"""One physical Franka workcell, native ROS 2 OmniGraph bridge and wrist RGB.

Uses APIs and node wiring from NVIDIA's installed moveit.py/camera_periodic.py.
Run with Isaac Sim's python.sh. No synthetic sensor messages are generated here.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time

P = argparse.ArgumentParser()
P.add_argument('--headless', action='store_true')
P.add_argument('--reload', action='store_true')
P.add_argument('--width', type=int, default=640)
P.add_argument('--height', type=int, default=480)
P.add_argument('--camera-skip', type=int, default=3)
P.add_argument('--focal', type=float, default=18.)
P.add_argument('--sensor-width', type=float, default=24.)
P.add_argument('--duration', type=float, default=0.)
args, kit_args = P.parse_known_args()
if args.sensor_width <= 0 or args.focal <= 0 or args.width <= 0 or args.height <= 0:
    P.error('Sensor width, focal length and resolution must be positive')
sys.argv = [sys.argv[0]] + kit_args
ROOT = Path(__file__).resolve().parents[1]
from isaacsim import SimulationApp
app = SimulationApp({'headless': args.headless, 'hide_ui': False,
                     'width': 1280, 'height': 720, 'window_width': 1500,
                     'window_height': 1000, 'renderer': 'RaytracedLighting'})

import numpy as np
import carb
import omni.graph.core as og
import omni.usd
import omni.replicator.core as rep
from pxr import Gf, Sdf, UsdGeom, UsdLux, UsdPhysics
from isaacsim.core.api import World
from isaacsim.core.api.objects import FixedCuboid
from isaacsim.core.utils.extensions import enable_extension
from isaacsim.core.utils.stage import open_stage
from isaacsim.core.utils.viewports import set_camera_view
from isaacsim.core.utils.types import ArticulationAction
from isaacsim.robot.manipulators.examples.franka import Franka

enable_extension('isaacsim.ros2.bridge')
app.update()
HOME = np.array([0., -0.785398, 0., -2.356194, 0., 1.570796, 0.785398, .04, .04])
ROBOT = '/World/Franka'
CAMERA = ROBOT + '/panda_hand/WristCamera'
USD = ROOT / 'assets/workcell/franka_vision.usd'
runtime = ROOT / 'runtime'
runtime.mkdir(exist_ok=True)

def write_json(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=2))
    os.replace(temp, path)

write_json(runtime/'sim_status.json', {'ready': False, 'phase': 'loading'})
source = USD if args.reload else ROOT.parent/'lecture_11/assets/franka_workcell.usd'
if not open_stage(str(source)):
    raise RuntimeError(f'Could not reopen {source}')
for _ in range(15): app.update()
world = World(stage_units_in_meters=1.0, physics_dt=1/60, rendering_dt=1/60)
robot = world.scene.add(Franka(ROBOT, name='franka'))
robot.set_joints_default_state(positions=HOME)
robot.gripper.set_default_state(np.array([.04, .04]))
from scene_setup import extend_scene, apply_scene_request, scene_metadata, mm_to_usd
if not args.reload:
    extend_scene(world.stage, CAMERA, args)
camera=UsdGeom.Camera(world.stage.GetPrimAtPath(CAMERA))
camera.GetFocalLengthAttr().Set(mm_to_usd(world.stage,args.focal))
# Keep both horizontal and vertical FOV fixed during resolution comparisons.
camera.GetHorizontalApertureAttr().Set(mm_to_usd(world.stage,args.sensor_width))
camera.GetVerticalApertureAttr().Set(mm_to_usd(world.stage,args.sensor_width*args.height/args.width))
K = og.Controller.Keys
# Apply trial resolution before physics/sensor pipelines are first activated.
# Changing the graph input alone during Play does not resize an existing product.
for port,value in [('width',args.width),('height',args.height)]:
    og.Controller.set(og.Controller.attribute('/World/ROS_Camera/RenderProduct.inputs:'+port),value)
for name in ('RGB','Depth','CameraInfo'):
    og.Controller.set(og.Controller.attribute('/World/ROS_Camera/'+name+'.inputs:frameSkipCount'),args.camera_skip)
set_camera_view(eye=np.array([1.65, 1.4, 1.05]), target=np.array([.35, 0., .32]))
world.reset()
robot.set_joint_positions(HOME)
robot.get_articulation_controller().apply_action(ArticulationAction(joint_positions=HOME))
for _ in range(60):
    world.step(render=True)
if not args.reload:
    world.stage.GetRootLayer().Export(str(USD))
    # This authored home pose is restored by the launcher on each reset/reload.
    write_json(ROOT/'assets/workcell_metadata.json', {'home':HOME.tolist(), 'joints':robot.dof_names,
          'robot_prim':ROBOT,'camera_prim':CAMERA,
          'usd_camera_from_hand':{'xyz':[.055,0.,.04],'xyzw':[1.,0.,0.,0.]},
          'ros_optical_from_hand':{'xyz':[.055,0.,.04],'xyzw':[0.,0.,0.,1.]},
          'scene':scene_metadata(world.stage, CAMERA), 'focal_mm':args.focal,'sensor_width_mm':args.sensor_width,'resolution':[args.width,args.height], 'camera_frame_skip':args.camera_skip,
          'physics_dt':1/60, 'units':'meter/radian', 'usd':USD.name,
          'articulation_roots':[str(p.GetPath()) for p in world.stage.Traverse() if p.HasAPI(UsdPhysics.ArticulationRootAPI)]})

print('LECTURE12_READY', robot.dof_names, flush=True)
last_status = 0.
last_action = ''
started=time.monotonic()
try:
    while app.is_running() and (not args.duration or time.monotonic()-started<args.duration):
        world.step(render=True)
        request_path = runtime/'sim_request.json'
        if request_path.exists():
            request = json.loads(request_path.read_text())
            request_path.unlink()
            action = request['action']
            last_action = action
            if action == 'pause': world.pause()
            elif action == 'play': world.play()
            elif action == 'reset':
                world.reset()
                robot.set_joint_positions(HOME)
                robot.get_articulation_controller().apply_action(ArticulationAction(joint_positions=HOME))
            elif action == 'select':
                omni.usd.get_context().get_selection().set_selected_prim_paths(request['paths'], True)
            elif action == 'view':
                set_camera_view(eye=np.array(request['eye']), target=np.array(request['target']))
            elif action == 'camera_view':
                from omni.kit.viewport.utility import get_active_viewport
                get_active_viewport().set_active_camera(request.get('path',CAMERA))
            elif action in ('light','checkerboard','object_motion','camera_focal','snapshot_state'):
                result=apply_scene_request(world.stage, CAMERA, request)
                write_json(runtime/'scene_state.json',scene_metadata(world.stage,CAMERA))
                write_json(runtime/'sim_response.json',{'action':action,'ok':True,**result})
                continue
            elif action == 'camera_config':
                write_json(runtime/'sim_response.json', {'action':action,'ok':False,
                    'error':'Restart with --reload --width WIDTH --height HEIGHT to rebuild the sensor pipeline'})
                continue
            elif action == 'ui':
                try:
                    import omni.ui as ui
                    for extension in request.get('enable',[]):
                        if extension not in ('omni.anim.window.timeline','omni.graph.window.action'):
                            raise ValueError('Unsupported UI extension')
                        enable_extension(extension)
                    for title,visible in request.get('visible',{}).items():
                        window=ui.Workspace.get_window(title)
                        if window:window.visible=visible
                    for title,size in request.get('windows',{}).items():
                        window=ui.Workspace.get_window(title)
                        if window:
                            if request.get('undock',False):window.undock()
                            window.width,window.height=size[:2]
                            if len(size)==4:window.position_x,window.position_y=size[2:]
                    if 'resolution' in request:
                        from omni.kit.viewport.utility import get_active_viewport
                        get_active_viewport().resolution=tuple(request['resolution'])
                    write_json(runtime/'sim_response.json',{'action':action,'ok':True,
                        'windows':[w.title for w in ui.Workspace.get_windows()]})
                except Exception as error:
                    write_json(runtime/'sim_response.json',{'action':action,'ok':False,'error':repr(error)})
                continue
            elif action == 'inspect':
                result={'joints':[],'camera_path':CAMERA,'robot_path':ROBOT}
                for prim in world.stage.Traverse():
                    if prim.IsA(UsdPhysics.Joint):
                        result['joints'].append({'path':str(prim.GetPath()),'type':prim.GetTypeName()})
                write_json(ROOT/'assets/scene_inspection.json',result)
                write_json(runtime/'sim_response.json',{'action':action,'ok':True,**result})
                continue
            elif action == 'graph':
                try:
                    enable_extension('omni.graph.window.action')
                    import omni.graph.window.action as graph_window
                    graph_window.ActionGraphExtension.show_graph([world.stage.GetPrimAtPath(request.get('path','/World/ROS_Joints'))])
                except Exception as error:
                    write_json(runtime/'sim_response.json', {'action':action,'ok':False,'error':repr(error)})
                    continue
            elif action == 'stop':
                write_json(runtime/'sim_response.json', {'action':action,'sim_time':world.current_time,'ok':True})
                break
            else:
                write_json(runtime/'sim_response.json', {'action':action,'ok':False,'error':'Unknown action'})
                continue
            write_json(runtime/'sim_response.json', {'action':action,'sim_time':world.current_time,'ok':True})
        now = time.monotonic()
        if now - last_status >= 1.:
            hand = world.stage.GetPrimAtPath(ROBOT+'/panda_hand')
            transform = UsdGeom.XformCache().GetLocalToWorldTransform(hand)
            write_json(runtime/'sim_status.json', {'ready':True,'playing':world.is_playing(),
                'sim_time':world.current_time,'wall_time':time.time(),'reloaded':args.reload,
                'joint_names':robot.dof_names,'positions':robot.get_joint_positions().tolist(),
                'hand_translation':list(transform.ExtractTranslation()),'scene':scene_metadata(world.stage,CAMERA),'last_action':last_action})
            last_status = now
finally:
    write_json(runtime/'sim_status.json', {'ready':False,'phase':'stopped'})
    world.stop()
    app.close()
