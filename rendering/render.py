from PIL import Image,ImageDraw,ImageFont,ImageOps
import numpy as np, math,json,subprocess,sys
from pathlib import Path
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
R=Path(__file__).resolve().parents[1]; A=R/'assets'; P=R/'previews'; FPS=30; W,H=540,960
spec=json.loads((R/'rigs/characters.json').read_text()); lines={x['id']:x for x in json.loads((R/'episodes/lines.json').read_text())}
fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'; font=lambda s:ImageFont.truetype(fontpath,s)
BG=Image.open(A/'environments/river_detail.png').convert('RGBA'); BG2=Image.open(A/'environments/riverbank.png').convert('RGBA'); AX=Image.open(A/'props/axe_head.png').convert('RGBA')
C={}
for n,v in spec.items():
 p=A/'characters'/n; C[n]={q:Image.open(p/(q+'.png')).convert('RGBA') for q in ['full','body','head','gesture_arm']+['mouth_'+x for x in 'ABCDEFGHX']}
for n in ['worker_blue','worker_green']:C[n]={'full':Image.open(A/'characters'/n/'full.png').convert('RGBA')}
cue={id:json.loads((A/'audio'/f'{id}.json').read_text())['mouthCues'] for id in lines}
def mouth(id,t):
 if id is None:return 'X'
 for q in cue[id]:
  if q['start']<=t<q['end']:return q['value']
 return 'X'
def ease(x):x=max(0,min(1,x));return x*x*(3-2*x)
def sprite(name,t,vis='X',gesture=0,flip=False,scale=1):
 v=spec[name];c=C[name];out=c['body'].copy();head=c['head'].copy();head.alpha_composite(c['mouth_'+vis]);d=ImageDraw.Draw(head)
 if (t+(.6 if name=='elisha' else 0))%4.2>4.04:
  for x,y in v['eyes']:
   d.ellipse((x-10,y-13,x+10,y+12),fill=(231,158,91,255));d.arc((x-10,y-5,x+10,y+5),0,180,fill=(87,43,27,255),width=3)
 hangle=1.2*math.sin(t*2)+(.6 if vis!='X' else 0)
 out.alpha_composite(c['gesture_arm'].rotate(gesture,resample=Image.Resampling.BICUBIC,center=tuple(v['arm_pivot'])));out.alpha_composite(head.rotate(hangle,resample=Image.Resampling.BICUBIC,center=tuple(v['pivot'])))
 if flip:out=ImageOps.mirror(out)
 return out.resize((round(out.width*scale),round(out.height*scale)),Image.Resampling.LANCZOS)
def place(img,sp,x,y):img.alpha_composite(sp,(round(x),round(y)))
def prepbg(b):return b.resize((int(b.width*H/b.height),H),Image.Resampling.LANCZOS)
bgs={'talk':prepbg(BG),'wide':prepbg(BG2),'river':prepbg(BG)}
def env(t,kind='wide'):
 b=bgs[kind];offset={'wide':.34,'talk':.36,'river':.77}[kind];x=int((b.width-W)*offset+4*math.sin(t*.45));return b.crop((x,0,x+W,H))
def text(img,txt,y,size=26,fill='white'):
 d=ImageDraw.Draw(img);f=font(size);arr=[];s=''
 for w in txt.split():
  if d.textlength((s+' '+w).strip(),font=f)>W-70:arr.append(s);s=w
  else:s=(s+' '+w).strip()
 if s:arr.append(s)
 for i,s in enumerate(arr):d.text((W/2,y+i*(size+9)),s,font=f,anchor='mt',fill=fill,stroke_width=3,stroke_fill='#1e2530')
def actor(img,name,t,x,y,sc,flip=False,line=None,local=0,gesture=0):place(img,sprite(name,t,mouth(line,local),gesture,flip,sc),x,y+2*math.sin(t*2.3))
accept=[{'id':'est','start':0,'end':1.25,'camera':'two'},{'id':'alas','start':1.25,'end':5.15,'camera':'wood'},{'id':'where','start':5.15,'end':7.6,'camera':'eli'},{'id':'point','start':7.6,'end':12.6,'camera':'two'}]
(R/'episodes/acceptance.json').write_text(json.dumps({'preset':'grace_colorful_cartoon_v1','fps':FPS,'duration':12.6,'render_size':[W,H],'export_size':[1080,1920],'shots':accept},indent=2))
def frame(t):
 shot=next((x for x in accept if x['start']<=t<x['end']),accept[-1]);id=shot['id'];local=t-shot['start'];cam=shot['camera'];img=env(t,'talk');overlay=Image.new('RGBA',(W,H));d=ImageDraw.Draw(overlay)
 for i in range(7):
  x=265+(i*51)%235+7*math.sin(t*.8+i);y=638+i*22;d.line((x,y,x+18+7*math.sin(t+i),y),fill=(211,246,241,65),width=2)
 img.alpha_composite(overlay)
 if cam=='wood':
  actor(img,'elisha',t,270,350,.69,True,gesture=1.5*math.sin(t));actor(img,'woodcutter',t,42,238,1.02,line='alas',local=local,gesture=-3-5*math.sin(math.pi*ease(local/2.7)))
 elif cam=='eli':
  actor(img,'woodcutter',t,-25,350,.75,gesture=-3);actor(img,'elisha',t,125,235,.86,True,line='where',local=local,gesture=3*math.sin(math.pi*ease(local/1.4)))
 else:
  actor(img,'elisha',t,227,346,.64,True,gesture=2*math.sin(t));actor(img,'woodcutter',t,50,350,.67,gesture=-3-7*ease(local/1.5)*ease((5-local)/1.5) if id=='point' else -3)
 if id in lines and local<lines[id]['duration']-.10:text(img,lines[id]['text'],810,26)
 if id=='est':text(img,'THE BORROWED AXE',115,27,'#ffe2a0')
 if id=='point' and local>3.5:text(img,'2 Kings 6:5–6',830,24,'#ffe2a0')
 return img.convert('RGB')
def audio_mix():
 sr=22050;dur=12.6;n=round(sr*dur);rng=np.random.default_rng(7);t=np.arange(n)/sr;noise=sosfilt(butter(3,[220,1700],btype='bandpass',fs=sr,output='sos'),rng.normal(0,1,n));mix=.009*noise/(np.std(noise)+1e-9)*(.7+.3*np.sin(t*.66)**2);mix+=.006*(np.sin(2*np.pi*130.81*t)+.45*np.sin(2*np.pi*196*t))*(.65+.35*np.sin(t*.8))
 for at in [.2,8.2,10.1]:
  i=int(at*sr);u=np.arange(int(.22*sr))/sr;mix[i:i+len(u)]+=.013*np.sin(2*np.pi*(2200*u+1700*u*u))*np.sin(np.pi*u/.22)**2
 for shot in accept:
  id=shot['id'];
  if id not in lines:continue
  _,a=wavfile.read(A/'audio'/f'{id}.wav');a=a.astype(float)/32768;a=a*.43/(np.max(np.abs(a))+1e-9);i=int(shot['start']*sr);mix[i:i+len(a)]+=a
 fade=int(.45*sr);mix[-fade:]*=np.linspace(1,0,fade);wavfile.write(P/'acceptance_mix.wav',sr,(np.clip(mix,-1,1)*32767).astype('int16'))
def timecode(t):
 ms=round(t*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
def main():
 audio_mix();srt=[]
 for shot in accept:
  if shot['id'] in lines:
   l=lines[shot['id']];srt.append(f'{len(srt)+1}\n{timecode(shot["start"])} --> {timecode(shot["start"]+l["duration"])}\n{l["text"]}\n')
 (P/'acceptance.srt').write_text('\n'.join(srt));frame(2.3).save(P/'acceptance_frame.png');frame(5.7).save(P/'acceptance_elisha.png');
 if '--frames-only' in sys.argv:return
 cmd=['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(P/'acceptance_mix.wav'),'-c:v','libx264','-preset','ultrafast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-af','acompressor=threshold=0.035:ratio=5:attack=5:release=90:makeup=3,loudnorm=I=-16:TP=-1.5:LRA=7','-ar','48000','-movflags','+faststart','-threads','3',str(P/'acceptance_native.mp4')];p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
 for i in range(round(12.6*FPS)):p.stdin.write(frame(i/FPS).tobytes())
 p.stdin.close();assert p.wait()==0
 subprocess.run(['ffmpeg','-y','-v','error','-i',str(P/'acceptance_native.mp4'),'-vf','scale=1080:1920:flags=bilinear','-c:v','libx264','-preset','ultrafast','-crf','21','-c:a','copy','-movflags','+faststart',str(P/'acceptance_final.mp4')],check=True)
if __name__=='__main__':main()
