"""Isaac 6.0-rc.22 official URDFImporter API; run via Isaac python.sh.

Reference: installed standalone_examples/api/isaacsim.asset.importer.urdf/urdf_import.py.
Imports the ROS-distributed ROBOTIS model, not a hand-drawn TurtleBot substitute.
"""
from pathlib import Path
import json
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
from isaacsim import SimulationApp
app=SimulationApp({'headless':True,'multi_gpu':False})
import omni.kit.app
from isaacsim.core.utils.extensions import enable_extension
enable_extension('omni.scene.optimizer.core')
enable_extension('isaacsim.asset.importer.urdf')
from isaacsim.asset.importer.urdf.impl import URDFImporter,URDFImporterConfig
try:
 # rc22's config declares ros_package_paths but converter.py does not forward it.
 # Resolve only mesh filenames in a separate URDF; preserve all original geometry.
 source=ROOT/'scene/tb3_burger_processed.urdf';tree=ET.parse(source)
 for mesh in tree.findall('.//mesh'):
  filename=mesh.attrib['filename'];prefix='package://turtlebot3_description/'
  if filename.startswith(prefix):
   local=ROOT/'scene/robot_source'/filename[len(prefix):]
   if not local.is_file():raise FileNotFoundError(local)
   mesh.set('filename',str(local))
 resolved=ROOT/'scene/tb3_burger_resolved.urdf';tree.write(resolved,encoding='unicode')
 cfg=URDFImporterConfig(urdf_path=str(resolved),usd_path=str(ROOT/'scene/turtlebot3'),
    merge_mesh=False,allow_self_collision=False,ros_package_paths=[{'name':'turtlebot3_description','path':str(ROOT/'scene/robot_source')}])
 output=URDFImporter(cfg).import_urdf()
 if not output:raise RuntimeError('URDF conversion did not produce a USD')
 output=Path(output)
 from pxr import Usd,UsdGeom
 imported=Usd.Stage.Open(str(output));meshes=[p for p in Usd.PrimRange(imported.GetPseudoRoot(),Usd.TraverseInstanceProxies()) if p.IsA(UsdGeom.Mesh)]
 if len(meshes)<4:raise RuntimeError(f'Expected four TurtleBot3 visual meshes, got {len(meshes)}')
 (ROOT/'scene/import_result.json').write_text(json.dumps({'usd':str(output.relative_to(ROOT)),'source':'ROBOTIS turtlebot3_description ROS Humble package','api':'isaacsim.asset.importer.urdf.impl.URDFImporter','stationary_lab':True,'visual_mesh_count':len(meshes),'mesh_resolution':'Explicit package URI resolution before rc22 import'},indent=2))
 print('ROBOT_IMPORT_OK',output,flush=True)
finally:app.close()
