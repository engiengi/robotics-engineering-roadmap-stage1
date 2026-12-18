"""Real PhysX IMU calibration fixture, Isaac Sim 6.0.0-rc22.

The fixture prescribes rigid-body velocity; native IMU output is never synthesized.
This is a sensor calibration exercise, not a wheel controller/traction experiment.
"""
import argparse, json, math, os, time, traceback
from pathlib import Path
from output_paths import new_dir, new_file, latest_path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
COURSE = ROOT.parent
p = argparse.ArgumentParser(); p.add_argument('--headless', action='store_true'); a=p.parse_args()
from isaacsim import SimulationApp
app = SimulationApp({'headless':a.headless,'hide_ui':False,'width':1280,'height':720,
    'window_width':1600,'window_height':1000,'multi_gpu':False,'renderer':'RaytracedLighting'})
from isaacsim.core.utils.extensions import enable_extension
for ext in ['isaacsim.ros2.bridge','isaacsim.sensors.experimental.physics','isaacsim.sensors.physics.nodes','omni.graph.window.action']:
    enable_extension(ext)
for _ in range(10):app.update()
import omni.usd, omni.kit.commands, omni.timeline
import omni.graph.core as og
import omni.replicator.core as rep
from pxr import Usd, UsdGeom, UsdPhysics, UsdLux, PhysxSchema, Gf, Sdf
from isaacsim.core.api import World
from isaacsim.core.prims import RigidPrim
from isaacsim.core.utils.viewports import set_camera_view
from isaacsim.sensors.experimental.physics import IMUSensor
from PIL import Image

world=World(physics_dt=1/60,rendering_dt=1/60,stage_units_in_meters=1.)
stage=omni.usd.get_context().get_stage()
UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z); UsdGeom.SetStageMetersPerUnit(stage,1.)
world_prim=UsdGeom.Xform.Define(stage,'/World');stage.SetDefaultPrim(world_prim.GetPrim())
world.get_physics_context().set_gravity(-9.81)
light=UsdLux.DomeLight.Define(stage,'/World/Light');light.CreateIntensityAttr(1300)

def cube(path,pos,size,color):
    c=UsdGeom.Cube.Define(stage,path);c.CreateSizeAttr(1)
    c.AddTranslateOp().Set(Gf.Vec3d(*pos));c.AddScaleOp().Set(Gf.Vec3d(*size))
    c.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    return c

cube('/World/Floor',(1,0,-.025),(8,6,.05),(.32,.37,.42))
for s in [-1,1]:cube('/World/Wall'+str(s).replace('-','M'),(1,s*.8,.45),(6,.1,.9),(.65,.70,.74))
cube('/World/Background',(3.05,0,.5),(.1,1.5,1),(.4,.55,.65))
# A visible pedestal makes the constrained calibration setup explicit.
cube('/World/FixtureBase',(-.032,0,.025),(.34,.34,.05),(.15,.22,.30))
cube('/World/FixtureSupport',(-.032,0,.058),(.055,.055,.07),(.95,.65,.15))
body_path='/World/TurtleBot3'
body=UsdGeom.Xform.Define(stage,body_path).GetPrim()
asset=COURSE/'scene/turtlebot3/tb3_burger_resolved/tb3_burger_resolved.usda'
body.GetReferences().AddReference(str(asset));body.GetVariantSets().GetVariantSet('Physics').SetVariantSelection('none')
# Disable imported collision guides: the visible robot is held in a calibration jig.
for prim in Usd.PrimRange(body):
    if prim.HasAPI(UsdPhysics.CollisionAPI):UsdPhysics.CollisionAPI(prim).CreateCollisionEnabledAttr(False)
rb=UsdPhysics.RigidBodyAPI.Apply(body);rb.CreateRigidBodyEnabledAttr(True)
mass=UsdPhysics.MassAPI.Apply(body);mass.CreateMassAttr(1);mass.CreateDiagonalInertiaAttr(Gf.Vec3f(.01,.01,.01))
# COM is the actual imported imu_link, so the rotation is about the sensor center.
mass.CreateCenterOfMassAttr(Gf.Vec3f(-.032,0,.078))
physx=PhysxSchema.PhysxRigidBodyAPI.Apply(body);physx.CreateDisableGravityAttr(True)
physx.CreateAngularDampingAttr(0);physx.CreateLinearDampingAttr(0)
rigid=world.scene.add(RigidPrim(prim_paths_expr=body_path,name='calibration_body',
    positions=np.array([[0.,0.,.09]]),reset_xform_properties=True))
base_path=body_path+'/Geometry/base_footprint/base_link'
imu_link=base_path+'/imu_link'
sensor_path=imu_link+'/IMU'
sensor=IMUSensor(prim_path=sensor_path,linear_acceleration_filter_size=1,
    angular_velocity_filter_size=1,orientation_filter_size=1)
# Orange front marker and XYZ axes are actual scene geometry, not edited screenshots.
cube(body_path+'/Front',(.09,0,.20),(.12,.018,.012),(.98,.35,.05))
cone=UsdGeom.Cone.Define(stage,body_path+'/FrontArrow');cone.CreateAxisAttr('X');cone.CreateHeightAttr(.05);cone.CreateRadiusAttr(.025)
cone.AddTranslateOp().Set(Gf.Vec3d(.17,0,.20));cone.CreateDisplayColorAttr([Gf.Vec3f(.98,.35,.05)])
for axis,vec,col in [('X',(.10,0,0),(1,.15,.08)),('Y',(0,.10,0),(.15,1,.2)),('Z',(0,0,.10),(.15,.4,1))]:
    pos=np.array([-.032,0,.078])+np.array(vec)/2
    size=[.004,.004,.004];size['XYZ'.index(axis)]=.10
    cube(body_path+'/Axis'+axis,pos,size,col)

k=og.Controller.Keys
graph='/World/ROS2_IMU'
og.Controller.edit({'graph_path':graph,'evaluator_name':'execution'},{
 k.CREATE_NODES:[('Tick','omni.graph.action.OnPlaybackTick'),('Gate','isaacsim.core.nodes.IsaacSimulationGate'),
 ('ReadIMU','isaacsim.sensors.physics.IsaacReadIMU'),('Context','isaacsim.ros2.bridge.ROS2Context'),
 ('PublishIMU','isaacsim.ros2.bridge.ROS2PublishImu')],
 k.CONNECT:[('Tick.outputs:tick','Gate.inputs:execIn'),('Gate.outputs:execOut','ReadIMU.inputs:execIn'),
 ('ReadIMU.outputs:execOut','PublishIMU.inputs:execIn'),('ReadIMU.outputs:linAcc','PublishIMU.inputs:linearAcceleration'),
 ('ReadIMU.outputs:angVel','PublishIMU.inputs:angularVelocity'),('ReadIMU.outputs:orientation','PublishIMU.inputs:orientation'),
 ('ReadIMU.outputs:sensorTime','PublishIMU.inputs:timeStamp'),('Context.outputs:context','PublishIMU.inputs:context')],
 k.SET_VALUES:[('Gate.inputs:step',2),('ReadIMU.inputs:imuPrim',[Sdf.Path(sensor_path)]),
 ('ReadIMU.inputs:readGravity',True),('ReadIMU.inputs:useLatestData',True),
 ('Context.inputs:useDomainIDEnvVar',True),('PublishIMU.inputs:topicName','/imu'),('PublishIMU.inputs:frameId','imu_link')]})
og.Controller.edit({'graph_path':'/World/ROS2_ClockTF','evaluator_name':'execution'},{
 k.CREATE_NODES:[('Tick','omni.graph.action.OnPlaybackTick'),('Time','isaacsim.core.nodes.IsaacReadSimulationTime'),
 ('Context','isaacsim.ros2.bridge.ROS2Context'),('Clock','isaacsim.ros2.bridge.ROS2PublishClock'),
 ('BaseTF','isaacsim.ros2.bridge.ROS2PublishTransformTree'),('ImuTF','isaacsim.ros2.bridge.ROS2PublishTransformTree')],
 k.CONNECT:[('Tick.outputs:tick',n+'.inputs:execIn') for n in ['Clock','BaseTF','ImuTF']]+
 [('Time.outputs:simulationTime',n+'.inputs:timeStamp') for n in ['Clock','BaseTF','ImuTF']]+
 [('Context.outputs:context',n+'.inputs:context') for n in ['Clock','BaseTF','ImuTF']],
 k.SET_VALUES:[('Context.inputs:useDomainIDEnvVar',True),('BaseTF.inputs:targetPrims',[Sdf.Path(base_path)]),
 ('ImuTF.inputs:parentPrim',[Sdf.Path(base_path)]),('ImuTF.inputs:targetPrims',[Sdf.Path(imu_link)])]})

camera_path='/World/RecordCamera'
record_camera=UsdGeom.Camera.Define(stage,camera_path)
record_camera.CreateFocalLengthAttr(24)
record_camera.CreateClippingRangeAttr(Gf.Vec2f(.01,100.))
rp=rep.create.render_product(camera_path,(960,720))
rgb=rep.AnnotatorRegistry.get_annotator('rgb');rgb.attach([rp])
def camera(name):
    views={'overview':([.55,-.55,.65],[-.01,0,.18]),'top':([0,-.015,1.35],[0,0,.15]),
           'roll':([.6,-.75,.38],[-.02,0,.18])}
    eye,target=views[name]
    for path in [camera_path,'/OmniverseKit_Persp']:
        set_camera_view(eye=np.array(eye),target=np.array(target),camera_prim_path=path)
camera('overview')
world.reset()
for _ in range(120):world.step(render=True)
camera('overview')
def wait_for_render():
    """Wait for consecutive RGB frames before starting a measured interval."""
    deadline=time.monotonic()+120
    valid_frames=0
    while time.monotonic()<deadline:
        world.step(render=True)
        data=rgb.get_data()
        valid=data.size>0 and data.ndim==3 and data.shape[2]>=3 and np.max(data[:,:,:3])>=5
        valid_frames=valid_frames+1 if valid else 0
        if valid_frames>=8:return
    raise RuntimeError('Camera frames are not ready. Check the GPU and restart the session.')
wait_for_render()
runtime=ROOT/'runtime';runtime.mkdir(exist_ok=True)
def reading(gravity=True):
    d=sensor.get_current_frame(read_gravity=gravity)
    return {k:(v.tolist() if hasattr(v,'tolist') else v) for k,v in d.items()}
def pose():
    pos,q=rigid.get_world_poses()
    return {'position':pos[0].tolist(),'quaternion_wxyz':q[0].tolist()}
def reset_pose():
    rigid.set_world_poses(positions=np.array([[0.,0.,.09]]),orientations=np.array([[1.,0.,0.,0.]]))
    rigid.set_linear_velocities(np.zeros((1,3)));rigid.set_angular_velocities(np.zeros((1,3)))
    for _ in range(60):world.step(render=True)
def save_scene(name):
    out=ROOT/'scene'/name;stage.GetRootLayer().Export(str(out))
    out.write_text(out.read_text().replace('@'+str(asset)+'@','@../../scene/turtlebot3/tb3_burger_resolved/tb3_burger_resolved.usda@'))

metadata={'isaac_sim':'6.0.0-rc22','physics_hz':60,'gate_step':2,'ros_domain_id':114,
 'sensor_prim':sensor_path,'body_prim':body_path,'base_link_prim':base_path,'imu_link_prim':imu_link,
 'robot_source':str(asset),'fixture':'Gravity-disabled dynamic rigid body; native angular velocity control; no wheel traction simulation',
 'rotation_center_body_m':[-.032,0,.078],'filter_widths':[1,1,1],'gravity_m_s2':9.81,
 'read_gravity':True,'orientation_source':'Simulator ground-truth, not estimated attitude',
 'noise_bias':'No injected sensor noise/bias; ideal simulator baseline',
 'coordinate_frames':'world -> base_link -> imu_link; ROS quaternion xyzw, Python sensor wxyz',
 'camera_clipping_m':[.01,100.]}
(ROOT/'scene/metadata.json').write_text(json.dumps(metadata,indent=2));save_scene('imu_lab.usda')

def run_case(name,capture=True,axis=None,angle=None,duration=None):
    if name not in ['stationary','yaw','roll']:raise ValueError(name)
    axis=axis or ('z' if name=='yaw' else 'x')
    angle=float(angle if angle is not None else (180 if name=='yaw' else 10 if name=='roll' else 0))
    duration=float(duration if duration is not None else (6 if name=='yaw' else 2))
    if axis not in ('x','y','z') or not math.isfinite(angle) or abs(angle)>360 or not 1<=duration<=12:raise ValueError('axis x/y/z, angle -360..360 deg, duration 1..12 s required')
    reset_pose();camera({'stationary':'overview','yaw':'top','roll':'roll'}[name])
    for _ in range(30):world.step(render=True)
    if capture:wait_for_render()
    n=round((duration+4)*60)
    out=new_dir(ROOT/'results'/name)
    frames=new_dir(ROOT/'captures'/name)
    start=world.current_time
    rows=[];frame_map=[];wall_start=time.time()
    for i in range(n):
        t=i/60
        omega=np.zeros(3)
        if 2<=t<2+duration:omega['xyz'.index(axis)]=math.radians(angle)/duration
        rigid.set_angular_velocities(omega[None,:]);rigid.set_linear_velocities(np.zeros((1,3)))
        world.step(render=True)
        d=reading(True);no_g=reading(False)
        rows.append({'index':i,'case_time':(i+1)/60,'simulation_time':world.current_time,
          'wall_time':time.time(),'command_angular_velocity':omega.tolist(),
          'imu':d,'imu_no_gravity':no_g,'ground_truth':pose()})
        if capture and i%4==3:
            data=rgb.get_data()
            if data.size==0 or np.max(data[:,:,:3])<5:
                raise RuntimeError('Camera frame is empty. Restart the session and run this case again.')
            fname=f'frame_{len(frame_map):04d}.png'
            Image.fromarray(np.array(data)[:,:,:3]).save(frames/fname)
            frame_map.append({'file':fname,'case_time':(i+1)/60,'simulation_time':world.current_time,'physics_index':i})
        if i%120==0:print('CASE_PROGRESS',name,i,n,flush=True)
    rigid.set_angular_velocities(np.zeros((1,3)))
    (out/'physics.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    (out/'frames.json').write_text(json.dumps(frame_map,indent=2))
    manifest={**metadata,'case':name,'output_directory':str(out.relative_to(ROOT)),'start_simulation_time':start,'end_simulation_time':world.current_time,
      'capture_directory':str(frames.relative_to(ROOT)),
      'command_axis':axis,'command_angle_deg':angle,'command_duration_s':duration,'duration_sim_s':n/60,'wall_duration_s':time.time()-wall_start,'physics_samples':len(rows),'frames':len(frame_map),
      'render_source':'Replicator RGB annotator, read immediately after world.step(render=True), every 4 physics steps',
      'frame_pairing':'Capture paired with post-step physics timestamp; GPU readback may lag by a render frame.'}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2));save_scene(out.name+'.usda')
    print('CASE_COMPLETE',json.dumps(manifest),flush=True)
    return manifest

from imu_live import LiveIMU
live=LiveIMU(ROOT,rigid,world,reading,reset_pose)
last_id=None;running=True
import faulthandler, signal
faulthandler.register(signal.SIGUSR1)
(runtime/'sim_status.json').write_text(json.dumps({'state':'ready','pid':os.getpid(),'metadata':metadata,'sample':reading()},indent=2))
print('IMU_LAB_READY',reading(),flush=True)
try:
 while app.is_running() and running:
    live.step_command()
    world.step(render=True)
    live.sample()
    try:req=json.loads((runtime/'request.json').read_text())
    except (FileNotFoundError,json.JSONDecodeError):continue
    if req.get('id')==last_id:continue
    last_id=req['id']
    try:
        action=req['action'];result={}
        if action=='live':result=live.action(req)
        elif action=='case':
            if live.active:raise ValueError('Save and pause the interactive run before starting a case.')
            result=run_case(req['case'],req.get('capture',True),req.get('axis'),req.get('angle'),req.get('duration'))
        elif action=='inspect':result={'gravity':reading(True),'no_gravity':reading(False),'pose':pose(),'metadata':metadata}
        elif action=='view':camera(req.get('view','overview'))
        elif action=='select':omni.usd.get_context().get_selection().set_selected_prim_paths([req.get('path',sensor_path)],True)
        elif action=='graph':
            from omni.graph.window.action.action_graph_extension import ActionGraphExtension
            ActionGraphExtension.show_graph([stage.GetPrimAtPath(graph)])
        elif action=='capture_ui':
            namespace={};path=ROOT/'scripts/focus_capture_ui.py'
            exec(compile(path.read_text(),str(path),'exec'),namespace);result=namespace['focus'](req)
        elif action=='stop':running=False
        else:raise ValueError(action)
        reply={'id':last_id,'ok':True,'result':result}
    except Exception as e:
        traceback.print_exc();reply={'id':last_id,'ok':False,'error':str(e)}
    tmp=runtime/'response.tmp';tmp.write_text(json.dumps(reply,indent=2));tmp.replace(runtime/'response.json')
finally:
 live.save()
 (runtime/'sim_status.json').write_text(json.dumps({'state':'stopped','time':time.time()}))
 omni.timeline.get_timeline_interface().stop();app.close()
