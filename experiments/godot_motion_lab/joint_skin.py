"""Small constrained, two-bone weighted strip. No production artwork or full hand collision solver."""
import math,json,argparse,pathlib
from motion import smooth
L=110.0
# Generous blending radius to avoid inner-elbow folds. Width tapers at the wrist.
XS=(0,30,60,75,90,100,110,120,130,145,160,190,220)
VERTICES=[(x,-(17-7*x/220)) for x in XS]+[(x,17-7*x/220) for x in reversed(XS)]
N=len(XS); WEIGHTS=[smooth((x-(L-40))/80) for x,y in VERTICES]
TRIANGLES=[]
for i in range(N-1):
    a,b=i,i+1; c,d=2*N-2-i,2*N-1-i
    TRIANGLES.extend(((a,b,c),(a,c,d)))
def pose(angle):
    if not math.isfinite(angle) or not 0<=angle<=90: raise ValueError('elbow angle must be in 0..90 degrees')
    r=math.radians(-angle); c,s=math.cos(r),math.sin(r)
    out=[]
    for (x,y),w in zip(VERTICES,WEIGHTS):
        rx=L+c*(x-L)-s*y;ry=s*(x-L)+c*y
        out.append(((1-w)*x+w*rx,(1-w)*y+w*ry))
    return out

def signed_area(a,b,c):return ((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2

def check():
    min_ratio=1.0
    rest=[signed_area(*(VERTICES[i] for i in tri)) for tri in TRIANGLES]
    for a in range(91):
        pts=pose(a)
        for t,area in zip(TRIANGLES,rest):
            ratio=signed_area(*(pts[i] for i in t))/area
            min_ratio=min(min_ratio,ratio)
            assert ratio>0, (a,t,ratio)
    assert all(0<=w<=1 for w in WEIGHTS)
    return {'tested_angles':91,'min_triangle_area_ratio':min_ratio,'note':'No inverted triangles in this limited untextured elbow strip; not a general skin or collision guarantee.'}

def data():return {'vertices':VERTICES,'triangles':TRIANGLES,'fore_weights':WEIGHTS,'upper_length':L,'max_bend':90,'qc':check()}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',default='godot/joint_skin.json');a=p.parse_args();d=data();pathlib.Path(a.out).write_text(json.dumps(d));print(json.dumps(d['qc'],indent=2))
