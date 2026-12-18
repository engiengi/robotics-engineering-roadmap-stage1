"""Audit recorded arrays and replay in an isolated ROS domain, never into live control."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import time

import rclpy
from rclpy.serialization import deserialize_message
from rclpy.qos import qos_profile_sensor_data
import rosbag2_py
from sensor_msgs.msg import JointState, Image, CameraInfo
from rosgraph_msgs.msg import Clock

p=argparse.ArgumentParser();p.add_argument('--run',default='data/run5');a=p.parse_args()
if os.environ.get('ROS_DOMAIN_ID')!='112':raise SystemExit('Run with ROS_DOMAIN_ID=112 (isolated replay domain)')
out=Path(a.run);reader=rosbag2_py.SequentialReader()
reader.open(rosbag2_py.StorageOptions(uri=str(out/'rosbag'),storage_id='mcap'),rosbag2_py.ConverterOptions('',''))
counts=Counter();bad=[];lengths={};q1=[]
while reader.has_next():
    topic,raw,stamp=reader.read_next();counts[topic]+=1
    if topic in ('/joint_states','/joint_command'):
        m=deserialize_message(raw,JointState)
        key=','.join(str(len(getattr(m,k))) for k in ('name','position','velocity','effort'))
        lengths.setdefault(topic,Counter())[key]+=1
        if len(set(m.name))!=len(m.name) or any(len(getattr(m,k)) not in (0,len(m.name)) for k in ('position','velocity','effort')):
            bad.append({'topic':topic,'time':stamp,'lengths':key})
        if topic=='/joint_states' and 'panda_joint1' in m.name:q1.append(m.position[list(m.name).index('panda_joint1')])
audit={'topic_counts':dict(counts),'joint_array_lengths':lengths,'malformed_messages':bad,
       'joint1_actual_range_rad':[min(q1),max(q1)],'success':not bad and max(q1)-min(q1)>.1}
(out/'bag_array_audit.json').write_text(json.dumps(audit,indent=2))
rclpy.init();node=rclpy.create_node('lecture11_isolated_replay_probe');received=Counter();stamps={};images=[]
def receive(topic,m):
    received[topic]+=1
    stamp=m.clock if topic=='/clock' else m.header.stamp
    stamps.setdefault(topic,[]).append(stamp.sec+stamp.nanosec*1e-9)
    if topic.endswith('image_raw'):images.append([m.width,m.height,m.encoding])
for cls,topic in [(Clock,'/clock'),(JointState,'/joint_states'),(Image,'/wrist_camera/image_raw'),(CameraInfo,'/wrist_camera/camera_info')]:
    node.create_subscription(cls,topic,lambda m,t=topic:receive(t,m),qos_profile_sensor_data)
with (out/'replay_player.log').open('w') as log:
    player=subprocess.Popen(['ros2','bag','play',str(out/'rosbag'),'--delay','1','--playback-duration','8','--disable-keyboard-controls'],stdout=log,stderr=subprocess.STDOUT)
    deadline=time.monotonic()+15
    while time.monotonic()<deadline and player.poll() is None:rclpy.spin_once(node,timeout_sec=.05)
    if player.poll() is None:player.terminate();player.wait(timeout=5)
result={'domain_id':112,'generated_clock':False,'player_exit_code':player.returncode,'received':dict(received),
        'stamp_ranges':{k:[min(v),max(v)] for k,v in stamps.items()},'image':images[-1] if images else None,
        'success':player.returncode==0 and len(received)==4 and all(n>1 for n in received.values())}
(out/'replay_verification.json').write_text(json.dumps(result,indent=2));print(json.dumps({'audit':audit,'replay':result},indent=2))
node.destroy_node();rclpy.try_shutdown()
if not audit['success'] or not result['success']:raise SystemExit(1)
