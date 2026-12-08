"""Focused private-art shoulder comparison. CPU diagnostic, not native Godot."""
import argparse,json,subprocess
from pathlib import Path
from collections import Counter
from PIL import Image,ImageDraw,ImageFont
import painted_study as legacy,painted_continuity as cloth,continuity_next as joints
from shoulder_fit import correct_layers,load_calibration

def frame(g,t,A,P,C,correct):
    ls=[l for l in legacy.frame(g,t) if l['asset'] not in {'rear','panel_back','panel_front'}]
    if correct:ls=correct_layers(ls,legacy.PROFILE)
    rows,flags=cloth.garment_rows(g,t);pix,(x,y)=cloth.warp(C,rows);i=next(i for i,l in enumerate(ls) if l['name']=='torso')
    ls.insert(i,dict(name='connected',asset='connected',m=[1.,0.,x,0.,1.,y],far=False))
    ls,aa,issues,_=joints.apply(g,t,ls,dict(A,connected=pix),P)
    return legacy.render(ls,aa),flags+issues

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--assets',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    A=cloth.load_assets(a.assets);P=joints.prepare(A);C=cloth.source_texture(A);report={};sheet=Image.new('RGB',(960,640*4));font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
    proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','960x640','-r','15','-i','-','-an','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(a.out/'shoulder_comparison.mp4')],stdin=subprocess.PIPE)
    for j,g in enumerate(legacy.motion.GAITS):
        flags=Counter();oldflags=Counter()
        for i in range(15):
            t=i/15*g.stride/g.speed;old,e=frame(g,t,A,P,C,False);new,f=frame(g,t,A,P,C,True);flags.update(f);oldflags.update(e)
            im=Image.new('RGB',(960,640));im.paste(Image.fromarray(old[:,240:720]),(0,0));im.paste(Image.fromarray(new[:,240:720]),(480,0));d=ImageDraw.Draw(im);d.text((24,24),'Previous shoulder socket',font=font,fill='#4c3527');d.text((504,24),'Rearward / raised shoulder socket',font=font,fill='#4c3527');d.text((24,600),g.name,font=font,fill='#4c3527');d.text((504,600),'One cycle normalized to 1 sec',font=font,fill='#4c3527');proc.stdin.write(im.tobytes())
            if i==5:sheet.paste(im,(0,j*640))
        report[g.name]={'samples':15,'old_flags':dict(oldflags),'new_flags':dict(flags)}
    proc.stdin.close();assert proc.wait()==0;sheet.save(a.out/'shoulder_contact.png');(a.out/'shoulder_report.json').write_text(json.dumps({'calibration':load_calibration(),'gaits':report},indent=2));print(report)
if __name__=='__main__':main()
