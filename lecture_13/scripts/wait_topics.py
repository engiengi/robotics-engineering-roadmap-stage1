"""Wait for usable sensor timing before opening the ROS displays."""
import math
import time
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan, PointCloud2
from rosgraph_msgs.msg import Clock

rclpy.init()
node = Node('lecture13_sensor_ready')
ready = {'scan': 0, 'cloud': False, 'clock': False}

def scan(msg):
    valid = (
        msg.header.frame_id == 'base_scan' and len(msg.ranges) > 0
        and math.isfinite(msg.scan_time) and 0 < msg.scan_time < 1
        and math.isfinite(msg.time_increment) and msg.time_increment >= 0
        and msg.time_increment * len(msg.ranges) <= 2 * msg.scan_time
        and any(math.isfinite(v) and v > 0 for v in msg.ranges)
    )
    ready['scan'] = ready['scan'] + 1 if valid else 0

def cloud(msg):
    ready['cloud'] = (
        msg.header.frame_id == 'base_scan' and msg.width * msg.height > 0
        and len(msg.data) == msg.row_step * msg.height
        and {'x', 'y', 'z'} <= {field.name for field in msg.fields}
    )

def clock(msg):
    ready['clock'] = msg.clock.sec > 0 or msg.clock.nanosec > 0

subscriptions = [
    node.create_subscription(LaserScan, '/scan', scan, qos_profile_sensor_data),
    node.create_subscription(PointCloud2, '/point_cloud', cloud, qos_profile_sensor_data),
    node.create_subscription(Clock, '/clock', clock, qos_profile_sensor_data),
]
deadline = time.monotonic() + 120
try:
    while time.monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=.2)
        if ready['scan'] >= 5 and ready['cloud'] and ready['clock']:
            print('READY: LiDAR / ROS2. RViz를 열어 실습을 진행하세요.')
            break
    else:
        raise RuntimeError('센서 수신을 확인하지 못했습니다. logs/sim.log를 확인하세요.')
finally:
    node.destroy_node()
    rclpy.shutdown()
