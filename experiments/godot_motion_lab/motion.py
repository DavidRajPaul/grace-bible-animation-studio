"""Deterministic motion laboratory. Metres for gait; local pixel units for hand.
Godot playback consumes the exact same sampled joint paths as the SVG diagnostic.
Not production artwork or a full contact physics solver.
"""
import math, json, argparse, pathlib
from dataclasses import dataclass, asdict
PI=math.pi
FPS=30
@dataclass(frozen=True)
class Gait:
    name:str; speed:float; stride:float; duty:float; lift:float; hip:float; bob:float; swing:float
GAITS=(Gait('Slow walk',.65,.78,.69,.055,.825,.012,16),Gait('Normal walk',1.20,1.20,.63,.085,.81,.018,25),Gait('Brisk walk',1.65,1.36,.56,.115,.785,.022,36),Gait('Run',2.8,1.80,.39,.25,.76,.065,58))
L1,L2=.46,.45

def smooth(u):
    u=max(0,min(1,u));return u*u*u*(10+u*(-15+6*u))
def add(a,b):return (a[0]+b[0],a[1]+b[1])
def vec(l,deg):return (l*math.cos(math.radians(deg)),l*math.sin(math.radians(deg)))
def ik(a,b,l1,l2,bend=1):
    dx,dy=b[0]-a[0],b[1]-a[1]; d=math.hypot(dx,dy)
    if not abs(l1-l2)+1e-8<d<l1+l2-1e-8: raise ValueError(f'unreachable {d:.4f}')
    ux,uy=dx/d,dy/d; x=(l1*l1-l2*l2+d*d)/(2*d); h=math.sqrt(max(0,l1*l1-x*x))
    return (a,(a[0]+ux*x+bend*uy*h,a[1]+uy*x-bend*ux*h),b)
def foot(g,t,offset):
    period=g.stride/g.speed; phase=t/period+offset; n=math.floor(phase); u=phase-n
    anchor=(n-offset)*g.stride+g.stride*g.duty/2
    if u<g.duty: return anchor,0.,True,0.
    v=(u-g.duty)/(1-g.duty)
    return anchor+g.stride*smooth(v),g.lift*math.sin(PI*v)**1.5,False,math.sin(2*PI*v)*11

def gait_pose(g,t):
    root=g.speed*t; phase=t*g.speed/g.stride; theta=2*PI*phase
    running=g.name=='Run'
    # One stride phase drives the complete body, with delayed secondary channels.
    hip_h=g.hip-g.bob*math.cos(2*theta-(1.2 if running else .55))
    hip=(root,-hip_h)
    pelvis_roll=(5.5 if running else 3.5)*math.cos(theta)
    lean=(13 if running else 3+g.speed*2)+(5 if running else 2.2)*math.sin(2*theta-.4)
    spine_flex=(5 if running else 2.5)*math.sin(2*theta-1.1)
    waist=add(hip,vec(.18,-90+lean*.62))
    chest=add(waist,vec(.25,-90+lean+spine_flex))
    neck=add(chest,vec(.095,-90+lean*.45))
    # Head partially counteracts torso pitch; it is attached at the neck.
    head_pitch=(3 if running else 1.2)+ (3.8 if running else 1.5)*math.sin(2*theta-1.8)-spine_flex*.35
    head_center=add(neck,vec(.105,-90+head_pitch))
    hip_twist=(.032 if running else .021)*math.cos(theta)
    shoulder_twist=-(.036 if running else .022)*math.cos(theta-.2)
    # These are projected fore/aft offsets in a side view, not 3D axial rotation.
    legs=[]; arms=[]
    for j,offset in enumerate((.5,0.)):
        sign=1 if j else -1
        x,lift,contact,pitch=foot(g,t,offset)
        ankle=(x,-.07-lift); h=add(hip,(sign*hip_twist,sign*.009*math.sin(theta)))
        chain=ik(h,ankle,L1,L2)
        legs.append({'points':chain,'contact':contact,'pitch':pitch,'far':j==0})
        shoulder=add(chest,(sign*shoulder_twist,sign*.008*math.sin(theta-.2)))
        swing=g.swing*math.cos(2*PI*(phase+offset)-.16); upper=90+swing+lean*.4
        elbow=add(shoulder,vec(.255,upper)); fore=upper-(65 if running else 12)-max(0,-swing)*.30
        wrist=add(elbow,vec(.23,fore));arms.append({'points':(shoulder,elbow,wrist),'far':j==0})
    return {'root':root,'hip':hip,'body':{'points':(hip,waist,chest,neck,head_center),'pelvis_roll':pelvis_roll,'lean':lean,'spine_flex':spine_flex,'head_pitch':head_pitch,'hip_twist':hip_twist,'shoulder_twist':shoulder_twist,'hem_sway':(7 if running else 3)*math.sin(theta-.7),'hair_sway':(9 if running else 4)*math.sin(2*theta-1.6)},'legs':legs,'arms':arms,'flight':not any(l['contact'] for l in legs)}

def hand_pose(u):
    u=max(0,min(1,u));e=smooth(u)
    # Finger chain angles are local flexion in ONE direction (0..90 degrees).
    # Four fingers use staggered timing, fixed lengths; projection is oblique.
    fingers=[]
    for i,(lengths,lane) in enumerate(zip(((29,21,15),(32,23,16),(30,22,15),(24,18,13)),(-24,-8,8,24))):
        v=smooth(max(0,min(1,u*1.15-i*.05)))
        angles=(7*v,87*v,86*v); q=0.; p=(0.,0.); pts=[p]
        for l,a in zip(lengths,angles): q+=a;p=add(p,vec(l,q));pts.append(p)
        # Oblique projection shows depth as a downward offset, rather than disconnected fingers.
        projected=[(x+64,lane+z*.72) for x,z in pts]
        fingers.append({'points':projected,'local':pts,'angles':angles,'lengths':lengths})
    # Thumb opposes from a separate anchored root. Continuous chain, no flipping.
    p=(28.,-25.);q=-40+55*e; a=add(p,vec(24,q));b=add(a,vec(20,q+65*e));
    return {'fingers':fingers,'thumb':(p,a,b),'curl':u}

def hand_at(t):
    return hand_pose(smooth(t/1.5) if t<1.5 else 1 if t<3 else 1-smooth((t-3)/1.5))

def samples():
    return {'fps':FPS,'gaits':[{'profile':asdict(g),'frames':[gait_pose(g,i/FPS) for i in range(120)]} for g in GAITS], 'hand':[hand_at(i/FPS) for i in range(135)]}

def self_test():
    checks={};
    for g in GAITS:
        flight=0;slip=0;last=[None,None]; n=600; leans=[]; heads=[]
        for i in range(n):
            p=gait_pose(g,i/120); flight+=p['flight']; body=p['body']; leans.append(body['lean']); heads.append(body['head_pitch'])
            for a,b,L in zip(body['points'],body['points'][1:],(.18,.25,.095,.105)): assert abs(math.dist(a,b)-L)<1e-8
            assert body['hip_twist']*body['shoulder_twist']<=.00006
            for arm in p['arms']:
                a,e,w=arm['points']; assert abs(math.dist(a,e)-.255)<1e-8 and abs(math.dist(e,w)-.23)<1e-8;
            for j,l in enumerate(p['legs']):
                a,k,b=l['points']; assert abs(math.dist(a,k)-L1)<1e-8 and abs(math.dist(k,b)-L2)<1e-8
                if l['contact']:
                    assert abs(b[1]+.07)<1e-9
                    if last[j] is not None: slip=max(slip,abs(b[0]-last[j]))
                    last[j]=b[0]
                else:last[j]=None
            if g.name!='Run': assert not p['flight']
        assert slip<1e-8 and (flight>0 if g.name=='Run' else flight==0)
        checks[g.name]={'stance_slip_m':slip,'flight_samples':flight,'sample_count':n,'speed_m_s':g.speed,'torso_pitch_range_deg':[min(leans),max(leans)],'head_pitch_range_deg':[min(heads),max(heads)]}
    for i in range(101):
        h=hand_pose(i/100)
        for f in h['fingers']:
            for a,b,l in zip(f['local'],f['local'][1:],f['lengths']):assert abs(math.dist(a,b)-l)<1e-8
            assert all(0<=a<=90 for a in f['angles'])
    checks['hand']={'fixed_segment_lengths':True,'flexion_0_to_90':True,'samples':101,'note':'No collision or artist validation implied.'}
    return checks
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',default='poses.json');p.add_argument('--test',action='store_true');a=p.parse_args();print(json.dumps(self_test(),indent=2));
    if not a.test:pathlib.Path(a.out).write_text(json.dumps(samples(),separators=(',',':')))
