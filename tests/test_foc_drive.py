"""Physical/control invariants for the interactive FOC drive."""
import sys,unittest,math
from pathlib import Path
from dataclasses import replace
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'lecture_08/scripts'))
from foc_model import Drive,Parameters,clarke,inverse_clarke,park,inverse_park

class FocDriveTests(unittest.TestCase):
    def test_coordinate_roundtrip_and_power(self):
        for theta in np.linspace(-math.pi,math.pi,23):
            ab=inverse_park(.7,2.1,theta);uvw=inverse_clarke(*ab)
            np.testing.assert_allclose(clarke(*uvw),ab,atol=1e-12)
            np.testing.assert_allclose(park(*ab,theta),[.7,2.1],atol=1e-12)
            self.assertAlmostEqual(sum(uvw),0)
            self.assertAlmostEqual(sum(x*x for x in uvw),1.5*(.7**2+2.1**2))
    def test_start_load_recovery_and_reverse(self):
        m=Drive();m.advance(.01);self.assertGreater(m.omega,0);self.assertLess(m.snapshot()['rpm'],120)
        s=m.advance(.99);self.assertAlmostEqual(s['rpm'],120,delta=.3);idle=s['iq']
        m.configure(load=.15);m.advance(.03);self.assertLess(m.snapshot()['rpm'],119)
        s=m.advance(1.47);self.assertAlmostEqual(s['rpm'],120,delta=.1)
        self.assertGreater(s['iq'],idle+1.2);self.assertAlmostEqual(s['torque'],.15+m.p.friction*m.omega,delta=.001)
        self.assertLess(abs(s['id']),.005)
        m.configure(target_rpm=-120);s=m.advance(2)
        self.assertAlmostEqual(s['rpm'],-120,delta=.1);self.assertLess(s['iq'],0)
        self.assertTrue(all(0<=r[k]<=1 for r in m.history for k in ['duty_u','duty_v','duty_w']))
    def test_current_limit_prevents_unlimited_torque(self):
        m=Drive();m.configure(load=.3,current_limit=1);s=m.advance(2)
        self.assertLess(abs(s['rpm']),10);self.assertLess(abs(s['torque']),.125)
        self.assertTrue(all(abs(r['iq_target'])<=1 for r in m.history))
        m.configure(load=0,current_limit=4);s=m.advance(2)
        self.assertAlmostEqual(s['rpm'],120,delta=.5)
    def test_time_step_convergence(self):
        a=Drive();b=Drive(replace(Parameters(),dt=.00005))
        a.configure(load=.1);b.configure(load=.1);sa=a.advance(.7);sb=b.advance(.7)
        self.assertAlmostEqual(sa['rpm'],sb['rpm'],delta=.08)
        self.assertAlmostEqual(sa['iq'],sb['iq'],delta=.01)
        self.assertAlmostEqual(a.angle,b.angle,delta=.005)
    def test_electromechanical_power_balance(self):
        m=Drive();m.configure(load=.1);p=m.p
        state=(1.2,-.7,10.,.4);voltage=(3.,-2.)
        da,db,dw,_=m.derivative(state,voltage);a,b,w,angle=state
        electrical=1.5*(voltage[0]*a+voltage[1]*b)
        stored=1.5*p.inductance*(a*da+b*db)+p.inertia*w*dw
        losses=1.5*p.resistance*(a*a+b*b)+p.friction*w*w+m.load*math.tanh(w/.5)*w
        self.assertAlmostEqual(electrical,stored+losses,places=10)

if __name__=='__main__':unittest.main(verbosity=2)
