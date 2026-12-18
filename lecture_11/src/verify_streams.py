"""Observe actual ROS messages while testing the simulator's pause/play control."""
import json
from pathlib import Path
import time
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import JointState,Image,CameraInfo
from tf2_ros import Buffer, TransformListener

ROOT=Path(__file__).resolve().parents[1]
class Probe(Node):
    def __init__(self):
        super().__init__('lecture11_stream_probe')
        self.stamps={k:[] for k in ['clock','joint','image','info']}
        self.joint=None;self.info=None;self.resolution=None
        self.create_subscription(Clock,'/clock',lambda m:self.stamps['clock'].append(m.clock.sec+m.clock.nanosec*1e-9),qos_profile_sensor_data)
        for kind,cls,topic in [('joint',JointState,'/joint_states'),('image',Image,'/wrist_camera/image_raw'),('info',CameraInfo,'/wrist_camera/camera_info')]:
            self.create_subscription(cls,topic,lambda m,k=kind:self.receive(k,m),qos_profile_sensor_data)
        self.buffer=Buffer();self.listener=TransformListener(self.buffer,self)
    def receive(self,kind,m):
        self.stamps[kind].append(m.header.stamp.sec+m.header.stamp.nanosec*1e-9)
        if kind=='joint':self.joint=m
        if kind=='info':self.info=m
        if kind=='image':self.resolution=[m.width,m.height,m.encoding,m.header.frame_id]
    def spin_for(self,seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:rclpy.spin_once(self,timeout_sec=.02)
    def request(self,action):
        response=ROOT/'runtime/sim_response.json';response.unlink(missing_ok=True)
        tmp=ROOT/'runtime/probe.tmp';tmp.write_text(json.dumps({'action':action}));tmp.replace(ROOT/'runtime/sim_request.json')
        end=time.monotonic()+15
        while not response.exists() and time.monotonic()<end:self.spin_for(.05)
        if not response.exists():raise TimeoutError(action)
        result=json.loads(response.read_text())
        if not result.get('ok'):raise RuntimeError(result)
    def sample(self,duration):
        self.stamps={k:[] for k in self.stamps};self.spin_for(duration)
        return {k:{'count':len(v),'first':v[0] if v else None,'last':v[-1] if v else None,
                   'distinct':len(set(v))} for k,v in self.stamps.items()}
    def run(self):
        self.spin_for(3)
        playing=self.sample(3)
        try:
            self.request('pause');self.spin_for(1);paused=self.sample(2)
        finally:self.request('play')
        resumed=self.sample(3)
        transform=self.buffer.lookup_transform('panda_link0','wrist_camera_optical_frame',rclpy.time.Time())
        t=transform.transform
        result={'playing':playing,'paused':paused,'resumed':resumed,'image':self.resolution,
                'joint_field_lengths':{k:len(getattr(self.joint,k)) for k in ['name','position','velocity','effort']},
                'camera_K':list(self.info.k),'tf_base_to_camera':{'xyz':[t.translation.x,t.translation.y,t.translation.z],
                'xyzw':[t.rotation.x,t.rotation.y,t.rotation.z,t.rotation.w]},
                'success':all(playing[k]['distinct']>1 and resumed[k]['distinct']>1 and paused[k]['distinct']<=1 for k in self.stamps)}
        (ROOT/'data/stream_verification.json').write_text(json.dumps(result,indent=2))
        print('stage     topic   count  first stamp       last stamp        distinct')
        for stage,values in [('playing',playing),('paused',paused),('resumed',resumed)]:
            for topic,value in values.items():
                print(f"{stage:9s} {topic:6s} {value['count']:5d}  {str(value['first']):17s} {str(value['last']):17s} {value['distinct']}")
        print('Image:',self.resolution,'\nCamera K:',list(self.info.k))
        print('Saved: data/stream_verification.json')
        if not result['success']:raise RuntimeError('Stream pause/play test failed')
rclpy.init();node=Probe()
try:node.run()
finally:node.destroy_node();rclpy.try_shutdown()
