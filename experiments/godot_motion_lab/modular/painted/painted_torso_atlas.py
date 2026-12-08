"""Calibrate independently painted torso atlas to existing metric rigs.

An opt-in asset replacement for review: preserves the head, leg, gait and
garment geometry. Only torso and arm-chain attachment change. Per-family
landmarks live in JSON. No approval claim.
"""
import argparse,json,math,shutil
from pathlib import Path
import numpy as np,cv2
from PIL import Image
from family_registry import load
from family_gait import pose,rot
from native_family_export import command,PPM

def isolate(sheet,c):
    x,y,X,Y=c['cell'];Y=min(Y,c['cut']);a=np.array(sheet.crop((x,y,X,Y)).convert('RGB'))
    bg=((a.min(2)>220)&(a.max(2).astype(int)-a.min(2)<30)).astype('uint8')
    n,l,_,_=cv2.connectedComponentsWithStats(bg,8); exterior=np.unique(np.r_[l[0],l[-1],l[:,0],l[:,-1]]);exterior=exterior[exterior!=0]
    mask=(~np.isin(l,exterior)).astype('uint8')*255
    n,l,stats,_=cv2.connectedComponentsWithStats(mask,8);mask=(l==1+np.argmax(stats[1:,cv2.CC_STAT_AREA])).astype('uint8')*255
    # Keep the belt and conceal the lower edge behind the matching skirt.
    fade=np.clip((Y-y-1-np.arange(Y-y))/12,0,1)[:,None];mask=(mask*fade).astype('uint8')
    return Image.fromarray(np.dstack([a,mask])),(x,y,X,Y)

def local_point(c,r,p):
    nx,ny=c['neck']; bx,by=c['belt']
    sy=abs(r.sockets['neck'][1])/(by-ny); sx=2*r.wardrobe['geometry']['waist_half']/c['belt_width']
    v=(p[1]-ny)/(by-ny);center=nx+(bx-nx)*v
    return (p[0]-center)*sx,(p[1]-by)*sy

def shape_torso(im,c,sleeve):
    a=np.array(im);x,y,_,_=c['cell'];yy,xx=np.indices(a.shape[:2]);cx,cy,rx,ry=c['armhole_fill'];u=(xx+x-cx)/rx;v=(yy+y-cy)/ry
    # An illustrated undershirt surface fills the armhole. Keep the drawn trim.
    mask=np.clip((1-u*u-v*v)*7,0,1)*(a[:,:,3]/255)
    src=np.array(sleeve.convert('RGB'));sh,sw=src.shape[:2]
    mx=np.clip((u*.5+.5)*(sw-1),0,sw-1).astype('float32');my=np.clip((v*.5+.5)*(sh-1)*.68,0,sh-1).astype('float32')
    fill=cv2.remap(src,mx,my,cv2.INTER_LINEAR).astype(float)
    shade=1-.22*np.clip(u*u+v*v,0,1)
    fill*=shade[:,:,None]
    a[:,:,:3]=np.clip(a[:,:,:3]*(1-mask[:,:,None])+fill*mask[:,:,None],0,255).astype('uint8')
    if 'child_chest_correction' in c:
        q=c['child_chest_correction'];w=np.clip((xx+x-q['start_x'])/(q['end_x']-q['start_x']),0,1)
        offset=q['strength']*np.exp(-((yy+y-q['center_y'])/q['spread_y'])**2)*w
        a=cv2.remap(a,(xx+offset).astype('float32'),yy.astype('float32'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    return Image.fromarray(a)

def recolor(im,target):
    a=np.array(im.convert('RGBA'));rgb=a[:,:,:3];mask=a[:,:,3]>220
    hsv=cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV).astype(float)
    t=cv2.cvtColor(np.uint8([[target]]),cv2.COLOR_RGB2HSV)[0,0].astype(float)
    mid=np.median(hsv[mask],axis=0)
    dh=(t[0]-mid[0]+90)%180-90
    hsv[:,:,0]=(hsv[:,:,0]+dh)%180
    hsv[:,:,1]=np.clip(hsv[:,:,1]+.75*(t[1]-mid[1]),0,255)
    hsv[:,:,2]=np.clip(hsv[:,:,2]+.65*(t[2]-mid[2]),0,255)
    a[:,:,:3]=cv2.cvtColor(hsv.astype('uint8'),cv2.COLOR_HSV2RGB)
    return Image.fromarray(a)

def apply(project,registry,atlas,calibration,out):
    project,out=Path(project),Path(out)
    if project.resolve()==out.resolve():raise ValueError('do not overwrite baseline')
    shutil.copytree(project,out,dirs_exist_ok=True)
    sheet=Image.open(atlas).convert('RGB');cfg=json.loads(Path(calibration).read_text())
    records=list(load(registry).values());data=json.loads((project/'mesh_frames.json').read_text())
    if data.get('fixture') is not False:raise ValueError('actual art required')
    crops={}
    for r in records:
        fid=r.family.id;c=cfg[fid];im,box=isolate(sheet,c);d=out/'textures'/fid;crops[fid]=box
        color=sheet.getpixel(tuple(c['sample']))
        for slot in ('garment','sleeve'):
            path=d/(slot+'.png');recolor(Image.open(path),color).save(path)
        shape_torso(im,c,Image.open(d/'sleeve.png')).save(d/'torso.png')
    for mode,frames in data['modes'].items():
        for i,fr in enumerate(frames):
            for j,r in enumerate(records):
                fid=r.family.id;c=cfg[fid];actual=fr['labels'][j]['mode'];P=pose(r,i/data['fps'],actual);ox=j%3*400+195;oy=j//3*540+494
                def Q(p):return np.array([ox+PPM*(p[0]-P['root']),oy+PPM*p[1]])
                hip=Q(P['hip']);lean=math.radians(P['lean'])
                def project(p):return (hip+PPM*np.asarray(rot(*local_point(c,r,p),lean))).tolist()
                x,y,X,Y=crops[fid];v=[project(p) for p in [(x,y),(X,y),(X,Y),(x,Y)]]
                shoulder=hip+PPM*np.array(rot(*local_point(c,r,c['shoulder']),lean))
                delta=shoulder-Q(P['shoulder'])
                for k,cmd in enumerate(fr['commands']):
                    family,slot=cmd['texture'].split('/')
                    if family!=fid:continue
                    if slot=='torso':fr['commands'][k]=command(cmd['texture'],v,[[0,0],[1,0],[1,1],[0,1]],[0,1,2,0,2,3])
                    elif slot in ('arm','sleeve','hand'):
                        cmd['vertices']=np.round(np.asarray(cmd['vertices'])+delta,4).tolist()
    (out/'mesh_frames.json').write_text(json.dumps(data,separators=(',',':')))
    (out/'torso_review_report.json').write_text(json.dumps({'families':list(cfg),'asset_status':'review_required','head_and_leg_geometry_unchanged':True,'artistic_acceptance':False},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('project','registry','atlas','calibration','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();apply(a.project,a.registry,a.atlas,a.calibration,a.out)
