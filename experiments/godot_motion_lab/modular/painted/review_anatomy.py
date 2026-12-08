"""Render opt-in painted ribbon comparison; rejected poses fall back explicitly."""
import argparse,subprocess,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import painted_continuity as p,painted_study as l,anatomy_study as a

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--assets',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    A=p.load_assets(args.assets);pr=a.prepare(A);font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',19)
    proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','960x640','-r','30','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(args.out/'joint_ribbons.mp4')],stdin=subprocess.PIPE)
    report={};sheet=Image.new('RGB',(960,640*4))
    for j,g in enumerate(l.motion.GAITS):
        report[g.name]={}
        for i in range(30):
            t=i/30;ls,aa,issues=a.apply(g,t,l.frame(g,t),A,pr)
            for issue in issues:report[g.name][issue]=report[g.name].get(issue,0)+1
            old=l.render(l.frame(g,t),A);new=l.render(ls,aa);im=Image.new('RGB',(960,640));im.paste(Image.fromarray(old[:,240:720]),(0,0));im.paste(Image.fromarray(new[:,240:720]),(480,0));d=ImageDraw.Draw(im);d.text((24,20),'BEFORE: rigid parts',font=font,fill='#4c3527');d.text((504,20),'TEST: continuous joint ribbons',font=font,fill='#4c3527');d.text((24,600),g.name,font=font,fill='#4c3527');d.text((504,600),'Fallback: '+', '.join(issues) if issues else 'No inverted triangles detected',font=font,fill='#4c3527');proc.stdin.write(im.tobytes())
            if i==22:sheet.paste(im,(0,j*640))
    proc.stdin.close();assert proc.wait()==0;sheet.save(args.out/'joint_ribbons_contact.png');(args.out/'joint_report.json').write_text(json.dumps(report,indent=2));print(report)
if __name__=='__main__':main()
