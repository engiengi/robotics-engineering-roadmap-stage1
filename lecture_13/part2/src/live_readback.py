"""Small live subscriber for a readable terminal evidence capture."""
import argparse
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu
p=argparse.ArgumentParser();p.add_argument('--topic',default='/imu');a=p.parse_args()
rclpy.init();node=Node('lecture13_imu_readback');received=[]
sub=node.create_subscription(Imu,a.topic,received.append,qos_profile_sensor_data)
while not received:rclpy.spin_once(node,timeout_sec=1)
m=received[-1]
print('LIVE ROS2 '+a.topic)
print('sensor_msgs/msg/Imu')
print(f'stamp: {m.header.stamp.sec}.{m.header.stamp.nanosec:09d}')
print('frame_id:',m.header.frame_id)
print('accel [m/s2]')
for k in 'xyz':print(f'  {k}: {getattr(m.linear_acceleration,k):+.4f}')
print('gyro [rad/s]')
print('  '+', '.join(f'{k}={getattr(m.angular_velocity,k):.3f}' for k in 'xyz'))
print('quaternion [x, y, z, w]')
print('  '+', '.join(f'{getattr(m.orientation,k):.4f}' for k in 'xyzw'))
zero=all(v==0 for a in [m.orientation_covariance,m.angular_velocity_covariance,m.linear_acceleration_covariance] for v in a)
print('orientation covariance[0]:',m.orientation_covariance[0])
node.destroy_node();rclpy.shutdown()
