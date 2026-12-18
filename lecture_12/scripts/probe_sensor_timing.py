import json,time
from pathlib import Path
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
rclpy.init();n=Node('sensor_timing_probe');values={'rgb':[],'depth':[]}
def receive(k,m):values[k].append([m.header.stamp.sec*1000000000+m.header.stamp.nanosec,time.monotonic(),len(m.data)])
for k,t in [('rgb','image_raw'),('depth','depth')]:n.create_subscription(Image,'/wrist_camera/'+t,lambda m,k=k:receive(k,m),qos_profile_sensor_data)
start=time.monotonic()
while time.monotonic()-start<12:rclpy.spin_once(n,timeout_sec=.01)
r={k:{'received':len(v),'wall_fps':(len(v)-1)/(v[-1][1]-v[0][1]) if len(v)>1 else 0,'first_stamps':[x[0] for x in v[:10]]} for k,v in values.items()}
r['exact_pairs']=len(set(x[0] for x in values['rgb'])&set(x[0] for x in values['depth']))
Path('results/measurements/sensor_timing_probe.json').write_text(json.dumps({'summary':r,'raw':values},indent=2));print(r)
n.destroy_node();rclpy.shutdown()
