"""Unit-tested coordinate math. Depth is rectified optical Z in meters."""
import numpy as np

def unletterbox(box,original_wh,input_wh):
    w,h=original_wh;iw,ih=input_wh
    if min(w,h,iw,ih)<=0:raise ValueError('Positive image sizes required')
    ratio=min(iw/w,ih/h);nw,nh=round(w*ratio),round(h*ratio)
    # Matches symmetric letterbox integer border rounding (Ultralytics).
    px,py=round((iw-nw)/2-.1),round((ih-nh)/2-.1)
    b=np.array(box,dtype=float)
    if b.shape!=(4,) or not np.all(np.isfinite(b)):raise ValueError('Finite xyxy required')
    b=(b-np.array([px,py,px,py]))/ratio
    b[[0,2]]=np.clip(b[[0,2]],0,w);b[[1,3]]=np.clip(b[[1,3]],0,h)
    if b[2]<=b[0] or b[3]<=b[1]:raise ValueError('Empty box')
    return b

def deproject(u,v,z,k):
    k=np.asarray(k,dtype=float).reshape(3,3)
    if not np.isfinite([u,v,z,*k.ravel()]).all() or z<=0 or k[0,0]<=0 or k[1,1]<=0:raise ValueError('Invalid depth/intrinsics')
    return np.array([(u-k[0,2])*z/k[0,0],(v-k[1,2])*z/k[1,1],z])

def sample_depth(depth,u,v,near=.05,far=3.,radius=0):
    if depth.ndim!=2:raise ValueError('Depth must be single-channel')
    u,v=int(round(u)),int(round(v));h,w=depth.shape
    if not (0<=u<w and 0<=v<h):raise ValueError('Pixel outside image')
    roi=depth[max(0,v-radius):min(h,v+radius+1),max(0,u-radius):min(w,u+radius+1)]
    valid=roi[np.isfinite(roi)&(roi>=near)&(roi<=far)]
    if not len(valid):raise ValueError('No valid depth in selection')
    return float(np.median(valid)),len(valid)

def transform_point(xyz,translation,quaternion_xyzw):
    q=np.asarray(quaternion_xyzw,dtype=float);norm=np.linalg.norm(q)
    if not np.isfinite(q).all() or norm<1e-12:raise ValueError('Invalid quaternion')
    x,y,z,w=q/norm
    R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    return R@np.asarray(xyz)+np.asarray(translation)

def validate_pair(rgb,depth,info):
    stamp=lambda m:(m.header.stamp.sec,m.header.stamp.nanosec)
    if stamp(rgb)!=stamp(depth):raise ValueError('RGB/Depth capture timestamps differ')
    if (rgb.width,rgb.height)!=(depth.width,depth.height) or (rgb.width,rgb.height)!=(info.width,info.height):raise ValueError('Dimensions differ')
    if not rgb.header.frame_id or len({m.header.frame_id for m in [rgb,depth,info]})!=1:raise ValueError('Optical frames differ')
    if depth.encoding!='32FC1':raise ValueError('Expected optical Z float32 meters')
    if any(abs(d)>1e-8 for d in info.d):raise ValueError('Rectify distorted camera before pinhole projection')
