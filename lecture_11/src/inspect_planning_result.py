"""Print a compact view of the actual saved MoveIt plan and validity checks."""
import argparse,json
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
p=argparse.ArgumentParser();p.add_argument('--output',default='data/planning_scene/practice01');a=p.parse_args();root=latest_path(a.output)
def read(name):
    path=root/(name+'.json')
    return json.loads(latest_path(path).read_text()) if path.is_file() else None
setup=read('setup')
if setup:
    print('START joints (rad):',setup['start'])
    print('GOAL joints (rad):',setup['target'])
    print('BOX center XYZ (m):',setup['box_center'],'size XYZ (m):',setup['box_size'])
for label in ['baseline','obstacle']:
    endpoints=read(label+'_endpoint_validity')
    if endpoints:print(label,'collision-free endpoints:',endpoints)
    response=read(label+'_response')
    if response is None:
        print('\nPLAN',label,': no saved response; read the terminal and endpoint check')
        continue
    path=response['trajectory']['joint_trajectory'];points=path['points']
    print('\nPLAN',label,'error_code=',response['error_code']['val'],'points=',len(points))
    if response['error_code']['val']!=1 or not points:
        print('REJECTED: not a successful trajectory; do not preview or use its duration')
        continue
    request=read(label+'_request')
    if request:print('velocity scaling:',request['motion_plan_request']['max_velocity_scaling_factor'])
    print('joint_names:',', '.join(path['joint_names']))
    for i in [0,len(points)//2,len(points)-1]:
        x=points[i];t=x['time_from_start'];seconds=t['sec']+t['nanosec']/1e9
        print(f'points[{i}] time_from_start={seconds:.3f}s')
        print('  positions:',[round(v,4) for v in x['positions']])
        print('  velocities:',[round(v,4) for v in x['velocities']])
for name in ['baseline_dense_validity','baseline_with_obstacle_validity','obstacle_dense_validity']:
    result=read(name)
    if result is None:print(name,': no saved check')
    else:print(name,':',result['samples'],'samples,',len(result['invalid_samples']),'in collision')
