"""Lecture 12 additions to the saved lecture 11 USD (meters, ROS optical Z)."""
import math
import numpy as np
from pxr import Gf, Sdf, UsdGeom, UsdLux, UsdPhysics, UsdShade
import omni.graph.core as og

def mm_to_usd(stage,mm):
    # USD lens/filmback properties are tenths of a stage unit, NOT always mm.
    return float(mm)/(100.*UsdGeom.GetStageMetersPerUnit(stage))

def material(stage, name, color, roughness=.35, metallic=0.):
    m=UsdShade.Material.Define(stage,'/World/VisionMaterials/'+name)
    s=UsdShade.Shader.Define(stage,str(m.GetPath())+'/Shader');s.CreateIdAttr('UsdPreviewSurface')
    s.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    s.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(roughness)
    s.CreateInput('metallic',Sdf.ValueTypeNames.Float).Set(metallic)
    m.CreateSurfaceOutput().ConnectToSource(s.ConnectableAPI(),'surface')
    return m

def bind(prim,mat): UsdShade.MaterialBindingAPI.Apply(prim).Bind(mat)

def lathe(stage,path,profile,mat,n=96):
    points=[(r*math.cos(2*math.pi*j/n),r*math.sin(2*math.pi*j/n),z) for r,z in profile for j in range(n)]
    faces=[]
    for i in range(len(profile)-1):
        for j in range(n):faces.extend([i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j])
    mesh=UsdGeom.Mesh.Define(stage,path);mesh.CreatePointsAttr(points)
    mesh.CreateFaceVertexCountsAttr([4]*(len(faces)//4));mesh.CreateFaceVertexIndicesAttr(faces)
    mesh.CreateSubdivisionSchemeAttr('none');mesh.CreateDoubleSidedAttr(True);bind(mesh.GetPrim(),mat)
    return mesh

def cube(stage,path,pos,scale,mat):
    c=UsdGeom.Cube.Define(stage,path);c.CreateSizeAttr(1.)
    c.AddTranslateOp().Set(Gf.Vec3d(*pos));c.AddScaleOp().Set(Gf.Vec3f(*scale));bind(c.GetPrim(),mat)
    return c

def camera_graph(path,camera,width,height,frame,topic,depth=True):
    k=og.Controller.Keys;nodes=[('Tick','omni.graph.action.OnPlaybackTick'),('Context','isaacsim.ros2.bridge.ROS2Context'),('RenderProduct','isaacsim.core.nodes.IsaacCreateRenderProduct'),('RGB','isaacsim.ros2.bridge.ROS2CameraHelper'),('CameraInfo','isaacsim.ros2.bridge.ROS2CameraInfoHelper')]
    kinds=['RGB','CameraInfo']
    if depth:nodes.append(('Depth','isaacsim.ros2.bridge.ROS2CameraHelper'));kinds.append('Depth')
    values=[('RenderProduct.inputs:cameraPrim',[Sdf.Path(camera)]),('RenderProduct.inputs:width',width),('RenderProduct.inputs:height',height),('RGB.inputs:type','rgb'),('RGB.inputs:topicName',topic+'/image_raw'),('CameraInfo.inputs:topicName',topic+'/camera_info')]
    if depth:values.extend([('Depth.inputs:type','depth'),('Depth.inputs:topicName',topic+'/depth')])
    for n in kinds:values.extend([(n+'.inputs:frameId',frame),(n+'.inputs:frameSkipCount',3)])
    og.Controller.edit({'graph_path':path,'evaluator_name':'execution'}, {k.CREATE_NODES:nodes,k.CONNECT:[('Tick.outputs:tick','RenderProduct.inputs:execIn')]+[(a,b) for n in kinds for a,b in [('RenderProduct.outputs:execOut',n+'.inputs:execIn'),('RenderProduct.outputs:renderProductPath',n+'.inputs:renderProductPath'),('Context.outputs:context',n+'.inputs:context')]],k.SET_VALUES:values})

def extend_scene(stage,camera,args):
    # Author only the new root layer in memory; lecture 11 is mounted read-only.
    for path in ['/World/Object1','/World/Object2','/World/PlanningObstacle','/World/ROS_Camera']:
        stage.RemovePrim(path)
    white=material(stage,'CeramicWhite',(.85,.82,.73),.22)
    green=material(stage,'BottleGreen',(.025,.19,.07),.2)
    label=material(stage,'LabelIvory',(.90,.82,.56),.8)
    red=material(stage,'Red',(.65,.015,.01),.45)
    black=material(stage,'Black',(.005,.005,.005),1.)
    table=material(stage,'Table',(.16,.20,.24),.8)
    bind(stage.GetPrimAtPath('/World/Table'),table)
    # Procedural, real rendered 3D geometry, no image billboards or AI labels.
    cup=UsdGeom.Xform.Define(stage,'/World/Cup');cup.AddTranslateOp().Set(Gf.Vec3d(.49,.09,.002))
    lathe(stage,'/World/Cup/Body',[(0,0),(.033,0),(.038,.006),(.043,.083),(.042,.09),(.037,.09),(.035,.013),(0,.013)],white)
    pts=[];faces=[];nu,nv=64,16
    for i in range(nu):
        t=2*math.pi*i/nu
        for j in range(nv):
            p=2*math.pi*j/nv
            pts.append((.042+(.026+.006*math.cos(p))*math.cos(t),.006*math.sin(p),.048+(.031+.006*math.cos(p))*math.sin(t)))
    for i in range(nu):
        for j in range(nv):faces.extend([i*nv+j,((i+1)%nu)*nv+j,((i+1)%nu)*nv+(j+1)%nv,i*nv+(j+1)%nv])
    h=UsdGeom.Mesh.Define(stage,'/World/Cup/Handle');h.CreatePointsAttr(pts);h.CreateFaceVertexCountsAttr([4]*(nu*nv));h.CreateFaceVertexIndicesAttr(faces);h.CreateSubdivisionSchemeAttr('none');bind(h.GetPrim(),white)
    bottle=UsdGeom.Xform.Define(stage,'/World/Bottle');bottle.AddTranslateOp().Set(Gf.Vec3d(.30,.02,.037));bottle.AddRotateXYZOp().Set(Gf.Vec3f(90.,0.,25.))
    lathe(stage,'/World/Bottle/Body',[(0,0),(.029,0),(.034,.008),(.034,.115),(.028,.145),(.013,.162),(.013,.21),(.015,.213),(.015,.222),(0,.222)],green)
    lathe(stage,'/World/Bottle/Label',[(.0342,.025),(.0342,.103)],label)
    cube(stage,'/World/RedBlock',(.52,-.12,.025),(.05,.05,.05),red)
    cube(stage,'/World/SmallPart',(.42,.015,.01),(.02,.02,.02),white)
    # The 2 cm fiducial is a known planar surface for independent depth checks.
    cube(stage,'/World/Fiducial',(.53,.0,.001),(.024,.024,.002),white)
    cube(stage,'/World/FiducialCenter',(.53,.0,.0021),(.008,.008,.0002),black)
    cb=UsdGeom.Xform.Define(stage,'/World/Checkerboard');cb.AddTranslateOp().Set(Gf.Vec3d(.43,0.,.12));cb.AddRotateXYZOp().Set(Gf.Vec3f(0,0,0))
    for y in range(7):
        for x in range(10):cube(stage,f'/World/Checkerboard/S{x}_{y}',((x-4.5)*.025,(y-3)*.025,0),(.025,.025,.001),black if (x+y)%2==0 else white)
    cb.CreateVisibilityAttr('invisible')
    ext=UsdGeom.Camera.Define(stage,'/World/ExternalCamera')
    mat=Gf.Matrix4d().SetLookAt(Gf.Vec3d(1.1,.85,.95),Gf.Vec3d(.4,0,.06),Gf.Vec3d(0,0,1)).GetInverse()
    ext.AddTransformOp().Set(mat);ext.CreateFocalLengthAttr(mm_to_usd(stage,24.));ext.CreateHorizontalApertureAttr(mm_to_usd(stage,24.));ext.CreateVerticalApertureAttr(mm_to_usd(stage,18.));ext.CreateClippingRangeAttr(Gf.Vec2f(.01,20.))
    camera_graph('/World/ROS_Camera',camera,args.width,args.height,'wrist_camera_optical_frame','/wrist_camera')
    camera_graph('/World/ROS_External','/World/ExternalCamera',640,480,'external_camera_optical_frame','/external_camera',False)
    UsdLux.DomeLight(stage.GetPrimAtPath('/World/Light')).GetIntensityAttr().Set(600.)

def scene_metadata(stage,camera):
    cache=UsdGeom.XformCache();c=UsdGeom.Camera(stage.GetPrimAtPath(camera))
    def pose(path):
        m=cache.GetLocalToWorldTransform(stage.GetPrimAtPath(path))
        return {'matrix_row_vector':np.array(m).tolist(),'translation_m':list(m.ExtractTranslation())}
    return {'camera':pose(camera),'external_camera':pose('/World/ExternalCamera'),
            'stage_meters_per_unit':UsdGeom.GetStageMetersPerUnit(stage),
            'usd_raw_optics':{'focalLength':c.GetFocalLengthAttr().Get(),'horizontalAperture':c.GetHorizontalApertureAttr().Get(),'verticalAperture':c.GetVerticalApertureAttr().Get()},
            'focal_length_mm':c.GetFocalLengthAttr().Get()*100.*UsdGeom.GetStageMetersPerUnit(stage),'horizontal_aperture_mm':c.GetHorizontalApertureAttr().Get()*100.*UsdGeom.GetStageMetersPerUnit(stage),'vertical_aperture_mm':c.GetVerticalApertureAttr().Get()*100.*UsdGeom.GetStageMetersPerUnit(stage),
            'depth_definition':'DistanceToImagePlane: optical-axis Z, meters',
            'objects':{n:pose('/World/'+n) for n in ['Cup','Bottle','RedBlock','SmallPart','Fiducial','Checkerboard']},
            'light_intensity':UsdLux.DomeLight(stage.GetPrimAtPath('/World/Light')).GetIntensityAttr().Get()}

def apply_scene_request(stage,camera,r):
    a=r['action']
    if a=='light':UsdLux.DomeLight(stage.GetPrimAtPath('/World/Light')).GetIntensityAttr().Set(float(r['intensity']))
    elif a=='camera_focal':UsdGeom.Camera(stage.GetPrimAtPath(camera)).GetFocalLengthAttr().Set(mm_to_usd(stage,r['focal']))
    elif a=='checkerboard':
        p=stage.GetPrimAtPath('/World/Checkerboard');p.GetAttribute('visibility').Set('inherited' if r.get('visible',True) else 'invisible')
        if 'position' in r:p.GetAttribute('xformOp:translate').Set(Gf.Vec3d(*r['position']))
        if 'rotation' in r:p.GetAttribute('xformOp:rotateXYZ').Set(Gf.Vec3f(*r['rotation']))
    elif a=='object_motion':
        if r['object'] not in ['Cup','Bottle','RedBlock']:raise ValueError('Unknown object')
        stage.GetPrimAtPath('/World/'+r['object']).GetAttribute('xformOp:translate').Set(Gf.Vec3d(*r['position']))
    return scene_metadata(stage,camera)
