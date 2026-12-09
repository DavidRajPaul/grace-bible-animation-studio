"""Reusable deterministic 2D hand sockets and ballistic prop release.
All coordinates are in the caller's chosen common units; no renderer dependency.
"""
from math import sin,cos,sqrt,hypot,atan2,isfinite

def lerp(a,b,u):return a+(b-a)*u

def curve(keys,t):
    if t<=keys[0][0]:return keys[0][1:]
    for a,b in zip(keys,keys[1:]):
        if t<=b[0]:
            u=(t-a[0])/(b[0]-a[0]); u=u*u*(3-2*u)
            return tuple(lerp(x,y,u) for x,y in zip(a[1:],b[1:]))
    return keys[-1][1:]

def rotate(p,angle):
    c,s=cos(angle),sin(angle);return (c*p[0]-s*p[1],s*p[0]+c*p[1])

def add(a,b):return (a[0]+b[0],a[1]+b[1])
def sub(a,b):return (a[0]-b[0],a[1]-b[1])

def solve_two_bone(root,target,l1,l2,bend=1):
    """Strict IK: unreachable target is rejected rather than stretching a limb."""
    if not all(isfinite(x) for x in (*root,*target,l1,l2)) or min(l1,l2)<=0 or bend not in (-1,1):raise ValueError('invalid limb')
    dx,dy=sub(target,root);d=hypot(dx,dy)
    if d<=abs(l1-l2)+1e-7 or d>=l1+l2-1e-7:raise ValueError(f'unreachable target: {d:.3f}')
    x=(l1*l1-l2*l2+d*d)/(2*d);h=sqrt(max(0,l1*l1-x*x));u,v=dx/d,dy/d
    return root,(root[0]+u*x-bend*v*h,root[1]+v*x+bend*u*h),target

def grip_wrist(grip, local_wrist, local_grip, angle, scale):
    return add(grip,rotate(tuple(scale*x for x in sub(local_wrist,local_grip)),angle))

def ballistic(start, velocity, gravity, t):
    if t<0:raise ValueError('negative flight time')
    return start[0]+velocity[0]*t,start[1]+velocity[1]*t+.5*gravity*t*t

def velocity_to_hit(start,end,gravity,duration):
    if duration<=0:raise ValueError('duration must be positive')
    return (end[0]-start[0])/duration,(end[1]-start[1]-.5*gravity*duration*duration)/duration
