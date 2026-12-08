from motion import *
from drawing import *
import io, subprocess
ROOT=pathlib.Path(__file__).parent

def connected_limb(points,widths,co,sh):
 a,k,b=[np.array(p,dtype=float) for p in points]
 u=(k-a)/np.linalg.norm(k-a); v=(b-k)/np.linalg.norm(b-k)
 n=lambda z:np.array([-z[1],z[0]])
 n1,n2=n(u),n(v); w1,w2,w3=widths
 A=a+n1*w1; B=k+n1*w2; C=k+n2*w2; D=b+n2*w3
 E=b-n2*w3; F=k-n2*w2; G=k-n1*w2; H=a-n1*w1
 return path(f'M {P(A)} L {P(B)} Q {P(k+(n1+n2)*w2*.64)} {P(C)} L {P(D)} Q {P(b+v*w3)} {P(E)} L {P(F)} Q {P(k-(n1+n2)*w2*.64)} {P(G)} L {P(H)} Q {P(a-u*w1)} {P(A)} Z',co)+path(f'M {P(a+n1*w1*.42)} L {P(a*.15+k*.85+n1*w2*.42)} M {P(k*.85+b*.15+n2*w2*.42)} L {P(b+n2*w3*.42)}','none',sh,2.4)

def gait_frame(g,t,overlay=False):
 p=gait_pose(g,t);scale=190;ground=470;root=p['root'];center=465
 def pos(a):return (center+(a[0]-root)*scale,ground+a[1]*scale)
 s=bg(g.name+'  /  '+str(g.speed)+' m/s','Extended stance • heel-to-toe support • full-body phase')
 s+=path('M 58 470 H 902','none','#ac9d81',2)
 for n in range(math.floor(root-2),math.ceil(root+2)+1):
  x=center+(n-root)*scale
  if 58<x<902:s+=path(f'M {x} 470 v8','none','#b29f7c',2)+txt(x,490,str(n)+' m',11,anchor='middle')
 body=p['body']; hp,wa,ch,ne,he=map(pos,body['points']); x,y=hp
 s+=ellipse(x,ground+2,43,5,'#d9ccb3')
 for l in p['legs']:
  a,k,b=map(pos,l['points']);co='#c4895d' if l['far'] else SKIN;sh='#a46c49' if l['far'] else SHADE
  s+=connected_limb((a,k,b),(13,9,6),co,sh)
  heel, toe, sole = stance.HEEL*scale,stance.TOE*scale,stance.H*scale
  shoe=path(f'M {heel} {sole} Q {heel-2} 2 -7 -6 Q 4 -10 10 1 Q {toe} 1 {toe} {sole}Z',co)+path(f'M {heel} {sole-4} H {toe} V {sole} H {heel}Z','#6f4a35')+path('M -7 -4 L 0 -6 L 6 9 L -2 10Z','#8b5f3b')+path(f'M 12 1 L 19 1 L 22 {sole-4} H 14Z','#8b5f3b')
  s+=group(shoe,f'translate({b[0]} {b[1]}) rotate({l["pitch"]})')
  if l['contact']:
   xcontact=pos((l['anchor']+l['pivot'],0))[0];s+=circle(xcontact,477,3,'#487d63')
 a,e,w=map(pos,p['arms'][0]['points']);s+=connected_limb((a,e,w),(13,9,7),'#be835b','#996141')+circle(*w,8,'#be835b',INK)
 wx,wy=wa;cx,cy=ch;nx,ny=ne
 sway=body['hem_sway']; roll=body['pelvis_roll']
 s+=path(f'M {cx-26} {cy+3} Q {cx} {cy-17} {cx+25} {cy+3} Q {wx+25} {wy-3} {wx+23} {wy+6} L {x+24} {y-9} L {x+31+sway} {y+42+roll*.4} Q {x+sway} {y+53} {x-32+sway} {y+42-roll*.4} L {x-25} {y-9} Q {wx-29} {wy} {cx-26} {cy+3}Z',LINEN)
 s+=path(f'M {cx-26} {cy+3} Q {cx-7} {cy-16} {cx+5} {cy+1} Q {wx+2} {wy-2} {x+1} {y-14} L {x-29} {y-9} Q {wx-28} {wy} {cx-26} {cy+3}Z',CLOTH)
 s+=group(path('M -27 -17 Q 0 -12 25 -18 L 27 -8 Q 0 -2 -28 -8Z','#815b3e'),f'translate({x} {y}) rotate({roll})')
 a,e,w=map(pos,p['arms'][1]['points']);s+=connected_limb((a,e,w),(15,10,7),SKIN,SHADE)+limb(a,tuple(np.array(a)*.35+np.array(e)*.65),16,12,LINEN,'#c2a67d')+circle(*w,8,SKIN,INK)
 s+=limb(ch,ne,9,8,SKIN,SHADE)
 s+=group(head(2),f'translate({nx} {ny}) rotate({body["head_pitch"]}) translate(0 -23) scale(.76)')
 s+=group(path('M -21 -25 Q -31 -16 -26 -2 Q -22 4 -18 9 Q -24 -5 -15 -18Z','#63432c'),f'translate({nx-8} {ny-16}) rotate({body["head_pitch"]+body["hair_sway"]})')
 if overlay:
  s+=path('M '+' L '.join(P(q) for q in (hp,wa,ch,ne,he)),'none','#458569',2.5)
  for q in (hp,wa,ch,ne,he):s+=circle(*q,4,'#458569','#fff',1)
 s+=txt(62,139,'Support',15,'#776858','bold')+txt(62,166,'Flight (run only)' if p['flight'] else ('Double support' if all(l['contact'] for l in p['legs']) else 'Single support'),17,'#426d55')
 s+=txt(62,190,f'Stride: {g.stride:.2f} m',15)+txt(62,214,f'Cadence: {120*g.speed/g.stride:.0f} steps/min',15)
 s+=txt(650,139,'Body motion',15,'#776858','bold')+txt(650,166,f'Torso lean {body["lean"]:.1f}°',14)+txt(650,190,f'Head pitch {body["head_pitch"]:.1f}°',14)+txt(650,214,'Green = planted foot',14,'#426d55')
 return svg(s)

def hand_frame2(t):
 p=hand_at(t);u=p['curl']
 s=bg('Connected finger articulation','Continuous curl • anchored knuckles • same-direction flexion • no detached digits')
 def handdraw(h):
  s=path('M -10 -23 Q 12 -34 43 -35 Q 62 -35 66 -25 L 68 30 Q 41 38 12 27 L -10 22 Z',SKIN)
  for f in reversed(h['fingers']):
   ps=f['points'];start=(ps[0][0]-7,ps[0][1]);d='M '+P(start)+' '+' '.join('L '+P(x) for x in ps)
   s+=path(d,'none',INK,15)+path(d,'none',LIGHT,11.5)
  s+=path('M -10 -23 Q 12 -34 43 -35 Q 57 -35 63 -28 L 63 29 Q 41 38 12 27 L -10 22 Z',SKIN,'none',0)
  thumb=h['thumb'];d='M '+' L '.join(P(x) for x in thumb);s+=path(d,'none',INK,19)+path(d,'none',SKIN,15)+path('M 6 -11 Q 28 -18 43 -8 M 12 14 Q 28 24 45 16','none',SHADE,1.5)
  return s
 s+=group(handdraw(p),'translate(143 245) scale(3.0)')
 s+=txt(75,132,'Continuous hand pose',19,'#503b2e','bold')+txt(660,132,'Joint chain (side view)',19,'#503b2e','bold')
 f=p['fingers'][1];pts=[(x*2.4+669,z*2.4+220) for x,z in f['local']];s+=path('M '+' L '.join(P(x) for x in pts),'none',INK,22)+path('M '+' L '.join(P(x) for x in pts),'none',LIGHT,18)
 for a in pts[:-1]:s+=circle(*a,4,'#5d8265','#fff',1)
 s+=txt(665,365,f'Flexion: {u*100:.0f}%',18,'#426d55','bold')
 for i,a in enumerate(f['angles']):s+=txt(665,395+i*25,f'Joint {i+1}: {a:.0f}°',14)
 s+=txt(44,500,'Diagnostic only — handle collision, thumb opposition and artist-approved grip poses remain to be calibrated.',13,'#887c6c')
 return svg(s)

def render2(name,fn,n):
 p=ROOT/(name+'.mp4');cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','960x540','-r','30','-i','-','-an','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(p)];proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
 for i in range(n):proc.stdin.write(Image.open(io.BytesIO(cairosvg.svg2png(bytestring=fn(i/30).encode()))).convert('RGB').tobytes())
 proc.stdin.close();assert proc.wait()==0;print(p,flush=True)
if __name__=='__main__':
 for i,g in enumerate(GAITS):render2('gait_'+str(i),lambda t:gait_frame(g,t),120)
 for name,fn,t in [('walk_still',lambda t:gait_frame(GAITS[1],t,True),.3),('run_still',lambda t:gait_frame(GAITS[3],t,True),.25)]:cairosvg.svg2png(bytestring=fn(t).encode(),write_to=str(ROOT/(name+'.png')))
