#!/usr/bin/env python3
"""Slice isolated artist-painted parts. Requires Pillow, numpy, scipy.
Config: {id, status, parts:[{id,box:[x0,y0,x1,y1], tintChannel, referenceColor,
 pivotNormalized, endNormalized, attachJoint, endJoint, slot, variant, view, zIndex, meshGrid, ...}]}.
Boxes are exclusive pixel bounds; pivots are relative to the *padded output crop*.
Without config, connected components are named uncalibrated_N and require review.
White matte removal is exterior-only; on white interior next to exterior (e.g. white cloth)
provide a separately painted alpha mask / transparent source instead of relying on color key.
"""
import argparse,json,re
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

SLOTS={'body':['torso','neck','upperArm','forearm','thigh','shin','hands','feet','nails'], 'face':['headBase','ears','eyes','eyebrows','nose','mouth','ageOverlay'], 'hair':['hairBack','hairFront','beard'], 'clothing':['topTorso','sleeve','bottomPelvis','bottomThigh','bottomShin','belt','outerRobe','footwear','hat']}
EXP=['neutral','happy','sad','angry','scared','surprised','confused','sarcastic','embarrassed','laughing']; VISEMES=['A','E','I','O','U','MBP']

def dematte(im,white_threshold=252):
    rgba=np.asarray(im.convert('RGBA'),dtype=np.float32)/255
    if np.any(rgba[:,:,3]<.999):return im.convert('RGBA')
    rgb=rgba[:,:,:3]; bright=rgb.min(2)>=white_threshold/255
    lab,_=ndi.label(bright); outside=np.unique(np.r_[lab[0],lab[-1],lab[:,0],lab[:,-1]]); outside=outside[outside!=0]
    exterior=np.isin(lab,outside)
    # Find opaque colors inside eroded nonwhite silhouette; estimate coverage for 1-2px AA boundary.
    inside=~exterior; solid=ndi.binary_erosion(inside,iterations=2)
    if not solid.any():solid=inside
    if not solid.any():return Image.new('RGBA',im.size)
    _,ix=ndi.distance_transform_edt(~solid,return_indices=True); prior=rgb[ix[0],ix[1]]
    boundary=inside & ~solid; den=((1-prior)**2).sum(2); a=np.clip(((1-rgb)*(1-prior)).sum(2)/np.maximum(den,1e-6),0,1)
    # Do not key bright internal artwork; only estimate within exterior-adjacent boundary.
    alpha=np.where(exterior,0,np.where(boundary & (den>.025),a,1))
    fg=np.clip((rgb-(1-alpha[:,:,None]))/np.maximum(alpha[:,:,None],1e-6),0,1)
    # At partially covered exterior pixels use a nearest-solid color estimate to avoid pale matte fringes.
    fg=np.where((boundary & (alpha<.94))[...,None],prior,fg)
    return Image.fromarray(np.round(np.dstack([fg,alpha])*255).astype('uint8'),'RGBA')

def layers(im,reference=None,tint=True):
    a=np.asarray(im.convert('RGBA'),dtype=np.float32)/255; rgb=a[:,:,:3]; alpha=a[:,:,3]
    # Base owns silhouette alpha. Ink overlays inside it: opaque dark line pixels retain original RGB;
    # intermediate shading is represented by neutral black opacity relative to reference luminance.
    if not tint:
        base=np.zeros_like(a); ink=a.copy(); return tuple(Image.fromarray(np.uint8(np.round(z*255))) for z in (base,ink))
    ref=np.array([int(reference[i:i+2],16)/255 for i in (1,3,5)]) if reference else np.median(rgb[alpha>.85],axis=0) if np.any(alpha>.85) else np.ones(3)
    lum=lambda x:x@np.array([.2126,.7152,.0722]); r=max(float(lum(ref)),.05); l=lum(rgb)
    darkness=np.clip(1-l/r,0,1); line=np.clip((darkness-.45)/.28,0,1)
    # Apply ink with source alpha via source-atop in the runtime, so base and ink cannot expand coverage.
    shade=np.clip(darkness,0,.62); opacity=np.maximum(line,shade); ink_rgb=np.where((line>0)[...,None],rgb,0)
    # Highlights represented by a light overlay instead of changing the base mask.
    highlight=np.clip((l-r)/max(1-r,.05),0,.75); ink_rgb=np.where((highlight>.01)[...,None],1,ink_rgb); opacity=np.where(highlight>.01,highlight,opacity)
    base=np.dstack([np.ones_like(rgb),alpha]); ink=np.dstack([ink_rgb,opacity*alpha]);
    return tuple(Image.fromarray(np.uint8(np.round(z*255)),'RGBA') for z in (base,ink))

def slice_sheet(sheet,out,config=None,padding=6,threshold=252):
    out=Path(out); (out/'parts').mkdir(parents=True,exist_ok=True); source=Image.open(sheet).convert('RGBA'); cfg=config or {}; entries=cfg.get('parts')
    if entries is None:
        matte=dematte(source,threshold); mask=np.asarray(matte)[:,:,3]>16; label,n=ndi.label(mask); entries=[]
        for k,sl in enumerate(ndi.find_objects(label),1):
            if sl is None or np.count_nonzero(label[sl]==k)<40:continue
            y,x=sl; entries.append({'id':f'uncalibrated_{k:03}','box':[x.start,y.start,x.stop,y.stop],'slot':'unassigned','view':'unassigned','tintChannel':None})
    manifest={'schemaVersion':1,'id':cfg.get('id','adult_male_ari'),'status':cfg.get('status','uncalibrated'),'headUnits':95,'stage':[500,700],'slots':SLOTS,'variants':{'hands':['relaxed','open_wave','grip','point'],'feet':['flat','toe_off'],'mouth':EXP+VISEMES},'parts':[]}
    seen=set()
    for e in entries:
        name=e['id']; assert re.fullmatch(r'[A-Za-z0-9_-]+',name) and name not in seen, name; seen.add(name)
        x0,y0,x1,y1=e['box']; assert 0<=x0<x1<=source.width and 0<=y0<y1<=source.height,name
        part=dematte(source.crop((x0,y0,x1,y1)),threshold); padded=Image.new('RGBA',(part.width+2*padding,part.height+2*padding));padded.paste(part,(padding,padding)); part=padded
        if not part.getbbox():raise ValueError(f'Empty part {name}')
        base,ink=layers(part,e.get('referenceColor'),e.get('tintChannel') is not None)
        for suffix,im in [('',part),('_base',base),('_ink',ink)]:im.save(out/'parts'/f'{name}{suffix}.png')
        # Config can use source region coordinates in normalized units, transformed to padded crop.
        def anchor(key,default):
            v=e.get(key,default);return [(v[0]*(x1-x0)+padding)/part.width,(v[1]*(y1-y0)+padding)/part.height]
        d={k:v for k,v in e.items() if k not in ('box','referenceColor','pivotNormalized','endNormalized')};d.update(file=f'parts/{name}.png',fileBase=f'parts/{name}_base.png',fileInk=f'parts/{name}_ink.png',width=part.width,height=part.height,pivotNormalized=anchor('pivotNormalized',[.5,.5]),endNormalized=anchor('endNormalized',[.5,.9]),attachJoint=e.get('attachJoint'),endJoint=e.get('endJoint'),zIndex=e.get('zIndex',0),tintChannel=e.get('tintChannel'),calibrated=bool(e.get('calibrated',False)))
        if e.get("drawSize"):d["drawSize"]=[e["drawSize"][0]*part.width/(x1-x0),e["drawSize"][1]*part.height/(y1-y0)]
        manifest['parts'].append(d)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');return manifest

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('sheet');p.add_argument('output');p.add_argument('--config');p.add_argument('--preset',choices=['five-sheets','six-sheets']);p.add_argument('--padding',type=int,default=6);p.add_argument('--white-threshold',type=int,default=252);a=p.parse_args()
 if a.preset in ('five-sheets','six-sheets'):
  from import_five_sheets import run
  run(Path(a.sheet),Path(a.output))
 else:
  m=slice_sheet(a.sheet,a.output,json.loads(Path(a.config).read_text()) if a.config else None,a.padding,a.white_threshold);print(f"Sliced {len(m['parts'])} parts: {m['status']}")
