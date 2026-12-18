#!/usr/bin/env python3
"""Present saved, actual MoveIt responses with explicit provenance."""
import argparse
import json
from pathlib import Path
from output_paths import latest_path
p=argparse.ArgumentParser();p.add_argument('mode',choices=['fk','ik','trajectory','collision']);p.add_argument('--run',default='data/run3/moveit');a=p.parse_args();d=latest_path(a.run)
def read(name):return json.loads(latest_path(d/(name+'.json')).read_text())
print('Recorded actual MoveIt results:',a.run)
print('No generated or predicted measurements.\n')
if a.mode=='fk':
    state=read('initial_state');print('FK INPUT: joint positions [rad]')
    for n,v in zip(state['name'],state['position']):print(f'  {n:22s} {v: .6f}')
    for name in ('fk_before','fk_after'):
        result=read(name);pose=result['pose_stamped'][0];print('\n',name,'error_code=',result['error_code']['val'])
        print('  frame:',pose['header']['frame_id']);print('  hand position [m]:',pose['pose']['position'])
    print('\nMeasured FK displacement [m]:',read('fk_displacement')['distance_m'])
elif a.mode=='ik':
    target=read('fk_before')['pose_stamped'][0];print('IK TARGET in',target['header']['frame_id'])
    print(json.dumps(target['pose'],indent=2));result=read('ik_solution');print('\nIK RESULT error_code=',result['error_code']['val'])
    js=result['solution']['joint_state']
    for name,value in zip(js['name'],js['position']):print(f'  {name:22s} {value: .6f} rad/m')
elif a.mode=='trajectory':
    plan=read('baseline_response');jt=plan['trajectory']['joint_trajectory'];print('group: panda_arm | planner result:',plan['error_code']['val'])
    print('joints:',', '.join(jt['joint_names']));print('\n time [s]     joint1 [rad]    velocity [rad/s]   acceleration [rad/s^2]')
    for point in jt['points']:
        t=point['time_from_start']['sec']+point['time_from_start']['nanosec']*1e-9
        print(f" {t:8.3f}     {point['positions'][0]:10.5f}     {point['velocities'][0]:10.5f}        {point['accelerations'][0]:10.5f}")
else:
    for name in ('baseline','with_obstacle','expected_failure'):
        plan=read(name+'_response');print(f"{name:20s} error={plan['error_code']['val']} points={len(plan['trajectory']['joint_trajectory']['points'])}")
        if name!='expected_failure':print('  checked states:',read(name+'_state_validity'))
    print('\nRegistered physical objects: worktable, red_object, blue_object, yellow_obstacle')
    print('failure_test_only: deliberately invalid planning-only box, removed after test.')
