import sys, unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from geometry import deproject,unletterbox,sample_depth,transform_point,validate_pair
from types import SimpleNamespace as NS

class GeometryTests(unittest.TestCase):
    def test_intrinsics_numeric_examples(self):
        k=[600,0,320,0,600,240,0,0,1]
        np.testing.assert_allclose(deproject(380,270,.5,k),[.05,.025,.5])
        np.testing.assert_allclose(deproject(380,270,1,k),[.1,.05,1])
    def test_letterbox_known_original_coordinates(self):
        np.testing.assert_allclose(unletterbox([100,190,300,340],(1280,720),(640,640)),[200,100,600,400])
        np.testing.assert_allclose(unletterbox([0,140,640,500],(1280,720),(640,640)),[0,0,1280,720])
    def test_invalid_depth_is_not_a_target(self):
        for d in [0.,float('nan'),float('inf'),-1.,10.]:
            with self.assertRaises(ValueError):sample_depth(np.full((3,3),d),1,1)
        with self.assertRaises(ValueError):sample_depth(np.ones((3,3)),3,1)
    def test_roi_ignores_invalid_values(self):
        d=np.array([[0,np.nan,.49],[.5,.51,np.inf],[10,-1,.5]])
        self.assertEqual(sample_depth(d,1,1,radius=1),(.5,4))
    def test_transform_rotation_and_translation(self):
        np.testing.assert_allclose(transform_point([1,0,0],[.1,.2,.3],[0,0,2**-.5,2**-.5]),[.1,1.2,.3],atol=1e-12)
    def test_bad_intrinsics(self):
        with self.assertRaises(ValueError):deproject(1,2,1,[0,0,0,0,1,0,0,0,1])
    def test_pair_rejects_timestamp_frame_encoding_and_distortion_mismatch(self):
        def image():return NS(width=640,height=480,encoding='32FC1',header=NS(frame_id='optical',stamp=NS(sec=1,nanosec=2)),d=[0.]*5)
        rgb,depth,info=image(),image(),image();validate_pair(rgb,depth,info)
        depth.header.stamp.nanosec=3
        with self.assertRaises(ValueError):validate_pair(rgb,depth,info)
        depth=image();depth.header.frame_id='other'
        with self.assertRaises(ValueError):validate_pair(rgb,depth,info)
        depth=image();depth.encoding='16UC1'
        with self.assertRaises(ValueError):validate_pair(rgb,depth,info)
        depth=image();info.d[0]=.1
        with self.assertRaises(ValueError):validate_pair(rgb,depth,info)

if __name__=='__main__':unittest.main()
