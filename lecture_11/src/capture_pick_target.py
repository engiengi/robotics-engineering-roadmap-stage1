"""Capture a synchronized RGB-D target, using TF at the image timestamp."""
import argparse,json,time
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import cv2
import rclpy
from rclpy.node import Node
from rclpy.time import Time
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image,CameraInfo
from cv_bridge import CvBridge
from tf2_ros import Buffer,TransformListener
from visual_target import locate

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a,rest=p.parse_known_args()
    a.output=new_file(a.output)
    rclpy.init(args=rest);node=Node('capture_pick_target',automatically_declare_parameters_from_overrides=True)
    buffer=Buffer();listener=TransformListener(buffer,node);bridge=CvBridge();pairs={};info=[None]
    def receive(kind,msg):
        stamp=msg.header.stamp.sec*10**9+msg.header.stamp.nanosec;pairs.setdefault(stamp,{})[kind]=msg
        for old in sorted(pairs)[:-20]:pairs.pop(old)
    node.create_subscription(CameraInfo,'/wrist_camera/camera_info',lambda m:info.__setitem__(0,m),qos_profile_sensor_data)
    for kind,topic in [('rgb','image_raw'),('depth','depth')]:node.create_subscription(Image,'/wrist_camera/'+topic,lambda m,k=kind:receive(k,m),qos_profile_sensor_data)
    end=time.monotonic()+30;error='No RGB-D/CameraInfo'
    try:
        while time.monotonic()<end:
            rclpy.spin_once(node,timeout_sec=.05)
            complete=[s for s,pair in pairs.items() if len(pair)==2]
            if not complete or info[0] is None:continue
            stamp=max(complete);pair=pairs.pop(stamp);rgb,dep=pair['rgb'],pair['depth'];ci=info[0]
            try:
                if len({m.header.frame_id for m in [rgb,dep,ci]})!=1 or (rgb.width,rgb.height)!=(ci.width,ci.height) or dep.encoding!='32FC1' or any(abs(x)>1e-8 for x in ci.d):raise ValueError('Rectified aligned RGB-D and matching CameraInfo required')
                tf=buffer.lookup_transform('panda_link0',rgb.header.frame_id,Time.from_msg(rgb.header.stamp))
                t=tf.transform.translation;q=tf.transform.rotation
                bgr=bridge.imgmsg_to_cv2(rgb,'bgr8');depth=bridge.imgmsg_to_cv2(dep,'passthrough')
                a.output.parent.mkdir(parents=True,exist_ok=True)
                cv2.imwrite(str(a.output.with_name(a.output.stem+'_input.png')),bgr)
                target,mask=locate(bgr,depth,ci.k,[t.x,t.y,t.z],[q.x,q.y,q.z,q.w]);target['stamp_s']=stamp/1e9
                a.output.parent.mkdir(parents=True,exist_ok=True)
                with a.output.open('w') as f:json.dump(target,f,indent=2)
                cv2.imwrite(str(a.output.with_suffix('.png')),bgr);cv2.imwrite(str(a.output.with_name(a.output.stem+'_mask.png')),mask.astype('uint8')*255)
                print(json.dumps(target,indent=2));return
            except Exception as exc:error=str(exc)
        raise RuntimeError('No usable target: '+error)
    finally:node.destroy_node();rclpy.try_shutdown()
if __name__=='__main__':main()
