"""Sheet-specific CLI diagnostic with hard-coded calibration coordinates; runs on invocation/import, not a reusable rig or library API."""
import argparse, hashlib, math, subprocess
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
parser=argparse.ArgumentParser(description="Silent concept-art motion diagnostic; not a skeletal rig test")
parser.add_argument("--source", type=Path, required=True)
parser.add_argument("--out-dir", type=Path, required=True)
args=parser.parse_args()
P=args.out_dir
P.mkdir(parents=True, exist_ok=True)
SOURCE=args.source
if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != "c7409e1ed001a545d6139d6cff3f8a4863c89a652c6fb9bef4cf544cb0e8230d":
    raise ValueError("Source sheet hash mismatch: calibrated concept artwork required")
W,H=1200,675
cv2.setNumThreads(1)
src=cv2.resize(cv2.imread(str(SOURCE)),(W,H),interpolation=cv2.INTER_AREA)
actors=[('YOUNG VILLAGER',(0,271),(154,92),(150,155),[(151,65),(182,62)],(166,105),(242,386),(160,473),(122,207)),('VILLAGE MOTHER',(273,570),(456,86),(447,147),[(446,71),(475,65)],(462,101),(549,387),(382,460),(349,147)),('MATURE WOMAN',(573,884),(754,81),(749,142),[(743,67),(778,61)],(766,93),(858,391),(648,498),(619,239)),('ELDER',(887,1200),(1090,107),(1086,164),[(1077,92),(1108,83)],(1096,119),(1170,395),(964,467),(941,414))]
fields=[]
for name,(x0,x1),head,neck,eyes,mouth,hand,cloth,hair in actors:
    yy,xx=np.mgrid[0:H,x0:x1].astype(np.float32)
    def g(p,rx,ry):
        cx,cy=p;return np.maximum(0,1-((xx-cx)/rx)**2-((yy-cy)/ry)**2)**2
    hw=g(head,67,106); nx,ny=neck; mw=g(mouth,19,12); cx,cy=mouth
    # inverse deformation fields; each local feature fades smoothly to fixed surrounding art
    fields.append((x0,x1,xx-x0,yy,src[:,x0:x1].copy(),np.stack([-(yy-ny)*hw,np.zeros_like(xx),g(hand,43,105),np.zeros_like(xx),g(cloth,78,123),g(hair,36,73),(xx-cx)*mw,np.zeros_like(xx),np.zeros_like(xx),np.zeros_like(xx)]),np.stack([(xx-nx)*hw,hw,np.zeros_like(xx),g(hand,43,105),np.zeros_like(xx),np.zeros_like(xx),np.zeros_like(xx),(yy-cy)*mw,-(yy-eyes[0][1])*g(eyes[0],13,10),-(yy-eyes[1][1])*g(eyes[1],13,10)])))

def pulse(t,a,b):return math.sin(math.pi*(t-a)/(b-a))**2 if a<t<b else 0.
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def F(n,b=False):return ImageFont.truetype(bold if b else font,n)
OW,OH=1280,720
base=Image.new('RGB',(OW,OH),(249,237,216));d=ImageDraw.Draw(base);d.rectangle((0,0,OW,39),fill='#203b49');d.text((22,9),'GRACE ANIMATION STUDIO  /  CHARACTER MOTION STUDY',font=F(17,True),fill='#fff1d7');d.text((1255,11),'v0.6 • ART PREVIEW',font=F(13),fill='#e0cba7',anchor='ra');d.rectangle((0,675,OW,720),fill='#203b49')
for name,(x0,x1),*_ in actors:d.text((int(75+1130*(x0+x1)/2400),689),name,font=F(13,True),fill='#fff1d7',anchor='mt')
base=np.array(base)[:,:,::-1].copy()
out=P/'character_motion_preview_10s.mp4';p=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{OW}x{OH}','-r','30','-i','-','-an','-c:v','libx264','-threads','2','-preset','fast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
for f in range(300):
    t=f/30;frame=src.copy()
    for i,(x0,x1,mx,my,pixels,fx,fy) in enumerate(fields):
        st=[.5,2.65,4.85,7.0][i];talk=pulse(t,st,st+2.6);gest=pulse(t,st+.1,st+2.05);b=max(pulse(t,z-.12,z+.12) for z in (1.1+i*.6,4.3+i*.48,8.05+i*.43));gust=math.sin(t*1.8-i*.4)+.38*math.sin(t*3.6-i*.7)
        theta=math.radians(1.5*math.sin(t*1.4+i*.85)+2*talk*math.sin((t-st)*2.7));syll=(.5+.5*math.sin(t*16+i))*(.75+.25*math.sin(t*9+2*i))
        c=np.array([theta,.65*math.sin(t*2.2+i*1.6),(7+i*2)*gest,-(25-i*2)*gest,3.5*gust,2*math.sin(t*2.1-i*.5),.10*talk*math.sin(t*12),.35*talk*syll,.75*b,.75*b],np.float32)
        dx=np.einsum('i,ijk->jk',c,fx,optimize=False);dy=np.einsum('i,ijk->jk',c,fy,optimize=False)
        frame[:,x0:x1]=cv2.remap(pixels,mx-dx,my-dy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    stage=base.copy();stage[39:675,75:1205]=cv2.resize(frame,(1130,636),interpolation=cv2.INTER_AREA)
    if f in (30,100,180,245):cv2.imwrite(str(P/f'frame_{f}.jpg'),stage)
    p.stdin.write(stage.tobytes())
p.stdin.close();assert p.wait()==0
ref=Image.open(SOURCE).convert('RGB').resize((1200,675),Image.Resampling.LANCZOS);canvas=Image.new('RGB',(1500,640),'#f8ecd7');d=ImageDraw.Draw(canvas);d.rectangle((0,0,1500,85),fill='#203b49');d.text((35,15),'FACIAL DESIGN STUDIES',font=F(34,True),fill='#fff2dc');d.text((35,55),'Four existing concepts • close-ups from the actual artwork',font=F(19),fill='#e1d1b4')
boxes=[(90,16,214,161),(383,12,500,157),(680,8,803,153),(1016,34,1139,179)];notes=[('Youthful oval','Large eyes','Tapered chin'),('Fuller cheeks','Rounded eyes','Broader facial silhouette'),('Mature oval','Almond-like eyes','Longer proportions'),('Older face','Narrower eyelids','Age lines and softer jaw')]
for i,(box,a,n) in enumerate(zip(boxes,actors,notes)):
    x=30+i*367;canvas.paste(ref.crop(box).resize((294,344),Image.Resampling.LANCZOS),(x+23,105));d.text((x+170,468),a[0],font=F(19,True),fill='#263e48',anchor='mt')
    for j,txt in enumerate(n):d.text((x+170,510+j*29),txt,font=F(19),fill='#59483b',anchor='mt')
canvas.save(P/'facial_design_comparison.png')
