"""Balanced SPMSM, encoder feedback FOC and averaged three-phase inverter.

Amplitude-invariant Clarke/Park, phase peak current, phase-neutral voltage.
Numerical integration is independent of the GUI playback interval.
"""
from dataclasses import dataclass, asdict
import math

SQRT3=math.sqrt(3)


def clarke(u,v,w):
    return (2*u-v-w)/3,(v-w)/SQRT3


def inverse_clarke(alpha,beta):
    return alpha,-alpha/2+SQRT3*beta/2,-alpha/2-SQRT3*beta/2


def park(alpha,beta,theta):
    c,s=math.cos(theta),math.sin(theta)
    return c*alpha+s*beta,-s*alpha+c*beta


def inverse_park(d,q,theta):
    c,s=math.cos(theta),math.sin(theta)
    return c*d-s*q,s*d+c*q


def clip(x,limit):return max(-limit,min(limit,x))


@dataclass(frozen=True)
class Parameters:
    resistance: float=.6
    inductance: float=.003
    pole_pairs: int=2
    flux: float=.04
    inertia: float=.002
    friction: float=.001
    dc_bus: float=24.
    current_kp: float=2.
    current_ki: float=400.
    speed_kp: float=.3
    speed_ki: float=1.5
    dt: float=.0001


class Drive:
    def __init__(self,parameters=None):
        self.p=parameters or Parameters();self.reset()

    def reset(self):
        self.time=0.;self.alpha=0.;self.beta=0.;self.omega=0.;self.angle=0.
        self.integral_d=0.;self.integral_q=0.;self.integral_speed=0.
        self.target_rpm=120.;self.load=.0;self.current_limit=4.
        self.last_voltage=(0.,0.);self.last_duty=(.5,.5,.5);self.iq_target=0.
        self.steps=0;self.history=[];self.events=[]
        self.history.append(self.snapshot())

    def configure(self,target_rpm=None,load=None,current_limit=None):
        values={'target_rpm':target_rpm,'load':load,'current_limit':current_limit}
        limits={'target_rpm':(-300,300),'load':(0,.4),'current_limit':(.5,4)}
        for key,value in values.items():
            if value is not None and (not math.isfinite(value) or not limits[key][0]<=value<=limits[key][1]):
                raise ValueError(f'{key}: {limits[key]}')
        changed={key:float(value) for key,value in values.items() if value is not None and value!=getattr(self,key)}
        for key,value in changed.items():setattr(self,key,value)
        if changed:self.events.append({'time_s':self.time,**changed})

    def snapshot(self):
        p=self.p;theta=p.pole_pairs*self.angle
        u,v,w=inverse_clarke(self.alpha,self.beta)
        # Controller feedback goes through both transforms from measured phase currents.
        a,b=clarke(u,v,w);d,q=park(a,b,theta)
        torque=1.5*p.pole_pairs*p.flux*q
        vd,vq=park(*self.last_voltage,theta)
        return dict(time_s=self.time,angle_rad=self.angle,electrical_angle_rad=theta,
                    rpm=self.omega*60/(2*math.pi),target_rpm=self.target_rpm,
                    iu=u,iv=v,iw=w,ialpha=a,ibeta=b,id=d,iq=q,iq_target=self.iq_target,
                    torque=torque,load_setting=self.load,load_torque=self.load*math.tanh(self.omega/.5),
                    vd=vd,vq=vq,duty_u=self.last_duty[0],duty_v=self.last_duty[1],duty_w=self.last_duty[2],
                    current_limit=self.current_limit)

    def derivative(self,state,voltage):
        a,b,omega,angle=state;p=self.p;theta=p.pole_pairs*angle;we=p.pole_pairs*omega
        ea=-p.flux*we*math.sin(theta);eb=p.flux*we*math.cos(theta)
        q=-a*math.sin(theta)+b*math.cos(theta)
        torque=1.5*p.pole_pairs*p.flux*q
        # Smooth passive opposing load: it cannot drive a stopped rotor backwards.
        opposing=self.load*math.tanh(omega/.5)
        return ((voltage[0]-p.resistance*a-ea)/p.inductance,
                (voltage[1]-p.resistance*b-eb)/p.inductance,
                (torque-opposing-p.friction*omega)/p.inertia,omega)

    def step(self):
        p=self.p;dt=p.dt;theta=p.pole_pairs*self.angle;we=p.pole_pairs*self.omega
        u,v,w=inverse_clarke(self.alpha,self.beta)
        a,b=clarke(u,v,w);d,q=park(a,b,theta)
        # Outer speed PI -> torque-producing current request, with conditional anti-windup.
        error_speed=self.target_rpm*2*math.pi/60-self.omega
        request=p.speed_kp*error_speed+self.integral_speed
        self.iq_target=clip(request,self.current_limit)
        if abs(request)<=self.current_limit or error_speed*request<0:
            self.integral_speed+=p.speed_ki*error_speed*dt
        # Two inner current PIs; feedforward cancels known dq coupling/back EMF.
        ed=-d;eq=self.iq_target-q
        vd=p.current_kp*ed+self.integral_d-we*p.inductance*q
        vq=p.current_kp*eq+self.integral_q+we*(p.inductance*d+p.flux)
        limit=p.dc_bus/SQRT3;scale=min(1.,limit/max(math.hypot(vd,vq),1e-12))
        applied_d,applied_q=vd*scale,vq*scale
        self.integral_d+=dt*(p.current_ki*ed+200*(applied_d-vd))
        self.integral_q+=dt*(p.current_ki*eq+200*(applied_q-vq))
        va,vb=inverse_park(applied_d,applied_q,theta)
        phases=inverse_clarke(va,vb)
        common=-(max(phases)+min(phases))/2
        duty=tuple(max(0.,min(1.,.5+(v+common)/p.dc_bus)) for v in phases)
        # Apply actual period-average phase voltages reconstructed from inverter duties.
        neutral=sum(duty)/3
        voltage=clarke(*(p.dc_bus*(x-neutral) for x in duty))
        self.last_voltage=voltage;self.last_duty=duty
        state=(self.alpha,self.beta,self.omega,self.angle)
        k1=self.derivative(state,voltage)
        mid=tuple(s+.5*dt*k for s,k in zip(state,k1));k2=self.derivative(mid,voltage)
        self.alpha,self.beta,self.omega,self.angle=(s+dt*k for s,k in zip(state,k2))
        self.steps+=1;self.time=self.steps*dt
        if self.steps%10==0:self.history.append(self.snapshot())

    def advance(self,duration):
        for _ in range(round(duration/self.p.dt)):self.step()
        return self.snapshot()

    def metadata(self):
        return {'parameters':asdict(self.p),'events':self.events,
                'model':'SPMSM stationary-frame electrical and mechanical dynamics; measured UVW -> Clarke -> Park -> speed/current PI -> inverse transforms -> averaged PWM inverter; encoder angle feedback; no switching ripple'}
