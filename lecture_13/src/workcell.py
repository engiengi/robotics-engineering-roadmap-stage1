"""Isaac Sim 6.0 rc22 / Python 3.12: stationary TurtleBot3, two real RTX sensors.

Based on the installed standalone_examples/api/isaacsim.ros2.bridge/rtx_lidar.py
and ROS2RtxLidarHelper. See docs/IMPLEMENTATION.md for upstream URLs/changes.
"""
import argparse, json, math, os, time, traceback, re
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--headless',action='store_true')
args=parser.parse_args()
from isaacsim import SimulationApp
app=SimulationApp({'headless':args.headless,'hide_ui':False,'width':1280,'height':800,
                   'window_width':1600,'window_height':1000,'multi_gpu':False,'renderer':'RaytracedLighting'})
from isaacsim.core.utils.extensions import enable_extension
for ext in ['isaacsim.ros2.bridge','isaacsim.sensors.rtx','omni.graph.window.action']:
    enable_extension(ext)
for _ in range(10):app.update()
import omni.usd, omni.timeline, omni.kit.commands
import omni.graph.core as og
import omni.replicator.core as rep
from pxr import Usd, UsdGeom, UsdPhysics, UsdLux, Gf, Sdf
from isaacsim.core.utils.viewports import set_camera_view

cfg=json.loads((ROOT/'config/lab.json').read_text());runtime=ROOT/'runtime'
runtime.mkdir(exist_ok=True);stagefile=ROOT/'scene/lidar_lab.usda'
# SimulationApp already owns a fresh stage. A synchronous new_stage() immediately
# after RTX graph extension activation crashed rc22 during graph destruction.
stage=omni.usd.get_context().get_stage()
UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z);UsdGeom.SetStageMetersPerUnit(stage,1.)
world=UsdGeom.Xform.Define(stage,'/World');stage.SetDefaultPrim(world.GetPrim())
UsdPhysics.Scene.Define(stage,'/World/PhysicsScene')
stage.SetTimeCodesPerSecond(60)
light=UsdLux.DomeLight.Define(stage,'/World/Light');light.CreateIntensityAttr(1000)

def cube(path,position,size,color):
    c=UsdGeom.Cube.Define(stage,path);c.CreateSizeAttr(1)
    c.AddTranslateOp().Set(Gf.Vec3d(*position));c.AddScaleOp().Set(Gf.Vec3d(*size))
    c.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    UsdPhysics.CollisionAPI.Apply(c.GetPrim())
    return c

robot=UsdGeom.Xform.Define(stage,'/World/TurtleBot3').GetPrim()
robot_asset=json.loads((ROOT/'scene/import_result.json').read_text())['usd']
robot.GetReferences().AddReference(str(ROOT/robot_asset))
robot.GetVariantSets().GetVariantSet('Physics').SetVariantSelection('none')
mesh_count=sum(p.IsA(UsdGeom.Mesh) for p in Usd.PrimRange(robot,Usd.TraverseInstanceProxies()))
if mesh_count<4:raise RuntimeError('TurtleBot3 visual geometry missing; rerun prepare_robot.sh')
cache=UsdGeom.XformCache()
original_scan=next(p for p in Usd.PrimRange(robot) if p.GetName()=='base_scan')
base=next(p for p in Usd.PrimRange(robot) if p.GetName()=='base_link')
orig_m=cache.GetLocalToWorldTransform(original_scan)
base_m=cache.GetLocalToWorldTransform(base)
orig=list(orig_m.ExtractTranslation());base_pos=list(base_m.ExtractTranslation())
# Mount is derived from the imported link; its world height is deliberately 0.20 m.
sensor_pos=[orig[0]+cfg.get('sensor_forward_offset_m',0.),orig[1],cfg['sensor_height_m']]
mount_path=str(original_scan.GetPath())+'/Lecture13Mount'
mount=UsdGeom.Xform.Define(stage,mount_path)
local=orig_m.GetInverse().Transform(Gf.Vec3d(*sensor_pos))
mount.AddTranslateOp().Set(local)
cube('/World/Floor',(1,0,-.025),(8,6,.05),(.32,.37,.42))
for side in [-1,1]:
    cube('/World/Wall'+('Left' if side>0 else 'Right'),(1,side*.8,.45),(6,.1,.9),(.65,.70,.74))
cube('/World/Background',(sensor_pos[0]+3.05,0,.5),(.1,1.5,1.),(.40,.55,.65))
box=cube('/World/Box',(sensor_pos[0]+1.1,0,.025),(.2,.3,.05),(.95,.42,.08))
box_ops=box.GetOrderedXformOps()

sensors={};products=[];profiles={}
for label,profile,kind,topic in [('2d',cfg['profile_2d'],'laser_scan','/scan'),('3d',cfg['profile_3d'],'point_cloud','/point_cloud')]:
    path=mount_path+'/RTX_'+label.upper()
    ok,prim=omni.kit.commands.execute('IsaacSensorCreateRtxLidar',path=path,
        config=profile,translation=Gf.Vec3d(0,0,0),orientation=Gf.Quatd(1,0,0,0))
    if not ok:raise RuntimeError('RTX creation failed')
    # Freeze the official profiles used in this run; avoid changed web assets on replay.
    prim.GetReferences().ClearReferences()
    prim.GetReferences().AddReference(str(ROOT/'docs/sources'/f'{profile}.usda'))
    changes={}
    for key,value in {'omni:sensor:tickRate':10.,'omni:sensor:Core:scanRateBaseHz':10,
                      'omni:sensor:Core:nearRangeM':.05,'omni:sensor:Core:farRangeM':10.,
                      'omni:sensor:Core:accumulateOutputs':True,
                      'omni:sensor:Core:skipDroppingInvalidPoints':True}.items():
        attr=prim.GetAttribute(key)
        if not attr:raise RuntimeError('Missing installed schema attribute '+key)
        changes[key]={'original':attr.Get(),'used':value};attr.Set(value)
    rp=rep.create.render_product(prim.GetPath(),[1,1],name='Lecture13_'+label)
    products.append(rp);sensors[label]=prim
    k=og.Controller.Keys
    og.Controller.edit({'graph_path':'/World/ROS2_'+label,'evaluator_name':'execution'}, {
        k.CREATE_NODES:[('Tick','omni.graph.action.OnPlaybackTick'),('Context','isaacsim.ros2.bridge.ROS2Context'),('Publish','isaacsim.ros2.bridge.ROS2RtxLidarHelper')],
        k.CONNECT:[('Tick.outputs:tick','Publish.inputs:execIn'),('Context.outputs:context','Publish.inputs:context')],
        k.SET_VALUES:[('Context.inputs:useDomainIDEnvVar',True),('Publish.inputs:renderProductPath',rp.path),
                      ('Publish.inputs:type',kind),('Publish.inputs:topicName',topic),('Publish.inputs:frameId','base_scan'),
                      ('Publish.inputs:fullScan',kind=='point_cloud'),('Publish.inputs:frameSkipCount',0),
                      ('Publish.inputs:useSystemTime',False),('Publish.inputs:showDebugView',False)]})
    elev=list(prim.GetAttribute('omni:sensor:Core:emitterState:s001:elevationDeg').Get())
    profiles[label]={'profile':profile,'prim':path,'prim_type':prim.GetTypeName(),'render_product':rp.path,
                     'topic':topic,'full_scan':kind=='point_cloud','changes':changes,'elevations_deg':sorted(set(elev)),
                     'number_of_emitters':prim.GetAttribute('omni:sensor:Core:numberOfEmitters').Get(),
                     'world_position_m':list(UsdGeom.XformCache().GetLocalToWorldTransform(prim).ExtractTranslation())}

k=og.Controller.Keys
og.Controller.edit({'graph_path':'/World/Clock','evaluator_name':'execution'}, {
 k.CREATE_NODES:[('Tick','omni.graph.action.OnPlaybackTick'),('Time','isaacsim.core.nodes.IsaacReadSimulationTime'),('Context','isaacsim.ros2.bridge.ROS2Context'),('Publish','isaacsim.ros2.bridge.ROS2PublishClock')],
 k.CONNECT:[('Tick.outputs:tick','Publish.inputs:execIn'),('Time.outputs:simulationTime','Publish.inputs:timeStamp'),('Context.outputs:context','Publish.inputs:context')],
 k.SET_VALUES:[('Context.inputs:useDomainIDEnvVar',True)]})

info={'sensor_world_m':sensor_pos,'original_base_scan_world_m':orig,'base_link_world_m':base_pos,
      'base_link_prim':str(base.GetPath()),'original_base_scan_prim':str(original_scan.GetPath()),
      'base_link_to_sensor_m':[a-b for a,b in zip(sensor_pos,base_pos)],
      'frame_id':'base_scan','world_frame':'world','axes':'+X front, +Y left, +Z up','units':'m, rad, s',
      'profiles':profiles,'robot_asset':robot_asset,'robot_physics_variant':'none','robot_visual_mesh_count':mesh_count,
      'ros_domain_id':os.environ.get('ROS_DOMAIN_ID'),'config':cfg}
(ROOT/'scene/scene_metadata.json').write_text(json.dumps(info,indent=2))

def camera(name='overview'):
    views={'overview':([-1.0,-1.1,2.4],[.8,0,.15]),'side':([.4,-.65,.6],[.8,0,.16]),
           'sensor':([-.5,-.55,.48],[sensor_pos[0],0,.16]),'top':([1,0,4],[1,0,0])}
    eye,target=views[name];set_camera_view(eye=Gf.Vec3d(*eye),target=Gf.Vec3d(*target),camera_prim_path='/OmniverseKit_Persp')

case_name='empty';case_generation=0
def save_stage(path):
    stage.GetRootLayer().Export(str(path))
    # Portable references in saved USD; the live anonymous stage keeps resolved paths.
    text=path.read_text()
    text=re.sub(r'@'+re.escape(str(ROOT))+r'/([^@]+)@',lambda m:'@'+os.path.relpath(ROOT/m.group(1),path.parent)+'@',text)
    path.write_text(text)
def set_case(name):
    global case_name,case_generation
    if name not in cfg['scenarios']:raise ValueError('Unknown case '+str(name))
    h=cfg['scenarios'][name]
    box.GetPrim().SetActive(name!='empty')
    if name!='empty':
        box_ops[0].Set(Gf.Vec3d(sensor_pos[0]+1.1,0,h/2));box_ops[1].Set(Gf.Vec3d(.2,.3,h))
    case_name=name;case_generation+=1
    metadata={**info,'case':name,'box_height_m':h,'box_front_sensor_m':[1.,0,0],
              'box_front_world_x_m':sensor_pos[0]+1.,'box_center_world_m':[sensor_pos[0]+1.1,0,h/2] if h else None,
              'generation':case_generation,'changed_at_unix':time.time()}
    (runtime/'case.json').write_text(json.dumps(metadata,indent=2))
    save_stage(ROOT/'scene'/f'{name}.usda')
    return metadata

camera()
for name in cfg['scenarios']:set_case(name)
set_case('empty');save_stage(stagefile)
timeline=omni.timeline.get_timeline_interface();timeline.set_target_framerate(60);timeline.play()
last_id=None;running=True;frames=0
inspector=None
(runtime/'sim_status.json').write_text(json.dumps({'state':'ready','pid':os.getpid(),'scene':info,'time':time.time()},indent=2))
print('LECTURE13_READY',json.dumps(info),flush=True)
try:
 while app.is_running() and running:
    app.update();frames+=1
    if frames%5:continue
    try:req=json.loads((runtime/'request.json').read_text())
    except (FileNotFoundError,json.JSONDecodeError):continue
    if req.get('id')==last_id:continue
    last_id=req['id']
    try:
        action=req['action'];result={}
        if action=='case':result=set_case(req['case'])
        elif action=='sampling_case':
            # A tall narrow obstacle isolates horizontal angular sampling.
            distance=float(req.get('distance_m',1.));width=float(req.get('width_m',.05))
            bearing=float(req.get('bearing_deg',.5))
            if not (.3<=distance<=5 and .01<=width<=.5 and abs(bearing)<=5):
                raise ValueError('Use distance 0.3–5 m, width 0.01–0.5 m, bearing ±5°')
            y=distance*math.tan(math.radians(bearing))
            box.GetPrim().SetActive(True)
            box_ops[0].Set(Gf.Vec3d(sensor_pos[0]+distance+.1,y,.25))
            box_ops[1].Set(Gf.Vec3d(.2,width,.5))
            bg=UsdGeom.Xformable(stage.GetPrimAtPath('/World/Background'))
            bg.GetOrderedXformOps()[0].Set(Gf.Vec3d(sensor_pos[0]+6.05,0,.5))
            result={'distance_m':distance,'width_m':width,'bearing_deg':bearing,
                    'center_y_m':y,'height_m':.5,'background_m':6.,'frame_id':'base_scan'}
            (runtime/'sampling_case.json').write_text(json.dumps(result,indent=2))
            set_camera_view(eye=Gf.Vec3d(sensor_pos[0]-1.5,-3.5,4.0),
                            target=Gf.Vec3d(sensor_pos[0]+2.2,0,.15),camera_prim_path='/OmniverseKit_Persp')
        elif action=='capture_viewport':
            from omni.kit.viewport.utility import get_active_viewport, capture_viewport_to_file
            destination=ROOT/req['output']
            if not destination.resolve().is_relative_to(ROOT.resolve()):
                raise ValueError('Choose a new capture path within the lecture folder')
            destination=new_file(destination)
            capture_viewport_to_file(get_active_viewport(),str(destination))
            result={'output':str(destination.relative_to(ROOT))}
        elif action=='view':camera(req.get('view','overview'))
        elif action=='select':omni.usd.get_context().get_selection().set_selected_prim_paths([req.get('path',mount_path)],True)
        elif action=='graph':
            from omni.graph.window.action.action_graph_extension import ActionGraphExtension
            ActionGraphExtension.show_graph([stage.GetPrimAtPath('/World/ROS2_'+req.get('sensor','3d'))])
        elif action=='capture_ui':
            # Presentation-only UI framing; does not change sensor settings or data.
            capture_script=ROOT/'scripts/focus_capture_ui.py'
            capture_namespace={}
            exec(compile(capture_script.read_text(),str(capture_script),'exec'),capture_namespace)
            result=capture_namespace['focus'](req)
        elif action=='sensor_ui':
            import omni.ui as ui
            inspector=ui.Window('Lecture 13 - live USD sensor settings',width=950,height=580)
            with inspector.frame:
                with ui.VStack(spacing=10):
                    ui.Label('LIVE USD READBACK | TurtleBot3 Burger',style={'font_size':24})
                    ui.Label('Original base_scan world Z: '+str(orig[2])+' m')
                    for label,prim in sensors.items():
                        pos=UsdGeom.XformCache().GetLocalToWorldTransform(prim).ExtractTranslation()
                        elev=sorted(set(prim.GetAttribute('omni:sensor:Core:emitterState:s001:elevationDeg').Get()))
                        ui.Label(label.upper()+' | '+prim.GetTypeName()+' | world XYZ: '+str(pos),style={'font_size':18})
                        for key in ['omni:sensor:tickRate','omni:sensor:Core:scanRateBaseHz','omni:sensor:Core:nearRangeM','omni:sensor:Core:farRangeM','omni:sensor:Core:accumulateOutputs']:
                            ui.Label(key+' = '+str(prim.GetAttribute(key).Get()))
                        ui.Label('Vertical channels (deg): '+', '.join(f'{v:.2f}' for v in elev),word_wrap=True,height=60)
                    ui.Label('3D ROS2 Helper fullScan = '+str(og.Controller.get(og.Controller.attribute('/World/ROS2_3d/Publish.inputs:fullScan'))))
        elif action=='inspect':result={**info,'case':case_name,'simulation_time_s':timeline.get_current_time()}
        elif action=='stop':running=False
        else:raise ValueError('Unknown action '+action)
        reply={'id':last_id,'ok':True,'result':result}
    except Exception as e:reply={'id':last_id,'ok':False,'error':str(e)};traceback.print_exc()
    tmp=runtime/'response.tmp';tmp.write_text(json.dumps(reply,indent=2));tmp.replace(runtime/'response.json')
finally:
 timeline.stop();(runtime/'sim_status.json').write_text(json.dumps({'state':'stopped','time':time.time()}));app.close()
