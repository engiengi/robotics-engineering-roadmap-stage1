"""ROS Image -> real AI worker -> Detection2DArray -> optical Z -> timestamped TF.

One inference in flight; choose the newest exact-stamp RGB-D pair instead of
growing an image queue. Empty detections and invalid depth never become targets.
"""
import argparse,json,time,signal,fcntl,hashlib
from photo_results import photo_panel
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
from collections import OrderedDict
import cv2,numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from rclpy.duration import Duration
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image,CameraInfo,PointCloud2,PointField
from sensor_msgs_py import point_cloud2
from geometry_msgs.msg import PointStamped,Point
from vision_msgs.msg import Detection2DArray,Detection2D,ObjectHypothesisWithPose
from visualization_msgs.msg import Marker,MarkerArray
from cv_bridge import CvBridge
from tf2_ros import Buffer,TransformListener
from tf2_geometry_msgs import do_transform_point
from geometry import validate_pair,sample_depth,deproject
from rgbd_capture import stamp,depth_color

ROOT=Path(__file__).resolve().parents[1]
def atomic_json(path,data):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2));tmp.replace(path)

class Vision(Node):
    def __init__(self,args):
        super().__init__('lecture12_vision',automatically_declare_parameters_from_overrides=True)
        self.args=args;self.out=new_dir(args.output)
        self.inbox=ROOT/'runtime/inference';self.inbox.mkdir(exist_ok=True)
        if not (self.inbox/'ready.json').exists():raise RuntimeError('Start ai.sh --serve first')
        self.client_lock=(self.inbox/'client.lock').open('a')
        try:fcntl.flock(self.client_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError('Another vision demo is running; stop it before starting a new demo')
        if (self.inbox/'request.json').exists() or (self.inbox/'result.json').exists():raise RuntimeError('Inference inbox is busy; stop previous client first')
        self.photo_token=None;self.previous_photo=None;self.photo_folders=[]
        self.accept=True;self.bridge=CvBridge();self.pending=OrderedDict();self.arrivals={};self.info=None;self.busy=None;self.seq=0;self.done=0;self.rows=[];self.start=time.monotonic();self.video=None;self.last_save=0.;self.received={'rgb':0,'depth':0};self.dropped=0;self.errors=[]
        self.tf=Buffer(cache_time=Duration(seconds=120));self.listener=TransformListener(self.tf,self)
        self.create_subscription(CameraInfo,'/wrist_camera/camera_info',lambda m:setattr(self,'info',m),qos_profile_sensor_data)
        for kind,topic in [('rgb','image_raw'),('depth','depth')]:self.create_subscription(Image,'/wrist_camera/'+topic,lambda m,k=kind:self.receive(k,m),qos_profile_sensor_data)
        self.detection_pub=self.create_publisher(Detection2DArray,'/vision/detections',10)
        self.point_pub=self.create_publisher(PointStamped,'/vision/point_base',10)
        self.camera_pub=self.create_publisher(PointStamped,'/vision/point_camera',10)
        self.marker_pub=self.create_publisher(MarkerArray,'/vision/markers',10)
        self.cloud_pub=self.create_publisher(PointCloud2,'/vision/cloud',1)
        self.create_timer(.02,self.tick)
        if args.gui:
            cv2.namedWindow('Lecture 12 | Vision to Robot Base',cv2.WINDOW_NORMAL);cv2.resizeWindow('Lecture 12 | Vision to Robot Base',1280,800)

    def receive(self,kind,msg):
        self.received[kind]+=1;key=stamp(msg);self.pending.setdefault(key,{})[kind]=msg
        if kind=='rgb':self.arrivals[key]=time.monotonic()
        while len(self.pending)>60:
            old,_=self.pending.popitem(last=False);self.arrivals.pop(old,None);self.dropped+=1

    def tick(self):
        if self.args.gui:cv2.waitKey(1)
        result=self.inbox/'result.json'
        if self.busy is not None and result.exists():
            r=json.loads(result.read_text())
            if r['request_id']!=self.busy['id']:raise RuntimeError('Inference result ID mismatch')
            result.unlink()
            if 'error' in r:
                self.errors.append(r['error'])
                self.get_logger().error('Inference input rejected: '+r['error']+'; correct the model/ROI controls')
                atomic_json(ROOT/'runtime/vision_status.json',{'error':r['error'],'control_id':self.busy['config'].get('control_id')})
            else:
                if self.busy.get('source')=='photo':self.finish_photo(r)
                else:self.finish_result(r)
            self.busy=None
        if self.busy is not None:
            if time.monotonic()-self.busy['submitted']>30:raise TimeoutError('AI worker did not respond')
            return
        if not self.accept:return
        config={'model':self.args.model,'prompt':self.args.prompt,'track':True,'source':'live'}
        control=ROOT/'runtime/vision_control.json'
        if control.exists():config.update(json.loads(control.read_text()))
        if config.get('source')=='photo':
            token=config.get('control_id')
            if token==self.photo_token:return
            self.photo_token=token
            try:
                source=(ROOT/config['photo']).resolve()
                source.relative_to(ROOT)
                bgr=cv2.imread(str(source))
                if bgr is None:raise ValueError('Choose a readable PNG or JPEG photo')
                config['track']=False
                identifier='photo_'+str(token)
                cv2.imwrite(str(self.inbox/'input.png'),bgr)
                self.busy={'id':identifier,'source':'photo','bgr':bgr,'submitted':time.monotonic(),'config':config,'source_name':config.get('photo_name',source.name)}
                atomic_json(self.inbox/'request.json',{'request_id':identifier,'image':str(self.inbox/'input.png'),**config,'metadata':{'source':'photo','source_name':config.get('photo_name',source.name)}})
            except (ValueError,KeyError) as exc:
                atomic_json(ROOT/'runtime/vision_status.json',{'error':str(exc),'control_id':token})
            return
        if self.info is None:return
        keys=[k for k,p in self.pending.items() if len(p)==2]
        if not keys:return
        ns=max(keys);pair=self.pending[ns];rgb,dep=pair['rgb'],pair['depth']
        try:
            validate_pair(rgb,dep,self.info)
            self.tf.lookup_transform('panda_link0',rgb.header.frame_id,Time.from_msg(rgb.header.stamp))
        except Exception as exc:
            self.errors.append(str(exc));return
        received=self.arrivals[ns]
        for k in list(self.pending):
            if k<=ns:self.pending.pop(k);self.arrivals.pop(k,None)
        bgr=self.bridge.imgmsg_to_cv2(rgb,'bgr8');depth=self.bridge.imgmsg_to_cv2(dep,'passthrough')
        self.seq+=1;identifier=f'{self.seq:06d}_{ns}'
        cv2.imwrite(str(self.inbox/'input.png'),bgr,[cv2.IMWRITE_PNG_COMPRESSION,1])
        self.busy={'id':identifier,'bgr':bgr,'depth':depth,'rgb':rgb,'info':self.info,'submitted':time.monotonic(),'received':received,'config':config}
        atomic_json(self.inbox/'request.json',{'request_id':identifier,'image':str(self.inbox/'input.png'),**config,'metadata':{'stamp_ns':ns,'frame_id':rgb.header.frame_id}})

    def finish_photo(self,r):
        b=self.busy;out=new_dir(ROOT/'results/images/photo01')
        r.update({'source':'photo','source_name':b['source_name'],'control_id':b['config']['control_id'],
                  'robot_coordinates':False,'input_sha256':hashlib.sha256(b['bgr'].tobytes()).hexdigest(),
                  'result_wall_time':time.time(),'output_directory':str(out.relative_to(ROOT))})
        cv2.imwrite(str(out/'input.png'),b['bgr']);atomic_json(out/'result.json',r)
        panel=photo_panel(self.previous_photo,(b['bgr'],r))
        cv2.imwrite(str(out/'comparison.png'),panel)
        self.previous_photo=(b['bgr'],r);self.photo_folders.append(str(out.relative_to(ROOT)))
        atomic_json(ROOT/'runtime/vision_status.json',r)
        if self.args.gui:
            cv2.setWindowTitle('Lecture 12 | Vision to Robot Base','Lecture 12 | PHOTO comparison')
            cv2.imshow('Lecture 12 | Vision to Robot Base',panel);cv2.waitKey(1)
        print('PHOTO_RESULT '+json.dumps(r),flush=True)

    def marker(self,i,typ,xyz,scale,color,text='',frame='panda_link0'):
        m=Marker();m.header.frame_id=frame;m.header.stamp=self.get_clock().now().to_msg();m.ns='lecture12';m.id=i;m.type=typ;m.action=Marker.ADD
        m.pose.orientation.w=1.;m.pose.position.x,m.pose.position.y,m.pose.position.z=map(float,xyz)
        m.scale.x,m.scale.y,m.scale.z=map(float,scale);m.color.r,m.color.g,m.color.b,m.color.a=map(float,color);m.text=text
        return m

    def finish_result(self,r):
        b=self.busy;rgb=b['rgb'];im=b['bgr'];depth=b['depth'];info=b['info'];self.done+=1
        if 'error' in r:self.errors.append(r['error']);return
        msg=Detection2DArray();msg.header=rgb.header;targets=[];drawn=im.copy();dc=depth_color(depth)
        markers=MarkerArray();clear=Marker();clear.action=Marker.DELETEALL;markers.markers.append(clear)
        markers.markers.append(self.marker(1,Marker.CUBE,[.4,0,-.035],[1.2,1,.07],[.3,.35,.4,.5]))
        # Moving objects are represented by the measured RGB-D point cloud.
        for i,box in enumerate(r['boxes']):
            x1,y1,x2,y2=box['xyxy'];u,v=int(round((x1+x2)/2)),int(round((y1+y2)/2))
            det=Detection2D();det.header=rgb.header;det.id=str(box.get('track_id',i))
            det.bbox.center.position.x=float((x1+x2)/2);det.bbox.center.position.y=float((y1+y2)/2);det.bbox.size_x=float(x2-x1);det.bbox.size_y=float(y2-y1)
            hyp=ObjectHypothesisWithPose();hyp.hypothesis.class_id=box['label'];hyp.hypothesis.score=box['score'];det.results.append(hyp);msg.detections.append(det)
            cv2.rectangle(drawn,(int(x1),int(y1)),(int(x2),int(y2)),(40,230,80),2)
            label=f"{box['label']} {box['score']:.2f}"+(f" ID {box['track_id']}" if 'track_id' in box else '')
            cv2.putText(drawn,label,(max(0,int(x1)),max(20,int(y1)-5)),cv2.FONT_HERSHEY_SIMPLEX,.55,(20,20,20),3);cv2.putText(drawn,label,(max(0,int(x1)),max(20,int(y1)-5)),cv2.FONT_HERSHEY_SIMPLEX,.55,(80,255,120),1)
            if not any(word in box['label'] for word in ['cup','bottle','red block']):continue
            target={'label':box['label'],'pixel_uv':[u,v],'box':box}
            try:
                z,valid=sample_depth(depth,u,v,radius=1);xyz=deproject(u,v,z,info.k)
                p=PointStamped();p.header=rgb.header;p.point.x,p.point.y,p.point.z=map(float,xyz)
                # Required: timestamp of the ORIGINAL sensor frame, never Time().
                tf=self.tf.lookup_transform('panda_link0',p.header.frame_id,Time.from_msg(p.header.stamp))
                pb=do_transform_point(p,tf);pb.header.stamp=rgb.header.stamp
                self.camera_pub.publish(p);self.point_pub.publish(pb)
                base=[pb.point.x,pb.point.y,pb.point.z];t=tf.transform.translation;q=tf.transform.rotation
                target.update({'depth_z_m':z,'valid_roi_pixels':valid,'camera_xyz_m':xyz.tolist(),'base_xyz_m':base,'tf_stamp_ns':stamp(tf),'base_from_camera':{'translation':[t.x,t.y,t.z],'quaternion_xyzw':[q.x,q.y,q.z,q.w]}})
                cv2.drawMarker(drawn,(u,v),(0,220,255),cv2.MARKER_CROSS,16,2);cv2.drawMarker(dc,(u,v),(255,255,255),cv2.MARKER_CROSS,16,2)
                markers.markers.append(self.marker(10+i,Marker.SPHERE,base,[.015]*3,[.1,1,.3,1]))
                markers.markers.append(self.marker(40+i,Marker.TEXT_VIEW_FACING,[base[0],base[1],base[2]+.07],[0,0,.022],[1,1,1,1],box['label']))
            except Exception as exc:target['error']=str(exc)
            targets.append(target)
        self.detection_pub.publish(msg);self.marker_pub.publish(markers)
        # A sparse colored point cloud uses the SAME calibrated RGB-D frame.
        h,w=depth.shape;vv,uu=np.mgrid[0:h:6,0:w:6];zz=depth[::6,::6];valid=np.isfinite(zz)&(zz>.05)&(zz<2.)
        cloud=np.zeros(int(valid.sum()),dtype=[('x','<f4'),('y','<f4'),('z','<f4'),('rgb','<u4')])
        cloud['x']=((uu-info.k[2])*zz/info.k[0])[valid];cloud['y']=((vv-info.k[5])*zz/info.k[4])[valid];cloud['z']=zz[valid]
        c=im[::6,::6][valid].astype(np.uint32);cloud['rgb']=(c[:,2]<<16)|(c[:,1]<<8)|c[:,0]
        fields=[PointField(name=n,offset=i*4,datatype=PointField.UINT32 if n=='rgb' else PointField.FLOAT32,count=1) for i,n in enumerate(['x','y','z','rgb'])]
        self.cloud_pub.publish(point_cloud2.create_cloud(rgb.header,fields,cloud))
        r.update({'result_wall_time':time.time(),'stamp_ns':stamp(rgb),'rgb_encoding':rgb.encoding,'depth_encoding':'32FC1','frame_id':rgb.header.frame_id,'k':list(info.k),'d':list(info.d),'targets':targets,'ros_receive_to_result_ms':(time.monotonic()-b['received'])*1000,'submission_to_result_ms':(time.monotonic()-b['submitted'])*1000,'simulation_result_age_s':self.get_clock().now().nanoseconds/1e9-stamp(rgb)/1e9})
        self.rows.append(r)
        panel=np.zeros((900,1280,3),np.uint8);panel[:]=(27,35,48)
        panel[90:570,:640]=cv2.resize(drawn,(640,480));panel[90:570,640:]=cv2.resize(dc,(640,480))
        def text(s,y,color=(240,240,240),scale=.7):cv2.putText(panel,s,(22,y),cv2.FONT_HERSHEY_SIMPLEX,scale,color,1,cv2.LINE_AA)
        text('LECTURE 12 | ROS RGB -> AI -> Depth -> Camera XYZ -> Base XYZ',33,scale=.82)
        text(f"{r['model']} | {r.get('prompt') or 'COCO classes / ByteTrack'} | capture {stamp(rgb)/1e9:.3f}s",66,(100,220,255),.63)
        region = r.get('roi')
        text(f"Threshold {r['threshold']:.2f} | ROI xyxy [px]: {region if region is not None else 'full image'} | boxes: {len(r['boxes'])}",86,scale=.52)
        text(f"640x480 view | RGB {rgb.width}x{rgb.height} {rgb.encoding} | Depth Z [m]; color 0.35-0.65m",604,scale=.65)
        text(f"Inference {r['inference_ms']:.1f} ms | model pipeline {r['total_ms']:.1f} ms | ROS receive-to-result {r['ros_receive_to_result_ms']:.1f} ms",638,scale=.65)
        for i,t in enumerate(targets[:3]):
            y=677+i*65
            if 'error' in t:text(t['label']+': invalid depth / TF: '+t['error'][:70],y,(80,100,255),.6);continue
            text(f"{t['label']} pixel={t['pixel_uv']} Z={t['depth_z_m']:.4f}m | Camera="+str([round(x,4) for x in t['camera_xyz_m']]),y,scale=.65)
            text('Base='+str([round(x,4) for x in t['base_xyz_m']])+f" m | TF at capture {t['tf_stamp_ns']/1e9:.3f}s",y+29,(100,245,150),.65)
        text('Surface points are observations; a collision-free grasp pose needs additional planning.',884,(175,190,210),.58)
        if self.video is None:self.video=cv2.VideoWriter(str(self.out/'vision_pipeline.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),10.,(1280,900))
        self.video.write(panel)
        if self.done==1 or time.monotonic()-self.last_save>self.args.save_interval:
            stem=f'result_{self.done:06d}';r['file_stem']=stem
            cv2.imwrite(str(self.out/(stem+'_rgb.png')),im);np.save(self.out/(stem+'_depth.npy'),depth)
            cv2.imwrite(str(self.out/(stem+'_panel.png')),panel);atomic_json(self.out/(stem+'.json'),r);cv2.imwrite(str(self.out/'latest_panel.png'),panel);self.last_save=time.monotonic()
        if self.args.gui:
            cv2.setWindowTitle('Lecture 12 | Vision to Robot Base','Lecture 12 | LIVE RGB-D')
            cv2.imshow('Lecture 12 | Vision to Robot Base',panel);cv2.waitKey(1)
        atomic_json(ROOT/'runtime/vision_status.json',{'source':'live','model':r['model'],'prompt':r.get('prompt'),'stamp_ns':stamp(rgb),'control_id':b['config'].get('control_id')})
        if self.done%10==0:print(f"RESULT {self.done} {r['model']} boxes={len(r['boxes'])} targets={[(t['label'],t.get('base_xyz_m')) for t in targets]}",flush=True)

    def finish(self):
        if self.video:self.video.release()
        atomic_json(self.out/'results.json',self.rows)
        atomic_json(self.out/'summary.json',{'results':self.done,'photo_runs':self.photo_folders,'received':self.received,'dropped_unmatched':self.dropped,'duration_s':time.monotonic()-self.start,'errors':self.errors[-30:],'video_timebase':'10 FPS presentation, original sensor/result times recorded in results.json'})

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--duration',type=float,default=60);p.add_argument('--model',choices=['yolo','grounding'],default='yolo');p.add_argument('--prompt',default='a cup. a bottle. a red block.');p.add_argument('--gui',action='store_true');p.add_argument('--save-interval',type=float,default=2.)
    args,other=p.parse_known_args();rclpy.init(args=other);node=Vision(args)
    stopping=False
    def request_stop(signum,frame):
        nonlocal stopping
        stopping=True
    signal.signal(signal.SIGINT,request_stop)
    signal.signal(signal.SIGTERM,request_stop)
    try:
        while rclpy.ok() and not stopping and time.monotonic()-node.start<args.duration:rclpy.spin_once(node,timeout_sec=.05)
    except (KeyboardInterrupt,ExternalShutdownException):pass
    finally:
        node.accept=False
        deadline=time.monotonic()+30
        try:
            while rclpy.ok() and node.busy is not None and time.monotonic()<deadline:rclpy.spin_once(node,timeout_sec=.05)
        finally:
            node.finish();node.destroy_node();rclpy.try_shutdown();node.client_lock.close()
    if not node.done and not node.photo_folders:raise SystemExit('No inference results')
if __name__=='__main__':main()
