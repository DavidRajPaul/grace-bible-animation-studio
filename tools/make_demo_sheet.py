#!/usr/bin/env python3
"""Original offline cel-shaded raster test fixture, NOT approved movie art.
Author new sheets separately; runtime never constructs SVG character paths.
"""
import json,io,sys
from pathlib import Path
from PIL import Image
import cairosvg
from slice_asset_sheet import slice_sheet
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'web-studio/assets/archetypes/adult_male_ari'; OUT.mkdir(parents=True,exist_ok=True)
INK='#382d2b'; SK='#bc8054'; HA='#392d27'; SH='#648b88'; PA='#534f67'; BE='#a56a43'; SA='#78523b'
parts=[]
def path(d,f,stroke=INK,w=1.8):return f'<path d="{d}" fill="{f}" stroke="{stroke}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'
def ell(x,y,rx,ry,c,stroke='none'):return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{c}" stroke="{stroke}"/>'
def add(id,slot,view,variant,w,h,body,ch,ref,attach,end=None,pivot=(.5,.5),tip=(.5,.9),z=0,grid=None,**kw):
    entry=dict(id=id,slot=slot,view=view,variant=variant,tintChannel=ch,referenceColor=ref,attachJoint=attach,endJoint=end,pivotNormalized=pivot,endNormalized=tip,zIndex=z,calibrated=True,drawSize=[w,h],**kw)
    if grid:entry['meshGrid']=grid
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{body}</svg>'
    im=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(),output_width=w*2,output_height=h*2))).convert('RGBA');parts.append((entry,im))
# Neck/rib/abdomen anatomically joined; front, 3/4 and profile contours authored separately.
for v in ['front','front34','profile']:
    w=128 if v=='front' else 116 if v=='front34' else 88; mid=w/2
    if v=='front': d='M45 5 Q42 22 20 30 Q9 43 12 77 Q17 110 28 133 Q35 157 26 187 Q64 201 102 187 Q93 157 100 133 Q111 110 116 77 Q119 43 108 30 Q86 22 83 5Z'
    elif v=='front34':d='M41 5 Q34 24 16 31 Q7 52 12 79 Q18 119 25 140 Q32 162 24 187 Q56 201 95 186 Q89 160 96 133 Q106 101 107 68 Q109 39 92 29 Q76 20 72 5Z'
    else:d='M28 5 Q25 26 17 39 Q10 71 20 111 Q30 143 13 187 Q43 201 73 187 Q68 157 62 130 Q61 109 75 80 Q84 55 67 31 Q52 20 52 5Z'
    add(v+'_torso','torso',v,'default',w,208,path(d,SK)+path(f'M{mid-28} 55 Q{mid-34} 100 {mid-18} 144 L{mid-18} 181 Q{mid-29} 166 {mid-26} 133 Q{mid-40} 93 {mid-28} 55Z','#96613e','none'),'skin',SK,'neck','pelvis',(.5,.035),(.5,.93),10,[5,7],midJoint='chest')
    # Neck overlaps the head jaw and shirt opening; no horizontal seam at either end.
    nd='M9 35 Q5 48 6 58 Q4 67 1 75 Q23 85 45 75 Q40 67 39 58 Q40 48 36 35Z'
    add(v+'_neck','neck',v,'default',46,90,path(nd,SK,'none')+path('M9 35 Q5 48 6 58 Q4 67 1 75 M36 35 Q40 48 39 58 Q40 67 45 75','none',INK,1.6)+path('M9 43 Q20 52 39 43 L39 50 Q20 58 7 50Z','#95613e','none'),'skin',SK,'head','neck',(.5,0),(.5,.60),29,[4,4])
    # shirt silhouette, collar and folds independent of body; separate sleeve overlaps under torso.
    if v=='front':d='M43 5 Q64 25 85 5 Q97 17 116 24 Q124 38 120 67 L110 91 Q103 129 107 154 L115 188 Q64 205 13 188 L21 154 Q25 129 18 91 L8 67 Q4 38 12 24 Q31 17 43 5Z'
    elif v=='front34':d='M37 5 Q56 25 75 5 Q89 17 105 24 Q116 40 108 73 Q100 110 97 136 L108 188 Q58 204 13 188 L20 151 Q20 125 12 90 Q4 50 12 25 Q27 16 37 5Z'
    else:d='M26 5 Q41 24 54 5 Q71 17 77 33 Q84 53 76 78 Q65 103 68 133 L80 187 Q47 202 9 188 Q21 154 22 134 Q12 100 13 61 Q10 36 26 5Z'
    folds=path(f'M{mid-31} 112 Q{mid-24} 151 {mid-35} 181 M{mid+30} 120 Q{mid+24} 154 {mid+37} 182 M{mid-19} 160 Q{mid} 169 {mid+20} 160','none','#486765',2)
    add(v+'_shirt','topTorso',v,'tunic',w,208,path(d,SH)+folds,'shirt',SH,'neck','pelvis',(.5,.035),(.5,.90),20,[5,7],midJoint='chest')
    # Longer robe demonstrator; only an overlay, no cloth physics.
    robe=path(f'M{mid-20} 8 Q{mid-30} 23 10 32 L5 191 Q{mid-16} 208 {mid-9} 188 L{mid-13} 50 Q{mid} 64 {mid+13} 50 L{mid+9} 188 Q{mid+16} 208 {w-5} 191 L{w-10} 32 Q{mid+30} 23 {mid+20} 8 Q{mid} 26 {mid-20} 8Z',SH)
    add(v+'_robe','outerRobe',v,'vest',w,208,robe,'shirt',SH,'neck','pelvis',(.5,.035),(.5,.90),22,[5,7],midJoint='chest')
    # rounded seat; profile posterior at left, front midline notch
    if v=='profile': seat=path('M28 7 Q10 18 8 43 Q3 65 22 79 Q40 91 57 76 Q80 61 78 41 Q78 19 61 7Z',PA)+path('M12 48 Q12 69 35 79','none','#3e3a4d',2)
    else: seat=path('M20 7 Q8 23 7 46 L10 81 Q31 86 48 74 Q66 86 88 81 L91 46 Q91 23 78 7Z',PA,'none')+path('M20 7 Q8 23 7 46 L10 72 M78 7 Q91 23 91 46 L88 72 M48 49 Q45 64 48 75','none',INK,1.6)
    add(v+'_seat','bottomPelvis',v,'trousers',100 if v!='profile' else 88,94,seat,'pants',PA,'pelvis',None,(.5,.40),(.5,.9),12,[5,5],axisJoint='chest')
    # Head base, separately authored in each view. 95-unit crown-to-chin.
    if v=='front': head='M13 34 Q10 7 46 5 Q82 5 83 34 L80 61 Q74 84 48 94 Q24 87 16 63Z'; hair='M12 43 Q3 34 10 22 Q4 12 17 10 Q20 0 32 5 Q43 -1 51 5 Q64 0 71 8 Q85 6 87 20 Q96 30 82 43 L76 25 Q60 27 50 17 Q34 33 20 27Z'; ear='M16 44 Q2 36 4 54 Q6 67 17 64 M80 44 Q94 36 92 54 Q90 67 79 64'; beard='M17 66 Q28 84 47 80 Q67 83 80 65 Q74 86 48 94 Q24 88 17 66Z'; centers=[30,65]; nx=48
    elif v=='front34':head='M15 30 Q12 5 44 5 Q76 2 82 29 Q87 43 84 57 Q81 82 58 94 Q32 91 21 72 Q12 59 15 30Z';hair='M15 45 Q5 34 13 21 Q5 12 22 8 Q28 -1 39 5 Q51 -2 60 6 Q74 4 82 16 Q93 26 83 42 L78 23 Q66 30 54 16 Q40 30 24 29Z';ear='M20 45 Q4 35 6 54 Q8 68 22 65';beard='M22 68 Q39 82 56 80 Q72 82 84 65 Q79 85 59 94 Q35 92 22 68Z';centers=[43,72];nx=62
    else:head='M17 29 Q14 4 42 5 Q73 5 76 31 L75 42 Q78 47 86 52 Q90 57 81 59 L77 60 Q82 66 77 70 Q79 81 67 89 Q54 99 35 85 Q14 73 15 51Z';hair='M17 46 Q4 37 12 23 Q7 13 22 8 Q28 -1 41 5 Q54 -2 65 6 Q82 10 81 26 L72 39 L68 23 Q50 30 40 16 Q30 35 23 35Z';ear='M28 43 Q13 36 16 56 Q19 68 32 64';beard='M29 68 Q44 84 61 82 Q73 81 78 69 Q81 84 65 91 Q51 98 32 83Z';centers=[64];nx=77
    add(v+'_head','headBase',v,'default',96,100,path(head,SK)+path('M18 32 Q16 65 36 85 Q24 76 20 57Z','#95613e','none'),'skin',SK,'head',None,(.5,.48),z=32,grid=[5,5],axisJoint='neck')
    add(v+'_ears','ears',v,'default',96,100,path(ear,SK),'skin',SK,'head',None,(.5,.48),z=31,axisJoint='neck')
    add(v+'_hair','hairFront',v,'curly',96,100,path(hair,HA)+path('M19 17 Q30 9 42 13 M49 12 Q65 9 74 21','none','#645247',2.4),'hair',HA,'head',None,(.5,.48),z=45,axisJoint='neck')
    # back locks are independently swappable, off by default
    add(v+'_hairback','hairBack',v,'long',96,114,path('M16 21 Q5 47 10 94 Q20 111 34 103 L31 37 M70 19 Q91 37 88 94 Q77 110 65 101 L67 35Z',HA),'hair',HA,'head',None,(.5,48/114),z=1,axisJoint='neck')
    add(v+'_beard','beard',v,'short',96,100,path(beard,HA),'hair',HA,'head',None,(.5,.48),z=39,axisJoint='neck')
    eyes='';iris='';brows=''
    for x in centers:
        eyes+=path(f'M{x-10} 46 Q{x} 36 {x+10} 46 Q{x+4} 57 {x-7} 53Z','#fff7e9',INK,1.4)
        iris+=ell(x+1,46,4.8,6.4,'#49352b',INK)+ell(x+1,47,2.7,4.5,'#241e20')+ell(x+2.5,44,1.5,1.8,'white')
        brows+=path(f'M{x-10} 36 Q{x} 31 {x+10} 35','none',HA,3.4)
    add(v+'_sclera','eyes',v,'sclera',96,100,eyes,None,None,'head',None,(.5,.48),z=35,axisJoint='neck')
    add(v+'_iris','eyes',v,'iris',96,100,iris,'eyes','#49352b','head',None,(.5,.48),z=36,axisJoint='neck',clipSlot='eyes',clipVariant='sclera')
    add(v+'_brows','eyebrows',v,'default',96,100,brows,'hair',HA,'head',None,(.5,.48),z=38,axisJoint='neck')
    for mood in ['sad','angry','scared','surprised','confused','sarcastic','embarrassed','laughing','happy','neutral']:
        b=''
        for i,x in enumerate(centers):
            if mood=='angry':dd=f'M{x-10} {30 if i==0 else 37} L{x+10} {37 if i==0 else 30}'
            elif mood in ['sad','scared','embarrassed']:dd=f'M{x-10} {37 if i==0 else 30} Q{x} 30 {x+10} {30 if i==0 else 37}'
            elif mood in ['surprised','confused','sarcastic']:dd=f'M{x-10} 32 Q{x} {22 if i==0 else 28} {x+10} 32'
            else:dd=f'M{x-10} 36 Q{x} 31 {x+10} 35'
            b+=path(dd,'none',HA,3.4)
        add(v+'_brows_'+mood,'eyebrows',v,mood,96,100,b,'hair',HA,'head',None,(.5,.48),z=38,axisJoint='neck')
    nose=path(f'M{nx} 46 Q{nx-2} 55 {nx-5} 60 Q{nx} 64 {nx+6} 60','none','#70452e',1.8) if v!='profile' else path('M74 47 Q78 54 81 55','none','#70452e',1.8)
    add(v+'_nose','nose',v,'default',96,100,nose,None,None,'head',None,(.5,.48),z=37,axisJoint='neck')
    for mood,dd in {'happy':f'M{nx-10} 70 Q{nx} 76 {nx+10} 69 Q{nx+4} 84 {nx-6} 77Z','neutral':f'M{nx-9} 72 Q{nx} 74 {nx+9} 71','sad':f'M{nx-9} 77 Q{nx} 66 {nx+9} 76','angry':f'M{nx-9} 73 L{nx+9} 72','surprised':f'M{nx-5} 70 Q{nx+7} 65 {nx+7} 76 Q{nx} 85 {nx-5} 76Z','scared':f'M{nx-10} 75 Q{nx} 66 {nx+10} 75 Q{nx} 81 {nx-10} 75Z','confused':f'M{nx-8} 76 Q{nx-2} 69 {nx+3} 74 Q{nx+7} 78 {nx+10} 71','sarcastic':f'M{nx-10} 75 Q{nx+4} 78 {nx+10} 67','embarrassed':f'M{nx-7} 73 Q{nx} 78 {nx+7} 73','laughing':f'M{nx-12} 68 Q{nx} 76 {nx+12} 68 Q{nx+8} 88 {nx} 85 Q{nx-10} 82 {nx-12} 68Z','A':f'M{nx-8} 69 Q{nx} 64 {nx+8} 69 Q{nx+12} 85 {nx} 85 Q{nx-12} 85 {nx-8} 69Z','E':f'M{nx-11} 70 Q{nx} 73 {nx+11} 70 Q{nx+7} 81 {nx-7} 79Z','I':f'M{nx-12} 73 Q{nx} 68 {nx+12} 73 Q{nx} 78 {nx-12} 73Z','O':f'M{nx-6} 70 Q{nx} 65 {nx+6} 70 Q{nx+10} 82 {nx} 83 Q{nx-10} 82 {nx-6} 70Z','U':f'M{nx-4} 72 Q{nx+6} 69 {nx+7} 75 Q{nx+3} 82 {nx-4} 77Z','MBP':f'M{nx-7} 73 Q{nx} 70 {nx+7} 73 Q{nx} 77 {nx-7} 73Z'}.items():
        add(v+'_mouth_'+mood,'mouth',v,mood,96,100,path(dd,'#713933' if mood in ['happy','surprised','scared','laughing','A','E','I','O','U','MBP'] else 'none','#713933',2),None,None,'head',None,(.5,.48),z=41,axisJoint='neck')
    add(v+'_age','ageOverlay',v,'wrinkles',96,100,path('M25 30 Q36 25 47 29 M25 32 Q35 29 42 31 M64 64 Q70 67 73 72','none','#8d6048',1.2),None,None,'head',None,(.5,.48),z=43,axisJoint='neck')
    add(v+'_hat','hat',v,'cap',96,100,path('M12 32 Q10 6 47 4 Q84 4 85 32 Q49 43 12 32Z',BE)+path('M9 30 Q49 38 89 29 L88 39 Q49 49 9 39Z',BE),'belt',BE,'head',None,(.5,.48),z=48,axisJoint='neck')
# Shared limb drawings (reused from every direction, explicitly not distinct hand profiles).
for slot,ln,width,ch,ref,z,attach,end,chain,seg in [('upperArm',84,19,'skin',SK,8,'shoulder{side}','elbow{side}',['shoulder{side}','elbow{side}','wrist{side}'],0),('forearm',79,16,'skin',SK,9,'elbow{side}','wrist{side}',['shoulder{side}','elbow{side}','wrist{side}'],1),('thigh',116,23,'skin',SK,4,'hip{side}','knee{side}',['hip{side}','knee{side}','ankle{side}'],0),('shin',116,18,'skin',SK,5,'knee{side}','ankle{side}',['hip{side}','knee{side}','ankle{side}'],1),('bottomThigh',116,25,'pants',PA,6,'hip{side}','knee{side}',['hip{side}','knee{side}','ankle{side}'],0),('bottomShin',98,20,'pants',PA,7,'knee{side}','ankle{side}',['hip{side}','knee{side}','ankle{side}'],1),('sleeve',48,23,'shirt',SH,21,'shoulder{side}','elbow{side}',['shoulder{side}','elbow{side}','wrist{side}'],0)]:
    w=2*width+12;h=ln+22;mid=w/2;start=11;stop=ln+11; taper=width*(.76 if slot in ['forearm','shin','bottomShin'] else .91)
    d=f'M{mid-width*.75} 4 Q{mid} -1 {mid+width*.75} 4 Q{mid+width} 22 {mid+width} 35 Q{mid+taper} {stop-15} {mid+taper} {stop} Q{mid} {stop+8} {mid-taper} {stop} Q{mid-width} {stop-15} {mid-width} 35 Q{mid-width} 17 {mid-width*.75} 4Z'
    sh=path(f'M{mid-width*.72} 22 Q{mid-width*.8} {stop*.55} {mid-taper*.7} {stop-3} L{mid-taper*.32} {stop} Q{mid-width*.35} {stop*.65} {mid-width*.28} 22Z',{'skin':'#95613e','shirt':'#486765','pants':'#3e3a4d'}[ch],'none')
    outer=path(d,ref,'none')+path(f'M{mid-width*.75} 4 Q{mid-width} 17 {mid-width} 35 Q{mid-width} {stop-15} {mid-taper} {stop} M{mid+width*.75} 4 Q{mid+width} 17 {mid+width} 35 Q{mid+width} {stop-15} {mid+taper} {stop}','none',INK,1.8)
    if slot in ['sleeve','bottomShin']:outer+=path(f'M{mid-taper} {stop} Q{mid} {stop+7} {mid+taper} {stop}','none',INK,1.8)
    add(slot,slot,'all','default',w,h,outer+sh,ch,ref,attach,end,(.5,start/h),(.5,stop/h),z,[4,6],chain=chain,segment=seg,boneFraction=ln/(84 if slot=='sleeve' else 116 if slot=='bottomShin' else ln),repeat='LR')
for variant,d in {'relaxed':'M10 5 Q7 15 5 24 Q3 29 7 31 L12 24 Q11 38 16 40 Q19 40 20 31 Q21 42 25 40 L27 31 Q32 39 35 33 Q38 24 32 14 L30 5Z','open_wave':'M10 5 Q7 15 4 21 Q1 27 5 28 L12 21 L12 40 Q15 44 18 40 L19 25 L21 43 Q24 46 27 42 L28 25 L32 39 Q35 42 38 38 L36 19 Q33 10 30 5Z','grip':'M10 5 Q5 15 6 26 Q8 36 20 36 Q37 35 36 23 Q35 10 30 5Z','point':'M10 5 Q5 16 7 27 Q10 35 24 31 L28 42 Q31 45 34 41 L32 21 Q35 12 30 5Z'}.items():
    add('hand_'+variant,'hands','all',variant,42,48,path(d,SK)+path('M11 23 Q18 19 22 24 M23 28 L24 33','none','#95613e',1.2),'skin',SK,'wrist{side}',None,(.5,.12),z=28,grid=[4,4],axisJoint='elbow{side}',repeat='LR')
# Nail-specific overlay follows the exact same hand cage/anchor; palms (wave) need no visible nail paint.
for variant,dd in {'relaxed':'M13 32 Q17 30 18 34 L17 37 Q13 37 13 32Z M22 34 Q25 32 26 35 L25 39 Q22 39 22 34Z M30 30 Q33 28 34 31 L33 35 Q30 35 30 30Z','grip':'M9 21 Q13 18 16 20 L16 24 Q11 27 9 21Z','point':'M28 38 Q31 36 34 38 L34 41 Q31 44 28 38Z'}.items():
    add('nails_'+variant,'nails','all',variant,42,48,path(dd,'#b97a5d','#80513e',.6),'nails','#b97a5d','wrist{side}',None,(.5,.12),z=29,grid=[4,4],axisJoint='elbow{side}',repeat='LR')
for v in ['front','front34','profile']:
    d='M13 3 L31 3 Q30 13 37 20 Q43 27 39 34 Q24 40 5 33 Q1 28 9 20Z' if v!='profile' else 'M9 3 L27 3 Q25 15 39 20 Q59 24 55 34 Q36 39 6 34 Q1 27 7 17Z';w=48 if v!='profile' else 62
    add(v+'_foot','feet',v,'flat',w,42,path(d,SK)+path('M13 20 L15 30 M21 20 L23 31 M29 21 L31 31','none','#95613e',1.2),'skin',SK,'ankle{side}',None,(.47 if v!='profile' else .29,.13),z=2,grid=[4,4],repeat='LR',foot=True)
    add(v+'_foot_toe','feet',v,'toe_off',w,42,path(d,SK)+path('M13 20 Q19 27 15 30 M21 20 Q26 27 23 31 M29 21 Q34 27 31 31','none','#95613e',1.4),'skin',SK,'ankle{side}',None,(.47 if v!='profile' else .29,.13),z=2,grid=[4,4],repeat='LR',foot=True)
    sandal=path(f'M5 31 Q{w/2} 36 {w-7} 31 L{w-7} 36 Q{w/2} 42 5 36Z',SA)+path(f'M8 21 Q{w/2} 15 {w-10} 22 L{w-10} 28 Q{w/2} 22 8 27Z',SA)
    add(v+'_sandal','footwear',v,'sandals',w,42,sandal,'sandals',SA,'ankle{side}',None,(.47 if v!='profile' else .29,.13),z=3,grid=[4,4],repeat='LR',foot=True)
# belt follows pelvis, not chest; leave advanced slots explicitly unpopulated.
add('belt','belt','all','default',106,19,path('M3 5 Q53 12 103 5 L103 14 Q53 21 3 14Z',BE),'belt',BE,'pelvis',None,(.5,.7),z=25,axisJoint='chest')
# pack separate regions on pure white; explicit boxes include transparent margins (needed for landmarks).
W=1800; x=y=12; row=0; regions=[]; placements=[]
for e,im in parts:
    if x+im.width+12>W:x=12;y+=row+12;row=0
    e['box']=[x,y,x+im.width,y+im.height];regions.append(e);placements.append((im,x,y));x+=im.width+12;row=max(row,im.height)
sheet=Image.new('RGB',(W,y+row+12),'white')
for im,x,y in placements:sheet.paste(im,(x,y),im)
sheet.save(OUT/'demo_sheet.png');cfg={'id':'adult_male_ari','status':'engineering_fixture_not_artist_approved','parts':regions};(OUT/'regions.json').write_text(json.dumps(cfg,indent=2)+'\n');m=slice_sheet(OUT/'demo_sheet.png',OUT,cfg,padding=4);print('Fixture:',len(m['parts']),'parts')
