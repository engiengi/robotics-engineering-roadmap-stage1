"""Record actual ROS2 LaserScan messages for the narrow-obstacle comparison."""
import argparse,json,time,math
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--count',type=int,default=10);a=p.parse_args()
root=Path(__file__).resolve().parents[1]
meta=json.loads((root/'runtime/sampling_case.json').read_text())
rclpy.init();node=Node('lecture13_sampling_recorder');rows=[];last=-1.;seen=0

def receive(m):
 global last,seen
 t=m.header.stamp.sec+m.header.stamp.nanosec*1e-9
 if t-last<.099:return
 last=t;seen+=1
 if seen<=20:return
 rows.append(dict(stamp_s=t,frame_id=m.header.frame_id,angle_min=m.angle_min,angle_increment=m.angle_increment,
                  scan_time=m.scan_time,time_increment=m.time_increment,range_min=m.range_min,range_max=m.range_max,
                  ranges=[float(x) if math.isfinite(x) else None for x in m.ranges]))
node.create_subscription(LaserScan,'/scan',receive,qos_profile_sensor_data)
end=time.monotonic()+120
while len(rows)<a.count and time.monotonic()<end:rclpy.spin_once(node,timeout_sec=.2)
node.destroy_node();rclpy.shutdown()
if len(rows)<a.count:raise SystemExit('Timed out before enough scans arrived')
a.output=new_file(a.output)
a.output.write_text(json.dumps(dict(source='Isaac Sim RTX LiDAR / ROS2 LaserScan',case=meta,scans=rows),allow_nan=False))
print(f'Saved {len(rows)} scans: {a.output}')
