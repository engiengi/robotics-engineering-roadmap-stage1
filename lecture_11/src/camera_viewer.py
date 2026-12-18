"""Display actual ROS RGB via cv_bridge; measure and save received frames."""
import argparse
import json
import time
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image, CameraInfo
from cv_bridge import CvBridge

class Viewer(Node):
    def __init__(self,args):
        super().__init__('lecture11_camera_viewer',automatically_declare_parameters_from_overrides=True)
        self.args=args; self.bridge=CvBridge(); self.count=0; self.start=time.monotonic()
        self.last=None; self.first=None; self.differences=[]; self.stamps=[]; self.info=None; self.video=None
        self.out=new_dir(args.output)
        if args.frames:(self.out/'frames').mkdir(exist_ok=True)
        self.image_subscription=self.create_subscription(Image,'/wrist_camera/image_raw',self.receive,qos_profile_sensor_data)
        self.image_topic=self.image_subscription.topic_name
        self.window_title=f'ROS 2 received | {self.image_topic}'
        self.create_subscription(CameraInfo,'/wrist_camera/camera_info',self.camera_info,qos_profile_sensor_data)
        if not args.headless:
            cv2.namedWindow(self.window_title,cv2.WINDOW_NORMAL)
            cv2.resizeWindow(self.window_title,640,480)

    def camera_info(self,m):
        self.info={'width':m.width,'height':m.height,'k':list(m.k),'d':list(m.d),'frame_id':m.header.frame_id}

    def receive(self,m):
        frame=self.bridge.imgmsg_to_cv2(m,desired_encoding='bgr8')
        stamp=m.header.stamp.sec+m.header.stamp.nanosec*1e-9
        if self.first is None:
            self.first=frame.copy(); cv2.imwrite(str(self.out/'first_received.png'),frame)
        if self.last is not None:
            self.differences.append(float(np.mean(cv2.absdiff(frame,self.last))))
        self.last=frame.copy(); self.stamps.append(stamp); self.count+=1
        if self.args.frames:
            cv2.imwrite(str(self.out/'frames'/f'{self.count-1:06}.jpg'),frame,[cv2.IMWRITE_JPEG_QUALITY,94])
        if self.args.video:
            if self.video is None:
                self.video=cv2.VideoWriter(str(self.out/'received_rgb.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),15.,(m.width,m.height))
                if not self.video.isOpened(): raise RuntimeError('VideoWriter failed')
            self.video.write(frame)
        if not self.args.headless:
            shown=frame.copy()
            cv2.rectangle(shown,(0,0),(m.width,38),(20,30,40),-1)
            cv2.putText(shown,f'{self.image_topic} | sim {stamp:.3f}s',(12,25),cv2.FONT_HERSHEY_SIMPLEX,.55,(255,255,255),1)
            cv2.imshow(self.window_title,shown); cv2.waitKey(1)
        if self.count%30 == 0:
            print(f'RGB {m.width}x{m.height} {m.encoding} frame={m.header.frame_id} sim={stamp:.3f}s count={self.count}',flush=True)
            cv2.imwrite(str(self.out/'latest_received.png'),frame)

    def finish(self):
        if self.video: self.video.release()
        if self.last is not None: cv2.imwrite(str(self.out/'last_received.png'),self.last)
        elapsed=time.monotonic()-self.start
        (self.out/'camera_metrics.json').write_text(json.dumps({'image_topic':self.image_topic,'messages':self.count,'wall_duration_s':elapsed,
            'wall_fps_including_startup':self.count/elapsed,'first_sim_stamp':self.stamps[0] if self.stamps else None,
            'last_sim_stamp':self.stamps[-1] if self.stamps else None,'camera_info':self.info,
            'mean_frame_difference':float(np.mean(self.differences)) if self.differences else None,
            'max_frame_difference':max(self.differences,default=None),
            'video_timebase':'15 fps presentation; original ROS timestamps stored separately'},indent=2))
        (self.out/'frame_stamps.json').write_text(json.dumps(self.stamps))
        cv2.destroyAllWindows()

def main():
    p=argparse.ArgumentParser(); p.add_argument('--headless',action='store_true'); p.add_argument('--video',action='store_true')
    p.add_argument('--frames',action='store_true',help='Save every received RGB frame with frame_stamps.json')
    p.add_argument('--output',default='data/camera'); p.add_argument('--duration',type=float,default=0)
    args,other=p.parse_known_args(); rclpy.init(args=other); node=Viewer(args)
    try:
        while rclpy.ok() and (not args.duration or time.monotonic()-node.start<args.duration):
            rclpy.spin_once(node,timeout_sec=.1)
    except (KeyboardInterrupt,ExternalShutdownException): pass
    finally: node.finish(); node.destroy_node(); rclpy.try_shutdown()
    if not node.count: raise SystemExit('No camera images received')
if __name__=='__main__': main()
