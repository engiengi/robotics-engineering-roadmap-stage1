#!/usr/bin/env python3
"""Derive a readable course layout from the pinned NVIDIA RViz configuration."""
from pathlib import Path
import yaml
import sys
from ament_index_python.packages import get_package_share_directory
root=Path(__file__).resolve().parents[1]
if (root/'config/ros2/workcell.rviz').exists() and '--force' not in sys.argv:
    print('Using the supplied config/ros2/workcell.rviz')
    raise SystemExit(0)
source=Path(get_package_share_directory('isaac_moveit'))/'rviz2/panda_moveit_config.rviz'
cfg=yaml.safe_load(source.read_text())
cfg['Panels']=[p for p in cfg['Panels'] if p['Class']=='rviz_common/Displays']
cfg['Panels'][0]['Property Tree Widget']['Tree Height']=180
view=cfg['Visualization Manager']['Views']['Current']
view.update({'Distance':1.65,'Focal Point':{'X':.3,'Y':0.,'Z':.35},'Pitch':.5,'Yaw':.75})
geometry=cfg['Window Geometry']
geometry.pop('QMainWindow State',None)
geometry.update({'X':0,'Y':30,'Width':1310,'Height':1000,'Hide Right Dock':True})
cfg['Visualization Manager']['Displays'].append({'Class':'rviz_default_plugins/TF','Name':'Reference Frames',
    'Enabled':False,'Value':False,'Show Names':True,'Show Axes':True,'Show Arrows':True,'Marker Scale':.35,
    'Filter (whitelist)':'panda_link0|panda_hand|wrist_camera_optical_frame|world',
    'Frames':{'All Enabled':False,**{n:{'Value':True} for n in ['world','panda_link0','panda_hand','wrist_camera_optical_frame']}}})
for display in cfg['Visualization Manager']['Displays']:
    if display['Class']=='moveit_rviz_plugin/Trajectory':display['Use Sim Time']=True
(root/'config/ros2/workcell.rviz').write_text(yaml.safe_dump(cfg,sort_keys=False))
print('Generated config/ros2/workcell.rviz from',source.name)
