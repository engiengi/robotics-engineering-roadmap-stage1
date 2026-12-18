"""Interactive recording of native IMU readings, integrated using simulation time."""
import json,math,time
from collections import deque
from pathlib import Path
import numpy as np
from output_paths import new_dir

def atomic(path,data):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data));tmp.replace(path)

class LiveIMU:
    def __init__(self,root,rigid,world,reading,reset_pose):
        self.root=root;self.rigid=rigid;self.world=world;self.reading=reading;self.reset_pose=reset_pose
        self.active=False;self.speed=0.;self.axis=0;self.sign=1.;self.rows=deque(maxlen=1200);self.out=None
        self.integral=np.zeros(3);self.previous=None;self.count=0;self.tick_count=0;self.expired=False
    def stop_motion(self):
        self.speed=0.;self.rigid.set_angular_velocities(np.zeros((1,3)))
        self.rigid.set_linear_velocities(np.zeros((1,3)))
    def start(self,reset=False):
        if self.active:raise ValueError('Save the current live run first.')
        self.stop_motion()
        if reset:self.reset_pose()
        self.out=new_dir(self.root/'results/live01');self.stream=(self.out/'physics.jsonl').open('w')
        self.rows.clear();self.integral=np.zeros(3);self.previous=None;self.count=0;self.start_time=self.world.current_time
        self.active=True;self.expired=False;self.write_meta('recording')
        return {'output_directory':str(self.out.relative_to(self.root))}
    def write_meta(self,state):
        atomic(self.out/'manifest.json',{'state':state,'source':'Isaac Sim PhysX IMUSensor','sensor_frame':'imu_link',
            'command_frame':'body local axes','angular_velocity_unit':'rad/s','acceleration_unit':'m/s2 incl. gravity',
            'integral_unit':'deg','integration':'trapezoidal native gyro over simulation_time; per-axis integrals, not Euler attitude',
            'start_simulation_time':self.start_time,'end_simulation_time':self.world.current_time,'samples':self.count,
            'output_directory':str(self.out.relative_to(self.root))})
    def save(self):
        self.stop_motion()
        if self.active:
            self.stream.flush();self.stream.close();self.active=False;self.write_meta('saved')
        return {'output_directory':str(self.out.relative_to(self.root)) if self.out else None,'samples':self.count}
    def action(self,req):
        op=req.get('operation','stop')
        if op=='begin':return self.start()
        if op=='reset':self.save();return self.start(reset=True)
        if op in ('save','close'):return self.save()
        if op=='stop':self.stop_motion();return {}
        if op!='rotate' or not self.active:raise ValueError('Start a new live run before rotating.')
        axis=req.get('axis','x');speed=float(req.get('speed_deg_s',15));sign=int(req.get('direction',1))
        if axis not in 'xyz' or len(axis)!=1 or not math.isfinite(speed) or not 1<=speed<=90 or sign not in (-1,1):raise ValueError('axis x/y/z; speed 1..90 deg/s; direction -1 or +1')
        self.axis='xyz'.index(axis);self.speed=speed;self.sign=sign;self.expired=False
        return {'axis':axis,'speed_deg_s':speed,'direction':sign}
    def step_command(self):
        if not self.active:return
        try:heartbeat=json.loads((self.root/'runtime/live_heartbeat.json').read_text())['wall_time']
        except (FileNotFoundError,KeyError,json.JSONDecodeError):heartbeat=0
        if time.time()-heartbeat>2:
            self.stop_motion();self.expired=True
        body_omega=np.zeros(3);body_omega[self.axis]=math.radians(self.speed)*self.sign
        _,q=self.rigid.get_world_poses();w,x,y,z=q[0]
        rotation=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                           [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                           [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
        self.command=body_omega;self.rigid.set_angular_velocities((rotation@body_omega)[None,:]);self.rigid.set_linear_velocities(np.zeros((1,3)))
    def sample(self):
        if not self.active:return
        d=self.reading(True);t=float(self.world.current_time)
        gyro=np.asarray(d['angular_velocity'],dtype=float);acc=np.asarray(d['linear_acceleration'],dtype=float)
        if self.previous is not None:
            last_t,last_g=self.previous;dt=t-last_t
            if dt>0:self.integral+=(gyro+last_g)*.5*dt*180/np.pi
        self.previous=(t,gyro)
        row={'simulation_time':t,'elapsed_sim_s':t-self.start_time,'angular_velocity':gyro.tolist(),
             'linear_acceleration':acc.tolist(),'integrated_angle_deg':self.integral.tolist(),
             'command_angular_velocity':self.command.tolist(),'imu':d}
        self.stream.write(json.dumps(row)+'\n');self.rows.append(row);self.count+=1
        if self.count%6==0:
            self.stream.flush()
            atomic(self.root/'runtime/live_telemetry.json',{'active':True,'output_directory':str(self.out.relative_to(self.root)),
                   'heartbeat_expired':self.expired,'samples':self.count,'rows':list(self.rows)})
