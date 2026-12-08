"""Compare two projected garment lengths with the same private source drawing."""
import argparse,subprocess,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import painted_continuity as p,painted_study as l

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--assets',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    A=p.load_assets(args.assets);P=p.source_texture(A);g=l.motion.GAITS[1];font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',19)
    proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','960x640','-r','30','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(args.out/'two_silhouettes.mp4')],stdin=subprocess.PIPE)
    flags=[0,0]
    for i in range(60):
        t=i/30;x,e=p.pose(g,t,A,P,124);y,f=p.pose(g,t,A,P,164);flags[0]+=bool(e);flags[1]+=bool(f);im=Image.new('RGB',(960,640));im.paste(Image.fromarray(x[:,240:720]),(0,0));im.paste(Image.fromarray(y[:,240:720]),(480,0));d=ImageDraw.Draw(im);d.text((24,25),'Knee-length tunic',font=font,fill='#4c3527');d.text((504,25),'Long tunic — same texture',font=font,fill='#4c3527');proc.stdin.write(im.tobytes())
        if i==22:im.save(args.out/'two_silhouettes.png')
    proc.stdin.close();assert proc.wait()==0;(args.out/'silhouettes_report.json').write_text(json.dumps({'frames':60,'flagged_frames':flags,'same_artwork':True},indent=2))
if __name__=='__main__':main()
