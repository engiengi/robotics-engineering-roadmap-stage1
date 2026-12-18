"""Fit real checkerboard corners observed through Isaac -> ROS RGB."""
import json,os
from pathlib import Path
import cv2,numpy as np
ROOT=Path(__file__).resolve().parents[1];base=ROOT/'results/images'/os.environ.get('CALIBRATION_DIR','metric_calibration');out=ROOT/'results/measurements/calibration';out.mkdir(parents=True,exist_ok=True)
pattern=(9,6);obj=np.zeros((54,3),np.float32);obj[:,:2]=np.mgrid[0:9,0:6].T.reshape(-1,2)*.025
points=[];world=[];used=[];failed=[];size=None;K=None
for folder in sorted(base.glob('pose_*')):
    found=False
    for f in sorted(folder.glob('frame_*_rgb.png'),reverse=True):
        im=cv2.imread(str(f));gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
        ok,corners=cv2.findChessboardCornersSB(gray,pattern,cv2.CALIB_CB_EXHAUSTIVE|cv2.CALIB_CB_ACCURACY)
        if not ok:continue
        size=gray.shape[::-1];points.append(corners);world.append(obj.copy());used.append(str(f.relative_to(ROOT)))
        info=json.loads(Path(str(f).replace('_rgb.png','.json')).read_text());K=np.array(info['k']).reshape(3,3)
        cv2.drawChessboardCorners(im,pattern,corners,ok);cv2.imwrite(str(out/(folder.name+'_corners.png')),im);found=True;break
    if not found:failed.append(folder.name)
if len(points)<8:raise RuntimeError(f'Only {len(points)} valid poses; add views: {failed}')
rms,k,d,r,t=cv2.calibrateCamera(world,points,size,None,None)
flags=cv2.CALIB_ZERO_TANGENT_DIST|cv2.CALIB_FIX_K1|cv2.CALIB_FIX_K2|cv2.CALIB_FIX_K3
rms0,k0,d0,r0,t0=cv2.calibrateCamera(world,points,size,None,None,flags=flags)
result={'views':len(points),'pattern_inner_corners':pattern,'square_size_m':.025,'resolution_wh':size,'source_images':used,'failed_views':failed,
        'provided_camera_info_K':K.tolist(),'provided_D':[0.]*5,'unconstrained_fit':{'rms_px':rms,'K':k.tolist(),'D':d.ravel().tolist()},
        'pinhole_fit':{'rms_px':rms0,'K':k0.tolist(),'D':d0.ravel().tolist(),'focal_error_percent':((np.diag(k0)[:2]-np.diag(K)[:2])/np.diag(K)[:2]*100).tolist(),'principal_error_px':(k0[:2,2]-K[:2,2]).tolist()},
        'interpretation':'The rendered source has zero lens distortion. Unconstrained fitted D models sampling/corner noise; it does not prove physical lens distortion. No fabricated distortion-correction benefit.'}
(out/'calibration.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
