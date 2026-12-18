"""Exact-stamp ROS RGB-D recorder with CameraInfo, capture-time TF and previews."""
import argparse,json,time
from collections import OrderedDict
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import cv2,numpy as np
import rclpy
from rclpy.node import Node
from rclpy.time import Time
from rclpy.duration import Duration
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image,CameraInfo
from cv_bridge import CvBridge
from tf2_ros import Buffer,TransformListener
from geometry import validate_pair

def stamp(m):return m.header.stamp.sec*1000000000+m.header.stamp.nanosec
def depth_color(d):
    valid=np.isfinite(d)&(d>.05)&(d<3.)
    scaled=np.uint8(np.clip((np.nan_to_num(d,nan=0,posinf=0)-.35)/.30,0,1)*255)
    out=cv2.applyColorMap(255-scaled,cv2.COLORMAP_TURBO);out[~valid]=0;return out

class Capture(Node):
    def __init__(self,args):
        super().__init__('lecture12_rgbd_capture',automatically_declare_parameters_from_overrides=True)
        self.args=args;self.bridge=CvBridge();self.info=None;self.external=None;self.pending=OrderedDict();self.rows=[];self.count=0;self.last_save=-1.;self.start=time.monotonic()
        self.out=new_dir(args.output)
        state_path=Path(__file__).resolve().parents[1]/'runtime/sim_status.json'
        if state_path.is_file():
            state=json.loads(state_path.read_text())
            if state.get('ready'):
                state['snapshot_phase']='capture_start'
                (self.out/'scene_state.json').write_text(json.dumps(state,indent=2))
        self.tf=Buffer(cache_time=Duration(seconds=120));self.listener=TransformListener(self.tf,self)
        self.create_subscription(CameraInfo,'/wrist_camera/camera_info',lambda m:setattr(self,'info',m),qos_profile_sensor_data)
        self.create_subscription(Image,'/external_camera/image_raw',lambda m:setattr(self,'external',m),qos_profile_sensor_data)
        self.create_subscription(Image,'/wrist_camera/image_raw',lambda m:self.receive('rgb',m),qos_profile_sensor_data)
        self.create_subscription(Image,'/wrist_camera/depth',lambda m:self.receive('depth',m),qos_profile_sensor_data)
        self.create_timer(.02,self.process);self.video=None
        if args.gui:cv2.namedWindow('Lecture 12 | RGB + optical Z depth',cv2.WINDOW_NORMAL);cv2.resizeWindow('Lecture 12 | RGB + optical Z depth',1280,540)

    def receive(self,kind,msg):
        key=stamp(msg);self.pending.setdefault(key,{})[kind]=msg
        while len(self.pending)>120:self.pending.popitem(last=False)

    def process(self):
        if self.info is None:return
        for ns,pair in list(self.pending.items()):
            if len(pair)!=2:continue
            rgb,dep=pair['rgb'],pair['depth']
            try:tf=self.tf.lookup_transform('panda_link0',rgb.header.frame_id,Time.from_msg(rgb.header.stamp))
            except Exception:
                if self.args.require_tf:continue
                tf=None
            del self.pending[ns];validate_pair(rgb,dep,self.info)
            bgr=self.bridge.imgmsg_to_cv2(rgb,'bgr8');depth=self.bridge.imgmsg_to_cv2(dep,'passthrough')
            now=time.monotonic();self.count+=1
            row={'stamp_ns':ns,'sim_time_s':ns/1e9,'receive_elapsed_s':now-self.start,'receive_wall_unix_s':time.time(),
                'frame_id':rgb.header.frame_id,'rgb_encoding':rgb.encoding,'depth_encoding':dep.encoding,'width':rgb.width,'height':rgb.height,
                'rgb_step':rgb.step,'rgb_data_bytes':len(rgb.data),'depth_data_bytes':len(dep.data),'k':list(self.info.k),'d':list(self.info.d),
                'camera_info_stamp_ns':stamp(self.info),'depth_stamp_ns':stamp(dep),'depth_definition':'DistanceToImagePlane: optical Z, meters'}
            if tf:
                t=tf.transform.translation;q=tf.transform.rotation
                row['base_from_camera']={'translation':[t.x,t.y,t.z],'quaternion_xyzw':[q.x,q.y,q.z,q.w],'stamp_ns':stamp(tf)}
            if now-self.last_save>=self.args.interval:
                name=f'frame_{self.count:06d}';cv2.imwrite(str(self.out/(name+'_rgb.png')),bgr);np.save(self.out/(name+'_depth.npy'),depth)
                (self.out/(name+'.json')).write_text(json.dumps(row,indent=2));row['file_stem']=name;self.last_save=now
                if self.external is not None:cv2.imwrite(str(self.out/(name+'_external.png')),self.bridge.imgmsg_to_cv2(self.external,'bgr8'))
            shown=np.hstack([bgr,depth_color(depth)])
            shown=cv2.copyMakeBorder(shown,54,0,0,0,cv2.BORDER_CONSTANT,value=(24,32,45))
            cv2.putText(shown,f'ROS RGB {rgb.width}x{rgb.height} {rgb.encoding}   |   Depth {dep.encoding} meters (color: 0.35-0.65m)',(16,22),cv2.FONT_HERSHEY_SIMPLEX,.6,(245,245,245),1)
            cv2.putText(shown,f'capture {ns/1e9:.6f}s | exact RGB/Depth stamps | {rgb.header.frame_id}',(16,44),cv2.FONT_HERSHEY_SIMPLEX,.55,(100,225,255),1)
            if 'file_stem' in row:
                cv2.imwrite(str(self.out/'latest_rgb.png'),bgr);cv2.imwrite(str(self.out/'latest_depth.png'),depth_color(depth));cv2.imwrite(str(self.out/'latest_panel.png'),shown)
            if self.video is None:
                self.video=cv2.VideoWriter(str(self.out/'rgbd_preview.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),10.,(shown.shape[1],shown.shape[0]))
                if not self.video.isOpened():raise RuntimeError('Video writer failed')
            self.video.write(shown)
            if self.args.gui:cv2.imshow('Lecture 12 | RGB + optical Z depth',shown);cv2.waitKey(1)
            self.rows.append(row)
            if self.count%30==0:print(f'EXACT_PAIR {self.count} stamp={ns/1e9:.6f} TF={tf is not None} finite_depth={np.isfinite(depth).mean():.4f}',flush=True)

    def finish(self):
        if self.video:self.video.release()
        (self.out/'frames.json').write_text(json.dumps(self.rows,indent=2))
        summary={'pairs':self.count,'duration_s':time.monotonic()-self.start,'video_timebase':'10 FPS presentation; acquisition timestamps in frames.json','pending_frames_at_shutdown':len(self.pending),'pending_unpaired':sum(len(p)==1 for p in self.pending.values()),'pending_waiting_tf':sum(len(p)==2 for p in self.pending.values())}
        if len(self.rows)>1:
            sim=np.diff([r['sim_time_s'] for r in self.rows]);wall=np.diff([r['receive_elapsed_s'] for r in self.rows])
            summary.update({'sim_fps':float(1/np.mean(sim)),'wall_fps':float(1/np.mean(wall)),'wall_interval_p50_ms':float(np.median(wall)*1000),'wall_interval_p95_ms':float(np.percentile(wall,95)*1000)})
        (self.out/'summary.json').write_text(json.dumps(summary,indent=2));print(summary,flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--duration',type=float,default=12);p.add_argument('--interval',type=float,default=1.);p.add_argument('--gui',action='store_true');p.add_argument('--require-tf',action='store_true')
    args,ros=p.parse_known_args();rclpy.init(args=ros);n=Capture(args)
    try:
        while rclpy.ok() and time.monotonic()-n.start<args.duration:rclpy.spin_once(n,timeout_sec=.1)
    except KeyboardInterrupt:pass
    finally:n.finish();n.destroy_node();rclpy.try_shutdown()
    if n.count<2:raise SystemExit('No synchronized RGB-D stream')
if __name__=='__main__':main()
