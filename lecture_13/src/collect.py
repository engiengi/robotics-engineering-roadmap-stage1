"""Save actual Humble messages, raw CDR, calibrated arrays and per-scan metrics.

Run after switching the simulator case. No synthetic sensor data fallback.
"""
import argparse,json,time,sys,shutil,zlib
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.serialization import serialize_message
from sensor_msgs.msg import LaserScan,PointCloud2
from lidar_math import scan_xy,front_stats,decode_cloud,box_roi,azimuth_coverage_deg

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--case',required=True,choices=['empty','low_box','tall_box'])
parser.add_argument('--output');parser.add_argument('--count',type=int,default=10);parser.add_argument('--warmup',type=int,default=10);parser.add_argument('--timeout',type=float,default=180)
args=parser.parse_args();meta=json.loads((ROOT/'runtime/case.json').read_text());cfg=meta['config']
if meta['case']!=args.case:raise SystemExit('Simulator case differs from collector case')
out=new_dir(ROOT/(args.output or 'results/'+args.case))
for d in ['raw','processed','screenshots','figures','logs']:(out/d).mkdir(parents=True,exist_ok=True)

def stamp(msg):return msg.header.stamp.sec+msg.header.stamp.nanosec*1e-9
def header(msg):return {'stamp':{'sec':msg.header.stamp.sec,'nanosec':msg.header.stamp.nanosec},'frame_id':msg.header.frame_id}
def write_json(path,value):path.write_text(json.dumps(value,indent=2,allow_nan=False))

class Collector(Node):
 def __init__(self):
    super().__init__('lecture13_collector');self.seen={'scan':0,'cloud':0};self.rows={'scan':[],'cloud':[]};self.last={'scan':None,'cloud':None};self.errors=[]
    self.messages={'scan':[],'cloud':[]};self.arrival=0.;self.fingerprints={'scan':None,'cloud':None};self.last_fresh={'scan':None,'cloud':None};self.repeated={'scan':0,'cloud':0}
    self.create_subscription(LaserScan,'/scan',lambda msg:self.receive('scan',msg),qos_profile_sensor_data)
    self.create_subscription(PointCloud2,'/point_cloud',lambda msg:self.receive('cloud',msg),qos_profile_sensor_data)
 def admit(self,kind,msg):
    t=stamp(msg)
    if t==self.last[kind]:return False
    self.last[kind]=t
    # rc22 writer can publish the previous full buffer with a new header stamp.
    # Count fresh scan payloads, separated by the configured 0.1 s scan period.
    checksum=zlib.crc32(msg.ranges if kind=='scan' else msg.data)
    if checksum==self.fingerprints[kind] or (self.last_fresh[kind] is not None and t-self.last_fresh[kind]<.099):
        self.repeated[kind]+=1;return False
    self.fingerprints[kind]=checksum;self.last_fresh[kind]=t;self.seen[kind]+=1
    return self.seen[kind]>args.warmup and len(self.messages[kind])<args.count
 def receive(self,kind,msg):
    if self.admit(kind,msg):self.messages[kind].append((msg,time.monotonic()))
 def scan(self,msg):
    try:
        i=len(self.rows['scan']);stem=f'scan_{i:03}'
        calibration={k:getattr(msg,k) for k in ['angle_min','angle_max','angle_increment','time_increment','scan_time','range_min','range_max']}
        m={'header':header(msg),**calibration,'length':len(msg.ranges)}
        a,xy,valid=scan_xy(msg.ranges,msg.angle_min,msg.angle_increment,msg.range_min,msg.range_max)
        coverage=float(np.degrees(msg.angle_increment*len(msg.ranges)))
        if coverage<350:raise ValueError('Incomplete LaserScan angle coverage '+str(coverage))
        if msg.header.frame_id!='base_scan':raise ValueError('Unexpected scan frame')
        (out/'raw'/f'{stem}.cdr').write_bytes(serialize_message(msg));write_json(out/'raw'/f'{stem}.json',m)
        np.savez_compressed(out/'raw'/f'{stem}.npz',ranges=np.asarray(msg.ranges),intensities=np.asarray(msg.intensities))
        np.savetxt(out/'processed'/f'{stem}_xy.csv',np.c_[np.arange(len(a)),a,msg.ranges,xy,valid.astype(int)],delimiter=',',header='index,angle_rad,range_m,x_sensor_m,y_sensor_m,valid',comments='')
        row={'index':i,'stamp_s':stamp(msg),'arrival_monotonic_s':self.arrival,'angle_coverage_deg':coverage,'frame_id':msg.header.frame_id,
             **front_stats(msg.ranges,msg.angle_min,msg.angle_increment,msg.range_min,msg.range_max,cfg['front_half_angle_deg'])}
        self.rows['scan'].append(row);print('SCAN',json.dumps(row),flush=True)
    except Exception as e:self.errors.append(str(e));self.get_logger().error(str(e))
 def cloud(self,msg):
    try:
        i=len(self.rows['cloud']);stem=f'cloud_{i:03}'
        fields=[{'name':f.name,'offset':f.offset,'datatype':f.datatype,'count':f.count} for f in msg.fields]
        m={'header':header(msg),'fields':fields,**{k:getattr(msg,k) for k in ['width','height','point_step','row_step','is_bigendian','is_dense']}}
        xyz,arrays=decode_cloud(msg.data,fields,msg.width,msg.height,msg.point_step,msg.row_step,msg.is_bigendian)
        valid=np.isfinite(xyz).all(1)&(np.linalg.norm(xyz,axis=1)>1e-6)
        points=xyz[valid];coverage=azimuth_coverage_deg(points)
        # fullScan controls acquisition; finite-return azimuth also depends on
        # occlusion, near range and mounting height. Keep it as an observation.
        if not meta['profiles']['3d']['full_scan']:raise ValueError('Enable fullScan for PointCloud2')
        if len(points)==0:raise ValueError('PointCloud2 contains no finite returns')
        if msg.header.frame_id!='base_scan':raise ValueError('Unexpected cloud frame')
        roi=box_roi(points,cfg['sensor_height_m'],meta['box_height_m'] or .35,cfg['box_front_distance_m'],cfg['box_width_m'],cfg['roi_x_tolerance_m'],cfg['roi_floor_exclusion_m'])
        box=points[roi];z=box[:,2]+cfg['sensor_height_m']
        (out/'raw'/f'{stem}.cdr').write_bytes(serialize_message(msg));(out/'raw'/f'{stem}.bin').write_bytes(bytes(msg.data));write_json(out/'raw'/f'{stem}.json',m)
        np.savez_compressed(out/'processed'/f'{stem}.npz',xyz=xyz,valid=valid,**{'field_'+k:v for k,v in arrays.items()})
        # Actual valid XYZ, binary little-endian PLY: no invented intensity/RGB.
        with (out/'processed'/f'{stem}.ply').open('wb') as f:
            f.write(('ply\nformat binary_little_endian 1.0\nelement vertex '+str(len(points))+'\nproperty float x\nproperty float y\nproperty float z\nend_header\n').encode());f.write(points.astype('<f4').tobytes())
        row={'index':i,'stamp_s':stamp(msg),'arrival_monotonic_s':self.arrival,'frame_id':msg.header.frame_id,'raw_points':len(xyz),'valid_points':len(points),'azimuth_coverage_deg':coverage,'box_roi_points':int(roi.sum()),
             'box_roi_z_world_min_m':float(z.min()) if len(z) else None,'box_roi_z_world_max_m':float(z.max()) if len(z) else None,
             'box_roi_x_median_m':float(np.median(box[:,0])) if len(box) else None,'box_roi_x_error_m':float(np.median(box[:,0])-1) if len(box) else None}
        self.rows['cloud'].append(row);print('CLOUD',json.dumps(row),flush=True)
    except Exception as e:self.errors.append(str(e));self.get_logger().error(str(e))

rclpy.init();node=Collector();start=time.monotonic()
try:
 while rclpy.ok() and time.monotonic()-start<args.timeout and any(len(v)<args.count for v in node.messages.values()):rclpy.spin_once(node,timeout_sec=.5)
 # Keep ROS callbacks fast. Compress/write only after all messages are received.
 for kind in ['scan','cloud']:
    for msg,arrival in node.messages[kind]:
        node.arrival=arrival;getattr(node,kind)(msg)
finally:
    meta.update({'capture_started_unix':time.time()-(time.monotonic()-start),'capture_duration_wall_s':time.monotonic()-start,'warmup_messages_per_topic':args.warmup,
                 'received_unique_messages':node.seen,'saved_scans':{k:len(v) for k,v in node.rows.items()},'collector_errors':node.errors,
                 'message_serialization':'ROS 2 Humble CDR; raw/*.cdr includes header; cloud*.bin is exact data buffer',
                 'point_coordinates':'base_scan, meters; world_z = sensor_z + local_z (rotation identity)',
                 'sampling':'Independent full scans per topic; changed payload CRC32 and >=0.099 s source-stamp spacing; not paired snapshots',
                 'discarded_repeated_or_early_messages':node.repeated})
    for kind,rows in node.rows.items():write_json(out/'processed'/f'{kind}_metrics.json',rows)
    write_json(out/'metadata.json',meta);node.destroy_node();rclpy.shutdown()
success=all(len(v)>=args.count for v in node.rows.values()) and not node.errors
print('CAPTURE_COMPLETE',success,meta['saved_scans'],flush=True);raise SystemExit(0 if success else 1)
