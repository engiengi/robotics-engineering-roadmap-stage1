"""Small bounded simulation-only motion, with stale feedback and clock watchdogs."""
import argparse
import json
import time
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import JointState
from joint_data import ARM, HOME, rows, validate_target

def main():
    p=argparse.ArgumentParser(); p.add_argument('--home',action='store_true'); p.add_argument('--output',default='data/command_result.json')
    p.add_argument('--joint',type=int,choices=range(1,8),default=1);p.add_argument('--delta',type=float,default=.16)
    p.add_argument('--move-time',type=float,default=4.)
    args,other=p.parse_known_args()
    if not np.isfinite([args.delta,args.move_time]).all() or abs(args.delta)>.3 or not 2<=args.move_time<=15:p.error('delta: -0.3..0.3 rad, move-time: 2..15 s')
    rclpy.init(args=other)
    node=Node('lecture11_joint_command_demo',automatically_declare_parameters_from_overrides=True)
    pub=node.create_publisher(JointState,'/joint_command',10)
    state={}
    def receive(m):
        d=rows(m)
        if all(n in d and d[n]['position'] is not None for n in ARM):
            state.update(q=np.array([d[n]['position'] for n in ARM]),wall=time.monotonic(),stamp=m.header.stamp.sec+m.header.stamp.nanosec*1e-9)
    node.create_subscription(JointState,'/joint_states',receive,qos_profile_sensor_data)
    deadline=time.monotonic()+25
    while not state and time.monotonic()<deadline: rclpy.spin_once(node,timeout_sec=.1)
    if not state: raise RuntimeError('No actual joint feedback; refusing command')
    # An inactive ros2_control controller can still leave TopicBasedSystem writing.
    # Allow DDS discovery, then require this process to be the only publisher.
    discovery_end=time.monotonic()+1.
    while time.monotonic()<discovery_end:rclpy.spin_once(node,timeout_sec=.05)
    if node.count_publishers('/joint_command') != 1:
        raise RuntimeError('Another /joint_command publisher exists. Stop the complete MoveIt launch before the direct demo.')
    initial=state['q'].copy(); target=np.array(HOME) if args.home else initial+np.eye(7)[args.joint-1]*args.delta
    validate_target(target.tolist())
    all_errors=[];trace=[]
    for goal in ([target] if args.home else [target,initial]):
        start_q=state['q'].copy(); start_sim=state['stamp']; last_stamp=start_sim; last_progress=time.monotonic()
        while True:
            rclpy.spin_once(node,timeout_sec=.015)
            now=time.monotonic()
            if node.count_publishers('/joint_command') != 1:
                raise RuntimeError('Another command publisher appeared; direct command stopped')
            if now-state['wall']>3: raise RuntimeError('Joint feedback stale; command stopped')
            if state['stamp'] != last_stamp:
                last_stamp=state['stamp']; last_progress=now
            if now-last_progress>3: raise RuntimeError('Simulation clock stopped; command stopped')
            elapsed=state['stamp']-start_sim
            if elapsed<0: raise RuntimeError('Simulation reset during command')
            u=min(elapsed/args.move_time,1.); blend=3*u*u-2*u*u*u
            command=start_q+(goal-start_q)*blend
            msg=JointState(); msg.header.stamp=node.get_clock().now().to_msg(); msg.name=ARM; msg.position=command.tolist(); pub.publish(msg)
            trace.append({'stamp':state['stamp'],'target':command.tolist(),'actual':state['q'].tolist()})
            if elapsed>=args.move_time+2.:
                error=float(np.max(np.abs(state['q']-goal))); all_errors.append(error)
                print(f'Target reached: max arm error {error:.6f} rad',flush=True); break
    result={'initial':initial.tolist(),'outbound_target':target.tolist(),'final':state['q'].tolist(),
            'max_final_errors_rad':all_errors,'success':all(x<.035 for x in all_errors),'trace':trace,'joint':args.joint,'move_time':args.move_time}
    out=new_file(args.output); out.write_text(json.dumps(result,indent=2))
    node.destroy_node(); rclpy.try_shutdown()
    if not result['success']: raise SystemExit('Measured goal tolerance failed')
if __name__=='__main__': main()
