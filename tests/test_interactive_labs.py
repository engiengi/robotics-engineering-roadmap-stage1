import importlib.util,sys,unittest,tempfile
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def load(n):
 path=ROOT/f'lecture_{n}/scripts';sys.path.insert(0,str(path))
 spec=importlib.util.spec_from_file_location('lab'+n,path/'interactive_lab.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
m8=load('08');m18=load('18');m13=load('13')
def defaults(m,kind):return {k:v[1] for k,v in m.FIELDS[kind].items()}
class Concepts(unittest.TestCase):
 def test_commutation_rotation(self):
  p=defaults(m8,'commutation');p['progress']=6;a=m8.render('commutation',None,p);p['progress']=0;b=m8.render('commutation',None,p)
  self.assertAlmostEqual(a['mechanical_deg']-b['mechanical_deg'],360/7);np.testing.assert_allclose(a['field'],b['field'])
 def test_back_emf_reduces_current(self):
  p=defaults(m8,'pwm');a=m8.render('pwm',None,p);p['speed']=120;b=m8.render('pwm',None,p);self.assertLess(b['current'][-1000:].mean(),a['current'][-1000:].mean())
  self.assertAlmostEqual(a['current'][-1000:].mean(),(24*.5-.08*40)/.2,delta=.15)
 def test_foc_angle_error(self):
  p=defaults(m8,'foc');a=m8.render('foc',None,p);p['error']=60;b=m8.render('foc',None,p);self.assertAlmostEqual(b['torque_Nm'],a['torque_Nm']/2)
  p['controller']=0;p['vector']=90;b=m8.render('foc',None,p);self.assertAlmostEqual(b['torque_Nm'],a['torque_Nm'])
 def test_force_moment(self):
  p=defaults(m8,'load');p.update(pose=0,fx=0);self.assertAlmostEqual(m8.joint_load(p)['joint_torque'],0)
  p['fx']=50;self.assertAlmostEqual(m8.joint_load(p)['joint_torque'],.213*50)
 def test_gear_speed_inertia(self):
  p=defaults(m8,'design');a=m8.motor_design(p);p['ratio']*=2;b=m8.motor_design(p);np.testing.assert_allclose(b['module_rpm'],2*a['module_rpm']);self.assertAlmostEqual(b['reflected_inertia'],4*a['reflected_inertia'])
 def test_causal_attention(self):
  p=defaults(m18,'attention');p['mask']=1;a=m18.render('attention',None,p);p['v']='[[2,0],[0,4],[16,2]]';b=m18.render('attention',None,p)
  np.testing.assert_allclose(a['weights'].sum(axis=1),1);np.testing.assert_allclose(a['output'][:2],b['output'][:2]);self.assertFalse(np.allclose(a['output'][2],b['output'][2]))
 def test_gradient_stability(self):
  p=defaults(m18,'learning');a=m18.render('learning',None,p);self.assertLess(a['history'][-1,2],1e-10);p['rate']=.6;b=m18.render('learning',None,p);self.assertGreater(b['history'][-1,2],b['history'][0,2])
 def test_quantization_endpoints(self):
  p=defaults(m18,'quantization')
  for x in [-4,4,0,.7]:
   p['value']=x;d=m18.render('quantization',None,p);self.assertTrue(0<=d['token']<p['bins']);self.assertLessEqual(d['error_mm'],d['width_cm']*5+1e-9)
 def test_chunk_observation_delay(self):
  p=defaults(m18,'chunk');a=m18.render('chunk',None,p);p['execute']=2;b=m18.render('chunk',None,p);self.assertGreater(a['cases'][0]['observation_delay_s'],b['cases'][0]['observation_delay_s'])
 def test_alignment_same_frames_and_boundaries(self):
  a=m18.aligned_frames(0,.12);b=m18.aligned_frames(.2,.12);self.assertEqual([r['frame'] for r in a['rows']],[r['frame'] for r in b['rows']]);self.assertGreater(m18.aligned_frames(0,.000001)['skipped'],a['skipped'])
  for row in b['rows']:
   if row['shifted']:
    self.assertTrue(0<=row['shifted']['state_age_s']<=.12);self.assertTrue(0<=row['shifted']['action_lead_s']<=.12)
 def test_recorded_filter(self):
  p=defaults(m13,'filter');d=m13.render('filter',None,p);metrics=d['metrics'];self.assertLess(abs(metrics['corrected']['final_angle_error_deg']),abs(metrics['injected']['final_angle_error_deg']));self.assertLess(metrics['ema_0.1']['stationary_std_rad_s'],metrics['corrected']['stationary_std_rad_s'])
 def test_sampling_no_points_created(self):
  p=defaults(m13,'sampling');a=m13.render('sampling',None,p);p['far']=1;b=m13.render('sampling',None,p);self.assertLessEqual(b['selected_hits'],a['selected_hits']);self.assertEqual(len(b['phase_counts']),p['step'])
if __name__=='__main__':unittest.main(verbosity=2)
