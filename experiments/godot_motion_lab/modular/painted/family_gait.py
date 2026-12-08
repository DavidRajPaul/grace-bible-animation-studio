"""Metric, family-specific walking with pinned contact and analytic two-bone IK."""
import math
from shared_fit import chain
import sys
from pathlib import Path
# Flat private recovery bundle and nested public repository both supported.
if not (Path(__file__).parent / 'stance_gait.py').is_file():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from stance_gait import sm,mix,rot

def pose(r,t,mode='walk'):
    f=r.family;g=r.gaits[mode];L,M=f.thigh_m,f.shin_m;H=g['ankle_height'];heel=-g['foot_heel'];toe=g['foot_toe'];speed=g['speed'];stride=g['stride'];duty=g['duty'];root=t*speed;phase=root/stride;theta=math.tau*phase
    def support(anchor,pitch,pivot):
        x,y=rot(-pivot,-H,pitch);return anchor+pivot+x,y
    def foot(off):
        q=phase+off;n=math.floor(q);u=q-n;anchor=(n-off)*stride+stride*duty/2;hp=-math.radians(g['heel']);tp=math.radians(g['toe'])
        if u<duty:
            s=u/duty
            if s<.17:p=hp*(1-sm(s/.17));pivot=heel
            elif s>.65:p=tp*sm((s-.65)/.35);pivot=toe
            else:p=0;pivot=0
            return dict(ankle=support(anchor,p,pivot),pitch=p,contact=True,anchor=anchor,pivot=pivot,stance=s)
        v=(u-duty)/(1-duty);x0,y0=support(anchor,tp,toe);x1,y1=support(anchor+stride,hp,heel);p=mix(tp,hp,sm(v));x=mix(x0,x1,sm(v));y=mix(y0,y1,sm(v))-g['lift']*math.sin(math.pi*v)**1.45;y=min(y,-max(rot(z,H,p)[1] for z in (heel,toe)))
        return dict(ankle=(x,y),pitch=p,contact=False)
    feet=[foot(.5),foot(0)];twist=g['hip_twist']*math.cos(theta);hx=[root-twist,root+twist];R=L+M-.008*(L+M)
    caps=[]
    for a,x in zip(feet,hx):
        dx=a['ankle'][0]-x
        if abs(dx)>=R:raise ValueError('unreachable gait')
        caps.append(-a['ankle'][1]+math.sqrt(R*R-dx*dx))
    load=max([math.sin(math.pi*min(1,a['stance']/.5))**2 for a in feet if a['contact']]+[0])
    h=min(R+H-g['load']*load,*caps);legs=[];arms=[]
    for i,(a,x) in enumerate(zip(feet,hx)):
        hip=(x,-h);b=a['ankle'];dx,dy=b[0]-x,b[1]+h;d=math.hypot(dx,dy)
        if not abs(L-M)<d<L+M:raise ValueError('unreachable leg')
        ux,uy=dx/d,dy/d;z=(L*L-M*M+d*d)/(2*d);j=math.sqrt(max(0,L*L-z*z));k=(x+ux*z+uy*j,-h+uy*z-ux*j);flex=math.degrees(math.pi-math.acos(max(-1,min(1,(L*L+M*M-d*d)/(2*L*M)))))
        legs.append(dict(a,points=(hip,k,b),flex=flex,limit_exceeded=flex>f.max_knee_deg))
    lean=g['lean']+1.1*math.sin(theta*2);rad=math.radians(lean);sx,sy=rot(*r.sockets['shoulder'],rad);shoulder=(root+sx,-h+sy)
    for i in range(2):
        angle=g['swing']*math.cos(theta+i*math.pi);a=(shoulder[0]+(-1 if i==0 else 1)*g['hip_twist'],shoulder[1]);arms.append(chain(f,'arm',a,angle, min(f.max_elbow_deg,12+max(0,-angle)*.45)))
    return dict(root=root,hip=(root,-h),legs=legs,arms=arms,shoulder=shoulder,lean=lean,phase=theta,flight=not any(a['contact'] for a in feet))
