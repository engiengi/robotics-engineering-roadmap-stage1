"""ROS-independent joint mapping; absent fields remain absent (never fabricated)."""
import math

ARM = [f'panda_joint{i}' for i in range(1, 8)]
HOME = [0., -.785398, 0., -2.356194, 0., 1.570796, .785398]
LIMITS = [(-2.8973,2.8973),(-1.7628,1.7628),(-2.8973,2.8973),(-3.0718,-.0698),
          (-2.8973,2.8973),(-.0175,3.7525),(-2.8973,2.8973)]

def rows(msg):
    """Map by name, accepting empty optional arrays but rejecting malformed data."""
    count = len(msg.name)
    if len(set(msg.name)) != count:
        raise ValueError('Duplicate joint names')
    for field in ('position','velocity','effort'):
        if len(getattr(msg,field)) not in (0,count):
            raise ValueError(f'{field} length does not match name')
    return {name:{field: (float(getattr(msg,field)[i]) if len(getattr(msg,field)) else None)
                  for field in ('position','velocity','effort')} for i,name in enumerate(msg.name)}

def validate_target(values):
    if len(values) != 7 or not all(math.isfinite(x) for x in values):
        raise ValueError('Expected seven finite joint positions')
    for name,x,(low,high) in zip(ARM,values,LIMITS):
        if not low <= x <= high:
            raise ValueError(f'{name}={x} outside [{low}, {high}] rad')
    return values
