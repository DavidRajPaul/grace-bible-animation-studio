"""Private painted-head atlas + independent vector component texture conversion.
This converts existing art; it does not certify artist-grade body artwork.
"""
import argparse,json,io,re
from pathlib import Path
import numpy as np,cv2,cairosvg
from PIL import Image
from family_registry import load

# Authored per-cell neck attachment coordinates on the original 1536x1024 sheet.
# Girl's braids and women's scarves extend below the neck anchor intentionally.
HEADS=[(0,0,512,512,240,442),(512,0,1024,512,772,440),(1024,0,1536,512,1270,434),(0,512,512,1024,267,905),(512,512,1024,1024,718,934),(1024,512,1536,1024,1245,941)]

def isolate(sheet,coords):
    x,y,X,Y,px,py=coords;a=np.array(sheet.crop((x,y,X,Y)).convert('RGB'));v=a.astype(float);bg=((v.min(2)>220)&(v.max(2)-v.min(2)<26)).astype('uint8');n,l,_,_=cv2.connectedComponentsWithStats(bg,8);exterior=np.unique(np.r_[l[0],l[-1],l[:,0],l[:,-1]]);exterior=exterior[exterior!=0];alpha=(~np.isin(l,exterior)).astype('uint8')*255
    # Keep largest foreground component; no global white removal of elderly hair.
    n,labels,stats,_=cv2.connectedComponentsWithStats(alpha,8);keep=1+np.argmax(stats[1:,cv2.CC_STAT_AREA]);alpha=(labels==keep).astype('uint8')*255
    ys,xs=np.where(alpha>0);b=(int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1));rgba=np.dstack([a,alpha]);img=Image.fromarray(rgba).crop(b);pivot=[px-x-b[0],py-y-b[1]];return img,pivot

def raster(path,replace):
    s=path.read_text();m=re.search(r'viewBox="([^\"]+)"',s);box=list(map(float,m.group(1).split()));
    for a,b in replace.items():s=s.replace(a,b)
    png=cairosvg.svg2png(bytestring=s.encode(),output_width=int(box[2]*4),output_height=int(box[3]*4));return Image.open(io.BytesIO(png)).convert('RGBA'),box

def pigment(im,seed):
    # Very subtle deterministic tonal grain; not a replacement for painted art.
    a=np.array(im).astype(np.float32);h,w=a.shape[:2];y,x=np.mgrid[0:h,0:w];rng=np.random.default_rng(seed);noise=rng.normal(0,.8,(h,w))+1.9*np.sin(x/8+y/11)+1.1*np.cos(x/17-y/19);a[:,:,:3]=np.clip(a[:,:,:3]+noise[:,:,None],0,255);return Image.fromarray(a.astype(np.uint8))

def unwrap(im,skip_top=0,skip_bottom=0,kind="limb"):
    a=np.array(im);m=a[:,:,3]>180;ys=np.flatnonzero(m.any(1));y0=ys[0]+skip_top;y1=ys[-1]-skip_bottom;W,H=96,192;sample_y=np.linspace(y0,y1,H);left=[];right=[]
    for y in range(y0,y1+1):
        xs=np.flatnonzero(m[y]);left.append(xs[0] if len(xs) else left[-1]);right.append(xs[-1] if len(xs) else right[-1])
    l=np.interp(sample_y,np.arange(y0,y1+1),left);r=np.interp(sample_y,np.arange(y0,y1+1),right);u=np.linspace(0,1,W);mx=l[:,None]+(r-l)[:,None]*u;my=np.broadcast_to(sample_y[:,None],mx.shape);out=cv2.remap(a,mx.astype('float32'),my.astype('float32'),cv2.INTER_LINEAR);out[:,:,3]=255
    # Interior material relief: broad soft folds for cloth, rounded skin volume for limbs.
    # Avoid modifying outline texels; source art still supplies its own ink and hems.
    u=np.linspace(0,1,W)[None,:];v=np.linspace(0,1,H)[:,None]
    if kind=='garment':
        relief=8*np.sin(2*np.pi*(u*2.8+.13*np.sin(v*4)))+5*np.sin(2*np.pi*(u*5.2-v*.24));relief*=np.sin(np.pi*u)**.6*np.sin(np.pi*v)**.5
    else:relief=(10*np.exp(-((u-.68)/.24)**2)-8*np.exp(-((u-.24)/.20)**2))*np.sin(np.pi*u)**.6
    out[:,:,:3]=np.clip(out[:,:,:3].astype(float)+relief[:,:,None],0,255).astype(np.uint8)
    return Image.fromarray(out)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--registry',type=Path,required=True);ap.add_argument('--art',type=Path,required=True);ap.add_argument('--sheet',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True);sheet=Image.open(args.sheet);assert sheet.size==(1536,1024);records=list(load(args.registry).values());out={}
    for i,(r,coords) in enumerate(zip(records,HEADS)):
        id=r.family.id;d=args.out/id;d.mkdir(exist_ok=True);src=args.art/id;pal=json.loads((src/'palette.json').read_text());head,pivot=isolate(sheet,coords);head.save(d/'head.png');meta={'head':{'box':[0,0,*head.size],'pivot':pivot,'crown_to_socket':pivot[1],'source_cell':list(coords[:4])}};a=np.array(head);cx,cy=pivot;sample=a[max(0,cy-34):cy-12,max(0,cx-12):cx+12,:3];med=np.median(sample.reshape(-1,3),axis=0);skin=np.clip(med*.82+np.array([226,161,109])*.18,0,255).astype(int);skin_hex='#'+''.join(f'{v:02x}' for v in skin);shade_hex='#'+''.join(f'{v:02x}' for v in np.clip(skin*[.76,.66,.63],0,255).astype(int));replace={pal['skin']:skin_hex,pal['shade']:shade_hex};print(id,pivot,head.size,skin_hex)
        for j,slot in enumerate(('torso','hand','foot','arm','leg','garment')):
            img,box=raster(src/(slot+'.svg'),replace);img=pigment(img,i*10+j)
            if slot in ('arm','leg'):img=unwrap(img,5,5)
            if slot=='garment':img=unwrap(img,2,3,'garment')
            img.save(d/(slot+'.png'));meta[slot]={'box':box,'pivot':{'torso':[0,-23],'hand':[0,-7],'foot':[0,-17]}.get(slot,[0,0])}
        # Sleeve material inherits garment cloth colors; hem edge is a rolled cuff.
        gar=Image.open(d/'garment.png');a=np.array(gar);h,w=a.shape[:2];sl=cv2.resize(a[:int(h*.48)],(96,80));dark=np.array([int(pal['dark'][k:k+2],16) for k in (1,3,5)]);trim=np.array([int(pal['trim'][k:k+2],16) for k in (1,3,5)]);sl[-10:-6,:,:3]=dark;sl[-6:-3,:,:3]=trim;sl[-3:,:,:3]=dark;Image.fromarray(sl).save(d/'sleeve.png');meta['sleeve']={'box':[0,0,96,80],'pivot':[0,0]};out[id]=meta
    (args.out.parent/'texture_metadata.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
