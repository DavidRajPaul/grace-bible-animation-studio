from components import *
import subprocess, argparse, html
import cairosvg

def scene(data,clip,i):
    bg='<rect width="1024" height="576" fill="#f4e9d4"/><path d="M0 465H1024V576H0Z" fill="#ded1ae"/><path d="M0 465H1024" stroke="#a99a7d" stroke-width="2"/>'
    bg+=f'<text x="36" y="46" font-family="sans-serif" font-size="26" font-weight="bold" fill="#51382d">Modular character study / {html.escape(clip["name"])}</text><text x="36" y="74" font-size="15" font-family="sans-serif" fill="#715c49">Shared motion · original independent components · no reference extraction</text>'
    for actor,pose in zip(data['actors'],clip['frames'][i]):
        for key in ORDER:
            x,y,a=pose[key];p=actor['parts'][key];bg+=f'<g transform="translate({x} {y}) rotate({a})">{p["art"]}</g>'
        x=pose['pelvis'][0];bg+=f'<text x="{x}" y="502" font-family="sans-serif" font-size="19" text-anchor="middle" fill="#51382d">{actor["id"].title()} / {actor["recipe"]["garment"]}</text>'
    return '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="576">'+bg+'</svg>'
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);data=export(a.out/'modular_poses.json')
    cairosvg.svg2png(bytestring=scene(data,data['clips'][1],13).encode(),write_to=str(a.out/'modular_lineup.png'))
    f=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-vcodec','png','-r','30','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(a.out/'modular_motion.mp4')],stdin=subprocess.PIPE)
    for clip in data['clips']:
        for i in range(90):f.stdin.write(cairosvg.svg2png(bytestring=scene(data,clip,i).encode()))
    f.stdin.close();assert f.wait()==0
