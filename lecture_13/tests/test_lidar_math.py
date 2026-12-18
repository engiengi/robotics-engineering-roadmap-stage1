import struct,sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from lidar_math import *

class LidarMathTests(unittest.TestCase):
    def test_tof_and_low_beam(self):
        self.assertAlmostEqual(roundtrip_time_ns(3),20.0138457,places=6)
        self.assertAlmostEqual(beam_height(1,-10),.0236730193,places=8)
        self.assertGreater(beam_height(1,-10),0);self.assertLess(beam_height(1,-10),.05)
    def test_angles_xy_and_invalid_ranges(self):
        a,xy,v=scan_xy([1,2,np.inf,0,np.nan,12],0,np.pi/2,.1,10)
        np.testing.assert_allclose(xy[:2],[[1,0],[0,2]],atol=1e-12)
        self.assertEqual(v.tolist(),[True,True,False,False,False,False])
    def test_front_index_wrap(self):
        r=np.ones(360)*3;r[0]=1
        s=front_stats(r,0,np.pi/180,.1,10)
        self.assertEqual(s['front_index'],0);self.assertEqual(s['count'],11)
        s=front_stats(r,-np.pi,np.pi/180,.1,10);self.assertEqual(s['front_index'],180)
    def test_endian_padding_and_extra_fields(self):
        f=[{'name':n,'offset':i*4,'datatype':7,'count':1} for i,n in enumerate(['x','y','z','intensity'])]
        for endian,big in [('<',False),('>',True)]:
            data=b''.join(struct.pack(endian+'ffff',*row)+b'pad!' for row in [(1,2,3,9),(4,5,6,8)])
            xyz,fields=decode_cloud(data,f,1,2,16,20,big)
            np.testing.assert_allclose(xyz,[[1,2,3],[4,5,6]]);self.assertEqual(fields['intensity'].tolist(),[9,8])
    def test_malformed_cloud(self):
        f=[{'name':n,'offset':i*4,'datatype':7,'count':1} for i,n in enumerate(['x','y','z'])]
        with self.assertRaises(ValueError):decode_cloud(bytes(11),f,1,1,12,12,False)
        with self.assertRaises(ValueError):decode_cloud(bytes(12),f,1,1,8,12,False)
        with self.assertRaises(ValueError):decode_cloud(bytes(12),f[:2],1,1,12,12,False)
    def test_floor_is_excluded_from_box_roi(self):
        xyz=np.array([[1,0,-.2],[1,0,-.1763],[1,0,0],[1,.3,-.18],[.5,0,-.18],[np.nan,0,0]])
        self.assertEqual(box_roi(xyz,.2,.05).tolist(),[False,True,False,False,False,False])
        self.assertEqual(box_roi(xyz,.2,.35).tolist(),[False,True,True,False,False,False])
    def test_full_rotation_and_partial_rotation(self):
        a=np.radians(np.arange(360));xyz=np.c_[np.cos(a),np.sin(a),np.zeros(360)]
        self.assertAlmostEqual(azimuth_coverage_deg(xyz),359)
        self.assertLess(azimuth_coverage_deg(xyz[:45]),45)
    def test_spacing(self):
        self.assertAlmostEqual(adjacent_ray_spacing(1,1),.01745307,places=7)
        self.assertAlmostEqual(adjacent_ray_spacing(5,.25),.0218166,places=6)
if __name__=='__main__':unittest.main()
