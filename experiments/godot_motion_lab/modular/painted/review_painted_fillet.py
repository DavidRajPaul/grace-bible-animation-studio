"""Private woodcutter comparison, unchanged gait, common fillet on existing raster strips."""
import argparse,json,subprocess
from pathlib import Path
from collections import Counter
from PIL import Image,ImageDraw,ImageFont
import painted_study as l,painted_continuity as p,continuity_next as c,shoulder_fit as s,wrist_fit as w,ankle_fit as a
from fillet_joint import fillet_grid

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--assets',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    A=p.load_assets(args.assets);P=c.prepare(A);C=p.source_texture(A);font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',19);g=l.motion.GAITS[3];flags=Counter()
    proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','960x640','-r','24','-i','-','-an','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(args.out/'painted_fillet.mp4')],stdin=subprocess.PIPE)
    for i in range(24):
        t=i/24;ls=s.correct_layers(l.frame(g,t),l.PROFILE);ls=[x for x in ls if x['asset'] not in {'rear','panel_back','panel_front'}];rows,e=p.garment_rows(g,t);pix,(x,y)=p.warp(C,rows);idx=next(i for i,v in enumerate(ls) if v['name']=='torso');ls.insert(idx,dict(name='connected',asset='connected',m=[1.,0.,x,0.,1.,y],far=False));aa=dict(A,connected=pix)
        images=[]
        for k in range(2):
            out,assets,f,_=c.apply(g,t,ls,aa,P,**({'solver':fillet_grid} if k else {}));flags.update(f'{k}:{z}' for z in e+f);out=w.correct_layers(out,l.PROFILE);assets=a.prepare(w.prepare(assets),l.PROFILE);images.append(l.render(out,assets))
        im=Image.new('RGB',(960,640));im.paste(Image.fromarray(images[0][:,240:720]),(0,0));im.paste(Image.fromarray(images[1][:,240:720]),(480,0));d=ImageDraw.Draw(im);d.text((24,20),'Previous quadratic joint',font=font,fill='#4c3527');d.text((504,20),'Shared tangent-arc joint',font=font,fill='#4c3527');d.text((24,600),'Run | same calibration and cloth',font=font,fill='#4c3527');d.text((504,600),'No art approval implied',font=font,fill='#4c3527');proc.stdin.write(im.tobytes())
        if i in (4,12,20):im.save(args.out/f'painted_pose_{i}.png')
    proc.stdin.close();assert proc.wait()==0;(args.out/'painted_report.json').write_text(json.dumps({'frames':24,'flags':dict(flags)},indent=2));print(flags)
if __name__=='__main__':main()
