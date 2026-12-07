"""Painted-art visual diagnostic, not a full skeletal or voiced film.
Run with private asset pack: python tools/visual_proof.py --root . --out previews/painted_proof.mp4
"""
import argparse, subprocess, tempfile
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
FPS, W, H, D = 30, 540, 960, 8

def interp(keys,t):
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if t<=b:
            u=max(0,min(1,(t-a)/(b-a))); return x+(y-x)*u*u*(3-2*u)
    return keys[-1][1]

def run(root,out):
    cv2.setNumThreads(1); a=root/'assets'
    bg=np.array(Image.open(a/'environments/river_detail.png').convert('RGB')); bh,bw=bg.shape[:2]; yy,xx=np.mgrid[:bh,:bw].astype(np.float32)
    def mask(poly,blur=3):
        m=np.zeros((bh,bw),np.uint8); cv2.fillPoly(m,[np.array(poly,np.int32)],255); return cv2.GaussianBlur(m,(0,0),blur).astype(np.float32)/255
    water=mask([(218,224),(262,216),(405,219),(475,240),(541,247),(657,258),(777,270),(777,389),(602,389),(569,367),(491,355),(454,329),(422,315),(365,312),(339,298),(294,289),(269,271),(244,263),(222,244)],2)
    water*=cv2.GaussianBlur(((bg[:,:,2].astype(float)>bg[:,:,0]*1.05)&(bg[:,:,1]>bg[:,:,0])).astype(np.float32),(0,0),1.2)
    canopy=mask([(0,0),(575,0),(560,28),(477,40),(403,48),(346,51),(303,66),(256,67),(227,45),(185,40),(117,54),(70,43),(0,51)],5)
    reeds=mask([(168,251),(191,237),(221,239),(242,249),(267,244),(292,253),(310,273),(315,316),(284,329),(239,323),(193,311)],3)*np.clip((330-yy)/83,0,1)
    def environment(t):
        dx=water*(2.8*np.sin(yy*.22+t*3.2)+np.sin(xx*.05-yy*.09+t*2.3))+canopy*(1.6*np.sin(xx*.026+t*1.4))+reeds*(3.2*np.sin(t*2+xx*.03))
        dy=water*.55*np.sin(xx*.13+t*2.6)+canopy*.45*np.sin(t*1.6+xx*.05)
        im=cv2.remap(bg,xx+dx,yy+dy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT101)
        light=water*(2.4*np.sin(xx*.17+yy*.48-t*3.7)+1.3*np.sin(xx*.04-yy*.75+t*4.5))
        return Image.fromarray(np.uint8(np.clip(im.astype(np.float32)+light[:,:,None],0,255))).resize((bw*2,bh*2),Image.Resampling.BICUBIC).convert('RGBA')
    C={n:{s:Image.open(a/'characters'/n/(s+'.png')).convert('RGBA') for s in ('body','head','gesture_arm','mouth_X')} for n in ('woodcutter','elisha')}
    ref=Image.open(a/'reference_sheet.png').convert('RGBA'); worry=C['woodcutter']['head'].copy()
    for src,dst in [((1173,476,1226,505),(145,126,205,162)),((1160,430,1194,452),(127,62,166,88)),((1200,429,1226,448),(178,63,205,83))]:
        p=ref.crop(src).resize((dst[2]-dst[0],dst[3]-dst[1]),Image.Resampling.LANCZOS); m=Image.new('L',p.size); ImageDraw.Draw(m).rounded_rectangle((2,2,p.width-3,p.height-3),radius=7,fill=255); p.putalpha(m.filter(ImageFilter.GaussianBlur(2))); worry.alpha_composite(p,dst[:2])
    axe=Image.open(a/'props/axe_head.png').convert('RGBA'); axe=axe.crop(axe.getbbox()); axe.thumbnail((83,83),Image.Resampling.LANCZOS)
    # Cache discrete head and arm key poses; interpolate independent channels.
    def actor(n,t):
        c=C[n]; head=(worry if n=='woodcutter' else c['head']).copy()
        if n=='elisha':
            head.alpha_composite(c['mouth_X']); hp,ap,anchor,rootp=(220,205),(306,249),(251,696),(276,360)
            h=interp([(0,0),(4.7,0),(5.4,-3),(6,3),(6.8,-2),(8,0)],t); g=interp([(0,-5),(4.7,-5),(5.4,5),(6.4,10),(7.2,-4),(8,-5)],t)
        else:
            hp,ap,anchor,rootp=(150,179),(82,234),(160,671),(194,352)
            h=interp([(0,0),(2.2,-1),(2.5,7),(3,-3),(3.6,-6),(4.3,2),(5.1,-2),(6.4,4),(8,-1)],t); g=interp([(0,0),(2.2,0),(2.5,-10),(3,5),(3.8,11),(4.4,0),(6,-6),(8,0)],t)
        key=(n,round(h),round(g)); sp=cache.get(key)
        if sp is None:
            sp=c['body'].copy(); sp.alpha_composite(c['gesture_arm'].rotate(key[2],Image.Resampling.BICUBIC,center=ap)); sp.alpha_composite(head.rotate(key[1],Image.Resampling.BICUBIC,center=hp))
            if n=='elisha': sp=ImageOps.mirror(sp)
            sp=sp.resize((round(sp.width*.434),round(sp.height*.434)),Image.Resampling.LANCZOS); cache[key]=sp
        return sp,(round(rootp[0]*2-anchor[0]*.434),round(rootp[1]*2-anchor[1]*.434))
    cache={}; font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',17)
    def frame(t):
        im=environment(t)
        if t<2.2:
            hit=.87; x,y=455*2,289*2
            if t<hit:
                u=t/hit; p=axe.rotate(55-100*u,Image.Resampling.BICUBIC,expand=True); py=y-205*(1-u*u); im.alpha_composite(p,(round(x-p.width/2),round(py-p.height/2)))
            else:
                dt=t-hit; fx=Image.new('RGBA',im.size); d=ImageDraw.Draw(fx)
                for j in range(4):
                    q=dt-j*.12
                    if 0<=q<1.35:
                        r=5+48*q; d.ellipse((x-r,y-r*.28,x+r,y+r*.28),outline=(237,251,253,round(195*(1-q/1.35))),width=2)
                for j in range(11):
                    if dt<.58:
                        px=x+(j-5)*22*dt; py=y-(95+14*abs(j-5))*dt+195*dt**2; r=2.4*(1-dt/.58); d.ellipse((px-r,py-r,px+r,py+r),fill=(242,252,255,225))
                im.alpha_composite(fx)
            cam=(400,172,110,195.5556)
        else:
            sh=Image.new('RGBA',im.size); d=ImageDraw.Draw(sh)
            for x,y in [(194,352),(276,360)]: d.ellipse((x*2-36,y*2-7,x*2+36,y*2+8),fill=(48,30,20,95))
            im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
            for n in ('woodcutter','elisha'):
                sp,at=actor(n,t); im.alpha_composite(sp,at)
            cam=(150,174,92,163.5556) if t<4.7 else (132,36,195,346.6667)
        x,y,w,h=cam; im=im.crop((round(2*x),round(2*y),round(2*(x+w)),round(2*(y+h)))).resize((W,H),Image.Resampling.LANCZOS).convert('RGB')
        d=ImageDraw.Draw(im); d.rounded_rectangle((12,12,310,39),radius=7,fill='#233329'); d.text((21,17),'VISUAL TEST - NO DIALOGUE',font=font,fill='white')
        return im
    out.parent.mkdir(parents=True,exist_ok=True); sr=48000; t=np.arange(D*sr)/sr; rng=np.random.default_rng(42)
    def noise(lo,hi):
        s=sosfilt(butter(3,[lo,hi],fs=sr,btype='bandpass',output='sos'),rng.normal(size=len(t)));return s/(np.std(s)+1e-9)
    audio=.026*noise(260,2100)*(.77+.23*np.sin(t*1.9))+.006*noise(1800,6000)
    dt=t-.87; audio+=.14*noise(450,4500)*(dt>=0)*np.exp(-np.maximum(dt,0)*7); audio*=np.minimum(np.minimum(t/.1,(D-t)/.45),1)
    with tempfile.TemporaryDirectory() as td:
        wav=Path(td)/'ambience.wav'; wavfile.write(wav,sr,(np.clip(audio,-.9,.9)*32767).astype(np.int16))
        cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(wav),'-c:v','libx264','-preset','ultrafast','-crf','20','-threads','3','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart',str(out)]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        try:
            for i in range(D*FPS): proc.stdin.write(frame(i/FPS).tobytes())
        finally: proc.stdin.close()
        if proc.wait(): raise RuntimeError('FFmpeg encode failed')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(out),'-f','null','-'],check=True)
    for t in (.55,1.13,3.2,6.8): frame(t).save(out.with_name(f'painted_proof_{t:.2f}.jpg'),quality=90)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path('.'));p.add_argument('--out',type=Path,required=True);args=p.parse_args();run(args.root,args.out)
