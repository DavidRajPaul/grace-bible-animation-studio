"""Compare the connected PR #11 fabric with a tilted fixed-length fabric surface."""
import argparse,subprocess,json
from pathlib import Path
from collections import Counter
from PIL import Image,ImageDraw,ImageFont
import painted_study as legacy, painted_continuity as cloth, draped_garment as drape

def frame(g,t,A,C):
    ls=[l for l in legacy.frame(g,t) if l['asset'] not in {'rear','panel_back','panel_front'}]
    layer,pix,flags,metrics=drape.layer(g,t,C);i=next(i for i,l in enumerate(ls) if l['name']=='torso');ls.insert(i,layer)
    return legacy.render(ls,dict(A,connected=pix)),flags,metrics

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--assets',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    A=cloth.load_assets(args.assets);C=cloth.source_texture(A);report={};sheet=Image.new('RGB',(960,640*4));font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
    proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','960x640','-r','30','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(args.out/'drape_comparison.mp4')],stdin=subprocess.PIPE)
    for j,g in enumerate(legacy.motion.GAITS):
        counts=Counter();width=[];baseline=[];angles=[]
        for i in range(60):
            t=i/30;before,_=cloth.pose(g,t,A,C);after,flags,metrics=frame(g,t,A,C);counts.update(flags);width.append(metrics['width_px']);angles.append(metrics['angle_deg']);baseline.append(drape.width(cloth.garment_rows(g,t)[0]));im=Image.new('RGB',(960,640));im.paste(Image.fromarray(before[:,240:720]),(0,0));im.paste(Image.fromarray(after[:,240:720]),(480,0));d=ImageDraw.Draw(im);d.text((24,24),'PR #11: vertical envelope',font=font,fill='#4c3527');d.text((504,24),'Tilted cloth: narrower baseline',font=font,fill='#4c3527');d.text((24,600),g.name,font=font,fill='#4c3527');d.text((504,600),f"Width {metrics['width_px']:.1f}px | tilt {metrics['angle_deg']:.1f}°",font=font,fill='#4c3527');proc.stdin.write(im.tobytes())
            if i==22:sheet.paste(im,(0,j*640))
        report[g.name]={'flags':dict(counts),'width_range':[min(width),max(width)],'prior_width_range':[min(baseline),max(baseline)],'angle_range':[min(angles),max(angles)]}
    proc.stdin.close();assert proc.wait()==0;sheet.save(args.out/'drape_contact.png');(args.out/'drape_report.json').write_text(json.dumps(report,indent=2));print(report)
if __name__=='__main__':main()
