"""Experimental stance-extension and heel/toe gait. All coordinates metres, y down.
Foot anchors are fixed in world coordinates; pelvis solves against reach of both legs.
Not a biomechanical simulator or production rig."""
import math, json
from dataclasses import dataclass,asdict
from pathlib import Path
PI=math.pi
@dataclass(frozen=True)
class Gait:
 name:str; speed:float; stride:float; duty:float; lift:float; heel:float; toe:float
GAITS=(Gait('Slow walk',.65,.75,.68,.055,12,20),Gait('Normal walk',1.2,1.16,.62,.085,17,27),Gait('Brisk walk',1.65,1.28,.56,.11,20,32),Gait('Run',2.8,1.68,.39,.28,8,35))
L1,L2=.46,.45
HEEL,TOE,H=-.065,.145,.075

def sm(x):
 x=max(0.,min(1.,x));return x*x*(3-2*x)
def mix(a,b,t):return a+(b-a)*t
def rot(x,y,a):
 c,s=math.cos(a),math.sin(a);return c*x-s*y,s*x+c*y

def support(anchor,pitch,pivot):
 dx,dy=rot(-pivot,-H,pitch);return anchor+pivot+dx,dy

def foot(g,t,off):
 phase=t*g.speed/g.stride+off;n=math.floor(phase);u=phase-n
 a=(n-off)*g.stride+g.stride*g.duty/2
 heel=-math.radians(g.heel);toe=math.radians(g.toe)
 if u<g.duty:
  s=u/g.duty
  if s<.17: pitch=heel*(1-sm(s/.17));pivot=HEEL
  elif s>.65:pitch=toe*sm((s-.65)/.35);pivot=TOE
  else:pitch=0.;pivot=0.
  return {'ankle':support(a,pitch,pivot),'pitch':pitch,'contact':True,'anchor':a,'pivot':pivot,'stance':s}
 v=(u-g.duty)/(1-g.duty); x0,y0=support(a,toe,TOE); x1,y1=support(a+g.stride,heel,HEEL)
 # Rounded toe-off, early tuck and late extension. End poses match contact exactly.
 lift=g.lift*math.sin(PI*v)**1.45
 pitch=mix(toe,heel,sm(v));x=mix(x0,x1,sm(v));y=mix(y0,y1,sm(v))-lift
 # enforce no sole penetration even during swing; lift floor is angle dependent
 ymin=max(rot(HEEL,H,pitch)[1],rot(TOE,H,pitch)[1]);y=min(y,-ymin)
 return {'ankle':(x,y),'pitch':pitch,'contact':False,'anchor':None,'pivot':None,'stance':None}

def ik(a,b):
 dx,dy=b[0]-a[0],b[1]-a[1];d=math.hypot(dx,dy)
 if not abs(L1-L2)<d<L1+L2:raise ValueError(('unreachable',d))
 ux,uy=dx/d,dy/d;x=(L1*L1-L2*L2+d*d)/(2*d);h=math.sqrt(max(0,L1*L1-x*x))
 return a,(a[0]+ux*x+uy*h,a[1]+uy*x-ux*h),b

def flex(leg):
 a,k,b=leg;d=math.dist(a,b);return math.degrees(math.pi-math.acos(max(-1,min(1,(L1*L1+L2*L2-d*d)/(2*L1*L2)))))

def pose(g,t):
 root=g.speed*t;phase=t*g.speed/g.stride;theta=2*PI*phase;run=g.name=='Run'
 fs=[foot(g,t,.5),foot(g,t,0.)];twist=.009*math.cos(theta)
 hipsx=[root-twist,root+twist]
 # Maximum reachable height is derived from ALL ankle targets, with a small extension reserve.
 # Walking seeks near extension at mid-stance, not a fixed deep crouch.
 R=L1+L2-.007
 caps=[-f['ankle'][1]+math.sqrt(max(.0001,R*R-(f['ankle'][0]-hx)**2)) for f,hx in zip(fs,hipsx)]
 support_fs=[(f,hx) for f,hx in zip(fs,hipsx) if f['contact']]
 # contact load compression early in stance, release toward push-off
 load=max([math.sin(PI*min(1.,f['stance']/.5))**2 for f,hx in support_fs]+[0.])
 if run:
  # running retains a deeper load absorption but extends on push-off; flight height from cycle
  nominal=.96-.10*load
 else:nominal=.97-.014*load
 hiph=min(nominal,*caps)
 hip=(root,-hiph)
 legs=[]
 for hx,f in zip(hipsx,fs):
  p=ik((hx,-hiph),f['ankle']);legs.append(dict(f,points=p,knee_flex=flex(p)))
 lean=(13 if run else 3+g.speed*1.5)+(4 if run else 1.8)*math.sin(2*theta-.4)
 return {'root':root,'hip':hip,'legs':legs,'lean':lean,'head_pitch':(2 if run else .9)+2*math.sin(2*theta-1.5),'arm_swing':(32 if run else 13+g.speed*7)*math.cos(theta),'hem_sway':math.sin(theta-.65)*(1 if run else .45),'flight':not any(f['contact'] for f in fs)}

def verify():
 result={}
 for g in GAITS:
  stance=[];mid=[];allk=[];maxerr=0.;minsole=0.;flight=0;heights=[];slip=0.;prev=[None,None]
  for i in range(2400):
   p=pose(g,i/240);flight+=p['flight'];heights.append(-p['hip'][1]);
   for j,l in enumerate(p['legs']):
    a,k,b=l['points'];maxerr=max(maxerr,abs(math.dist(a,k)-L1),abs(math.dist(k,b)-L2));allk.append(l['knee_flex']);
    for x in (HEEL,TOE):minsole=max(minsole,b[1]+rot(x,H,l['pitch'])[1])
    if l['contact']:
     stance.append(l['knee_flex']);s=l['stance']
     if .35<s<.62:mid.append(l['knee_flex'])
     contact=(b[0]+rot(l['pivot'],H,l['pitch'])[0],b[1]+rot(l['pivot'],H,l['pitch'])[1]);expected=(l['anchor']+l['pivot'],0.)
     slip=max(slip,math.dist(contact,expected))
   assert (g.name=='Run' or not p['flight'])
  assert maxerr<1e-8 and slip<1e-8 and minsole<1e-8
  assert max(allk)<155
  assert sum(mid)/len(mid)<(45 if g.name=='Run' else 30), 'persistent crouch regression'
  assert (flight>0 if g.name=='Run' else flight==0)
  result[g.name]={'midstance_knee_mean_deg':round(sum(mid)/len(mid),2),'stance_knee_range_deg':[round(min(stance),2),round(max(stance),2)],'hip_range_m':[round(min(heights),3),round(max(heights),3)],'contact_error_m':slip,'max_bone_error_m':maxerr,'flight_samples':flight,'samples':2400}
 return result
if __name__=='__main__':print(json.dumps(verify(),indent=2))
