"""Exercise the real detection control path with a deterministic model double (no inference claim)."""
import ast,unittest,time
from pathlib import Path
from types import SimpleNamespace
import numpy as np
source=(Path(__file__).resolve().parents[1]/'lecture_12/src/model_runner.py').read_text();tree=ast.parse(source)
cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Detectors')
methods=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='detect'];module=ast.Module(body=methods,type_ignores=[])
ns={'np':np,'time':time};exec(compile(ast.fix_missing_locations(module),'<detect>','exec'),ns)
class Tensor:
 def __init__(self,x):self.x=x
 def cpu(self):return self
 def tolist(self):return self.x
class Fake:
 def __init__(self):self.predictor=SimpleNamespace(trackers=[SimpleNamespace(reset=self.reset)]);self.resets=0
 def reset(self):self.resets+=1
 def track(self,**kw):return self.predict(**kw)
 def predict(self,**kw):
  self.kw=kw
  box=SimpleNamespace(xyxy=[Tensor([1,2,8,9])],conf=[.8],cls=[0],id=None)
  return [SimpleNamespace(boxes=[box],names={0:'test'},speed={'preprocess':1,'inference':2,'postprocess':1})]
class Controls(unittest.TestCase):
 def test_roi_and_threshold(self):
  obj=SimpleNamespace(sync=lambda:None,device='cpu',yolo=Fake())
  result=ns['detect'](obj,np.zeros((480,640,3),np.uint8),track=True,threshold=.7,roi=[100,120,300,320])
  self.assertEqual(obj.yolo.kw['source'].shape,(200,200,3));self.assertEqual(obj.yolo.kw['conf'],.7);self.assertEqual(result['boxes'][0]['xyxy'],[101,122,108,129]);self.assertEqual(result['original_size_wh'],[640,480]);self.assertEqual(obj.yolo.resets,1)
  ns['detect'](obj,np.zeros((480,640,3),np.uint8),track=True,roi=[100,120,300,320]);self.assertEqual(obj.yolo.resets,1)
  ns['detect'](obj,np.zeros((480,640,3),np.uint8),track=True,roi=None);self.assertEqual(obj.yolo.resets,2)
 def test_invalid_roi(self):
  obj=SimpleNamespace(sync=lambda:None,device='cpu',yolo=Fake())
  with self.assertRaises(ValueError):ns['detect'](obj,np.zeros((480,640,3),np.uint8),roi=[600,0,700,100])
if __name__=='__main__':unittest.main(verbosity=2)
