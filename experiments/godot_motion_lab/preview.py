from motion import *
from drawing import *
import io, subprocess
ROOT=pathlib.Path(__file__).parent

def gait_frame(g,t):
 p=gait_pose(g,t);scale=217;ground=470;root=p['root'];center=465
 def pos(a):return (center+(a[0]-root)*scale,ground+a[1]*scale)
 s=bg(g.name+'  /  '+str(g.speed)+' m/s','Continuous root motion • fixed bone lengths • independent foot placement')
 s+=path('M 58 470 H 902','none','#ac9d81',2)
 for n in range(math.floor(root-2),math.ceil(root+2)+1):
  x=center+(n-root)*scale
  if 58<x<902:s+=path(f'M {x} 470 v8','none','#b29f7c',2)+txt(x,490,str(n)+' m',11,anchor='middle')
 x,y=pos(p['hip']);s+=ellipse(x,ground+2,43,5,'#d9ccb3')
 for l in p['legs']:
  a,k,b=map(pos,l['points']);co='#c4895d' if l['far'] else SKIN;sh='#a46c49' if l['far'] else SHADE
  s+=limb(a,k,15,10,co,sh)+limb(k,b,10,7,co,sh)+group(sandal((0,0),0,l['far']),f'translate({b[0]} {b[1]}) scale(.83)')
  if l['contact']:s+=path(f'M {b[0]-13} 477 h38','none','#487d63',3)
 a,e,w=map(pos,p['arms'][0]['points']);s+=limb(a,e,13,9,'#be835b','#996141')+limb(e,w,9,7,'#be835b','#996141')+circle(*w,8,'#be835b',INK)
 lean=12 if g.name=='Run' else 4
 s+=path(f'M {x-25+lean} {y-94} Q {x+4+lean} {y-106} {x+27+lean} {y-94} L {x+24} {y-17} L {x+31} {y+42} Q {x} {y+53} {x-32} {y+42} L {x-25} {y-20}Z',LINEN)
 s+=path(f'M {x-26+lean} {y-94} Q {x-7+lean} {y-105} {x+5+lean} {y-91} L {x+1} {y-20} L {x-29} {y-14}Z',CLOTH)+path(f'M {x-27} {y-22} Q {x} {y-16} {x+25} {y-23} L {x+27} {y-13} Q {x} {y-7} {x-28} {y-13}Z','#815b3e')
 a,e,w=map(pos,p['arms'][1]['points']);s+=limb(a,e,16,12,LINEN,'#c2a67d')+limb(e,w,10,7,SKIN,SHADE)+circle(*w,8,SKIN,INK)
 s+=path(f'M {x+lean-7} {y-111} h16 l4 17 h-24Z',SKIN)+group(head(2),f'translate({x+lean+3} {y-119}) scale(.78)')
 s+=txt(62,139,'Support',15,'#776858','bold')+txt(62,166,'Flight (run only)' if p['flight'] else ('Double support' if all(l['contact'] for l in p['legs']) else 'Single support'),17,'#426d55')
 s+=txt(62,190,f'Stride: {g.stride:.2f} m',15)+txt(62,214,f'Cadence: {120*g.speed/g.stride:.0f} steps/min',15)
 s+=txt(650,139,'Tracking camera',15,'#776858','bold')+txt(650,165,'Ground marks show travel',14)+txt(650,190,'Green = planted foot',14,'#426d55')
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
 render2('connected_fingers',hand_frame2,135)
 for i,g in enumerate(GAITS):render2('gait_'+str(i),lambda t:gait_frame(g,t),120)
 for name,fn,t in [('hand_still',hand_frame2,.8),('walk_still',lambda t:gait_frame(GAITS[1],t),.3)]:cairosvg.svg2png(bytestring=fn(t).encode(),write_to=str(ROOT/(name+'.png')))
