"""Artist-calibrated sprite crops from supplied sheets. No assembled sprite at runtime.
Occluded anatomy in sheet 6 is not present: mirrored/reused visible limbs are provisional.
"""
import json,base64
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as ndi
from slice_asset_sheet import dematte,layers
from sheet_presets import BODIES,JOINTS
# Global source coordinates, visible side (near) landmarks; far side is occluded.
PROFILE6={
 'child_boy':([119,245,239,825],[(170,548),(171,424),(171,373),(176,311),(166,551),(177,551),(161,692),(175,693),(164,786),(179,785),(158,409),(172,409),(157,480),(170,480),(178,558),(184,558)]),
 'child_girl':([338,255,451,825],[(393,551),(390,434),(391,382),(393,322),(381,550),(397,550),(376,694),(390,694),(380,786),(394,786),(372,414),(390,414),(375,482),(390,482),(397,558),(405,558)]),
 'adult_female':([551,85,684,825],[(620,456),(615,278),(615,220),(624,151),(610,460),(634,460),(603,625),(619,625),(602,782),(620,782),(591,253),(618,253),(596,367),(620,367),(616,483),(631,483)]),
 'adult_male_heavy':([766,70,956,826],[(858,477),(856,281),(860,206),(871,148),(840,481),(867,481),(837,643),(863,643),(833,783),(858,783),(810,251),(852,251),(820,376),(857,376),(846,488),(878,488)]),
 'elder_male':([1020,120,1213,825],[(1100,503),(1106,307),(1138,245),(1154,189),(1088,509),(1110,509),(1083,647),(1104,647),(1081,783),(1105,783),(1081,285),(1109,285),(1066,390),(1097,390),(1090,508),(1120,508)]),
 'elder_female':([1258,141,1415,825],[(1340,516),(1334,327),(1350,271),(1358,214),(1327,520),(1350,520),(1319,656),(1343,656),(1319,784),(1341,784),(1309,305),(1337,305),(1320,419),(1348,419),(1342,521),(1370,521)])}

def extract(im,box,poly=None,remove_floor=False):
    x0,y0,x1,y1=box; a=np.array(dematte(im.crop(box),242));
    if poly:
        m=Image.new('L',(x1-x0,y1-y0));ImageDraw.Draw(m).polygon([(x-x0,y-y0) for x,y in poly],fill=255);a[:,:,3]=np.minimum(a[:,:,3],np.array(m))
    if remove_floor:
        rgb=np.asarray(im.crop(box)).astype(int); neutral=rgb.max(2)-rgb.min(2)<40
        # Only remove the horizontal guide at its known y, not the foot outline.
        for y in range(max(0,788-y0),min(y1-y0,794-y0)):a[y,:,3][neutral[y]]=0
    return Image.fromarray(a)

def encode(im):
    import io
    b=io.BytesIO();im.save(b,format='PNG');return 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()

def make(sheets,out):
    out.mkdir(parents=True,exist_ok=True);pack={};im=sheets[1]
    def part(root,id,src,box,anchors,channel=None,poly=None,status='isolated_source',remove_floor=False,**kw):
        img=extract(src,box,poly,remove_floor); b,i=layers(img,tint=channel is not None);root.mkdir(parents=True,exist_ok=True)
        for suffix,v in [('',img),('_base',b),('_ink',i)]:v.save(root/(id+suffix+'.png'))
        return dict(id=id,sourceBox=box,anchors=[[x-box[0],y-box[1]] for x,y in anchors],pivotNormalized=[(anchors[0][0]-box[0])/img.width,(anchors[0][1]-box[1])/img.height],width=img.width,height=img.height,file=id+'.png',fileBase=id+'_base.png',fileInk=id+'_ink.png',tintChannel=channel,status=status,image=encode(img),baseImage=encode(b),inkImage=encode(i),**kw)
    root=out/'adult_male_ari'/'parts';common={}
    # Arm split from the right-hand bare bent arm; a rounded overlap is retained on both pieces.
    common['upperArm']=part(root,'upperArm',im,[1040,348,1105,477],[(1074,377),(1074,449)],'skin',[(1040,348),(1105,348),(1105,464),(1088,477),(1040,468)])
    common['forearm']=part(root,'forearm',im,[1046,431,1136,581],[(1074,449),(1110,557)],'skin',[(1046,437),(1090,431),(1136,542),(1136,581),(1080,581),(1046,471)])
    common['sleeve']=part(root,'sleeve',im,[884,324,979,448],[(938,358),(926,425)],'shirt',[(884,324),(979,324),(979,414),(962,448),(884,432)])
    common['thigh']=part(root,'thigh',im,[1180,345,1287,577],[(1233,382),(1230,536)],'pants',[(1190,365),(1210,355),(1256,355),(1279,370),(1287,577),(1180,577)])
    common['shin']=part(root,'shin',im,[1334,348,1434,634],[(1384,388),(1380,610)],'pants',[(1364,376),(1382,370),(1401,370),(1417,381),(1425,403),(1434,634),(1334,634),(1343,406),(1350,389)])
    common['pelvisCap']=part(root,'pelvisCap',sheets[4],[97,332,257,442],[(177,362),(177,423)],'pants',status='isolated_wardrobe_seat')
    common['hand']=part(root,'hand',im,[625,664,703,801],[(655,680),(670,785)],'skin')
    common['hand_open']=part(root,'hand_open',im,[742,659,853,801],[(810,782),(788,687)],'skin')
    common['hand_grip']=part(root,'hand_grip',im,[898,670,980,783],[(927,684),(944,766)],'skin')
    common['foot_flat']=part(root,'foot_flat',im,[1176,683,1295,812],[(1258,708),(1278,783),(1190,795)],None)
    common['foot_toe_off']=part(root,'foot_toe_off',im,[1329,666,1450,811],[(1387,695),(1345,750),(1427,794)],None)
    # Torso silhouette excludes the baked sleeves, which are animated independently.
    common['torso']=part(root,'torso',im,[638,310,816,610],[(727,353),(729,553)],None,[(688,317),(767,317),(797,333),(808,384),(793,455),(798,500),(805,590),(728,609),(647,586),(657,505),(654,450),(643,386),(653,337)])
    common['head']=part(root,'head',im,[1023,66,1165,269],[(1094,155),(1094,237)],None)
    # An actual profile head and torso are missing in the separated right-hand parts.
    # Isolate only these regions of the left profile reference, never the assembled body.
    profhead=part(root,'profile_head',im,[373,68,505,251],[(450,151),(442,227)],None,[(373,68),(505,68),(505,222),(475,251),(412,245),(396,216),(373,203)],status='isolated_profile_reference')
    # Reconstruct the occluded blue tunic area from neighbouring cloth pixels in a bounded region.
    bx=[363,220,501,498]; p=extract(im,bx,[(400,220),(432,220),(465,246),(483,280),(493,362),(491,400),(487,430),(498,490),(382,498),(369,472),(388,423),(378,358),(363,332),(366,272)])
    a=np.array(p); rgb=a[:,:,:3].astype(int); blue=(rgb[:,:,1]>rgb[:,:,0]+5)&(rgb[:,:,2]>rgb[:,:,0]+5)&(a[:,:,3]>100); skin=(rgb[:,:,0]>rgb[:,:,1]+10)&(rgb[:,:,1]>rgb[:,:,2]+6)&(a[:,:,3]>50); yy,xx=np.indices(skin.shape); fill=skin & (yy>45) & (yy<272)
    # Replace the occluded arm region row-wise using visible cloth and belt pixels.
    # Restrict reconstruction to the interior silhouette; no whole-body art is animated.
    arm_poly=Image.new('L',p.size);ImageDraw.Draw(arm_poly).polygon([(18,110),(65,115),(65,156),(72,186),(89,224),(82,270),(48,274),(31,237),(14,182)],fill=255)
    repair=(np.array(arm_poly)>0)&(a[:,:,3]>0)
    for y in range(a.shape[0]):
        if not repair[y].any():continue
        belt=181<=y<=198
        valid=(a[y,:,3]>200)&~repair[y]
        if belt:valid &= (rgb[y,:,0]>rgb[y,:,1]+9)&(rgb[y,:,1]>rgb[y,:,2]+5)
        else:valid &= blue[y]
        col=np.median(rgb[y,valid],axis=0) if valid.any() else np.array([115,78,49] if belt else [100,138,139])
        for x in np.flatnonzero(repair[y]):
            a[y,x,:3]=np.clip(col*(.91+.11*x/a.shape[1]),0,255)
    # Remove exposed trouser and skin pixels at the very bottom of the shirt crop.
    bottom=(yy>265)&~blue&~repair;a[bottom,3]=0
    p=Image.fromarray(a); tmp=Image.new('RGB',im.size,'white');tmp.paste(p,(bx[0],bx[1]),p);proftorso=part(root,'profile_torso',tmp,bx,[(431,274),(433,477)],None,status='profile_reference_occlusion_reconstructed')
    pack['adult_male_ari']={'front34':common,'profile':{**common,'head':profhead,'torso':proftorso}}
    # Other archetypes: exact same named regions, with real source profile registration.
    # Their drawings have overlapping limbs and clothes; do not claim calibrated isolated meshes.
    for aid,(box,points) in PROFILE6.items():
        root=out/aid/'parts';j=dict(zip(JOINTS,points));base=sheets[6];parts={};margin=round((box[3]-box[1])*.038)
        for slot,keys in {'head':['head','neck'],'torso':['chest','pelvis'],'upperArm':['shoulderL','elbowL'],'forearm':['elbowL','wristL'],'thigh':['hipL','kneeL'],'shin':['kneeL','ankleL'],'hand':['wristL'],'foot':['ankleL']}.items():
            pts=[j[k] for k in keys]; x0=max(box[0],min(x for x,y in pts)-margin);x1=min(box[2],max(x for x,y in pts)+margin);y0=max(box[1],min(y for x,y in pts)-margin);y1=min(box[3],max(y for x,y in pts)+margin)
            if slot=='head': x0,x1,y0=box[0],box[2],box[1]
            if slot=='torso':x0,x1=box[0],box[2]
            if slot in ('hand','foot'): y1=min(box[3],y1+margin);x1=min(box[2],x1+margin)
            if slot=='foot':y1=box[3]
            poly=None
            if slot in ('upperArm','forearm','thigh','shin'):
                (ax,ay),(bx,by)=pts;dx,dy=bx-ax,by-ay;norm=max(1,(dx*dx+dy*dy)**.5);nx,ny=dy/norm,-dx/norm;w=margin*(.73 if slot in ('upperArm','forearm') else 1.04)
                poly=[(ax+nx*w-dx/norm*margin*.42,ay+ny*w-dy/norm*margin*.42),(bx+nx*w*.78+dx/norm*margin*.42,by+ny*w*.78+dy/norm*margin*.42),(bx-nx*w*.78+dx/norm*margin*.42,by-ny*w*.78+dy/norm*margin*.42),(ax-nx*w-dx/norm*margin*.42,ay-ny*w-dy/norm*margin*.42)]
            parts[slot]=part(root,'profile_'+slot,base,[x0,y0,x1,y1],pts,None,poly=poly,status='provisional_visible_region_occlusion_unresolved',remove_floor=True)
        manifest={'id':aid,'view':'profile','groundY':640,'sourceSheet':6,'sourceBox':box,'bind':j,'parts':{k:{a:b for a,b in v.items() if not a.endswith('Image') and a!='image'} for k,v in parts.items()},'status':'reference_regions_require_masking'}
        (root.parent/'manifest.json').write_text(json.dumps(manifest,indent=2));pack[aid]={'profile':parts}
    # Strip image data from per-archetype manifests; packed art is private.
    (out/'adult_male_ari'/'manifest.json').write_text(json.dumps({'id':'adult_male_ari','groundY':640,'views':{k:{n:{a:b for a,b in v.items() if not a.endswith('Image') and a!='image'} for n,v in parts.items()} for k,parts in pack['adult_male_ari'].items()}},indent=2))
    return pack
