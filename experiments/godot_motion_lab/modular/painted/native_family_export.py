"""Export six-family native 2D indexed mesh playback; private textures are inputs.
No pre-rendered frame images. Metres remain canonical until camera projection.
"""
import argparse,json,math,shutil
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from family_registry import load
from family_gait import pose,rot
from family_cloth import cloth_pose
from fillet_joint import fillet_grid

W,H,PPM=1200,1080,250

def strip_mesh(L,R,phase=0.,fold=False,columns=5):
    L=np.asarray(L,float);R=np.asarray(R,float);n=len(L)
    if L.shape!=R.shape or n<2:raise ValueError('invalid strip')
    verts=[];uv=[];indices=[]
    for i,(a,b) in enumerate(zip(L,R)):
        v=i/(n-1)
        for j in range(columns):
            u=j/(columns-1);verts.append((a+(b-a)*u).tolist())
            # Interior material coordinates move smoothly; edges and stitched hem locked.
            du=.034*math.sin(math.pi*u)*math.sin(math.pi*v)**2*math.sin(phase-.8+v*4) if fold else 0.
            uv.append([u+du,v])
    for i in range(n-1):
        for j in range(columns-1):
            a=i*columns+j;b=a+1;c=a+columns;d=c+1;indices.extend([a,b,d,a,d,c])
    return verts,uv,indices

def quad(anchor,angle,scale,source_box,pivot):
    x,y,w,h=source_box; px,py=pivot; sx,sy=scale
    return [[anchor[0]+a,anchor[1]+b] for a,b in (rot((u-px)*sx,(v-py)*sy,angle) for u,v in [(x,y),(x+w,y),(x+w,y+h),(x,y+h)])]

def command(tex,vertices,uv,indices,tint=1.):
    a=np.asarray(vertices,float);u=np.asarray(uv,float);idx=np.asarray(indices,int)
    if not np.isfinite(a).all() or not np.isfinite(u).all() or np.any(u<-.0001) or np.any(u>1.0001) or min(idx)<0 or max(idx)>=len(a):raise ValueError('invalid mesh')
    tri=a[idx.reshape(-1,3)];d=tri[:,1]-tri[:,0];e=tri[:,2]-tri[:,0];area=d[:,0]*e[:,1]-d[:,1]*e[:,0]
    if np.any(abs(area)<1e-8) or not (np.all(area>0) or np.all(area<0)):raise ValueError('degenerate or inverted mesh '+tex)
    return {'texture':tex,'vertices':np.round(a,4).tolist(),'uv':np.round(u,6).tolist(),'indices':list(map(int,idx)),'tint':tint}

def actor(r,meta,t,mode,ox,oy):
    f=r.family;g=r.gaits[mode];P=pose(r,t,mode);phase=P['phase'];Q=lambda v:np.asarray([ox+PPM*(v[0]-P['root']),oy+PPM*v[1]])
    commands=[];issues=[];prefix=f.id+'/'
    def mesh(slot,L,R,far=False,fold=False):
        vertices,uv,idx=strip_mesh(L,R,phase,fold);commands.append(command(prefix+slot,vertices,uv,idx,.80 if far else 1.))
    def sprite(slot,anchor,angle,scale,pivot=None,far=False):
        m=meta[slot];v=quad(anchor,angle,scale,m['box'],pivot or m['pivot']);commands.append(command(prefix+slot,v,[[0,0],[1,0],[1,1],[0,1]],[0,1,2,0,2,3],.80 if far else 1.))
    def limb(points,rad,kind,far):
        ts=np.linspace(0,1,49);profile=np.interp(ts,[0,.18,.49,.62,.90,1],[.88,1,.77,.82,.56,.50] if kind=='arm' else [.96,1,.72,.78,.56,.48]);radii=np.stack((-rad*profile,rad*profile),axis=1)
        L,R,bad,_=fillet_grid(np.asarray(points),radii)
        if bad:issues.append(kind+'_corrective_required')
        l=np.array([Q(p) for p in L]);rr=np.array([Q(p) for p in R]);mesh(kind,l,rr,far)
        if kind=='arm':
            # Sleeve shares the same rows, with short authored proximal overlap.
            n=15;u=l[:n].copy();v=rr[:n].copy();m=(u+v)/2;u=m+(u-m)*1.17;v=m+(v-m)*1.17
            u[0]=m[0]+(u[0]-m[0])*.68;v[0]=m[0]+(v[0]-m[0])*.68
            # Add a shared underlap row rather than a floating shoulder patch.
            u=np.vstack((u[0]-(m[2]-m[0])*.6,u));v=np.vstack((v[0]-(m[2]-m[0])*.6,v));mesh('sleeve',u,v,far,True)
    def arm(i):
        far=i==0;pts=P['arms'][i];hand=Q(pts[-1]);angle=math.atan2(pts[-1][1]-pts[-2][1],pts[-1][0]-pts[-2][0])-math.pi/2;sc=PPM*f.arm_radius_m/11
        # Distal artwork overlaps the same wrist socket, then the skin mesh covers its cuff.
        sprite('hand',hand,angle,(sc,sc),far=far);limb(pts,f.arm_radius_m,'arm',far)
    for i,leg in enumerate(P['legs']):
        far=i==0;ankle=Q(leg['points'][-1]);fs=PPM*(g['foot_heel']+g['foot_toe'])/49;fy=PPM*g['ankle_height']/23;ax=-17+49*g['foot_heel']/(g['foot_heel']+g['foot_toe']);sprite('foot',ankle,leg['pitch'],(fs,fy),(ax,-17),far);limb(leg['points'],f.leg_radius_m,'leg',far)
        if leg['limit_exceeded']:issues.append('knee_limit')
    arm(0)
    L,R,flags,_,_=cloth_pose(r,P,mode);issues.extend(flags);mesh('garment',[Q(p) for p in L],[Q(p) for p in R],False,True)
    hip=Q(P['hip']);lean=math.radians(P['lean']);neck=Q((P['hip'][0]+rot(*r.sockets['neck'],lean)[0],P['hip'][1]+rot(*r.sockets['neck'],lean)[1]));torso_h=abs(r.sockets['neck'][1]);waist=r.wardrobe['geometry']['waist_half'];sx=2*waist*PPM/54;sy=torso_h*PPM/77
    # Neck sits below the top edge of the head by a calibrated overlap.
    hm=meta['head'];height=max(.16,f.height_m-(f.thigh_m+f.shin_m+g['ankle_height'])-torso_h);hs=PPM*height/hm['crown_to_socket'];sprite('head',neck+np.asarray([0,3]),lean*.20,(hs,hs))
    sprite('torso',hip,lean,(sx,sy));arm(1)
    return commands,issues

def fixture_textures(records,dest):
    """Public test-only colored textures. No private illustrations included."""
    out={}
    for i,r in enumerate(records):
        d=dest/r.family.id;d.mkdir(parents=True,exist_ok=True);meta={}
        for j,slot in enumerate(('head','torso','hand','foot','arm','leg','garment','sleeve')):
            im=Image.new('RGBA',(64,64),(90+i*20,90+j*13,180-i*12,255));dr=ImageDraw.Draw(im);dr.line((4,4,59,59),fill=(230,180,100,255),width=5);im.save(d/(slot+'.png'))
            box,pivot=({'head':([0,0,64,64],[32,61]),'torso':([-45,-106,90,100],[0,-23]),'hand':([-14,-10,30,37],[0,-7]),'foot':([-20,-22,58,30],[0,-17])}).get(slot,([0,0,64,64],[0,0]));meta[slot]={'box':box,'pivot':pivot,'crown_to_socket':61}
        out[r.family.id]=meta
    return out

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--registry',type=Path,required=True);ap.add_argument('--texture-root',type=Path);ap.add_argument('--metadata',type=Path);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--frames',type=int,default=48);ap.add_argument('--fps',type=int,default=24);ap.add_argument('--fixture',action='store_true');a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True);dest=a.out/'textures';records=list(load(a.registry).values())
    if a.fixture:meta=fixture_textures(records,dest)
    else:
        if not a.texture_root or not a.metadata:raise ValueError('missing private texture data')
        meta=json.loads(a.metadata.read_text());shutil.copytree(a.texture_root,dest,dirs_exist_ok=True)
    modes={};report={}
    for mode in ('walk','run'):
        frames=[];report[mode]={r.family.id:0 for r in records}
        for i in range(a.frames):
            cmds=[];labels=[]
            for j,r in enumerate(records):
                actual=mode if mode in r.gaits else 'walk';x=j%3*400;y=j//3*540;c,issues=actor(r,meta[r.family.id],i/a.fps,actual,x+195,y+494);cmds.extend(c);report[mode][r.family.id]+=bool(issues);labels.append({'name':r.family.id.split('_illustrated')[0].replace('_',' '),'mode':actual,'x':x+20,'y':y+28})
            frames.append({'commands':cmds,'labels':labels})
        modes[mode]=frames
    if any(v for d in report.values() for v in d.values()):raise ValueError('unresolved geometry flags '+str(report))
    data={'schema':'grace_native_mesh_v1','width':W,'height':H,'fps':a.fps,'fixture':a.fixture,'modes':modes,'report':report}
    (a.out/'mesh_frames.json').write_text(json.dumps(data,separators=(',',':')));(a.out/'mesh_report.json').write_text(json.dumps(report,indent=2))
    src=Path(__file__).parent
    for name,target in [('native_family.gd','native_family.gd'),('native_family_project.godot','project.godot'),('native_family.tscn','native_family.tscn')]:shutil.copy2(src/name,a.out/target)
    print('exported',len(records),'families',a.frames*2,'frames',sum(len(f['commands']) for fs in modes.values() for f in fs),'mesh commands')
if __name__=='__main__':main()
