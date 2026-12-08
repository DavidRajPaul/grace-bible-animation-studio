"""Joint continuity pass. Isolated from the accepted production renderer."""
import math, argparse, json, subprocess
from pathlib import Path
from collections import Counter
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import painted_study as legacy
import painted_continuity as cloth
import anatomy_study as anatomy
from limb_surface import render_strip
from adaptive_joint import smooth_grid
from body_fit import point

def prepare(assets):
    prepared=anatomy.prepare(assets)
    # Preserve the entire proximal illustrated shoulder, not a cut cross section.
    # Feather the ribbon over the cap; leave distal elbow/wrist artwork independent.
    cap=assets['sleeve'].copy(); y=np.indices(cap.shape[:2])[0]
    cap*=np.clip((135-y)/28,0,1)[:,:,None]
    return prepared,cap

def apply(g,t,layers,assets,prepared,solver=smooth_grid):
    parts,cap=prepared;p=legacy.motion.gait_pose(g,t)
    q=lambda v:(480+legacy.S*(v[0]-p['root']),legacy.FLOOR+legacy.S*v[1]);issues=[];radii_used=[]
    out=list(layers);aa=dict(assets,shoulder_cap=cap)
    for i in range(2):
        for kind,slots in (('leg',('thigh','shin')),('arm',('sleeve','forearm'))):
            pts=np.asarray([q(v) for v in p['legs' if kind=='leg' else 'arms'][i]['points']],float)
            names={s+str(i) for s in slots};original=next(l for l in out if l['name']==slots[0]+str(i))
            if kind=='arm':
                # Match the EXACT existing shoulder transform, including projected shoulder twist.
                anchor=np.array(point(original['m'],legacy.PROFILE['fit']['sleeve_shoulder_px']));pts+=anchor-pts[0]
            tex,radii=parts[kind];left,right,bad,f=solver(pts,radii);radii_used.append(float(f['trim_fraction'] if isinstance(f,dict) else f))
            if bad:issues.append(f'{kind}{i}_corrective_required');continue
            pix,(x,y)=render_strip(tex,left,right);idx=min(j for j,l in enumerate(out) if l['name'] in names)
            out=[l for l in out if l['name'] not in names];key=kind+str(i)+'_surface';aa[key]=pix
            out.insert(idx,dict(name=key,asset=key,m=[1.,0.,float(x),0.,1.,float(y)],far=i==0))
            if kind=='arm':out.insert(idx+1,dict(original,asset='shoulder_cap',name='cap'+str(i)))
    return out,aa,issues,radii_used

def make_frame(g,t,A,P,C):
    ls=[l for l in legacy.frame(g,t) if l['asset'] not in {'rear','panel_back','panel_front'}];rows,flags=cloth.garment_rows(g,t);pix,(x,y)=cloth.warp(C,rows);i=next(i for i,l in enumerate(ls) if l['name']=='torso');ls.insert(i,dict(name='connected',asset='connected',m=[1.,0.,x,0.,1.,y],far=False));aa=dict(A,connected=pix)
    out,aa,issues,used=apply(g,t,ls,aa,P)
    return legacy.render(out,aa),flags+issues,used

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--assets',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    A=cloth.load_assets(args.assets);P=prepare(A);C=cloth.source_texture(A);report={};sheet=Image.new('RGB',(960,640*4));font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
    proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','960x640','-r','30','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(args.out/'adaptive_joint.mp4')],stdin=subprocess.PIPE)
    for j,g in enumerate(legacy.motion.GAITS):
        counter=Counter();used=[]
        for i in range(60):
            t=i/30;before,_=cloth.pose(g,t,A,C);after,issues,f=make_frame(g,t,A,P,C);counter.update(issues);used.extend(f)
            im=Image.new('RGB',(960,640));im.paste(Image.fromarray(before[:,240:720]),(0,0));im.paste(Image.fromarray(after[:,240:720]),(480,0));d=ImageDraw.Draw(im);d.text((24,24),'PR #11: rigid limbs',font=font,fill='#4c3527');d.text((504,24),'Adaptive joints + original shoulder cap',font=font,fill='#4c3527');d.text((24,600),g.name,font=font,fill='#4c3527');d.text((504,600),str(issues) if issues else 'No sampled triangle inversion',font=font,fill='#4c3527');proc.stdin.write(im.tobytes())
            if i==22:sheet.paste(im,(0,j*640))
        report[g.name]={'flags':dict(counter),'trim_range':[min(used),max(used)]}
    proc.stdin.close();assert proc.wait()==0;sheet.save(args.out/'adaptive_joint_contact.png');(args.out/'adaptive_joint_report.json').write_text(json.dumps(report,indent=2));print(report)
if __name__=='__main__':main()
