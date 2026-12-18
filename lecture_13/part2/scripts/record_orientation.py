"""Record independently received IMU source, raw and estimated ROS messages."""
import argparse, base64, json, signal, time
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.serialization import serialize_message
from rosidl_runtime_py.convert import message_to_ordereddict
from sensor_msgs.msg import Imu

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--output',type=Path,required=True)
p.add_argument('--stop-file',type=Path,required=True)
a=p.parse_args();a.output=new_dir(a.output)
rclpy.init();node=Node('lecture13_orientation_recorder')
topics={'/imu':'reference','/imu/raw':'raw','/imu/estimated':'estimated'}
files={t:(a.output/(n+'.jsonl')).open('w') for t,n in topics.items()}
counts={t:0 for t in topics};running=True
def record(topic,m):
    files[topic].write(json.dumps({'received_wall_ns':time.time_ns(),
        'message':message_to_ordereddict(m),
        'cdr_base64':base64.b64encode(serialize_message(m)).decode()})+'\n')
    files[topic].flush();counts[topic]+=1
subs=[node.create_subscription(Imu,t,lambda m,t=t:record(t,m),qos_profile_sensor_data) for t in topics]
def stop(*_):
    global running
    running=False
signal.signal(signal.SIGINT,stop);signal.signal(signal.SIGTERM,stop)
print('ORIENTATION_RECORDER_READY',flush=True)
try:
    while running and not a.stop_file.exists():rclpy.spin_once(node,timeout_sec=.2)
finally:
    for f in files.values():f.close()
    (a.output/'metadata.json').write_text(json.dumps({'topics':topics,'counts':counts,'source':'live ROS2 subscriptions; original CDR retained'},indent=2))
    node.destroy_node();rclpy.shutdown()
