"""Private-art single-view axe carry/release contact study; no finger articulation."""
import math,subprocess,argparse,json
from pathlib import Path
import numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
import painted_study as legacy
from painted_continuity import load_assets,source_texture,garment_rows,warp
from grip_contact import Transform,Prop
from body_fit import point

def axe_texture():
    im=Image.new('RGBA',(360,140));d=ImageDraw.Draw(im)
    d.rounded_rectangle((25,60,335,82),radius=9,fill='#8e5934',outline='#50331e',width=5)
    d.line((40,66,318,66),fill='#bd8552',width=4)
    d.polygon([(60,45),(105,35),(130,14),(155,25),(151,110),(125,126),(101,102),(60,96)],fill='#81919b',outline='#343e45',width=5)
    d.line((145,30,141,106),fill='#cbd8da',width=5)
    a=np.array(im,dtype=np.float32)/255;a[:,:,:3]*=a[:,:,3:];return a

def build(g,t,assets,texture,held):
    ls=[l for l in legacy.frame(g,t) if l['asset'] not in {'rear','panel_back','panel_front'}]
    rows,_=garment_rows(g,t);pix,(x,y)=warp(texture,rows);aa=dict(assets,connected=pix)
    i=next(i for i,l in enumerate(ls) if l['name']=='torso');ls.insert(i,dict(name='connected',asset='connected',m=[1.,0.,x,0.,1.,y],far=False))
    hand=next(l for l in ls if l['name']=='hand1');m=hand['m'];angle=math.atan2(m[3],m[0]);wrist=point(m,(88,35));fist=legacy.mat(wrist,(65,29),angle,.19,.19);grip=point(fist,(108,149))
    if held:hand.update(asset='fist',m=fist)
    return ls,aa,Transform(*grip,angle)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--assets',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    assets=load_assets(a.assets);texture=source_texture(assets);assets['axe']=axe_texture();g=legacy.motion.GAITS[1]
    _,_,h=build(g,0,assets,texture,True);prop=Prop(Transform(h.x,h.y,h.angle+.2),(0.,0.));prop.attach('right_hand',h)
    proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','960x640','-r','30','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(a.out/'axe_contact.mp4')],stdin=subprocess.PIPE)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',23);err=0.;released=None
    for i in range(120):
        t=i/30;held=i<75;ls,aa,h=build(g,min(t,2.5),assets,texture,held)
        if held:
            prop.follow('right_hand',h);err=max(err,math.dist(prop.contact(),(h.x,h.y)));pose=prop.pose
        else:
            if released is None:released=prop.release('right_hand')
            u=(i-75)/30;pose=Transform(released.x+25*u,min(548,released.y+180*u*u),released.angle+.7*min(u,1))
        m=legacy.mat((pose.x,pose.y),(198,71),pose.angle,.52,.52);j=next(j for j,l in enumerate(ls) if l['name']=='hand1');ls.insert(j,dict(name='axe',asset='axe',m=m,far=False));frame=Image.fromarray(legacy.render(ls,aa));d=ImageDraw.Draw(frame);d.text((24,20),'v0.7D — axe socket / carry / release',font=font,fill='#493225');d.text((24,600),'Contact locked' if held else 'Released — illustrative fall',font=font,fill='#493225');proc.stdin.write(frame.tobytes())
        if i in (30,74,100):frame.save(a.out/f'grip_{i}.png')
    proc.stdin.close();assert proc.wait()==0;(a.out/'grip_report.json').write_text(json.dumps({'contact_error_px':err,'held_frames':75,'released_frames':45,'articulated_fingers':False,'turns':False},indent=2))
if __name__=='__main__':main()
