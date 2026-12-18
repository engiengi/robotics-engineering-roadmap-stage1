#!/usr/bin/env python3
"""Educational 6-axis IMU attitude estimator; never use input orientation to update q."""
import argparse
import copy
import json
import math
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

def norm(v):
    return math.sqrt(sum(x*x for x in v))

def unit(v):
    n = norm(v)
    return [x/n for x in v]

def mul(a, b):
    x,y,z,w = a
    X,Y,Z,W = b
    return [w*X+x*W+y*Z-z*Y, w*Y-x*Z+y*W+z*X,
            w*Z+x*Y-y*X+z*W, w*W-x*X-y*Y-z*Z]

def cross(a,b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]

def rpy(q):
    x,y,z,w = q
    return [math.atan2(2*(w*x+y*z),1-2*(x*x+y*y)),
            math.asin(max(-1.,min(1.,2*(w*y-z*x)))),
            math.atan2(2*(w*z+x*y),1-2*(y*y+z*z))]

def delta_q(omega, dt):
    n = norm(omega)
    if n < 1e-12:
        return [0.,0.,0.,1.]
    h = n*dt/2
    return [v*math.sin(h)/n for v in omega]+[math.cos(h)]

class Estimator:
    """q is body->world, xyzw; gravity correction cannot observe absolute yaw."""
    def __init__(self, tau=0.5):
        if not math.isfinite(tau) or tau <= 0:
            raise ValueError('tau must be positive')
        self.tau=tau
        self.q=None
        self.t=None
        self.prev_gyro=None

    def update(self,t,a,g):
        if not all(math.isfinite(v) for v in [t,*a,*g]):
            return None
        an=norm(a)
        if self.q is None or t < self.t or t-self.t > 0.25:
            # Begin each run while stationary; yaw is defined as zero.
            if abs(an-9.81)>0.15*9.81:
                self.q=None
                return None
            roll=math.atan2(a[1],a[2])
            pitch=math.atan2(-a[0],math.hypot(a[1],a[2]))
            self.q=mul([0.,math.sin(pitch/2),0.,math.cos(pitch/2)],
                       [math.sin(roll/2),0.,0.,math.cos(roll/2)])
            self.t=t
            self.prev_gyro=list(g)
            return list(self.q)
        if t==self.t:
            return None
        dt=t-self.t
        # Trapezoidal gyro integration; body-frame angular rate, right multiplication.
        omega=[(x+y)/2 for x,y in zip(self.prev_gyro,g)]
        q=unit(mul(self.q,delta_q(omega,dt)))
        # Rotate world up into body coordinates, compare to measured specific force.
        if abs(an-9.81)<=0.15*9.81:
            inv=[-q[0],-q[1],-q[2],q[3]]
            up=mul(mul(inv,[0.,0.,1.,0.]),q)[:3]
            correction=cross(unit(a),up)
            gain=1-math.exp(-dt/self.tau)
            q=unit(mul(q,delta_q(correction,gain)))
        self.q=q
        self.t=t
        self.prev_gyro=list(g)
        return list(q)

def replay(source,output,tau):
    est=Estimator(tau)
    rows=[]
    reference_heading=None
    for line in latest_path(source).read_text().splitlines():
        if not line.strip():
            continue
        m=json.loads(line)['message']
        t=m['header']['stamp']['sec']+m['header']['stamp']['nanosec']*1e-9
        q=est.update(t,[m['linear_acceleration'][k] for k in 'xyz'],
                       [m['angular_velocity'][k] for k in 'xyz'])
        if q is not None:
            row={'stamp_s':t,'estimated_xyzw':q,'estimated_rpy_deg':[math.degrees(v) for v in rpy(q)]}
            # GT is read ONLY for evaluation, after estimator update.
            gt=[m['orientation'][k] for k in 'xyzw']
            if norm(gt)>0 and m.get('orientation_covariance',[0])[0]!=-1:
                gt=unit(gt)
                # Heading zero is arbitrary for six axes. Align the comparison
                # heading once; never feed this alignment into the estimator.
                if reference_heading is None:
                    yaw=rpy(gt)[2]
                    reference_heading=[0.,0.,-math.sin(yaw/2),math.cos(yaw/2)]
                gt=unit(mul(reference_heading,gt))
                row['reference_xyzw']=gt
                row['angle_error_deg']=math.degrees(2*math.acos(min(1.,abs(sum(x*y for x,y in zip(gt,q))))))
            rows.append(row)
    if not rows:
        raise ValueError('No valid estimates; use stationary-start record with gravity included')
    output=new_file(output)
    with output.open('w') as f:
        json.dump(rows,f,indent=2)
    print(json.dumps({'samples':len(rows),'last':rows[-1]},indent=2))

def live(tau,stop_file=None):
    import rclpy
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import Imu
    class AttitudeNode(Node):
        def __init__(self):
            super().__init__('lecture13_imu_attitude')
            self.est=Estimator(tau)
            self.raw_pub=self.create_publisher(Imu,'/imu/raw',qos_profile_sensor_data)
            self.pub=self.create_publisher(Imu,'/imu/estimated',qos_profile_sensor_data)
            self.sub=self.create_subscription(Imu,'/imu',self.callback,qos_profile_sensor_data)
        def callback(self,m):
            raw=copy.deepcopy(m)
            # Standard Imu convention: raw 6-axis readings contain no attitude estimate.
            raw.orientation.x=raw.orientation.y=raw.orientation.z=0.
            raw.orientation.w=1.
            raw.orientation_covariance=[-1.]+[0.]*8
            self.raw_pub.publish(raw)
            t=m.header.stamp.sec+m.header.stamp.nanosec*1e-9
            q=self.est.update(t,[getattr(m.linear_acceleration,k) for k in 'xyz'],
                                [getattr(m.angular_velocity,k) for k in 'xyz'])
            if q is None:
                return
            out=copy.deepcopy(m)
            out.orientation.x,out.orientation.y,out.orientation.z,out.orientation.w=q
            # Unknown covariance, not zero uncertainty.
            out.orientation_covariance=[0.]*9
            self.pub.publish(out)
    rclpy.init()
    node=AttitudeNode()
    print('ORIENTATION_ESTIMATOR_READY',flush=True)
    try:
        while rclpy.ok() and not (stop_file and stop_file.exists()):
            rclpy.spin_once(node,timeout_sec=.2)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--tau',type=float,default=.5)
    p.add_argument('--stop-file',type=Path)
    a=p.parse_args()
    if a.input:
        if not a.output:
            p.error('--input requires --output')
        replay(a.input,a.output,a.tau)
    else:
        live(a.tau,a.stop_file)
