"""Shared SVG preview: authored head/torso/hand/foot art and calibrated live contours.
Not the production painted renderer. Every family uses the same drawing and gait functions.
"""
import argparse, json, math, subprocess, io
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np, cairosvg
from PIL import Image
from family_registry import load,asset_paths
from family_gait import pose
from fillet_joint import fillet_grid
from family_cloth import cloth_pose
from xml.sax.saxutils import escape
W,H,PPM=1200,1080,250

def fmt(p):return f'{p[0]:.2f},{p[1]:.2f}'
def path(points,fill,stroke='none',width=1.5,closed=True):
    return '<path d="M'+ ' L'.join(map(fmt,points))+('Z' if closed else '')+f'" fill="{fill}" stroke="{stroke}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/>'
def art_text(p):
    s=p.read_text();return s[s.index('>')+1:s.rindex('</svg>')]
def group(art,x,y,sx,sy,angle=0,ax=0,ay=0):return f'<g transform="translate({x:.3f} {y:.3f}) rotate({angle:.3f}) scale({sx:.5f} {sy:.5f}) translate({-ax:.3f} {-ay:.3f})">{art}</g>'
def load_art(r,root):
    art={}
    for slot,filename in asset_paths(r,root).items():
        art[slot]=art_text(filename)
    art['palette']=json.loads((root/r.family.id/'palette.json').read_text());return art

def actor(r,A,t,ox,oy,mode='walk'):
    f=r.family;g=r.gaits[mode];P=pose(r,t,mode);pal=A['palette'];ink=pal['ink'];skin=pal['skin'];shade=pal['shade'];cloth=pal['cloth'];dark=pal['dark'];light=pal['light'];trim=pal['trim'];Q=lambda p:np.array([ox+PPM*(p[0]-P['root']),oy+PPM*p[1]])
    hip=Q(P['hip']);shoulder=Q(P['shoulder']);flags=[];pieces=[];segments=[]
    for L in P['legs']:
        if L['limit_exceeded']:flags.append('knee_limit')
        a,k,b=L['points'];segments.extend(((a,k,f.leg_radius_m),(k,b,f.leg_radius_m*.72)))
    def limb(points,rad,kind,far):
        # Authored width taper, no pose-dependent thinning. Shared mesh used for all families.
        ts=np.linspace(0,1,65);profile=np.interp(ts,[0,.18,.49,.62,.90,1],[.88,1,.77,.82,.56,.50] if kind=='arm' else [.96,1,.72,.78,.56,.48]);radii=np.stack((-rad*profile,rad*profile),axis=1)
        L,R,bad,_=fillet_grid(np.asarray(points)*PPM,radii*PPM)
        if bad:flags.append(kind+'_corrective_required')
        shift=np.array([ox-PPM*P['root'],oy]);L+=shift;R+=shift
        base=path(np.r_[L,R[::-1]],skin if not far else shade,ink,1.65)
        base+=path(np.r_[L,(L*.66+R*.34)[::-1]],shade,'none')
        if kind=='arm':
            # Attached sleeve artwork follows the first portion of the same shared limb.
            n=19;u=L[:n].copy();v=R[:n].copy();mid=(u+v)/2;u=mid+(u-mid)*1.16;v=mid+(v-mid)*1.16;u[0]=mid[0]+(u[0]-mid[0])*.65;v[0]=mid[0]+(v[0]-mid[0])*.65;top=mid[0]-(mid[2]-mid[0])*.85;base+=path(np.r_[top[None,:],u,v[::-1]],dark if far else cloth,ink,1.6)+path([u[-3],v[-3]],'none',trim,1.5,False)
        return base
    for i in (0,1):
        far=i==0;leg=P['legs'][i];a,k,b=leg['points'];ankle=Q(b);foot_scale=PPM*(g['foot_heel']+g['foot_toe'])/49;foot_y=PPM*g['ankle_height']/23;foot_ax=-17+49*g['foot_heel']/(g['foot_heel']+g['foot_toe'])
        pieces.append(group(A['foot'],*ankle,foot_scale,foot_y,math.degrees(leg['pitch']),foot_ax,-17))
        pieces.append(limb(leg['points'],f.leg_radius_m,'leg',far))
        if far:
            # Far arm behind trunk.
            arm=P['arms'][i];pieces.append(limb(arm,f.arm_radius_m,'arm',True));hand=Q(arm[2]);angle=math.degrees(math.atan2(arm[2][1]-arm[1][1],arm[2][0]-arm[1][0]))-90;scale=PPM*f.arm_radius_m/11;pieces.append(group(A['hand'],*hand,scale,scale,angle,0,-7))
    L,R,issues,_,_=cloth_pose(r,P,mode);flags.extend(issues)
    left=np.array([Q(v) for v in L]);right=np.array([Q(v) for v in R]);pieces.append(path(np.r_[left,right[::-1]],cloth,ink,2))
    pieces.append(path(np.r_[left,(left*.71+right*.29)[::-1]],dark));pieces.append(path(np.r_[(left*.40+right*.60),(left*.23+right*.77)[::-1]],light))
    for u in (.22,.58,.82):
        curve=left*(1-u)+right*u;pieces.append(path(curve[5:-4:4], 'none',dark if u<.6 else trim,1.1,False))
    pieces.append(path([left[-3],right[-3]],'none',trim,2.8,False))
    # Torso is independently authored per family; its waist and neck are fitted to physical profile.
    upper=f.height_m-(f.thigh_m+f.shin_m+g['ankle_height']);head_h=upper*(.43 if f.age=='school_age' else .34);torso_h=upper-head_h*.92
    waist=r.wardrobe['geometry']['waist_half'];sx=2*waist*PPM/54;sy=torso_h*PPM/77;lean=P['lean'];pieces.append(group(A['torso'],hip[0],hip[1],sx,sy,lean,0,-23))
    neck=hip+np.array([math.sin(math.radians(lean))*torso_h*PPM,-math.cos(math.radians(lean))*torso_h*PPM]);hs=PPM*head_h/105;pieces.append(group(A['head'],*neck,hs,hs,lean*.2,45,101))
    arm=P['arms'][1];pieces.append(limb(arm,f.arm_radius_m,'arm',False));hand=Q(arm[2]);angle=math.degrees(math.atan2(arm[2][1]-arm[1][1],arm[2][0]-arm[1][0]))-90;scale=PPM*f.arm_radius_m/11;pieces.append(group(A['hand'],*hand,scale,scale,angle,0,-7))
    return ''.join(pieces),flags

def scene(records,arts,t,mode='walk'):
    elements=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><rect width="{W}" height="{H}" fill="#f2ebda"/>'];reports={}
    for i,(r,A) in enumerate(zip(records,arts)):
        col=i%3;row=i//3;x=col*400;y=row*540;ox=x+195;oy=y+494;pal=A['palette'];elements.append(f'<rect x="{x+6}" y="{y+6}" width="388" height="528" rx="12" fill="#f9f3e6" stroke="#cbbda4"/><path d="M{x+18} {oy}H{x+382}" stroke="#bba98e" stroke-width="2"/><ellipse cx="{ox}" cy="{oy+3}" rx="55" ry="6" fill="#bbaa8c" opacity=".32"/>')
        actual=mode if mode in r.gaits else 'walk';art,flags=actor(r,A,t,ox,oy,actual);reports[r.family.id]=flags;elements.append(art);elements.append(f'<text x="{x+20}" y="{y+28}" font-size="18" font-family="DejaVu Sans" font-weight="bold" fill="#4e382d">{escape(pal["name"])}</text><text x="{x+20}" y="{y+50}" font-size="13" font-family="DejaVu Sans" fill="#705e51">{r.family.height_m:.2f} m | {r.gaits[actual]["speed"]:.2f} m/s | {escape(r.wardrobe["kind"])} | {actual}</text><text x="{x+20}" y="{y+521}" font-size="12" font-family="DejaVu Sans" fill="#705e51">Side-view vector rig • review required</text>')
    return ''.join(elements)+'</svg>',reports

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--registry',type=Path,required=True);ap.add_argument('--art',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--frames',type=int,default=48);ap.add_argument('--mode',choices=('slow','walk','brisk','run'),default='walk');args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True);records=list(load(args.registry).values());arts=[load_art(r,args.art) for r in records];report={r.family.id:0 for r in records}
    proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','24','-i','-','-an','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(args.out/f'six_family_{args.mode}.mp4')],stdin=subprocess.PIPE)
    for i in range(args.frames):
        s,flags=scene(records,arts,i/24,args.mode);report={k:v+bool(flags[k]) for k,v in report.items()};png=cairosvg.svg2png(bytestring=s.encode());im=Image.open(io.BytesIO(png)).convert('RGB');proc.stdin.write(im.tobytes())
        if i in (0,12,24,36):im.save(args.out/f'pose_{i:02d}.png')
    proc.stdin.close();assert proc.wait()==0;(args.out/'render_report.json').write_text(json.dumps({'frames':args.frames,'flagged_frames':report,'artistic_acceptance':False},indent=2))
if __name__=='__main__':main()
