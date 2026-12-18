"""Inspect FK and IK through MoveIt services without executing a trajectory."""
import argparse
import copy
import rclpy
from moveit_msgs.srv import GetPositionFK, GetPositionIK
from joint_data import ARM
from moveit_experiment import Experiment

p=argparse.ArgumentParser();p.add_argument('--output',default='data/kinematics/practice01')
a,ros=p.parse_known_args();a.official=False;a.home_only=False
rclpy.init(args=ros);n=Experiment(a)
try:
    n.spin_for(2);state=n.robot_state()
    request=GetPositionFK.Request();request.header.frame_id='panda_link0';request.fk_link_names=['panda_hand'];request.robot_state=state
    before=n.call('fk',request);n.save('fk_current',before)
    request.robot_state=copy.deepcopy(state)
    idx=request.robot_state.joint_state.name.index('panda_joint1')
    request.robot_state.joint_state.position[idx]+=.25
    after=n.call('fk',request);n.save('fk_changed_joint1',after)
    print('FK: hypothetical joint1 +0.25 rad; robot is not moved.')
    for label,result in [('current',before),('joint1 +0.25',after)]:
        point=result.pose_stamped[0].pose.position
        print(f'{label:14s} hand XYZ = ({point.x:.4f}, {point.y:.4f}, {point.z:.4f}) m')
    for label,far in [('reachable',False),('unreachable',True)]:
        ik=GetPositionIK.Request();ik.ik_request.group_name='panda_arm';ik.ik_request.ik_link_name='panda_hand'
        ik.ik_request.robot_state=state;ik.ik_request.pose_stamped=copy.deepcopy(before.pose_stamped[0])
        ik.ik_request.avoid_collisions=True;ik.ik_request.timeout.sec=3
        if far:
            point=ik.ik_request.pose_stamped.pose.position;point.x=point.y=point.z=2.
        result=n.call('ik',ik);n.save('ik_'+label,result)
        print(f'IK {label}: error_code={result.error_code.val}')
        if result.error_code.val==1:
            values=dict(zip(result.solution.joint_state.name,result.solution.joint_state.position))
            print('  joints:',{name:round(values[name],4) for name in ARM})
finally:
    n.destroy_node();rclpy.try_shutdown()
