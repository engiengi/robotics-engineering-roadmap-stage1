"""Open each exported stage in the installed Isaac USD runtime; no simulation."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
from isaacsim import SimulationApp
app=SimulationApp({'headless':True,'multi_gpu':False})
from pxr import Usd,UsdGeom,Gf
try:
 report={}
 for case,h in [('empty',0.),('low_box',.05),('tall_box',.35)]:
  stage=Usd.Stage.Open(str(ROOT/'scene'/f'{case}.usda'));assert stage
  robot=stage.GetPrimAtPath('/World/TurtleBot3');count=sum(p.IsA(UsdGeom.Mesh) for p in Usd.PrimRange(robot,Usd.TraverseInstanceProxies()));assert count>=4
  sensors=[p for p in stage.Traverse() if p.GetTypeName()=='OmniLidar'];assert len(sensors)==2
  pos=[list(UsdGeom.XformCache().GetLocalToWorldTransform(p).ExtractTranslation()) for p in sensors]
  assert all(abs(v[2]-.2)<1e-6 for v in pos) and pos[0]==pos[1]
  box=stage.GetPrimAtPath('/World/Box');assert box.IsActive()==(h>0)
  if h:
   m=UsdGeom.XformCache().GetLocalToWorldTransform(box);center=m.ExtractTranslation();size=UsdGeom.Xformable(box).GetOrderedXformOps()[1].Get()
   assert abs(center[0]-size[0]/2-pos[0][0]-1)<1e-6 and abs(size[2]-h)<1e-6
  assert stage.GetPrimAtPath('/World/ROS2_3d/Publish').GetAttribute('inputs:fullScan').Get()
  report[case]={'status':'PASS','visual_meshes':count,'sensors_world_m':pos,'box_height_m':h}
 (ROOT/'results/usd_validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
finally:app.close()
