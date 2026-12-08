"""Real painted joint/attachment comparison; existing connected cloth retained."""
import argparse,json,subprocess
from pathlib import Path
from collections import Counter
from PIL import Image,ImageDraw,ImageFont
import painted_study as l,painted_continuity as p,continuity_next as c,shoulder_fit as s,wrist_fit as w,ankle_fit as a

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--assets',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    A=p.load_assets(args.assets);P=c.prepare(A);C=p.source_texture(A);font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',19)
    proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','960x640','-r','24','-i','-','-an','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(args.out/'shared_ankle.mp4')],stdin=subprocess.PIPE)
    sheet=Image.new('RGB',(960,1280));report={}
    for j,g in enumerate([l.motion.GAITS[1],l.motion.GAITS[3]]):
        flags=Counter()
        for i in range(24):
            t=i/24;ls=s.correct_layers(l.frame(g,t),l.PROFILE);ls=[x for x in ls if x['asset'] not in {'rear','panel_back','panel_front'}];rows,e=p.garment_rows(g,t);pix,(x,y)=p.warp(C,rows);idx=next(i for i,v in enumerate(ls) if v['name']=='torso');ls.insert(idx,dict(name='connected',asset='connected',m=[1.,0.,x,0.,1.,y],far=False));aa=dict(A,connected=pix);out,aa,f,_=c.apply(g,t,ls,aa,P);flags.update(e+f);out=w.correct_layers(out,l.PROFILE);aa=w.prepare(aa)
            old=l.render(out,aa);new=l.render(out,a.prepare(aa,l.PROFILE));im=Image.new('RGB',(960,640));im.paste(Image.fromarray(old[:,240:720]),(0,0));im.paste(Image.fromarray(new[:,240:720]),(480,0));d=ImageDraw.Draw(im);d.text((24,20),'Previous ankle cuff',font=font,fill='#4c3527');d.text((504,20),'Shared concealed overlap',font=font,fill='#4c3527');d.text((24,600),g.name+' | real-time samples',font=font,fill='#4c3527');d.text((504,600),'Foot transform unchanged',font=font,fill='#4c3527');proc.stdin.write(im.tobytes())
            if i==8:sheet.paste(im,(0,j*640))
        report[g.name]={'frames':24,'flags':dict(flags)}
    proc.stdin.close();assert proc.wait()==0;sheet.save(args.out/'shared_ankle_contact.png');(args.out/'shared_report.json').write_text(json.dumps(report,indent=2));print(report)
if __name__=='__main__':main()
