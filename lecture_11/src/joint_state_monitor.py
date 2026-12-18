"""Live monitor and flushed long-format CSV with simulation stamps and epochs."""
import argparse
import csv
import time
from pathlib import Path
import rclpy
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import JointState
from joint_data import rows

class Monitor(Node):
    def __init__(self, output, duration):
        super().__init__('lecture11_joint_monitor', automatically_declare_parameters_from_overrides=True)
        self.output = Path(output)
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.stream = self.output.open('w', newline='')
        self.writer = csv.writer(self.stream)
        self.writer.writerow(['epoch','sim_time_s','wall_time_s','joint','position','velocity','effort','target_position'])
        self.targets = {}
        self.previous_stamp = None
        self.epoch = 0
        self.last_print = 0.
        self.start = time.monotonic()
        self.duration = duration
        self.count = 0
        self.create_subscription(JointState, '/joint_states', self.receive, qos_profile_sensor_data)
        self.create_subscription(JointState, '/joint_command', self.command, 10)

    def command(self, msg):
        try:
            for name, fields in rows(msg).items():
                if fields['position'] is not None:
                    self.targets[name] = fields['position']
        except ValueError as e:
            self.get_logger().warning(str(e))

    def receive(self, msg):
        try: data = rows(msg)
        except ValueError as e:
            self.get_logger().error(str(e)); return
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if self.previous_stamp is not None and stamp < self.previous_stamp:
            self.epoch += 1
        self.previous_stamp = stamp
        wall = time.time()
        for name, fields in data.items():
            self.writer.writerow([self.epoch,f'{stamp:.9f}',f'{wall:.6f}',name,
                                  fields['position'],fields['velocity'],fields['effort'],self.targets.get(name)])
        self.stream.flush()
        self.count += 1
        if time.monotonic()-self.last_print > 1.:
            print(f'\nSIM {stamp:9.3f} s | epoch {self.epoch} | messages {self.count}', flush=True)
            print('joint               position      velocity      effort    target', flush=True)
            def fmt(x): return '     n/a' if x is None else f'{x:8.4f}'
            for name, d in data.items():
                print(f'{name:20s} {fmt(d["position"])}  {fmt(d["velocity"])}  {fmt(d["effort"])} {fmt(self.targets.get(name))}',flush=True)
            self.last_print = time.monotonic()

def main():
    p=argparse.ArgumentParser(); p.add_argument('--output',default='data/joint_states.csv'); p.add_argument('--duration',type=float,default=0)
    args,ros_args=p.parse_known_args(); rclpy.init(args=ros_args)
    node=Monitor(args.output,args.duration)
    try:
        while rclpy.ok() and (not args.duration or time.monotonic()-node.start < args.duration):
            rclpy.spin_once(node,timeout_sec=.2)
    except (KeyboardInterrupt,ExternalShutdownException): pass
    finally:
        node.stream.close(); node.destroy_node(); rclpy.try_shutdown()
    if node.count == 0: raise SystemExit('No JointState received')
if __name__=='__main__': main()
