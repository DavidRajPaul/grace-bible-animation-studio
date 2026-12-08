"""Connected side-view garment surface. Coordinates in caller's consistent units.
A single row mesh carries one illustrated texture; no independently rotating panels.
This is an experimental clearance envelope, not a cloth physics simulation.
"""
from dataclasses import dataclass
from math import hypot, sqrt, sin, isfinite

@dataclass(frozen=True)
class Garment:
    length: float
    waist_half: float
    hem_half: float
    clearance: float
    max_slope: float = 1.8
    rows: int = 65
    max_width_ratio: float = 1.45
    def __post_init__(self):
        if not all(isfinite(x) and x > 0 for x in (self.length,self.waist_half,self.hem_half,self.clearance,self.max_slope,self.max_width_ratio)) or not isinstance(self.rows,int) or self.rows < 3:
            raise ValueError('invalid garment calibration')

def capsule_slice(a,b,r,y):
    """Exact horizontal extent of a round-capped constant-radius bone proxy."""
    xs=[]
    for x,z in (a,b):
        if abs(y-z)<=r:
            d=sqrt(max(0,r*r-(y-z)**2)); xs.extend((x-d,x+d))
    dx,dy=b[0]-a[0],b[1]-a[1]; length=hypot(dx,dy)
    if length>0:
        nx,ny=-dy*r/length,dx*r/length
        for sign in (-1,1):
            x,z=a[0]+sign*nx,a[1]+sign*ny
            if abs(dy)>1e-12:
                t=(y-z)/dy
                if 0<=t<=1: xs.append(x+t*dx)
            elif abs(y-z)<1e-12: xs.extend((x,x+dx))
    return (min(xs),max(xs)) if xs else None

def envelope(garment,anchor,segments,phase=0):
    """Shared rows (y,left,right), anchored waist, fixed projected hem length.
    Segments are (start,end,radius), including BOTH legs. Returns unresolved
    waist clearance or slope conflicts explicitly; never masks exposed pixels.
    """
    if not all(isfinite(x) for x in (*anchor,phase)):
        raise ValueError('invalid pose')
    segments=tuple(segments)
    for a,b,r in segments:
        if not all(isfinite(x) for x in (*a,*b,r)) or r<=0: raise ValueError('invalid clearance proxy')
    g=garment; x0,y0=anchor; step=g.length/(g.rows-1); raw=[]
    for i in range(g.rows):
        u=i/(g.rows-1); y=y0+i*step
        center=x0+0.035*g.length*u*u*sin(phase-.7)
        half=g.waist_half+(g.hem_half-g.waist_half)*u
        left,right=center-half,center+half
        for a,b,r in segments:
            hit=capsule_slice(a,b,r+g.clearance,y)
            if hit: left=min(left,hit[0]);right=max(right,hit[1])
        raw.append((y,left,right))
    # Least outward Lipschitz majorant: spread local clearance into neighboring
    # rows rather than forming a narrow knee-shaped protrusion.
    left=[p[1] for p in raw];right=[p[2] for p in raw];d=g.max_slope*step
    for indices in (range(1,g.rows),range(g.rows-2,-1,-1)):
        direction=1 if indices.step==1 else -1
        for i in indices:
            j=i-direction;left[i]=min(left[i],left[j]+d);right[i]=max(right[i],right[j]-d)
    # A closed hanging garment should drape outward to the hem rather than
    # follow each knee in and out. Preserve clearance while softening corners.
    for i in range(1,g.rows):
        left[i]=min(left[i],left[i-1]);right[i]=max(right[i],right[i-1])
    for _ in range(4):
        l0=left[:];r0=right[:]
        for i in range(1,g.rows-1):
            left[i]=min(l0[i],(l0[i-1]+2*l0[i]+l0[i+1])/4)
            right[i]=max(r0[i],(r0[i-1]+2*r0[i]+r0[i+1])/4)
    issues=[]
    if max(r-l for l,r in zip(left,right))>2*max(g.waist_half,g.hem_half)*g.max_width_ratio:
        issues.append('corrective_art_required_width')
    if left[0]<x0-g.waist_half-1e-8 or right[0]>x0+g.waist_half+1e-8:
        issues.append('waist_clearance_or_slope')
    left[0],right[0]=x0-g.waist_half,x0+g.waist_half
    return [(p[0],l,r) for p,l,r in zip(raw,left,right)],issues

def mesh(rows,columns=9):
    """One indexed surface; shared vertices at all internal boundaries."""
    if columns<2 or len(rows)<2 or any(r<=l for y,l,r in rows) or any(b[0]<=a[0] for a,b in zip(rows,rows[1:])):
        raise ValueError('invalid surface rows')
    vertices=[];uv=[];triangles=[]
    for i,(y,l,r) in enumerate(rows):
        for j in range(columns):
            u=j/(columns-1);vertices.append((l+(r-l)*u,y));uv.append((u,i/(len(rows)-1)))
    for i in range(len(rows)-1):
        for j in range(columns-1):
            a=i*columns+j;b=a+1;c=a+columns;d=c+1
            triangles.extend(((a,b,d),(a,d,c)))
    return vertices,uv,triangles
