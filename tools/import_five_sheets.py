"""Import the private five-sheet set. Source crops and masks are kept separate from code."""
import json, sys, base64
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
from scipy import ndimage as ndi
from sheet_presets import BODIES,PROFILE,JOINTS,CATALOG
from slice_asset_sheet import dematte,layers
ROOT=Path(__file__).resolve().parents[1]

def pngdata(p):return 'data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode()
def crop(im,box,body=False):
    raw=im.crop(box); p=dematte(raw,242)
    a=np.array(p); m=a[:,:,3]>20
    if body:
        # The sheet-5 floor line touches some feet. Restrict near-neutral thin pixels
        # at the floor to the contiguous body envelope; preserve colored foot art.
        if box[1] != 60 and box[1]!=62:
            y=779-box[1]; rgb=np.asarray(raw).astype(int); neutral=rgb.max(2)-rgb.min(2)<45
            a[max(0,y-3):y+4,:,3][neutral[max(0,y-3):y+4]] = 0
        m=a[:,:,3]>20; labels,n=ndi.label(m); counts=np.bincount(labels.ravel()); counts[0]=0
        if len(counts)>1:
            keep=counts[labels]>max(50,counts.max()*.002); a[:,:,3]*=keep
    return Image.fromarray(a)

def save_part(im,out,id,slot,variant,channel):
    out.mkdir(parents=True,exist_ok=True); f=out/(id+'.png');im.save(f)
    # Multicolor originals are retained; neutral base/ink masks are generated for artist review.
    b,i=layers(im,tint=channel is not None);b.save(out/(id+'_base.png'));i.save(out/(id+'_ink.png'))
    return dict(id=id,slot=slot,variant=variant,file=f.name,fileBase=id+'_base.png',fileInk=id+'_ink.png',width=im.width,height=im.height,tintChannel=channel,pivotNormalized=[.5,.5],attachJoint='head' if slot in ['eyes','eyebrows','nose','mouth','ears','hairFront','beard','headBase'] else None,endJoint=None,zIndex=0,calibrated=False)

def run(source,out):
    out.mkdir(parents=True,exist_ok=True); sheets={i:Image.open(source/f'sheet{i}.jpeg').convert('RGB') for i in range(1,7) if (source/f'sheet{i}.jpeg').exists()}
    assert all(im.size==(1536,864) for im in sheets.values())
    common=out/'shared';parts=[]
    channels={'eyes':'eyes','eyebrows':'hair','ears':'skin','nose':'skin','hairFront':'hair','beard':'beard','topTorso':'shirt','bottomPelvis':'pants','skirt':'pants','belt':'belt','footwear':'footwear','outerRobe':'shirt','hat':'shirt','hands':'skin','feet':'skin','headBase':'skin'}
    for si,groups in CATALOG.items():
        for slot,variants in groups.items():
            for variant,box in variants.items():
                p=crop(sheets[si],box); id=slot+'_'+variant
                if slot=='hairFront' and variant in ['spiky','twin_braids','bob','silver_bun']:
                    arr=np.array(p);mask=arr[:,:,3]>30; thick=ndi.distance_transform_edt(mask)>2.8
                    if thick.any():arr[:,:,3]*=ndi.distance_transform_edt(~thick)<6.0;p=Image.fromarray(arr)
                entry=save_part(p,common,id,slot,variant,channels.get(slot)); entry.update(sheet=si,box=box)
                parts.append(entry)
                if slot=='eyes':
                    mid=p.width//2
                    for side,rect in [('L',(0,0,mid,p.height)),('R',(mid,0,p.width,p.height))]:
                        eye=p.crop(rect);bbox=eye.getbbox();eye=eye.crop(bbox) if bbox else eye
                        ep=save_part(eye,common,'eyes'+side+'_'+variant,'eyes'+side,variant,'eyes');ep.update(sheet=si,sourcePart=id);parts.append(ep)
    # Region-split wardrobe candidates, kept out of runtime selection until calibrated.
    splits=[]
    for e in parts:
        if e['slot'] not in ['topTorso','bottomPelvis']:continue
        p=Image.open(common/e['file']);w,h=p.size
        if e['slot']=='topTorso': regions={'torso':(.22,0,.78,1),'sleeveL':(0,.04,.40,1),'sleeveR':(.60,.04,1,1)}
        else: regions={'pelvisCap':(0,0,1,.37),'thighL':(0,.21,.56,.66),'thighR':(.44,.21,1,.66),'shinL':(0,.54,.56,1),'shinR':(.44,.54,1,1)}
        for slot,r in regions.items():
            box=tuple(int(k*(w if i%2==0 else h)) for i,k in enumerate(r));split=save_part(p.crop(box),common/'wardrobe-regions',e['id']+'_'+slot,slot,e['variant'],e['tintChannel']);split.update(status='uncalibrated_overlapping_region',sourcePart=e['id'],sourceRegion=list(box));splits.append(split)
    catalog={'schemaVersion':2,'status':'private_source_crops_unapproved','parts':parts,'wardrobeRegions':splits}
    (common/'manifest.json').write_text(json.dumps(catalog,indent=2))
    bodies={}
    for aid,spec in BODIES.items():
        views=[spec]+([PROFILE] if aid=='adult_male_ari' else [])
        if 6 in sheets and aid!='adult_male_ari':
            from articulated_sheets import PROFILE6
            box,joints=PROFILE6[aid];views.append(dict(sheet=6,box=box,joints=joints,view='profile'))
        root=out/'archetypes'/aid;root.mkdir(parents=True,exist_ok=True); entries=[]
        for v in views:
            box=v['box']; im=crop(sheets[v['sheet']],box,True);
            if v['sheet']==6:
                from articulated_sheets import extract
                im=extract(sheets[6],box,remove_floor=True)
            name=v['view'];file=root/(name+'.png');im.save(file)
            bind={k:[x-box[0],y-box[1]] for k,(x,y) in zip(JOINTS,v['joints'])}
            # Candidate source-region part crops, with overlapping joint margins. These
            # preserve pixels but are not isolated anatomy; artist masking remains necessary.
            regions={"headBase":["head","neck"],"torso":["neck","shoulderL","shoulderR","pelvis","hipL","hipR"],"pelvisCap":["pelvis","hipL","hipR"]}
            for side in ['L','R']:
                for part,a,b in [('upperArm','shoulder','elbow'),('forearm','elbow','wrist'),('hand','wrist','wrist'),('thigh','hip','knee'),('shin','knee','ankle'),('foot','ankle','ankle')]:regions[part+side]=[a+side,b+side]
            reg=[];margin=max(10,round(im.height*.055))
            for part,ks in regions.items():
                pts=[bind[k] for k in ks];extra=margin*2 if part=='headBase' else margin
                x0=max(0,int(min(p[0] for p in pts)-extra));y0=max(0,int(min(p[1] for p in pts)-extra));x1=min(im.width,int(max(p[0] for p in pts)+extra));y1=min(im.height,int(max(p[1] for p in pts)+extra));
                if part.startswith(('hand','foot')):y1=min(im.height,y1+margin)
                if part=='headBase':y0=0
                r=save_part(im.crop((x0,y0,x1,y1)),root/'parts',name+'_'+part,part,'source_region',None);r.update(sourceRegion=[x0,y0,x1,y1],attachJoint=ks[0],endJoint=ks[-1] if ks[-1]!=ks[0] else None,pivotNormalized=[(pts[0][0]-x0)/(x1-x0),(pts[0][1]-y0)/(y1-y0)],status='unseparated_reference_region');reg.append(r)
            entries.append(dict(view=name,file=file.name,width=im.width,height=im.height,bind=bind,sourceBox=box,sourceSheet=v['sheet'],sourceRegions=reg))
        m=dict(schemaVersion=2,id=aid,heightM=spec['heightM'],headsTall=spec['headsTall'],status='calibration_candidate',views=entries);(root/'manifest.json').write_text(json.dumps(m,indent=2));bodies[aid]=m
    packed={'bodies':{},'catalog':[]}
    for aid,m in bodies.items():packed['bodies'][aid]={**m,'views':[{**v,'image':pngdata(out/'archetypes'/aid/v['file'])} for v in m['views']]}
    for e in parts:packed['catalog'].append({**e,'image':pngdata(common/e['file']),'baseImage':pngdata(common/e['fileBase']),'inkImage':pngdata(common/e['fileInk'])})
    if 6 in sheets:
        from articulated_sheets import make
        packed['articulated']=make(sheets,out/'articulated')
    (out/'creator-pack.json').write_text(json.dumps(packed,separators=(',',':')))
    print('Imported',len(parts),'shared components;',len(bodies),'body archetypes;',sum(len(m['views']) for m in bodies.values()),'authored views')
if __name__=='__main__':run(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'private-sheets',Path(sys.argv[2]) if len(sys.argv)>2 else ROOT/'web-studio/assets/creator-private')
