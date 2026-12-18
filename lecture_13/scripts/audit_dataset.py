"""Humble-side independent round-trip audit of all raw CDR and exported arrays."""
import argparse,hashlib,json,sys,zlib
from pathlib import Path
import numpy as np
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import LaserScan,PointCloud2
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from lidar_math import decode_cloud,front_stats,box_roi,azimuth_coverage_deg
p=argparse.ArgumentParser();p.add_argument('--results',default='results');a=p.parse_args();results=ROOT/a.results
report={'status':'PASS','cases':{},'checks':['raw CDR deserialization','raw data buffer equality','NPZ equality','unique SHA256 payloads','>=0.099 s stamp spacing','LaserScan full angle; PointCloud2 fullScan setting and observed azimuth','ROI metrics recomputed from CDR','actual TurtleBot3 visual mesh count >=4']}
for case in ['empty','low_box','tall_box']:
    d=results/case;meta=json.loads((d/'metadata.json').read_text());cfg=meta['config'];checks={}
    assert meta['robot_visual_mesh_count']>=4
    for kind,typ in [('scan',LaserScan),('cloud',PointCloud2)]:
        paths=sorted((d/'raw').glob(kind+'_*.cdr'));assert len(paths)>=5
        metrics=json.loads((d/'processed'/f'{kind}_metrics.json').read_text());hashes=[];stamps=[]
        for i,path in enumerate(paths):
            msg=deserialize_message(path.read_bytes(),typ);stamps.append(msg.header.stamp.sec+msg.header.stamp.nanosec*1e-9);assert msg.header.frame_id=='base_scan'
            if kind=='scan':
                arr=np.load(path.with_suffix('.npz'));assert np.array_equal(arr['ranges'],msg.ranges,equal_nan=True)
                hashes.append(hashlib.sha256(msg.ranges).hexdigest());f=front_stats(msg.ranges,msg.angle_min,msg.angle_increment,msg.range_min,msg.range_max)
                assert np.isclose(f['forward_x_median_m'],metrics[i]['forward_x_median_m'])
                assert np.degrees(msg.angle_increment*len(msg.ranges))>350
            else:
                assert bytes(msg.data)==path.with_suffix('.bin').read_bytes();hashes.append(hashlib.sha256(msg.data).hexdigest())
                fields=[dict(name=f.name,offset=f.offset,datatype=f.datatype,count=f.count) for f in msg.fields]
                xyz,arrays=decode_cloud(msg.data,fields,msg.width,msg.height,msg.point_step,msg.row_step,msg.is_bigendian)
                saved=np.load(d/'processed'/f'{path.stem}.npz');assert np.array_equal(xyz,saved['xyz'],equal_nan=True)
                for name,values in arrays.items():assert np.array_equal(values,saved['field_'+name],equal_nan=True)
                valid=np.isfinite(xyz).all(1)&(np.linalg.norm(xyz,axis=1)>1e-6);assert np.array_equal(valid,saved['valid'])
                roi=box_roi(xyz[valid],cfg['sensor_height_m'],meta['box_height_m'] or .35,cfg['box_front_distance_m'],cfg['box_width_m'],cfg['roi_x_tolerance_m'],cfg['roi_floor_exclusion_m'])
                assert int(roi.sum())==metrics[i]['box_roi_points']
                assert meta['profiles']['3d']['full_scan'] and valid.any()
                assert np.isclose(azimuth_coverage_deg(xyz[valid]),metrics[i]['azimuth_coverage_deg'])
        assert len(set(hashes))==len(paths);assert min(np.diff(stamps))>=.099
        checks[kind]={'messages':len(paths),'unique_payloads':len(set(hashes)),'minimum_stamp_spacing_s':float(min(np.diff(stamps))),'payload_sha256':hashes}
    report['cases'][case]=checks
(results/'audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
