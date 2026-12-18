"""Find the top face of a known red 5 cm cube from calibrated RGB-D."""
import math
import cv2
import numpy as np

def locate(bgr,depth,k,translation,quaternion):
    if bgr.shape[:2]!=depth.shape or bgr.ndim!=3:raise ValueError('RGB/Depth sizes differ')
    k=np.asarray(k).reshape(3,3);q=np.asarray(quaternion,dtype=float)
    if not np.isfinite(k).all() or min(k[0,0],k[1,1])<=0 or not np.isfinite(q).all() or np.linalg.norm(q)<1e-10:raise ValueError('Invalid calibration')
    hsv=cv2.cvtColor(bgr,cv2.COLOR_BGR2HSV)
    mask=((hsv[:,:,0]<10)|(hsv[:,:,0]>170))&(hsv[:,:,1]>110)&(hsv[:,:,2]>70)&np.isfinite(depth)&(depth>.1)&(depth<1.5)
    count,labels,stats,_=cv2.connectedComponentsWithStats(mask.astype(np.uint8),8)
    ids=[i for i in range(1,count) if stats[i,cv2.CC_STAT_AREA]>=40]
    if len(ids)!=1:raise ValueError('Expected exactly one red component of at least 40 depth pixels')
    v,u=np.where(labels==ids[0]);z=depth[v,u]
    xyz=np.column_stack(((u-k[0,2])*z/k[0,0],(v-k[1,2])*z/k[1,1],z))
    x,y,zq,w=q/np.linalg.norm(q)
    R=np.array([[1-2*(y*y+zq*zq),2*(x*y-zq*w),2*(x*zq+y*w)],
                [2*(x*y+zq*w),1-2*(x*x+zq*zq),2*(y*zq-x*w)],
                [2*(x*zq-y*w),2*(y*zq+x*w),1-2*(x*x+y*y)]])
    points=xyz@R.T+np.asarray(translation)
    top=points[np.abs(points[:,2]-.05)<.008]
    if len(top)<30:raise ValueError('Cube top face is not visible: need 30 points at z=0.05 m')
    xy=(np.percentile(top[:,:2],5,axis=0)+np.percentile(top[:,:2],95,axis=0))/2
    if not (.44<=xy[0]<=.56 and -.24<=xy[1]<=-.10):raise ValueError('Red cube lies outside the practice pickup region')
    return {'frame_id':'panda_link0','pick_xy':xy.tolist(),'surface_z_m':float(np.median(top[:,2])),
            'top_points':len(top),'method':'HSV red component + RGB-D top face; known 0.05 m cube'},mask

def validate_target(data,now):
    xy=data.get('pick_xy',[]);age=now-float(data['stamp_s'])
    if data.get('frame_id')!='panda_link0' or len(xy)!=2 or not all(math.isfinite(v) for v in xy):raise ValueError('Invalid target frame/coordinates')
    if not (.44<=xy[0]<=.56 and -.24<=xy[1]<=-.10):raise ValueError('Target outside pickup region')
    if not math.isfinite(age) or not 0<=age<=15:raise ValueError('Target is stale or from another simulation; capture again')
    height=float(data['surface_z_m']);points=float(data['top_points'])
    if not math.isfinite(height) or not math.isfinite(points) or abs(height-.05)>.008 or points<30:raise ValueError('Invalid top surface')
    return xy
