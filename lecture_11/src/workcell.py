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
P.add_argument('--editor',action='store_true',help='Prepare the base scene, then let the GUI own Play/Stop and file editing')
P.add_argument('--reload', action='store_true')
P.add_argument('--width', type=int, default=640)
P.add_argument('--height', type=int, default=480)
P.add_argument('--camera-skip', type=int, default=3)
P.add_argument('--vision-pick',action='store_true',help='Downward camera for the RGB-D pick exercise')
P.add_argument('--box-xy',nargs=2,type=float,default=[.5,-.18])
P.add_argument('--pick-lift', action='store_true', help='Use a dynamic graspable box and a separate gripper command topic')
args, kit_args = P.parse_known_args()
if not (.44<=args.box_xy[0]<=.56 and -.24<=args.box_xy[1]<=-.10):P.error('box-xy outside pickup region')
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
from isaacsim.core.api.objects import FixedCuboid, DynamicCuboid
from isaacsim.core.api.materials import PhysicsMaterial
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
USD = ROOT / ('assets/franka_pick_lift.usd' if args.pick_lift else 'assets/franka_workcell.usd')
runtime = ROOT / 'runtime'
runtime.mkdir(exist_ok=True)

def write_json(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=2))
    os.replace(temp, path)

write_json(runtime/'sim_status.json', {'ready': False, 'phase': 'loading'})
if args.reload:
    if not open_stage(str(USD)):
        raise RuntimeError(f'Could not reopen {USD}')
    for _ in range(15):
        app.update()
world = World(stage_units_in_meters=1.0, physics_dt=1/60, rendering_dt=1/60)
if not args.reload:
    world.scene.add_default_ground_plane(z_position=-0.76)
    world.scene.add(FixedCuboid('/World/Table', name='table', position=np.array([.40, 0., -.035]),
                               scale=np.array([1.2, 1.0, .07]), color=np.array([.42, .47, .54])))
    if args.pick_lift:
        grip_material = PhysicsMaterial('/World/GripMaterial', static_friction=1.2, dynamic_friction=1., restitution=0.)
        world.scene.add(DynamicCuboid('/World/Object1', name='object1',
            position=np.array([*args.box_xy, .026]), scale=np.array([.05]*3),
            mass=.06, color=np.array([.86, .055, .025]), physics_material=grip_material))
        world.scene.add(FixedCuboid('/World/Object2', name='object2',
            position=np.array([.65, .29, .035]), scale=np.array([.07]*3), color=np.array([.04,.22,.86])))
    else:
        for i, (y, color) in enumerate([(-.12, [.84, .08, .04]), (.13, [.04, .22, .86])]):
            world.scene.add(FixedCuboid(f'/World/Object{i+1}', name=f'object{i+1}',
                                       position=np.array([.50, y, .035]), scale=np.array([.07]*3), color=np.array(color)))
    # A matching collision box is explicitly added by the MoveIt experiment.
    world.scene.add(FixedCuboid('/World/PlanningObstacle', name='obstacle',
                               position=np.array([.32 if args.pick_lift else .52, .38 if args.pick_lift else .31, .16]), scale=np.array([.12, .12, .32]),
                               color=np.array([.9, .62, .08])))
    light = UsdLux.DomeLight.Define(world.stage, '/World/Light')
    light.CreateIntensityAttr(1600)
robot = world.scene.add(Franka(ROBOT, name='franka'))
robot.set_joints_default_state(positions=HOME)
robot.gripper.set_default_state(np.array([.04, .04]))
if args.pick_lift and not args.reload:
    from pxr import UsdShade, PhysxSchema
    for prim in world.stage.Traverse():
        if ('panda_leftfinger' in str(prim.GetPath()) or 'panda_rightfinger' in str(prim.GetPath())) and prim.HasAPI(UsdPhysics.CollisionAPI):
            UsdShade.MaterialBindingAPI.Apply(prim).Bind(grip_material.material, UsdShade.Tokens.weakerThanDescendants, 'physics')
    PhysxSchema.PhysxRigidBodyAPI.Apply(world.stage.GetPrimAtPath('/World/Object1')).CreateSolverPositionIterationCountAttr(16)
if not args.reload:
    camera = UsdGeom.Camera.Define(world.stage, CAMERA)
    camera.AddTranslateOp().Set(Gf.Vec3d(.055, 0., .04))
    # USD camera looks down -Z; hand +Z points towards the work surface.
    camera_orientation = Gf.Rotation(Gf.Vec3d(0,1,0), -35).GetQuat() * Gf.Quatd(0.,1.,0.,0.) if args.pick_lift and not args.vision_pick else Gf.Quatd(0.,1.,0.,0.)
    camera.AddOrientOp().Set(Gf.Quatf(camera_orientation))
    camera.CreateFocalLengthAttr(18.)
    camera.CreateHorizontalApertureAttr(24.)
    camera.CreateVerticalApertureAttr(18.)
    camera.CreateClippingRangeAttr(Gf.Vec2f(.01, 20.))

K = og.Controller.Keys
if not args.reload:
    og.Controller.edit({'graph_path':'/World/ROS_Joints', 'evaluator_name':'execution'}, {
        K.CREATE_NODES: [('Tick','omni.graph.action.OnPlaybackTick'),
                        ('Time','isaacsim.core.nodes.IsaacReadSimulationTime'),
                        ('Context','isaacsim.ros2.bridge.ROS2Context'),
                        ('JointState','isaacsim.ros2.bridge.ROS2PublishJointState'),
                        ('Command','isaacsim.ros2.bridge.ROS2SubscribeJointState'),
                        ('Controller','isaacsim.core.nodes.IsaacArticulationController'),
                        ('Clock','isaacsim.ros2.bridge.ROS2PublishClock')],
        K.CONNECT: [('Tick.outputs:tick', f'{n}.inputs:execIn') for n in ('JointState','Command','Controller','Clock')]
          + [('Context.outputs:context',f'{n}.inputs:context') for n in ('JointState','Command','Clock')]
          + [('Time.outputs:simulationTime',f'{n}.inputs:timeStamp') for n in ('JointState','Clock')]
          + [('Command.outputs:jointNames','Controller.inputs:jointNames'),
             ('Command.outputs:positionCommand','Controller.inputs:positionCommand'),
             ('Command.outputs:velocityCommand','Controller.inputs:velocityCommand'),
             ('Command.outputs:effortCommand','Controller.inputs:effortCommand')],
        K.SET_VALUES: [('JointState.inputs:targetPrim',[Sdf.Path(ROBOT)]),
                       ('JointState.inputs:topicName','/joint_states'),
                       ('Command.inputs:topicName','/joint_command'),
                       ('Controller.inputs:robotPath',ROBOT),
                       ('Clock.inputs:topicName','/clock')]})
    if args.pick_lift:
        og.Controller.edit({'graph_path':'/World/ROS_Gripper', 'evaluator_name':'execution'}, {
            K.CREATE_NODES:[('Tick','omni.graph.action.OnPlaybackTick'),
                            ('Context','isaacsim.ros2.bridge.ROS2Context'),
                            ('Command','isaacsim.ros2.bridge.ROS2SubscribeJointState'),
                            ('Controller','isaacsim.core.nodes.IsaacArticulationController')],
            K.CONNECT:[('Tick.outputs:tick','Command.inputs:execIn'),('Tick.outputs:tick','Controller.inputs:execIn'),
                       ('Context.outputs:context','Command.inputs:context'),
                       ('Command.outputs:jointNames','Controller.inputs:jointNames'),
                       ('Command.outputs:positionCommand','Controller.inputs:positionCommand')],
            K.SET_VALUES:[('Command.inputs:topicName','/gripper_command'),('Controller.inputs:robotPath',ROBOT)]})
    # Camera helper creates a native render product sensor pipeline.
    og.Controller.edit({'graph_path':'/World/ROS_Camera', 'evaluator_name':'execution'}, {
        K.CREATE_NODES: [('Tick','omni.graph.action.OnPlaybackTick'),
                        ('Context','isaacsim.ros2.bridge.ROS2Context'),
                        ('RenderProduct','isaacsim.core.nodes.IsaacCreateRenderProduct'),
                        ('RGB','isaacsim.ros2.bridge.ROS2CameraHelper'),
                        ('Depth','isaacsim.ros2.bridge.ROS2CameraHelper'),
                        ('CameraInfo','isaacsim.ros2.bridge.ROS2CameraInfoHelper')],
        K.CONNECT: [('Tick.outputs:tick','RenderProduct.inputs:execIn')]
          + [('RenderProduct.outputs:execOut',f'{n}.inputs:execIn') for n in ('RGB','CameraInfo','Depth')]
          + [('RenderProduct.outputs:renderProductPath',f'{n}.inputs:renderProductPath') for n in ('RGB','CameraInfo','Depth')]
          + [('Context.outputs:context',f'{n}.inputs:context') for n in ('RGB','CameraInfo','Depth')],
        K.SET_VALUES: [('RenderProduct.inputs:cameraPrim',[Sdf.Path(CAMERA)]),
                       ('RenderProduct.inputs:width',args.width),('RenderProduct.inputs:height',args.height),
                       ('RGB.inputs:topicName','/wrist_camera/image_raw'),('RGB.inputs:type','rgb'),
                       ('RGB.inputs:frameId','wrist_camera_optical_frame'),
                       ('Depth.inputs:topicName','/wrist_camera/depth'),('Depth.inputs:type','depth'),
                       ('Depth.inputs:frameId','wrist_camera_optical_frame'),('Depth.inputs:frameSkipCount',args.camera_skip),
                       ('CameraInfo.inputs:topicName','/wrist_camera/camera_info'),
                       ('CameraInfo.inputs:frameId','wrist_camera_optical_frame'),
                       ('RGB.inputs:frameSkipCount',args.camera_skip),('CameraInfo.inputs:frameSkipCount',args.camera_skip)]})

# Apply trial resolution before physics/sensor pipelines are first activated.
# Changing the graph input alone during Play does not resize an existing product.
for port,value in [('width',args.width),('height',args.height)]:
    og.Controller.set(og.Controller.attribute('/World/ROS_Camera/RenderProduct.inputs:'+port),value)
for name in ('RGB','CameraInfo','Depth'):
    og.Controller.set(og.Controller.attribute('/World/ROS_Camera/'+name+'.inputs:frameSkipCount'),args.camera_skip)
set_camera_view(eye=np.array([1.65, 1.4, 1.05]), target=np.array([.35, 0., .32]))
capture = None
if args.pick_lift:
    from pick_lift_capture import PickLiftCapture
    capture = PickLiftCapture(ROOT, world, robot)
world.reset()
if args.pick_lift:
    controller=robot.get_articulation_controller()
    kp,kd=controller.get_gains()
    # Arm position tracking gains; retain the finger contact/mimic gains.
    kp[:7]=4000.;kd[:7]=200.
    controller.set_gains(kps=kp,kds=kd)
robot.set_joint_positions(HOME)
robot.get_articulation_controller().apply_action(ArticulationAction(joint_positions=HOME))
for _ in range(60):
    world.step(render=True)
if args.editor:
    from scene_editor import author_home_pose
    author_home_pose(world.stage, robot.dof_names, HOME)
if not args.reload:
    world.stage.GetRootLayer().Export(str(USD))
    # This authored home pose is restored by the launcher on each reset/reload.
    write_json(ROOT/('assets/pick_lift_metadata.json' if args.pick_lift else 'assets/workcell_metadata.json'), {'home':HOME.tolist(), 'joints':robot.dof_names,
          'robot_prim':ROBOT,'camera_prim':CAMERA,
          'usd_camera_from_hand':{'xyz':[.055,0.,.04],
              'xyzw':list(camera_orientation.GetImaginary())+[camera_orientation.GetReal()]},
          'ros_optical_from_hand':{'xyz':[.055,0.,.04],
              'xyzw':[0.,float(np.sin(np.deg2rad(-17.5))),0.,float(np.cos(np.deg2rad(-17.5)))] if args.pick_lift and not args.vision_pick else [0.,0.,0.,1.]},
          'resolution':[args.width,args.height], 'camera_frame_skip':args.camera_skip,
          'physics_dt':1/60, 'units':'meter/radian', 'usd':USD.name,
          'articulation_roots':[str(p.GetPath()) for p in world.stage.Traverse() if p.HasAPI(UsdPhysics.ArticulationRootAPI)]})

if args.editor:
    if args.headless or args.pick_lift:raise ValueError('Editor requires the base scene and a GUI display')
    from scene_editor import run
    run(app, USD)
    raise SystemExit(0)

print('LECTURE11_READY', robot.dof_names, flush=True)
last_status = 0.
last_action = ''
try:
    while app.is_running():
        world.step(render=True)
        if capture:
            capture.step()
        request_path = runtime/'sim_request.json'
        if request_path.exists():
            request = json.loads(request_path.read_text())
            request_path.unlink()
            action = request['action']
            last_action = action
            if capture and action in ('record_start','record_stop','phase','capture_frame'):
                response=capture.request(request)
                write_json(runtime/'sim_response.json', {'action':action,'ok':True,**response})
                continue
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
                'hand_translation':list(transform.ExtractTranslation()),'last_action':last_action,
                **({'object_position':capture.object_pose()[0], 'pick_lift':True} if capture else {})})
            last_status = now
finally:
    if capture:
        capture.close()
    write_json(runtime/'sim_status.json', {'ready':False,'phase':'stopped'})
    world.stop()
    app.close()
