"""Sensor-independent SI geometry and defensive ROS PointCloud2 decoding."""
import math
import numpy as np

POINT_TYPES={1:'i1',2:'u1',3:'i2',4:'u2',5:'i4',6:'u4',7:'f4',8:'f8'}

def decode_cloud(data,fields,width,height,point_step,row_step,is_bigendian):
    if width<0 or height<0 or point_step<=0 or row_step<width*point_step:
        raise ValueError('Invalid PointCloud2 dimensions/strides')
    if len(data)<row_step*height:raise ValueError('Truncated PointCloud2 data')
    names=[];formats=[];offsets=[]
    for f in fields:
        name=f['name'];count=int(f['count']);kind=POINT_TYPES.get(int(f['datatype']))
        if name in names or count<=0 or kind is None:raise ValueError('Invalid or duplicate field')
        typ=np.dtype(('>' if is_bigendian else '<')+kind);offset=int(f['offset'])
        if offset<0 or offset+typ.itemsize*count>point_step:raise ValueError('Field outside point_step')
        names.append(name);formats.append(typ if count==1 else (typ,(count,)));offsets.append(offset)
    if not {'x','y','z'}<=set(names):raise ValueError('Missing XYZ fields')
    dtype=np.dtype({'names':names,'formats':formats,'offsets':offsets,'itemsize':point_step})
    organized=np.ndarray((height,width),dtype=dtype,buffer=bytes(data),strides=(row_step,point_step))
    records=organized.copy().reshape(-1)
    xyz=np.column_stack([records[n] for n in ['x','y','z']]).astype(np.float64)
    if xyz.shape!=(width*height,3):raise ValueError('XYZ fields must be scalar')
    return xyz,{n:records[n].copy() for n in names}

def scan_xy(ranges,angle_min,angle_increment,range_min,range_max):
    if not (np.isfinite(angle_min) and np.isfinite(angle_increment) and angle_increment>0 and 0<=range_min<range_max):
        raise ValueError('Invalid LaserScan calibration')
    r=np.asarray(ranges,dtype=float);a=angle_min+np.arange(r.size)*angle_increment
    valid=np.isfinite(r)&(r>=range_min)&(r<=range_max)&(r>0)
    xy=np.full((r.size,2),np.nan);xy[valid]=np.c_[r[valid]*np.cos(a[valid]),r[valid]*np.sin(a[valid])]
    return a,xy,valid

def wrap_angle(angle):return np.arctan2(np.sin(angle),np.cos(angle))

def front_stats(ranges,angle_min,angle_increment,range_min,range_max,half_angle_deg=5):
    a,xy,valid=scan_xy(ranges,angle_min,angle_increment,range_min,range_max)
    mask=valid&(abs(wrap_angle(a))<=math.radians(half_angle_deg)+1e-7)
    r=np.asarray(ranges)[mask];x=xy[mask,0]
    idx=int(np.argmin(abs(wrap_angle(a))))
    return {'count':int(mask.sum()),'range_min_m':float(r.min()) if r.size else None,
        'range_median_m':float(np.median(r)) if r.size else None,'range_max_m':float(r.max()) if r.size else None,
        'forward_x_median_m':float(np.median(x)) if x.size else None,'front_index':idx,
        'front_angle_rad':float(a[idx]),'front_range_m':float(ranges[idx]) if valid[idx] else None}

def box_roi(xyz,sensor_height,box_height,front=1.,width=.3,x_tolerance=.025,floor_exclusion=.005):
    xyz=np.asarray(xyz,dtype=float);z_world=xyz[:,2]+sensor_height
    return np.isfinite(xyz).all(1)&(abs(xyz[:,0]-front)<=x_tolerance)&(abs(xyz[:,1])<=width/2+.002)&(z_world>floor_exclusion)&(z_world<=box_height+.002)

def azimuth_coverage_deg(xyz):
    p=np.asarray(xyz);p=p[np.isfinite(p).all(1)&(np.linalg.norm(p[:,:2],axis=1)>1e-6)]
    if len(p)<2:return 0.
    a=np.sort(np.mod(np.arctan2(p[:,1],p[:,0]),2*np.pi));gap=np.diff(np.r_[a,a[0]+2*np.pi]).max()
    return float(np.degrees(2*np.pi-gap))

def beam_height(distance_m,elevation_deg,sensor_height_m=.2):
    return sensor_height_m+distance_m*math.tan(math.radians(elevation_deg))

def roundtrip_time_ns(distance_m):return 2*distance_m/299792458.*1e9

def adjacent_ray_spacing(distance_m,angle_deg):return 2*distance_m*math.sin(math.radians(angle_deg)/2)
