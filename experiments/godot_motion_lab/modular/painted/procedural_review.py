"""Procedural SVG body, garment and limb rendering on registered gait. Optional identity head art."""
import argparse,base64,json,math,subprocess
from dataclasses import asdict
from pathlib import Path
import numpy as np
import cairosvg
from PIL import Image
from family_registry import load
from family_gait import pose,rot
from family_cloth import cloth_pose
from fillet_joint import fillet_grid
from procedural_tailor import Design,from_record,draft,upper,fitted_record,design_for
W,H,S=1200,1080,250

def shade(c,m):return '#'+''.join(f'{max(0,min(255,round(int(c[i:i+2],16)*m))):02x}' for i in (1,3,5))
def xy(p):return f'{p[0]:.2f},{p[1]:.2f}'
def poly(v):return 'M'+' L'.join(map(xy,v))+' Z'
def smooth(v):
    v=np.asarray(v);s='M'+xy(v[0])
    for i in range(len(v)-1):
        p,q=v[i:i+2];a=p+(q-v[max(0,i-1)])/6;b=q-(v[min(len(v)-1,i+2)]-p)/6;s+=' C'+xy(a)+' '+xy(b)+' '+xy(q)
    return s

def actor(r,pal,b,d,t,mode,ox,oy,head=None,sewn=None,covered=False, *, metric=None, view="side_right", appearance=None, accessories=None, cut=None, donor=""):
    if metric is not None and (metric.family_id != r.family.id or metric.mode != mode or metric.time != t):raise ValueError("pose/actor mismatch")
    if view != "side_right":
        if view != "front" or metric is None or appearance is None or not covered or sewn is not None:raise ValueError("front requires shared metric pose, directional art and covered garment")
        from directional_render import front_actor
        return front_actor(r,pal,b,d,metric,ox,oy,S,appearance,accessories or {},cut,donor)
    directional=appearance is not None
    if directional and metric is None:raise ValueError("directional art requires shared metric pose")
    accessories=accessories or {}
    f=r.family;g=r.gaits[mode];P=metric.sagittal() if metric is not None else pose(r,t,mode);lean=math.radians(P['lean']);phase=P['phase'];Q=lambda v:np.array([ox+S*(v[0]-P['root']),oy+S*v[1]]);hip=np.array(P['hip']);T=lambda x,y:Q(hip+rot(x,y,lean));ink=pal['ink'];skin=pal['skin'];cloth=pal['cloth'];trim=pal['trim'];out=[];flags=[]
    def fill(path,c,stroke=ink,w=1.5):out.append(f'<path d="{path}" fill="{c}" stroke="{stroke}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>')
    def line(v,c,w=1.2):fill(smooth(v),'none',c,w)
    def grad(tag,c):
        ident=f.id+tag;out.append(f'<defs><linearGradient id="{ident}"><stop stop-color="{shade(c,.76)}"/><stop offset=".45" stop-color="{shade(c,1.13)}"/><stop offset="1" stop-color="{shade(c,.87)}"/></linearGradient></defs>');return 'url(#'+ident+')'
    cg=grad('cloth',cloth);texture=None
    if cut:
        from hybrid_texture import overlay
        texture=True
    if directional:
        from directional_material import SkinMaterial
        from directional_art import neck_svg,head_svg
        from directional_shapes import side_hand,sleeve_side
        material=SkinMaterial.from_palette(pal);tag=r.family.id+'_side_'
        out.append('<defs>'+material.gradient(tag+'skin')+material.gradient(tag+'far',True)+'</defs>');sg='url(#'+tag+'skin)';dg='url(#'+tag+'far)'
    else:sg=grad('skin',skin);dg=grad('far',shade(skin,.80))
    from covered_garment import leg_profile,foot_polygon
    def limb(points,kind):
        rad=b.arm_radius if kind=='arm' else b.leg_radius;profile=np.interp(np.linspace(0,1,49),[0,.18,.49,.62,.90,1],[.96,1,.76,.82,.58,.51]) if kind=='arm' else leg_profile();L,R,bad,_=fillet_grid(points,np.stack((-rad*profile,rad*profile),axis=1));flags.extend([kind+'_bend'] if bad else []);return np.array([Q(v) for v in L]),np.array([Q(v) for v in R])
    def foot(leg,far):
        a=Q(leg['points'][-1]);h=g['ankle_height'];heel=g['foot_heel'];toe=g['foot_toe'];F=lambda x,y:a+S*np.array(rot(x,y,leg['pitch']));v=[Q(v) for v in foot_polygon(leg,g)];fill(poly(v),dg if far else sg);line([F(-heel,h*.84),F(toe*.5,h*.90),F(toe,h*.84)],trim,2.6);line([F(-heel*.35,-h*.22),F(toe*.05,h*.42),F(toe*.44,h*.74)],trim,3.5)
    def arm(i):
        far=i==0;L,R=limb(P['arms'][i],'arm');m=(L+R)/2;u=m[-1]-m[-2];u/=np.linalg.norm(u);n=np.array([u[1],-u[0]]);e=m[-1];hw=S*b.hand_width/2;hl=S*b.hand_length
        if directional:
            out.append(side_hand(L,R,b,S,material,dg if far else sg,1 if i==0 else -1))
            out.append(sleeve_side(L,R,b,d,S,shade(cloth,.83) if far else cg,ink,shade(cloth,.68)))
            return
        hand=[e-u*hl*.16-n*hw*.55,e+u*hl*.3-n*hw,e+u*hl*.84-n*hw*.70,e+u*hl+n*hw*.12,e+u*hl*.8+n*hw*.8,e+u*hl*.32+n*hw,e-u*hl*.14+n*hw*.55];fill(smooth(hand)+' Z',dg if far else sg);fill(poly(np.r_[L,R[::-1]]),dg if far else sg)
        k=max(5,int(24*d.sleeve_fraction));l=L[:k].copy();rr=R[:k].copy();c=(l+rr)/2;l=c+(l-c)*1.30;rr=c+(rr-c)*1.30;u=c[1]-c[0];u/=np.linalg.norm(u);cap=c[0]-u*S*b.arm_radius*.65;boundary=np.r_[[cap],l,rr[::-1],[cap]];fill(smooth(boundary)+' Z',shade(cloth,.72) if far else cg);line([l[-1],c[-1]+u*2,rr[-1]],shade(cloth,.62),1.5)
    for i,leg in enumerate(P['legs']):
        foot(leg,i==0);L,R=limb(leg['points'],'leg');fill(poly(np.r_[L,R[::-1]]),dg if i==0 else sg)
    arm(0)
    if covered:
        if sewn is not None:raise ValueError('select one lower garment renderer')
        from covered_garment import garment
        LL,RR,hem,issues,_=garment(r,dict(P,mode=mode),b,d);flags.extend(issues)
        L=np.array([Q(v) for v in LL]);R=np.array([Q(v) for v in RR]);hem=np.array([Q(v) for v in hem])
        # Maintain the legacy waist row index for belt and fold rendering.
        L=np.r_[L[:1],L];R=np.r_[R[:1],R]
        stations=upper(b,d);back=[T(-l,y) for y,l,rr in stations];front=[T(rr,y) for y,l,rr in stations];back[-1]=L[1];front[-1]=R[1];rev=smooth(front[::-1])
        bottom=' Q'+xy(hem[0])+' '+xy(hem[1])+' Q'+xy(hem[2])+' '+xy(hem[3])+' Q'+xy(hem[4])+' '+xy(hem[5])
        outline=smooth(back)+' L'+' L'.join(map(xy,L[2:]))+bottom+' L'+' L'.join(map(xy,R[-2:0:-1]))+rev[rev.index(' C'):]+' Z'
    else:
        L,R,issues,_,_=cloth_pose(fitted_record(r,b,d),P,mode);flags.extend(issues);L=np.array([Q(v) for v in L]);R=np.array([Q(v) for v in R]);stations=upper(b,d);back=[T(-l,y) for y,l,rr in stations];front=[T(rr,y) for y,l,rr in stations];back[-1]=L[1];front[-1]=R[1];rev=smooth(front[::-1]);outline=smooth(back)+' L'+' L'.join(map(xy,L[2:]))+' L'+' L'.join(map(xy,R[:0:-1]))+rev[rev.index(' C'):]+' Z'
    if directional:
        n=T(*r.sockets['neck']);hh=b.head_height*S;hw=hh*.78
        out.append(head_svg(*n,hh,hw,material,pal,'side_right',appearance,accessories,metric.phase,layer='back'))
        out.append(neck_svg(*n,hh,hw,material,'side_right'))
    if sewn is None:
        fill(outline,cg)
        if texture:
            pts=np.vstack((L,R,back,front));lo=pts.min(axis=0)-4;hi=pts.max(axis=0)+4
            out.append(overlay(f.id+'side_fabric',outline,cloth,cut.textile,donor,(*lo,*(hi-lo))))
        if cut and cut.detail in ('vest','overlap','wrap'):
            a=T(-b.neck*.45,-b.torso);c=T(b.chest*.14,-b.torso*.62);e=T(b.waist*.24,-b.torso*.03)
            fill('M'+xy(a)+' Q'+xy(c)+' '+xy(e)+' L'+xy(T(-b.waist*.24,-b.torso*.03))+' Q'+xy(T(-b.chest*.40,-b.torso*.63))+' '+xy(a)+' Z',shade(cloth,.80),shade(cloth,.64),1.1)
            line([a,c,e],trim,1.5)
    else:
        from sewn_review import draw_lower
        raw,faces,n=sewn;out.append(draw_lower(raw,faces,n,Q,hip,cloth,ink));top=raw[:n];L[1]=Q(hip+np.array([top[:,0].min(),0.]));R[1]=Q(hip+np.array([top[:,0].max(),0.]));back[-1]=L[1];front[-1]=R[1];rev=smooth(front[::-1]);fill(smooth(back)+' L'+xy(front[-1])+rev[rev.index(' C'):]+' Z',cg)
    if sewn is None:
        for u in (.21,.42,.69,.84):
            v=[]
            for k in range(2,len(L),5):
                z=k/(len(L)-1);x=u+.018*math.sin(phase+z*5)*math.sin(math.pi*z);v.append(L[k]+(R[k]-L[k])*x)
            line(v,shade(cloth,.75 if u in (.21,.69) else 1.16),1.25)
        line([L[-1]*.98+L[-3]*.02,(L[-1]+R[-1])/2,R[-1]*.98+R[-3]*.02],shade(cloth,.65),2) if not covered else fill('M'+xy(hem[1])+' Q'+xy(hem[2])+' '+xy(hem[3]),'none',shade(cloth,.65),1.5)
    line([T(-b.chest*.26,-b.torso*.73),T(-b.chest*.30,-b.torso*.48),T(-b.waist*.22,-b.torso*.14)],shade(cloth,.73),1.7);line([T(b.chest*.28,-b.torso*.75),T(b.chest*.31,-b.torso*.42),T(b.waist*.18,-b.torso*.12)],shade(cloth,1.17),1.7)
    belt=np.array([L[1],R[1]]);dv=T(0,-b.torso*.065)-T(0,0)
    if not directional or 'belt' in accessories:
        belt_color=accessories['belt'].color if directional else trim
        if directional:dv*=accessories['belt'].size
        fill(poly([belt[0]+dv,belt[1]+dv,belt[1]-dv*.3,belt[0]-dv*.3]),belt_color);line([belt[0]+dv*.55,belt[1]+dv*.55],shade(belt_color,1.35),1.2)
    n=T(*r.sockets['neck']);line([T(-b.neck*.45,-b.torso),T(0,-b.torso*.955),T(b.neck*.45,-b.torso)],shade(cloth,.58),2);hh=b.head_height*S;hw=hh*(head[1]/head[2] if head else .79)
    if directional:out.append(head_svg(*n,hh,hh*.78,material,pal,'side_right',appearance,accessories,metric.phase,layer='front'))
    elif head:out.append(f'<image x="{n[0]-hw*.48:.2f}" y="{n[1]-hh*.92:.2f}" width="{hw:.2f}" height="{hh:.2f}" href="data:image/png;base64,{head[0]}"/>')
    else:
        x,y=n;fill(f'M{x-hw*.38},{y} Q{x-hw*.63},{y-hh*.75} {x-hw*.1},{y-hh*.93} Q{x+hw*.48},{y-hh*.95} {x+hw*.43},{y-hh*.49} L{x+hw*.58},{y-hh*.34} Q{x+hw*.47},{y-hh*.24} {x+hw*.30},{y-hh*.24} Q{x+hw*.21},{y-hh*.08} {x+hw*.06},{y} Z',sg);fill(f'M{x-hw*.40},{y-hh*.20} Q{x-hw*.72},{y-hh*.95} {x},{y-hh*.99} Q{x+hw*.48},{y-hh*.99} {x+hw*.40},{y-hh*.65} Q{x-hw*.18},{y-hh*.80} {x-hw*.19},{y-hh*.25} Z',pal['hair']);out.append(f'<ellipse cx="{x+hw*.24}" cy="{y-hh*.53}" rx="{hw*.07}" ry="{hh*.06}" fill="{ink}"/>')
    arm(1);return ''.join(out),flags

def render(records,art,heads,t,mode,sewn=None,covered=False):
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}"><rect width="100%" height="100%" fill="#f6efe1"/>'];flags=[]
    for j,r in enumerate(records):
        x=j%3*400;y=j//3*540;actual=mode if mode in r.gaits else 'walk';pal=json.loads((art/r.family.id/'palette.json').read_text());b=from_record(r);s,f=actor(r,pal,b,design_for(r),t,actual,x+195,y+488,heads.get(r.family.id),None if sewn is None else sewn[r.family.id],covered);flags.extend((r.family.id,z) for z in f);out.append(f'<rect x="{x+6}" y="{y+6}" width="388" height="528" rx="10" fill="#faf5e9" stroke="#d7c9b3"/><path d="M{x+15},{y+488}h370" stroke="#c8b79f"/><text x="{x+18}" y="{y+30}" font-size="18" fill="#564234">{r.family.id.split("_illustrated")[0].replace("_"," ")} / {actual}</text>'+s+f'<text x="{x+18}" y="{y+521}" font-size="14" fill="#665747">{"Covered curved-hem diagnostic" if covered else "Procedural tailoring diagnostic"}</text>')
    return ''.join(out)+'</svg>',flags

def main():
    a=argparse.ArgumentParser();a.add_argument('--registry',type=Path,required=True);a.add_argument('--art',type=Path,required=True);a.add_argument('--heads',type=Path);a.add_argument('--out',type=Path,required=True);a.add_argument('--frames',type=int,default=24);a.add_argument('--covered',action='store_true');args=a.parse_args();args.out.mkdir(parents=True,exist_ok=True);records=list(load(args.registry).values());heads={}
    if args.heads:
        for r in records:
            p=args.heads/r.family.id/'head.png';im=Image.open(p);heads[r.family.id]=(base64.b64encode(p.read_bytes()).decode(),*im.size)
    patterns={r.family.id:{'body':asdict(from_record(r)),'draft':draft(from_record(r),design_for(r),r.wardrobe['geometry']['length'])} for r in records};(args.out/'patterns.json').write_text(json.dumps(patterns,indent=2));report={}
    for mode in ('walk','run'):
        p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-vcodec','png','-framerate','24','-i','-','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(args.out/f'{mode}.mp4')],stdin=subprocess.PIPE);flags=[]
        for i in range(args.frames):
            svg,e=render(records,args.art,heads,i/24,mode,covered=args.covered);flags.extend(e);png=cairosvg.svg2png(bytestring=svg.encode());p.stdin.write(png)
            if i in (0,8,16):(args.out/f'{mode}_{i:03d}.png').write_bytes(png)
        p.stdin.close();assert p.wait()==0;report[mode]={'frames':args.frames,'flags':flags}
    (args.out/'report.json').write_text(json.dumps(report,indent=2));print(report)
if __name__=='__main__':main()
