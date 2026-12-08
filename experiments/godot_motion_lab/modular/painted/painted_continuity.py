"""Private-art side-view continuity experiment; no production or native claims."""
import math, json, argparse, subprocess
from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont
import painted_study as legacy
from continuous_garment import Garment,envelope
cv2.setNumThreads(1)

def load_assets(path):
    assets={}
    for f in Path(path).glob('*.png'):
        z=np.asarray(Image.open(f).convert('RGBA')).astype(np.float32)/255
        z[:,:,:3]*=z[:,:,3:];assets[f.stem]=z
    return assets

def source_texture(assets):
    # The rear drawing has a single closed cloth body, unlike the split front.
    # Remove its belt (the torso owns the belt) and retain the drawn hem.
    a=assets['rear'].copy()[43:309]
    # Restore the front patch on the same cloth plane, using its original drawing.
    patch=assets['front'][187:270,216:300].copy()
    h,w=patch.shape[:2]; yy,xx=np.indices((h,w))
    feather=np.clip(np.minimum.reduce([xx,yy,w-1-xx,h-1-yy])/7,0,1).astype(np.float32)
    patch*=feather[:,:,None]
    target=a[143:143+h,211:211+w];target[:]=patch+target*(1-patch[:,:,3:])
    # Keep a smooth outer envelope for UVs; actual alpha retains scalloped hem.
    mask=a[:,:,3]>.5; ys=np.flatnonzero(mask.any(1)); a=a[ys[0]:ys[-1]+1];mask=a[:,:,3]>.5
    bounds=np.array([(np.flatnonzero(r)[0],np.flatnonzero(r)[-1]) if r.any() else (0,0) for r in mask],np.float32)
    # Final 10% maps against a stable outer width, not a collapsed hem row.
    j=int(len(bounds)*.89);bounds[j:]=bounds[j]
    return a,bounds

def warp(prepared,rows):
    a,bounds=prepared;r=np.asarray(rows,np.float32)
    x0=max(0,int(r[:,1].min())-2);x1=min(legacy.W,int(r[:,2].max())+3)
    y0=max(0,int(r[0,0])-2);y1=min(legacy.H,int(r[-1,0])+3)
    y,x=np.mgrid[y0:y1,x0:x1].astype(np.float32)
    l=np.interp(y[:,0],r[:,0],r[:,1])[:,None];rr=np.interp(y[:,0],r[:,0],r[:,2])[:,None]
    u=(x-l)/(rr-l);v=(y-r[0,0])/(r[-1,0]-r[0,0]);sy=v*(len(bounds)-1)
    sl=np.interp(sy[:,0],np.arange(len(bounds)),bounds[:,0])[:,None];sr=np.interp(sy[:,0],np.arange(len(bounds)),bounds[:,1])[:,None]
    sx=sl+u*(sr-sl)
    pix=cv2.remap(a,sx.astype(np.float32),sy.astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    pix[(u<0)|(u>1)|(v<0)|(v>1)]=0
    return pix,(x0,y0)

def garment_rows(g,t,length=124):
    p=legacy.motion.gait_pose(g,t);q=lambda v:(480+legacy.S*(v[0]-p['root']),legacy.FLOOR+legacy.S*v[1]); hip=q(p['hip']);seg=[]
    for leg in p['legs']:
        a,k,b=map(q,leg['points']);seg.extend(((a,k,19),(k,b,15)))
    # Near-side torso belt covers the upper edge. Neutral length remains fixed.
    rows,issues=envelope(Garment(length,39,67,3,max_width_ratio=1.45),(hip[0]+8,hip[1]-5),seg,2*math.pi*t*g.speed/g.stride)
    return rows,issues

def pose(g,t,assets,prepared,length=124):
    rows,issues=garment_rows(g,t,length); pix,(x,y)=warp(prepared,rows)
    layers=[l for l in legacy.frame(g,t) if l['asset'] not in {'rear','panel_back','panel_front'}]
    index=next(i for i,l in enumerate(layers) if l['name']=='torso')
    layers.insert(index,dict(name='connected',asset='connected',m=[1.,0.,x,0.,1.,y],far=False))
    return legacy.render(layers,dict(assets,connected=pix)),issues

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--assets',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    assets=load_assets(args.assets);prepared=source_texture(assets)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',19)
    proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','960x640','-r','30','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(args.out/'painted_connected.mp4')],stdin=subprocess.PIPE)
    report={}; samples=[]
    for g in legacy.motion.GAITS:
        report[g.name]={}
        for i in range(60):
            t=i/30; im,issues=pose(g,t,assets,prepared)
            for issue in issues:report[g.name][issue]=report[g.name].get(issue,0)+1
            old=legacy.render(legacy.frame(g,t),assets)
            combined=Image.new('RGB',(960,640),'#f4ebd8');combined.paste(Image.fromarray(old[:,240:720]),(0,0));combined.paste(Image.fromarray(im[:,240:720]),(480,0));d=ImageDraw.Draw(combined);d.text((25,24),'BEFORE — split panels',font=font,fill='#533924');d.text((505,24),'AFTER — continuous fabric',font=font,fill='#533924');d.text((25,600),g.name,font=font,fill='#533924');d.text((505,600),'Experimental • '+('width flag' if issues else 'geometry pass'),font=font,fill='#533924');proc.stdin.write(combined.tobytes())
            if i in (8,22,38): samples.append(combined.copy())
    proc.stdin.close();assert proc.wait()==0
    sheet=Image.new('RGB',(960,640*4),'white')
    for i in range(4):sheet.paste(samples[i*3+1],(0,i*640))
    sheet.save(args.out/'painted_comparison.png');(args.out/'painted_report.json').write_text(json.dumps(report,indent=2));print(report)
if __name__=='__main__':main()
