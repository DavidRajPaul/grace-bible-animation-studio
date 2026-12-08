"""Experimental two-panel lower garment stitching and position-based draping.
Coordinates are metres: x forward, y down, z lateral. No external solver required.
Panel side edges share actual vertex indices. Waist is constrained to the body.
No self-collision, upper garment, sleeves or production validation yet.
"""
from dataclasses import dataclass
import math
import numpy as np
from procedural_tailor import circumference

@dataclass(frozen=True)
class Pattern:
    waist_depth:float
    waist_width:float
    length:float
    flare:float
    ease:float=.025
    rows:int=13
    half_cols:int=12
    def __post_init__(self):
        if not all(math.isfinite(v) and v>0 for v in (self.waist_depth,self.waist_width,self.length)) or not all(math.isfinite(v) and v>=0 for v in (self.flare,self.ease)) or not isinstance(self.rows,int) or not isinstance(self.half_cols,int) or self.rows<3 or self.half_cols<4:raise ValueError('invalid sewing pattern')
    def width(self,u):
        return (circumference(self.waist_width,self.waist_depth)+self.ease)/2+self.flare*u
    def panel(self):
        return np.array([[(j/self.half_cols-.5)*self.width(i/(self.rows-1)),i*self.length/(self.rows-1)] for i in range(self.rows) for j in range(self.half_cols+1)])

def from_body(b,d,length):
    return Pattern(b.waist,b.shoulder*.84,length,d.flare,d.ease)

class Sewn:
    def __init__(self,pattern):
        self.p=pattern; p=pattern;n=2*p.half_cols; self.n=n; self.edges=[];self.faces=[];self.panel=pattern.panel()
        # Two planar panels map their side boundaries onto common vertices, no gap.
        self.mapping=np.array([[[i*n+(j if side==0 else p.half_cols+j)%n for j in range(p.half_cols+1)] for i in range(p.rows)] for side in range(2)])
        rest={};bend={}
        def add(dest,a,b,dist):
            key=tuple(sorted((a,b)))
            if key in dest and abs(dest[key]-dist)>1e-8:raise ValueError('incompatible seam lengths')
            dest[key]=dist
        flat=self.panel.reshape(p.rows,p.half_cols+1,2)
        for side in range(2):
            m=self.mapping[side]
            for i in range(p.rows):
                for j in range(p.half_cols+1):
                    for di,dj in ((1,0),(0,1),(1,1),(1,-1),(2,0),(0,2)):
                        I,J=i+di,j+dj
                        if I>=p.rows or not 0<=J<=p.half_cols:continue
                        add(bend if di==2 or dj==2 else rest,m[i,j],m[I,J],np.linalg.norm(flat[i,j]-flat[I,J]))
                    if i<p.rows-1 and j<p.half_cols:
                        a,b,c,d=m[i,j],m[i,j+1],m[i+1,j],m[i+1,j+1];self.faces.extend(((a,c,b),(b,c,d)))
        self.faces=np.array(self.faces,int);self.ij=np.array(list(rest),int);self.rest=np.array(list(rest.values()));self.bij=np.array(list(bend),int);self.brest=np.array(list(bend.values()))
        self.fixed=np.arange(n);self.inv=np.ones(p.rows*n);self.inv[:n]=0
        self.waist=self.ring(0);self.x=np.concatenate([self.ring(i/(p.rows-1)) for i in range(p.rows)]);self.prev=self.x.copy()
        self.groups=self._colors(self.ij);self.bgroups=self._colors(self.bij)
    def ring(self,u):
        # Elliptical initial wrap; width from flat pattern circumference.
        p=self.p;theta=np.arange(self.n)*math.tau/self.n;ratio=p.waist_depth/p.waist_width
        z=p.waist_width/2; x=p.waist_depth/2
        scale=2*p.width(u)/circumference(2*z,2*x)
        return np.c_[x*scale*np.cos(theta),np.full(self.n,u*p.length),z*scale*np.sin(theta)]
    def _colors(self,ij):
        # Greedy edge coloring makes each batch independent (Gauss-Seidel between batches).
        used=[set() for _ in self.x];groups=[]
        for k,(a,b) in enumerate(ij):
            c=0
            while c in used[a] or c in used[b]:c+=1
            while len(groups)<=c:groups.append([])
            groups[c].append(k);used[a].add(c);used[b].add(c)
        return [np.asarray(g,int) for g in groups]
    def _solve(self,ij,rest,groups,weight):
        for ids in groups:
            a,b=ij[ids].T;d=self.x[b]-self.x[a];dist=np.linalg.norm(d,axis=1);w=self.inv[a]+self.inv[b];v=(weight*(dist-rest[ids])/np.maximum(dist,1e-9)/np.maximum(w,1))[:,None]*d
            self.x[a]+=v*self.inv[a,None];self.x[b]-=v*self.inv[b,None]
    def _collide(self,segments):
        # Capsule proxy only. Push along the shortest outward radial direction.
        for a,b,r in segments:
            a=np.asarray(a);b=np.asarray(b);v=b-a;d=self.x-a;t=np.clip((d@v)/max(v@v,1e-12),0,1);rad=d-t[:,None]*v;dist=np.linalg.norm(rad,axis=1);bad=(dist<r)&(self.inv>0);rad[dist<1e-10]=[1,0,0];norm=np.linalg.norm(rad,axis=1);self.x[bad]+=(r-dist[bad])[:,None]*rad[bad]/norm[bad,None]
    def step(self,anchor,segments=(),acceleration=(0,0,0),dt=1/120,iterations=18):
        if dt<=0 or iterations<1:raise ValueError('invalid integration')
        anchor=np.asarray(anchor,float);v=(self.x-self.prev)*.97;self.prev=self.x.copy();self.x+=v+np.array(acceleration)*dt*dt+np.array([0,9.81,0])*dt*dt;self.x[:self.n]=anchor
        for _ in range(iterations):
            self._solve(self.ij,self.rest,self.groups,1.);self._solve(self.bij,self.brest,self.bgroups,.10);self._collide(segments);self.x[:self.n]=anchor
    def metrics(self,segments=()):
        dist=np.linalg.norm(self.x[self.ij[:,0]]-self.x[self.ij[:,1]],axis=1);strain=np.abs(dist/self.rest-1);penetration=0.
        for a,b,r in segments:
            a=np.asarray(a);v=np.asarray(b)-a;d=self.x[self.n:]-a;t=np.clip((d@v)/max(v@v,1e-12),0,1);penetration=max(penetration,float(np.max(r-np.linalg.norm(d-t[:,None]*v,axis=1))))
        return {'max_strain':float(strain.max()),'p95_strain':float(np.percentile(strain,95)),'max_sampled_penetration_m':penetration,'finite':bool(np.isfinite(self.x).all())}

def proxies(record,pose):
    hip=np.asarray(pose['hip']);r=record.family.leg_radius_m;z=record.family.shoulder_width_m*.17;out=[]
    for i,leg in enumerate(pose['legs']):
        a,k,b=[np.r_[np.asarray(p)-hip,(-1 if i==0 else 1)*z] for p in leg['points']];a=a+(k-a)*.08;out.extend(((a,k,r+.008),(k,b,r*.72+.008)))
    return out

def simulate(record,mode,frames=48,fps=24):
    from procedural_tailor import from_record,design_for
    from family_gait import pose
    b=from_record(record);d=design_for(record);s=Sewn(from_body(b,d,record.wardrobe['geometry']['length']));sub=5;dt=1/(fps*sub);data=[];reports=[]
    # Warm up a fixed standing/first pose, then follow each continuous gait sample.
    for _ in range(80):s.step(s.waist,proxies(record,pose(record,0,mode)),dt=dt)
    for i in range(frames):
        for k in range(sub):
            t=max(0,(i-1+(k+1)/sub)/fps);p=pose(record,t,mode);seg=proxies(record,p);acc=(0,0,0);s.step(s.waist,seg,acc,dt)
        data.append(s.x.copy());reports.append(s.metrics(seg))
    return s,np.array(data),reports
