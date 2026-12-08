"""Sample actual texture alpha overlap at named attachment pairs (CPU diagnostic).
Overlap is necessary for these closed joins, not proof of natural anatomy or no penetration.
"""
import argparse,json
from pathlib import Path
from collections import defaultdict
import numpy as np
from PIL import Image
from render_mesh_review import draw_mesh

PAIRS={'ankle_far':('foot',0,'leg',0),'ankle_near':('foot',1,'leg',1),
       'wrist_far':('hand',0,'arm',0),'wrist_near':('hand',1,'arm',1),
       'sleeve_far':('sleeve',0,'torso',0),'sleeve_near':('sleeve',1,'torso',0),
       'neck':('head',0,'torso',0),'waist':('garment',0,'torso',0)}

def masks_for_pair(a,b,textures):
    xy=np.concatenate([np.asarray(c['vertices']) for c in (a,b)])
    lo=np.floor(xy.min(0)).astype(int)-2; hi=np.ceil(xy.max(0)).astype(int)+3
    w,h=hi-lo; masks=[]
    for c in (a,b):
        local=dict(c,vertices=(np.asarray(c['vertices'])-lo).tolist(),tint=1.)
        canvas=np.zeros((h,w,3),np.float32);draw_mesh(canvas,local,textures[c['texture']]);masks.append(canvas[:,:,0]>.5)
    return int(np.count_nonzero(masks[0]&masks[1])),min(int(m.sum()) for m in masks)

def audit(project, indices):
    project=Path(project); data=json.loads((project/'mesh_frames.json').read_text())
    if data.get('fixture') is not False:raise ValueError('requires actual character textures')
    tex={}
    for p in (project/'textures').glob('*/*.png'):
        a=np.asarray(Image.open(p).convert('RGBA'),np.float32)/255;a[:,:,:3]=a[:,:,3:];tex[str(p.relative_to(project/'textures').with_suffix(''))]=a
    report={};zeros=[];total=0
    for mode,frames in data['modes'].items():
        for i in indices:
            if not 0<=i<len(frames):raise ValueError('frame outside prepared sequence')
            actors=defaultdict(lambda:defaultdict(list))
            for c in frames[i]['commands']:
                family,slot=c['texture'].split('/');actors[family][slot].append(c)
            for family,slots in actors.items():
                stats=report.setdefault(family,{})
                for name,(a,ai,b,bi) in PAIRS.items():
                    overlap,smaller=masks_for_pair(slots[a][ai],slots[b][bi],tex)
                    s=stats.setdefault(name,{'samples':0,'zero_overlap':0,'min_overlap_pixels':None,'min_fraction':None});s['samples']+=1;total+=1
                    frac=overlap/max(1,smaller)
                    s['min_overlap_pixels']=overlap if s['min_overlap_pixels'] is None else min(s['min_overlap_pixels'],overlap)
                    s['min_fraction']=frac if s['min_fraction'] is None else min(s['min_fraction'],frac)
                    if overlap==0:s['zero_overlap']+=1;zeros.append({'family':family,'mode':mode,'frame':i,'pair':name})
    return {'method':'actual texture alpha > 0.5, isolated mesh raster, no occlusion inference','samples':total,'zero_overlap':zeros,'families':report,'artistic_acceptance':False}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--project',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--frames',type=int,nargs='+',default=[0,8,16]);a=p.parse_args();r=audit(a.project,a.frames);a.out.write_text(json.dumps(r,indent=2)+'\n');print('attachment samples:',r['samples'],'zero overlap:',len(r['zero_overlap']))
