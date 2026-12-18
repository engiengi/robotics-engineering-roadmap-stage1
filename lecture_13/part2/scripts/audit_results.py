"""Checks independent ROS samples, pose agreement, TF, frame validity, video length."""
import json,subprocess,hashlib
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
summary=json.loads((ROOT/'results/summary.json').read_text());checks=[]
def check(name,ok,detail):
    checks.append({'check':name,'passed':bool(ok),'detail':detail})
    if not ok:raise AssertionError((name,detail))
for name,n in [('stationary',180),('yaw',300),('roll',300)]:
    s=summary[name]
    check(name+' ROS sample count',s['ros_samples']==n,s['ros_samples'])
    check(name+' sim 30 Hz',abs(s['sim_hz']-30)<.001,s['sim_hz'])
    check(name+' no duplicate/gap',s['nonpositive_dt']==s['large_gaps_over_50ms']==0,[s['dt_min_ms'],s['dt_max_ms']])
    check(name+' frame/quaternion',s['frame_ids']==['imu_link'] and s['quaternion_norm_max_error']<1e-6,s['quaternion_norm_max_error'])
    result=latest_path(ROOT/'results'/name)
    capture=ROOT/json.loads((result/'manifest.json').read_text()).get('capture_directory','captures/'+name)
    frames=sorted(capture.glob('frame_*.png'))
    check(name+' image count',len(frames)==(90 if name=='stationary' else 150),len(frames))
    blank=[f.name for f in frames if np.array(Image.open(f)).max()<5]
    check(name+' rendered frames nonblank',not blank,blank)
check('yaw integral vs PhysX pose',abs(summary['yaw']['final_error_deg'])<.01,summary['yaw']['final_error_deg'])
check('roll actual pose',abs(summary['roll']['stable_gt_roll_deg']-10)<.001,summary['roll']['stable_gt_roll_deg'])
check('stationary gravity exclusion',np.allclose(summary['stationary']['gravity_false_mean_xyz'],0,atol=1e-6),summary['stationary']['gravity_false_mean_xyz'])
edges=set()
for l in (ROOT/'results/ros/tf.jsonl').open():
    for t in json.loads(l)['message']['transforms']:edges.add((t['header']['frame_id'],t['child_frame_id']))
check('TF chain',{('world','base_link'),('base_link','imu_link')}<=edges,sorted(edges))
for path in sorted((ROOT/'videos').glob('*.mp4')):
    d=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-show_entries','stream=width,height,r_frame_rate','-of','json',str(path)]))
    check(path.name+' duration',abs(float(d['format']['duration'])-10)<1e-3,d)
report={'status':'passed','checks':checks,'total_ros_samples':sum(v['ros_samples'] for v in summary.values()),
 'scope':'Ideal simulated sensor in a constrained calibration jig; does not validate real sensor noise, wheel traction, or fusion accuracy.'}
(ROOT/'results/audit.json').write_text(json.dumps(report,indent=2));print('PASS',len(checks),'checks')
