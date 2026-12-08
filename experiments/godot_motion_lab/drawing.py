"""Independent vector motion studies; not production rigs. Python + CairoSVG + FFmpeg."""
import math, subprocess, io, pathlib
import cairosvg
from PIL import Image
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parent
W,H=960,540; FPS=30
INK='#52382d'; SKIN='#e9ae78'; SHADE='#c78458'; LIGHT='#f6c895'; CLOTH='#b66849'; DARK='#824432'; LINEN='#e9d5ae'; BLUE='#526b83'
def smooth(x):
 x=max(0,min(1,x)); return x*x*(3-2*x)
def lerp(a,b,u):return a+(b-a)*u
def P(p):return f'{p[0]:.2f} {p[1]:.2f}'
def path(d,fill='none',stroke=INK,w=2.5,extra=''):return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round" {extra}/>'
def circle(x,y,r,fill,stroke='none',w=2):return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"/>'
def ellipse(x,y,rx,ry,fill,extra=''):return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{fill}" {extra}/>'
def txt(x,y,t,size=18,fill='#50463e',weight='normal',anchor='start'):return f'<text x="{x}" y="{y}" font-family="DejaVu Sans,sans-serif" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{t}</text>'
def group(s,transform):return f'<g transform="{transform}">{s}</g>'
def bg(title,sub):
 return '<rect width="960" height="540" fill="#f7f1e5"/><rect x="20" y="20" width="920" height="500" rx="19" fill="#fffaf0" stroke="#d7c7aa"/>'+txt(44,58,title,26,'#503b2e','bold')+txt(44,84,sub,14,'#7d6e5e')
def svg(s):return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{s}</svg>'
def limb(a,b,w1,w2,color,shade):
 a=np.array(a);b=np.array(b);v=b-a;n=np.array([-v[1],v[0]])/max(np.linalg.norm(v),.01);u=v/max(np.linalg.norm(v),.01)
 A=a+n*w1;B=b+n*w2;C=b-n*w2;D=a-n*w1
 d=f'M {P(A)} Q {P((A+B)/2+n*2)} {P(B)} Q {P(b+u*w2)} {P(C)} L {P(D)} Q {P(a-u*w1)} {P(A)} Z'
 return path(d,color)+path(f'M {P(a+n*w1*.63)} Q {P((a+b)/2+n*w1*.60)} {P(b+n*w2*.62)}','none',shade,max(2,w2*.42))
def head(view=2):
 # each view uses distinct silhouette, hair contour, nose, eye positions
 if view<0:return group(head(-view),'scale(-1 1)')
 if view==0:
  s=path('M -41 -33 Q -48 -77 0 -84 Q 47 -81 44 -35 L 36 6 Q 27 36 0 40 Q -28 36 -37 6 Z','#523a2a')
  s+=path('M -31 -40 Q -25 -59 0 -60 Q 26 -59 31 -40 L 32 -2 Q 27 26 0 29 Q -28 26 -32 -2 Z',SKIN)
  s+=path('M -32 -45 Q -24 -72 0 -66 Q 21 -75 34 -44 Q 12 -52 0 -43 Q -15 -54 -32 -45 Z','#63432c')
  for x in [-15,15]:s+=ellipse(x,-19,9,6,'#fff7e6')+ellipse(x,-19,3.6,5,'#46342b')+path(f'M {x-8} -30 Q {x} -34 {x+8} -29','none',INK,3)
  s+=path('M 0 -16 L -3 -4 Q 1 -1 5 -4 M -9 12 Q 0 16 10 11','none',INK,2)
 elif view==1:
  s=path('M -44 -32 Q -51 -77 -4 -84 Q 44 -86 43 -40 L 37 7 Q 21 36 -12 38 Q -43 32 -44 -5 Z','#523a2a')
  s+=path('M -30 -43 Q -20 -62 6 -59 Q 33 -54 34 -29 L 40 -12 L 32 -5 Q 31 19 12 28 Q -11 31 -27 11 L -31 -14 Z',SKIN)
  s+=path('M -35 -43 Q -23 -72 6 -66 Q 32 -69 38 -42 Q 15 -51 6 -45 Q -12 -55 -35 -43 Z','#63432c')
  s+=ellipse(-8,-20,10,6,'#fff7e6')+ellipse(-4,-20,4,5,'#46342b')+ellipse(23,-20,6,5,'#fff7e6')+ellipse(25,-20,3,4,'#46342b')+path('M -18 -31 Q -8 -36 1 -30 M 18 -31 Q 23 -34 29 -29 M 18 -12 L 27 -5 M 8 11 Q 18 15 25 9','none',INK,2.5)
 else:
  s=path('M -43 -35 Q -49 -79 -6 -84 Q 35 -84 41 -48 L 30 5 Q 7 38 -25 34 Q -44 20 -43 -35 Z','#523a2a')
  s+=path('M -22 -48 Q 8 -65 28 -48 Q 33 -38 34 -23 L 45 -9 Q 48 -4 36 0 L 33 11 Q 28 30 5 30 L -18 13 Z',SKIN)
  s+=path('M -32 -44 Q -31 -74 0 -72 Q 28 -73 35 -48 Q 13 -55 -4 -44 L -17 -5 L -28 -7 Z','#63432c')
  s+=ellipse(17,-22,8,6,'#fff7e6')+ellipse(20,-22,3.4,5,'#46342b')+path('M 9 -32 Q 18 -36 26 -30 M 25 9 Q 32 12 35 7','none',INK,2.5)+ellipse(-16,-6,8,10,'#d89160')
 s+=path('M -28 -66 Q -15 -76 3 -76','none','#a3744c',4)
 return s

def sandal(a,pitch,far=False):
 x,y=a; fill='#c78d61' if far else SKIN
 s=path('M -12 -13 Q 3 -15 11 -4 Q 20 2 35 3 Q 43 4 43 13 L -16 13 Q -20 9 -16 1 Z',fill)+path('M -16 13 L 43 13 L 43 18 Q 12 21 -16 18 Z','#6f4a35')+path('M -9 -8 Q -4 -10 2 -7 L 7 12 L -1 12 Z','#8b5f3b')+path('M 18 1 Q 26 0 31 4 L 29 12 L 20 12 Z','#8b5f3b')
 return group(s,f'translate({x} {y}) rotate({pitch})')

