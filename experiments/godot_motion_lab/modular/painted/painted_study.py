"""Independent illustrated asset-sheet assembly. Experimental side-view rig."""
import math,json,subprocess,argparse
from body_fit import load_profile, point, validate_profile
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont
import sys
if not (Path(__file__).parent / "motion.py").exists():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import motion
CELLS={'head':(15,0,340,360),'torso':(415,10,685,360),'sleeve':(792,10,1010,355),'forearm':(1178,10,1355,355),'relaxed':(75,400,283,715),'fist':(445,425,649,675),'thigh':(794,390,1002,725),'shin':(1170,390,1336,735),'foot':(17,790,346,1042),'front':(383,743,723,1070),'rear':(741,748,1061,1070)}
W,H,S,FLOOR=960,640,245,570
PROFILE=load_profile(Path(__file__).with_name('body_fit.json'))

def prep(sheet,d):
 im=np.asarray(Image.open(sheet).convert('RGB'));assert im.shape[:2]==(1086,1448)
 for k,(x,y,X,Y) in CELLS.items():
  rgb=im[y:Y,x:X];m=(rgb.min(2)>218).astype('uint8');n,l,_,_=cv2.connectedComponentsWithStats(m,8);outside=np.unique(np.r_[l[0],l[-1],l[:,0],l[:,-1]]);alpha=np.where(np.isin(l,outside[outside!=0]),0,255).astype('uint8');n,l,st,_=cv2.connectedComponentsWithStats((alpha>0).astype('uint8'),8);alpha[l!=1+np.argmax(st[1:,4])]=0;Image.fromarray(np.dstack((rgb,alpha))).save(d/(k+'.png'))
 a=np.array(Image.open(d/'front.png'));a[:40,:,3]=0
 for name,side in [('panel_back',0),('panel_front',1)]:
  b=a.copy();b[:,158:,3]=0 if side==0 else b[:,158:,3];b[:,:158,3]=0 if side else b[:,:158,3];Image.fromarray(b).save(d/(name+'.png'))
 a=np.array(Image.open(d/'rear.png'));a[:35,:,3]=0;Image.fromarray(a).save(d/'rear.png')
 # Remove redundant cuff from forearm; retain underlap at the elbow.
 a=np.array(Image.open(d/'forearm.png'));a[:68,:,3]=0;Image.fromarray(a).save(d/'forearm.png')
 # Round the hidden knee overlap and feather only the interior cut end.
 for k in ('thigh','shin'):
  a=np.array(Image.open(d/(k+'.png')));h,w=a.shape[:2];yy,xx=np.indices((h,w));
  if k=='thigh':
   mask=np.clip((1-((xx-83)/65)**2-((yy-252)/75)**2)*8,0,1);mask[yy<252]=1
  else:
   mask=np.clip((1-((xx-65)/66)**2-((yy-68)/70)**2)*8,0,1);mask[yy>68]=1
  a[:,:,3]=(a[:,:,3]*mask).astype('uint8');Image.fromarray(a).save(d/(k+'.png'))
def mat(p,a,ang,sx,sy):
 c,s=math.cos(ang),math.sin(ang);u,v,w,z=c*sx,-s*sy,s*sx,c*sy;return [u,v,p[0]-u*a[0]-v*a[1],w,z,p[1]-w*a[0]-z*a[1]]
def seg(a,b,sa,sb,width=1):
 d=math.dist(a,b)/math.dist(sa,sb);ang=math.atan2(b[1]-a[1],b[0]-a[0])-math.atan2(sb[1]-sa[1],sb[0]-sa[0]);return mat(a,sa,ang,d*width,d)
def frame(g,t):
 p=motion.gait_pose(g,t);q=lambda v:(480+S*(v[0]-p['root']),FLOOR+S*v[1]);hip,waist,chest,neck,head=map(q,p['body']['points']);lean=math.radians(p['body']['lean']);pitch=math.radians(p['body']['head_pitch']);ls=[]
 fit=PROFILE['fit'];torso=mat((hip[0],hip[1]+4),fit['torso_waist_px'],lean,*fit['torso_scale']);shoulder=point(torso,fit['shoulder_px']);neck_socket=point(torso,fit['neck_px']);
 def add(name,asset,m,far=False):ls.append(dict(name=name,asset=asset,m=m,far=far))
 def leg(i):
  a,k,b=map(q,p['legs'][i]['points']);far=i==0
  add('foot'+str(i),'foot',mat(b,(68,154),math.radians(p['legs'][i]['pitch']),.22,.22),far);add('shin'+str(i),'shin',seg(k,b,(68,52),(61,310),fit['shin_width']),far);add('thigh'+str(i),'thigh',seg(a,k,(85,36),(82,281),fit['thigh_width']),far)
 def arm(i):
  old,k,b=map(q,p['arms'][i]['points']);far=i==0
  # Anchor the upper arm to the illustrated armhole rather than the generic chest point.
  # Keep elbow/wrist chain lengths unchanged when relocating the shoulder.
  a=(shoulder[0]+old[0]-chest[0],shoulder[1]+old[1]-chest[1]);dx,dy=a[0]-old[0],a[1]-old[1];k=(k[0]+dx,k[1]+dy);b=(b[0]+dx,b[1]+dy)
  hand='fist' if g.name=='Run' else 'relaxed';pa=(65,29) if hand=='fist' else (88,35);theta=math.atan2(b[1]-k[1],b[0]-k[0])-math.pi/2
  add('hand'+str(i),hand,mat(b,pa,theta,*fit['hand_scale']),far);add('forearm'+str(i),'forearm',seg(k,b,(79,85),(67,302),fit['forearm_width']),far);add('sleeve'+str(i),'sleeve',seg(a,k,fit['sleeve_shoulder_px'],(85,294),fit['sleeve_width']),far)
 def panel(i,asset,anchor):
  a,k,_=map(q,p['legs'][i]['points']);phase=2*math.pi*t*g.speed/g.stride;tilt=math.atan2(-(k[0]-a[0]),k[1]-a[1])*.96+.035*math.sin(phase-.7+i*math.pi);tilt=max(-1.18,min(1.18,tilt));add(asset,asset,mat((a[0]+(-4 if i==0 else 4),hip[1]-9),anchor,tilt,*fit['panel_scale']),i==0)
 arm(0);add('rear','rear',mat((hip[0],hip[1]-13),(155,44),lean*.24,*fit['panel_scale']),True);leg(0);panel(0,'panel_back',(86,43));leg(1);panel(1,'panel_front',(241,43));add('torso','torso',torso);add('head','head',mat((neck_socket[0]+1,neck_socket[1]+7),(164,310),pitch,.38,.38));arm(1);return ls

def render(ls,assets):
 bg=np.empty((H,W,3),np.uint8);bg[:]=[244,235,216];bg[FLOOR:]=[221,206,175];cv2.line(bg,(0,FLOOR),(W,FLOOR),(174,150,115),2);cv2.ellipse(bg,(480,FLOOR+3),(58,7),0,0,360,(185,168,136),-1)
 for l in ls:
  a=assets[l['asset']];m=np.array(l['m']).reshape(2,3);h,w=a.shape[:2];corn=np.array([[0,0],[w,0],[0,h],[w,h]])@m[:,:2].T+m[:,2];x,y=np.maximum(0,np.floor(corn.min(0)).astype(int)-2);X,Y=np.minimum([W,H],np.ceil(corn.max(0)).astype(int)+2)
  if X<=x or Y<=y:continue
  m[:,2]-=[x,y];b=cv2.warpAffine(a,m,(X-x,Y-y),flags=cv2.INTER_LINEAR);b[:,:,:3]*=.78 if l['far'] else 1;bg[y:Y,x:X]=np.clip(b[:,:,:3]*255+bg[y:Y,x:X]*(1-b[:,:,3:]),0,255).astype('uint8')
 return bg

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--sheet',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();o=a.out;d=o/'mobile/assets';d.mkdir(parents=True,exist_ok=True);(o/'preview').mkdir(exist_ok=True);prep(a.sheet,d);assets={}
 for f in d.glob('*.png'):
  z=np.array(Image.open(f).convert('RGBA')).astype('float32')/255;z[:,:,:3]*=z[:,:,3:];assets[f.stem]=z
 poses=[];font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20);big=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',26)
 proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(o/'preview/painted_motion.mp4')],stdin=subprocess.PIPE)
 for j,g in enumerate(motion.GAITS):
  for i in range(45):
   ls=frame(g,i/30);poses.append(dict(gait=g.name,layers=ls));im=Image.fromarray(render(ls,assets));draw=ImageDraw.Draw(im);draw.text((24,20),'Grace Studio — anatomical fit study',font=big,fill='#4c3527');draw.text((24,55),g.name+' | calibrated shoulder and knee-length tunic',font=font,fill='#6b5140');draw.text((24,605),'Adult average-build pilot · experimental artwork',font=font,fill='#6b5140');proc.stdin.write(im.tobytes())
   if i==22:im.save(o/'preview'/f'pose_{j}.png')
 proc.stdin.close();assert proc.wait()==0;(o/'mobile/poses.json').write_text(json.dumps(dict(fps=30,width=W,height=H,frames=poses),separators=(',',':')));print('frames:',len(poses),'assets:',len(assets))
if __name__=='__main__':main()
