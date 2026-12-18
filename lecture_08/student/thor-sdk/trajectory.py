"""Finite two-axis quintic trajectory, using existing per-axis limits."""
import math


class Trajectory:
    def __init__(self, profile, centers=None):
        self.axes = profile['axes']
        if not self.axes or len({a['wire_axis'] for a in self.axes}) != len(self.axes):
            raise ValueError('Axis list is empty or contains duplicates')
        self.centers = centers or {a['wire_axis']: 0.0 for a in self.axes}
        for key in ('start_hold_seconds','hold_seconds','end_hold_seconds'):
            if not math.isfinite(profile[key]) or profile[key] < 0:
                raise ValueError('Hold times must be finite and nonnegative')
        self.segments = []
        self.duration = float(profile['start_hold_seconds'])
        self.start_hold = self.duration
        self.initial = [self.centers[a['wire_axis']] for a in self.axes]
        pose = self.initial[:]
        for factor in [1, -1, 0]:
            target = [c + factor*a['amplitude_deg'] for c,a in zip(self.initial,self.axes)]
            duration = 0.0
            for a, q0, q1 in zip(self.axes,pose,target):
                if not 0 <= a['wire_axis'] < 12:
                    raise ValueError('Invalid wire axis')
                if not all(math.isfinite(a[k]) and a[k]>0 for k in ('velocity_deg_s','acceleration_deg_s2')):
                    raise ValueError('Velocity/acceleration must be positive')
                if not all(math.isfinite(v) for v in (q0,q1,a['min_deg'],a['max_deg'])):
                    raise ValueError('Non-finite target')
                if not (a['min_deg'] <= q0 <= a['max_deg'] and a['min_deg'] <= q1 <= a['max_deg']):
                    raise ValueError(f"Trajectory exceeds stored axis {a['wire_axis']} position interval")
                delta=abs(q1-q0)
                duration=max(duration,1.875*delta/a['velocity_deg_s'],
                             math.sqrt((10/math.sqrt(3))*delta/a['acceleration_deg_s2']))
            duration=max(0.5,duration*1.05)
            self.segments.append((self.duration,duration,pose[:],target[:]))
            self.duration += duration + profile['hold_seconds']
            pose=target
        self.duration += profile['end_hold_seconds']

    def sample(self, t):
        q=self.initial[:]; v=[0.0]*len(q); a=[0.0]*len(q)
        for start,duration,q0,q1 in self.segments:
            if t < start:
                break
            if t >= start+duration:
                q=q1[:]
                continue
            u=(t-start)/duration
            f=10*u**3-15*u**4+6*u**5
            df=(30*u**2-60*u**3+30*u**4)/duration
            ddf=(60*u-180*u**2+120*u**3)/duration**2
            q=[x+(y-x)*f for x,y in zip(q0,q1)]
            v=[(y-x)*df for x,y in zip(q0,q1)]
            a=[(y-x)*ddf for x,y in zip(q0,q1)]
            break
        return q,v,a
