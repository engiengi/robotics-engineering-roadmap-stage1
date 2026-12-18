"""Independent ROS2 subscriber: exact serialized messages + lossless JSON fields."""
import argparse,json,time,base64,signal
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.serialization import serialize_message
from rosidl_runtime_py.convert import message_to_ordereddict
from sensor_msgs.msg import Imu
from rosgraph_msgs.msg import Clock
from tf2_msgs.msg import TFMessage

p=argparse.ArgumentParser();p.add_argument('--output',default='results/ros');p.add_argument('--stop-file');a=p.parse_args()
out=new_dir(a.output)
rclpy.init();node=Node('lecture13_imu_recorder');node.set_parameters([rclpy.parameter.Parameter('use_sim_time',value=True)])
files={topic:open(out/(topic.strip('/')+'.jsonl'),'w') for topic in ['/imu','/clock','/tf']}
counts={k:0 for k in files};running=True
def callback(topic,msg):
    files[topic].write(json.dumps({'received_wall_ns':time.time_ns(),'message':message_to_ordereddict(msg),
       'cdr_base64':base64.b64encode(serialize_message(msg)).decode()})+'\n')
    files[topic].flush();counts[topic]+=1
subs=[]
for topic,typ in [('/imu',Imu),('/clock',Clock),('/tf',TFMessage)]:
    subs.append(node.create_subscription(typ,topic,lambda msg,t=topic:callback(t,msg),qos_profile_sensor_data))
def stop(*_):
    global running
    running=False
signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
print('ROS_RECORDER_READY',flush=True)
try:
    while running and not (a.stop_file and Path(a.stop_file).exists()):rclpy.spin_once(node,timeout_sec=.2)
finally:
    for f in files.values():f.close()
    (out/'metadata.json').write_text(json.dumps({'counts':counts,'use_sim_time':True,'node':node.get_name(),'serialization':'ROS2 CDR, base64 for lossless archive'},indent=2))
    node.destroy_node();rclpy.shutdown()
