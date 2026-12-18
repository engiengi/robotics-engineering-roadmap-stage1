"""Read real recorded CDR messages and verify capture headers and RGB-D pairing."""
import json
from pathlib import Path
import rosbag2_py
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message
ROOT=Path(__file__).resolve().parents[1];r=rosbag2_py.SequentialReader()
r.open(rosbag2_py.StorageOptions(uri=str(ROOT/'data/metric_integrated_bag'),storage_id='mcap'),rosbag2_py.ConverterOptions('',''))
types={t.name:get_message(t.type) for t in r.get_all_topics_and_types()};stamps={};counts={};examples={}
while r.has_next():
    topic,data,receipt=r.read_next();counts[topic]=counts.get(topic,0)+1
    if topic not in ['/wrist_camera/image_raw','/wrist_camera/depth','/wrist_camera/camera_info','/vision/detections','/vision/point_camera','/vision/point_base']:continue
    m=deserialize_message(data,types[topic]);ns=m.header.stamp.sec*10**9+m.header.stamp.nanosec;stamps.setdefault(topic,set()).add(ns)
    if topic not in examples:
        e={'stamp_ns':ns,'frame_id':m.header.frame_id,'message_type':str(type(m))}
        for key in ['width','height','encoding','step']:
            if hasattr(m,key):e[key]=getattr(m,key)
        if hasattr(m,'detections'):e['detections']=[{'id':d.id,'center_xy':[d.bbox.center.position.x,d.bbox.center.position.y],'size_xy':[d.bbox.size_x,d.bbox.size_y],'labels':[h.hypothesis.class_id for h in d.results]} for d in m.detections]
        examples[topic]=e
rgb=stamps['/wrist_camera/image_raw'];dep=stamps['/wrist_camera/depth'];det=stamps['/vision/detections']
tests={'rgb_depth_exact_stamp_sets':rgb==dep,'detection_stamps_inside_bag_image_interval':{s for s in det if min(rgb)<=s<=max(rgb)}<=rgb,'camera_point_stamps_equal_detections':stamps['/vision/point_camera']==det,'base_point_stamps_equal_detections':stamps['/vision/point_base']==det,'image_optical_frame':examples['/wrist_camera/image_raw']['frame_id']=='wrist_camera_optical_frame','point_base_frame':examples['/vision/point_base']['frame_id']=='panda_link0'}
out={'capture_boundary_detections_outside_rgb_interval':sorted(s for s in det if s<min(rgb) or s>max(rgb)), 'boundary_note':'Recorder can start/stop between sensor capture and inference output. Only detections inside the recorded image time interval are required to have source frames in this bag.','counts':counts,'tests':tests,'passed':all(tests.values()),'examples':examples}
(ROOT/'results/measurements/rosbag_audit.json').write_text(json.dumps(out,indent=2));print(json.dumps(tests,indent=2));assert out['passed']
