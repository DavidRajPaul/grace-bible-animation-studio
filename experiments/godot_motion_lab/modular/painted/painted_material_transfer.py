"""Experimental reuse of illustrated material swatches on calibrated silhouettes.
Retains all target alpha, texture sizes and UVs. Not independently painted anatomy.
Input source artwork must be authorized; no artwork is bundled with this code.
"""
import argparse,json,hashlib,shutil
from pathlib import Path
import cv2,numpy as np
from PIL import Image

DONORS={'torso':('torso',0.,1.),'arm':('forearm',.08,.94),'leg':('shin',.04,.96),'garment':('rear',.07,.96),'sleeve':('sleeve',.02,.82),'hand':('relaxed',0.,1.),'foot':('foot',0.,1.)}

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rgba(p):return np.array(Image.open(p).convert('RGBA'))
def rgb(h):return np.array([int(h[i:i+2],16) for i in (1,3,5)],np.float32)

def row_bounds(mask):
    ys=np.flatnonzero(mask.any(1))
    if not len(ys):raise ValueError('empty painted material')
    l=[];r=[]
    for y in ys:
        xs=np.flatnonzero(mask[y]);l.append(xs[0]);r.append(xs[-1])
    return ys,np.array(l),np.array(r)

def map_material(source,target,start=0.,end=1.,edge_inset=0.):
    """Map normalized row coordinates from source into target; preserve target alpha."""
    sy,sl,sr=row_bounds(source[:,:,3]>180);ty,tl,tr=row_bounds(target[:,:,3]>180)
    h,w=target.shape[:2];Y,X=np.mgrid[:h,:w].astype(np.float32)
    # Source silhouette may be concave: interpolate bounds and reject transparent samples.
    y0,y1=sy[0]+start*(sy[-1]-sy[0]),sy[0]+end*(sy[-1]-sy[0]);v=np.clip((Y-ty[0])/max(1,ty[-1]-ty[0]),0,1);my=y0+v*(y1-y0)
    l=np.interp(Y[:,0],ty,tl)[:,None];r=np.interp(Y[:,0],ty,tr)[:,None];u=np.clip((X-l)/np.maximum(r-l,1),0,1)
    a=np.interp(my[:,0],sy,sl)[:,None];b=np.interp(my[:,0],sy,sr)[:,None];mx=a+(b-a)*(edge_inset+(1-2*edge_inset)*u)
    out=cv2.remap(source,mx.astype(np.float32),my.astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    return out

def recolor(painted,target,slot,palette,design='painted_vest'):
    """Preserve source local contrast and line work; retain family palette and skin tone."""
    s=painted[:,:,:3].astype(np.float32);t=target[:,:,:3].astype(np.float32);mask=(painted[:,:,3]>200)&(target[:,:,3]>180)
    # HSV classification retains brown leather strap detail on the sandal and dark ink.
    hsv=cv2.cvtColor(s/255,cv2.COLOR_RGB2HSV);lum=s@np.array([.2126,.7152,.0722],np.float32)
    if not mask.any():raise ValueError('no material correspondence')
    body=slot in ('arm','leg','hand','foot');skin=(hsv[:,:,0]>10)&(hsv[:,:,0]<48)&(hsv[:,:,1]>.32)&(lum>85)
    if slot in ('arm','leg','hand'):skin=lum>75
    # For foot, dark strap pixels should stay brown. For torso and garment recolor fabric.
    if slot=='foot':skin &= (s[:,:,0]>160)&(s[:,:,1]>95)
    if body:
        tskin=np.median(t[(target[:,:,3]>180)&(t[:,:,0]>160)&(t[:,:,1]>75)],axis=0) if np.any((target[:,:,3]>180)&(t[:,:,0]>160)&(t[:,:,1]>75)) else rgb(palette['skin'])
        base=np.median(s[mask&skin],axis=0) if (mask&skin).any() else np.median(s[mask],axis=0)
        # Skin matching is additive to preserve painted highlights and warm shadow hues.
        recol=s+(tskin-base);recol=np.where(skin[:,:,None],recol,s)
    else:
        color=rgb(palette['cloth']);mid=np.percentile(lum[mask],65);ratio=np.clip(lum/max(mid,1),.13,1.45)
        recol=color[None,None,:]*ratio[:,:,None]
        # Dark ink retains a warm neutral outline; highlight stays warm, not clipped white.
        dark=(lum<65);recol[dark]=s[dark]*.7+rgb(palette['ink'])*.3
        if slot=='torso' and design=='painted_vest':
            # Belt/vest maintain original material contrast using palette-relative mapping.
            leather=(lum<110)&(~dark);recol[leather]=rgb(palette['dark'])*np.clip(lum[leather,None]/90,.55,1.25)
        # High-frequency pigment variation from donor channels survives palette remap.
        recol+=.12*(s-lum[:,:,None])
    # Existing independently authored costume design is retained for non-vest torsos.
    if slot=='torso' and design=='original_pattern':
        smooth=cv2.GaussianBlur(lum,(0,0),7); detail=np.clip(lum-smooth,-26,26); shade=np.clip((smooth-np.median(smooth[mask]))*.23,-22,22)
        recol=t+(detail*.48+shade)[:,:,None]
    # Original target silhouette and anti-aliased alpha remain exact. Source holes fall back to target.
    mix=np.clip((painted[:,:,3].astype(np.float32)-90)/120,0,1)[:,:,None]*.94
    result=target.copy();result[:,:,:3]=np.clip(t*(1-mix)+recol*mix,0,255).astype(np.uint8);return result

def transfer(base,donor,art,out,designs=None):
    base,donor,art,out=map(Path,(base,donor,art,out));
    if base.resolve()==out.resolve() or base.resolve() in out.resolve().parents:raise ValueError('output must be separate from baseline')
    shutil.copytree(base,out,dirs_exist_ok=True);records=[];designs=designs or {}
    for family in sorted((base/'textures').iterdir()):
        if not family.is_dir():continue
        pal=json.loads((art/family.name/'palette.json').read_text())
        for slot,(name,start,end) in DONORS.items():
            design=designs.get(family.name,'original_pattern')
            if design not in ('painted_vest','original_pattern'):raise ValueError('unknown torso design')
            if slot=='torso' and design=='original_pattern':name,start,end='rear',.16,.78
            p=family/(slot+'.png');d=donor/(name+'.png');old=rgba(p);new=recolor(map_material(rgba(d),old,start,end,.035 if slot=='garment' else 0.),old,slot,pal,design);dest=out/'textures'/family.name/p.name
            if not np.array_equal(old[:,:,3],new[:,:,3]):raise AssertionError('alpha changed')
            Image.fromarray(new).save(dest);records.append({'family':family.name,'slot':slot,'source':name+'.png','source_sha256':digest(d),'before_sha256':digest(p),'after_sha256':digest(dest),'alpha_identical':True})
        assert digest(family/'head.png')==digest(out/'textures'/family.name/'head.png')
    assert digest(base/'mesh_frames.json')==digest(out/'mesh_frames.json')
    report={'status':'painted material retargeting; original target silhouettes and meshes unchanged; not independent painted artwork','source_mesh_sha256':digest(base/'mesh_frames.json'),'textures':records}
    (out/'material_transfer_report.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base',required=True);p.add_argument('--donor',required=True);p.add_argument('--art',required=True);p.add_argument('--out',required=True);p.add_argument('--designs');a=p.parse_args();print('transferred',len(transfer(a.base,a.donor,a.art,a.out,json.loads(Path(a.designs).read_text()) if a.designs else None)['textures']),'textures')
