"""World-space staging, script-directed acting, environmental motion, and dialogue gating.
Default preview is ambience-only, never a release or replacement for natural recorded speech.
"""
import argparse, json, math, subprocess, sys, hashlib
from scene import validate_scene, validate_cues, mouth_at, local_path, require
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, resample_poly
R=Path(__file__).resolve().parents[1]; A=R/'assets'; P=R/'previews'
def options():
 ap=argparse.ArgumentParser();ap.add_argument('--mode',choices=['visual','scratch','release'],default='visual');ap.add_argument('--scene');ap.add_argument('--lines',default='episodes/lines.json');ap.add_argument('--frames-only',action='store_true');ap.add_argument('--output');return ap.parse_args()
args=None

def initialize(q):
 global SC,SPECS,LINES,FPS,W,H,SS,DUR,font,B,BH,BW,yy,xx,water,canopy,reeds,C
 P.mkdir(exist_ok=True)
 config=local_path(R,q.scene or ('episodes/acceptance_v2_recorded.json' if q.mode=='release' else 'episodes/acceptance_v2.json'))
 if not config.exists():raise ValueError('Recorded scene unavailable; generate and retime real speech first.')
 SC=json.loads(config.read_text());SPECS=json.loads((R/'rigs/characters.json').read_text());LINES={x['id']:x for x in json.loads(local_path(R,q.lines).read_text())};validate_scene(SC,LINES)
 # This renderer still uses pilot-specific environment and character artwork masks.
 require(SC['world']['background']=='assets/environments/river_detail.png' and set(SC['actors'])<=set(SPECS),'Unsupported environment/actor rig for current renderer')
 cv2.setNumThreads(1);FPS=SC['fps'];W,H=540,960;SS=2;DUR=SC['duration'];font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',24)
 B=np.array(Image.open(local_path(R,SC['world']['background'])).convert('RGB'));BH,BW=B.shape[:2];yy,xx=np.mgrid[:BH,:BW].astype(np.float32)
 require([BW,BH]==SC['world']['size'],'World dimensions do not match background')
 # Masks follow the visible shoreline; no distortion of the solid ground or distant hills.
 water=mask([(218,224),(262,216),(335,220),(405,219),(459,224),(475,240),(541,247),(595,259),(657,258),(778,270),(778,390),(602,390),(569,367),(491,355),(454,329),(422,315),(365,312),(339,298),(294,289),(269,271),(244,263),(222,244)],2)
 # Wind in the tree canopy and reed tips, tapering to stationary roots.
 canopy=mask([(0,0),(575,0),(560,28),(477,40),(403,48),(346,51),(303,66),(256,67),(227,45),(185,40),(117,54),(70,43),(0,51)],5)
 reeds=mask([(168,251),(191,237),(221,239),(242,249),(267,244),(292,253),(310,273),(315,316),(284,329),(239,323),(193,311)],3)*np.clip((330-yy)/83,0,1)
 # Water luminance only where actual blue-green water pixels are present.
 blue=(B[:,:,2].astype(float)>B[:,:,0].astype(float)*1.05)&(B[:,:,1]>B[:,:,0]);water*=cv2.GaussianBlur(blue.astype(np.float32),(0,0),1.2)
 C={}
 for n in SC['actors']:
  p=A/'characters'/n;C[n]={s:Image.open(p/(s+'.png')).convert('RGBA') for s in ['body','head','gesture_arm','full']+['mouth_'+x for x in 'ABCDEFGHX']}
 # Use the approved concerned expression sheet as the source of the woodcutter's expression artwork.
 ref=Image.open(A/'reference_sheet.png').convert('RGBA'); worried=C['woodcutter']['head'].copy() if 'woodcutter' in C else None
 for source,target in ([((1173,476,1226,505),(145,126,205,162)),((1160,430,1194,452),(127,62,166,88)),((1200,429,1226,448),(178,63,205,83))] if worried is not None else []):
  patch=ref.crop(source).resize((target[2]-target[0],target[3]-target[1]),Image.Resampling.LANCZOS);m=Image.new('L',patch.size);ImageDraw.Draw(m).rounded_rectangle((2,2,patch.width-3,patch.height-3),radius=7,fill=255);patch.putalpha(m.filter(ImageFilter.GaussianBlur(2)));worried.alpha_composite(patch,target[:2])
 if worried is not None:C['woodcutter']['concerned']=worried
def mask(poly,blur=3):
 a=np.zeros((BH,BW),np.uint8);cv2.fillPoly(a,[np.array(poly,np.int32)],255);return cv2.GaussianBlur(a,(0,0),blur).astype(np.float32)/255
# Every actor remains anchored to one foot point.
def smoothkeys(keys,t):
 if t<=keys[0][0]:return keys[0][1]
 for (a,x),(b,y) in zip(keys,keys[1:]):
  if a<=t<=b:
   u=(t-a)/(b-a);u=u*u*(3-2*u);return x+(y-x)*u
 return keys[-1][1]
def environment(t):
 dx=water*(2.8*np.sin(yy*.22+t*3.2)+1.0*np.sin(xx*.05-yy*.09+t*2.3))+canopy*(1.6*np.sin(xx*.026+t*1.4))+reeds*(3.2*np.sin(t*2.0+xx*.03))
 dy=water*(.55*np.sin(xx*.13+t*2.6))+canopy*.45*np.sin(t*1.6+xx*.05)
 im=cv2.remap(B,xx+dx.astype(np.float32),yy+dy.astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT101)
 light=water*(2.4*np.sin(xx*.17+yy*.48-t*3.7)+1.3*np.sin(xx*.04-yy*.75+t*4.5));im=np.uint8(np.clip(im.astype(np.float32)+light[:,:,None],0,255))
 return Image.fromarray(im).resize((BW*SS,BH*SS),Image.Resampling.BICUBIC).convert('RGBA')
def load_dialogue(mode):
 tracks=[]
 for q in SC['dialogue']:
  ident=q['id']; line=LINES[ident]; base=A/('audio_final' if mode=='release' else 'audio'); wav=base/(ident+'.wav'); cues=base/(ident+'.json')
  if not wav.is_file() or not cues.is_file():raise SystemExit(f'RELEASE BLOCKED: missing recorded speech or alignment: {ident}')
  data=json.loads(cues.read_text());sr,a=wavfile.read(wav);duration=len(a)/sr
  require(sr>0 and a.size>0 and np.isfinite(a).all() and np.max(np.abs(a.astype(np.float64)))>0,'Silent or invalid WAV: '+ident)
  clean=validate_cues(data,duration,release=mode=='release',wav=wav,transcript=line['text'])
  if q['start']+duration>SC['duration']+1e-6:raise ValueError('Dialogue exceeds scene length; retime the script.')
  tracks.append(dict(q,text=line['text'],duration=duration,cues=clean,wav=wav))
 for l,r in zip(tracks,tracks[1:]):
  if l['start']+l['duration']>r['start']:raise SystemExit('Dialogue overlap; retime the script.')
 return tracks

active=mouth_at

def sprite(n,t,vis):
 s=SPECS[n]; c=C[n]; a=SC['acting'][n]; head=(c['concerned'] if n=='woodcutter' else c['head']).copy();head.alpha_composite(c['mouth_'+vis]); d=ImageDraw.Draw(head)
 # A brief blink follows its own clock; a listener does not inherit the speaker's animation.
 phase=(t+(0.85 if n=='elisha' else 0.0))%4.37
 if phase>4.23:
  for x,y in s['eyes']:
   d.ellipse((x-9,y-11,x+9,y+11),fill=(226,151,86,255));d.arc((x-9,y-5,x+9,y+4),0,180,fill=(78,43,26,255),width=2)
 h=smoothkeys(a['head'],t);g=smoothkeys(a['arm'],t)
 # Pivot rotations with restrained angles; overlap kept beneath the head and shoulder.
 g=max(-12,min(12,g*.42)); out=c['body'].copy();out.alpha_composite(c['gesture_arm'].rotate(g,Image.Resampling.BICUBIC,center=tuple(s['arm_pivot'])));out.alpha_composite(head.rotate(h,Image.Resampling.BICUBIC,center=tuple(s['pivot'])))
 if SC['actors'][n]['flip']:out=ImageOps.mirror(out)
 sc=SC['actors'][n]['scale']*SS;out=out.resize((round(out.width*sc),round(out.height*sc)),Image.Resampling.LANCZOS);return out

def frame(t,tracks):
 im=environment(t)
 # Ground contact shadows, drawn below both actors and unaffected by speaker selection.
 sh=Image.new('RGBA',im.size);d=ImageDraw.Draw(sh)
 for n,a in SC['actors'].items():
  x,y=[v*SS for v in a['root']];d.ellipse((x-31*SS,y-4*SS,x+31*SS,y+5*SS),fill=(55,41,28,102))
 im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3*SS)))
 for n,a in sorted(SC['actors'].items(),key=lambda q:q[1]['depth']):
  sp=sprite(n,t,active(tracks,n,t)); x,y=[round(v*SS) for v in a['root']];ax,ay=a['foot_anchor']; sc=a['scale']*SS; im.alpha_composite(sp,(x-round(ax*sc),y-round(ay*sc)))
 shot=next((s for s in SC['shots'] if s['start']<=t<s['end']),SC['shots'][-1]);x,y,w,h=shot['camera']; im=im.crop(tuple(round(z*SS) for z in (x,y,x+w,y+h))).resize((W,H),Image.Resampling.LANCZOS)
 # Caption clock follows actual speech, not shot duration.
 for q in tracks:
  if q['start']<=t<q['start']+q['duration']:
   d=ImageDraw.Draw(im); words=q['text'].split(); rows=[];s=''
   for word in words:
    new=(s+' '+word).strip()
    if d.textlength(new,font=font)>W-60:rows.append(s);s=word
    else:s=new
   rows.append(s)
   for i,row in enumerate(rows):d.text((W/2,790+i*30),row,anchor='mt',font=font,fill='white',stroke_width=2,stroke_fill='#24251c')
 return im.convert('RGB')
def audio(tracks,mode):
 sr=48000; n=round(DUR*sr);t=np.arange(n)/sr;rng=np.random.default_rng(42)
 def noise(lo,hi):
  s=sosfilt(butter(3,[lo,hi],fs=sr,btype='bandpass',output='sos'),rng.normal(size=n));return s/(np.std(s)+1e-9)
 amb=.014*noise(240,2100)*(.76+.24*np.sin(t*1.07))+.006*noise(1000,4700)
 # Birds with smooth attack/release, and gentle water rustle.
 for start,f in [(0.7,2350),(3.9,2630),(7.5,2170),(10.0,2420)]:
  j=int(start*sr)
  if j>=n:continue
  u=np.arange(min(int(.23*sr),n-j))/sr;amb[j:j+len(u)]+=.015*np.sin(2*np.pi*(f*u+900*u*u))*np.sin(np.pi*u/.23)**2
 if mode=='release' or mode=='scratch':
  for q in tracks:
   s,a=wavfile.read(q['wav']);a=a.astype(np.float64);a=a.mean(axis=1) if a.ndim>1 else a; a=resample_poly(a,sr, s);a=a/(np.max(np.abs(a))+1e-9)*.48;j=round(q['start']*sr);a=a[:max(0,n-j)];amb[j:j+len(a)]=amb[j:j+len(a)]*.32+a
 fade=min(round(.5*sr),n//2);amb[:fade]*=np.linspace(0,1,fade);amb[-fade:]*=np.linspace(1,0,fade);p=P/f'v2_{mode}_mix.wav';wavfile.write(p,sr,(np.clip(amb,-1,1)*32767).astype(np.int16));return p

def main():
 args=options();initialize(args);tracks=load_dialogue(args.mode)
 for time in [DUR*.05,DUR*.21,DUR*.50,DUR*.76]:frame(time,tracks).save(P/f'v2_frame_{time:.3f}.png')
 if args.frames_only:return
 wav=audio(tracks,args.mode);out=local_path(R,args.output) if args.output else P/f'acceptance_v2_{args.mode}.mp4';require(out.suffix=='.mp4','Output must be MP4');out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix('.tmp.mp4');cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{W}x{H}','-framerate',str(FPS),'-i','-','-i',str(wav),'-c:v','libx264','-preset','veryfast','-crf','19','-threads','3','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',str(tmp)]
 p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
 try:
  for i in range(round(DUR*FPS)):p.stdin.write(frame(i/FPS,tracks).tobytes())
  p.stdin.close()
  if p.wait()!=0:raise RuntimeError('FFmpeg encode failed')
  subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(tmp),'-f','null','-'],check=True)
  tmp.replace(out);print(out)
 except BaseException:
  if p.poll() is None:p.kill();p.wait()
  tmp.unlink(missing_ok=True);raise
if __name__=='__main__':main()
