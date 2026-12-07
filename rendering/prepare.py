from PIL import Image, ImageDraw
import numpy as np, cv2, json, shutil
from scipy.ndimage import distance_transform_edt
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; A=ROOT/'assets'; R=ROOT/'rigs'
S=Image.open(A/'reference_sheet.png').convert('RGB'); T=Image.open(A/'reference_style.jpg').convert('RGB')
def crop(im,b):
 s=im.width/1000; return im.crop(tuple(round(v*s) for v in b))
def matte(im):
 a=np.array(im); bg=np.array([248,239,226]); diff=np.max(np.abs(a.astype(float)-bg),2)
 # only remove pale connected background, not interior robe highlights
 candidate=((diff<40)&(a[:,:,0]>211)&(a[:,:,1]>190)&(a[:,:,2]>169)).astype('uint8'); n,l,_,_=cv2.connectedComponentsWithStats(candidate,8)
 borders=np.unique(np.r_[l[0],l[-1],l[:,0],l[:,-1]]); borders=borders[borders!=0]; alpha=np.where(np.isin(l,borders),0,255).astype('uint8')
 n,l,st,_=cv2.connectedComponentsWithStats((alpha>0).astype('uint8'),8); k=1+np.argmax(st[1:,4]); alpha=np.where(l==k,255,0).astype('uint8'); alpha=cv2.GaussianBlur(alpha,(3,3),.55)
 return Image.fromarray(np.dstack([a,alpha]),'RGBA')
def layer(im,poly):
 m=Image.new('L',im.size); ImageDraw.Draw(m).polygon(poly,fill=255); a=np.asarray(im.getchannel('A')); m=np.minimum(a,np.asarray(m)); out=im.copy();out.putalpha(Image.fromarray(m)); return out
def remove(im,poly):
 m=Image.new('L',im.size); ImageDraw.Draw(m).polygon(poly,fill=0); return im
spec={
'elisha':{'box':(110,7,268,235),'head':[(68,0),(305,0),(312,165),(282,195),(244,226),(201,228),(143,199),(67,165)],'pivot':[220,205],'arm':[(290,216),(335,240),(353,271),(386,265),(437,245),(483,260),(485,329),(390,343),(380,415),(338,427),(296,377),(285,308)],'arm_pivot':[306,249],'mouth':[218,137],'mouth_size':[33,13],'eyes':[[188,88],[232,86]],'face':'right'},
'woodcutter':{'box':(282,248,374,468),'head':[(21,0),(224,0),(233,118),(218,171),(193,185),(148,192),(99,180),(30,212),(12,187)],'pivot':[150,179],'arm':[(80,205),(112,212),(130,255),(114,326),(96,355),(98,420),(79,455),(31,460),(22,420),(28,344),(19,311),(32,270)],'arm_pivot':[82,234],'mouth':[174,145],'mouth_size':[29,13],'eyes':[[149,101],[191,99]],'face':'right'}}
for name,v in spec.items():
 p=A/'characters'/name;p.mkdir(exist_ok=True); im=crop(S,v['box']); im=im.resize((im.width*2,im.height*2),Image.Resampling.LANCZOS); im=matte(im); ar=np.array(im); yy,xx=np.indices(ar.shape[:2]); pale=(ar[:,:,0]>220)&(ar[:,:,1]>207)&(ar[:,:,2]>187); region=((yy>610)&(xx>140)&(xx<245)) if name=='elisha' else ((yy>535)&(xx>105)&(xx<179)); ar[:,:,3][pale&region]=0; im=Image.fromarray(ar); im.save(p/'full.png'); v['size']=list(im.size)
 # overlap edges around neck and shoulder; torso is composited under independently rotating parts
 head=layer(im,v['head']); arm=layer(im,v['arm']); head.save(p/'head.png'); arm.save(p/'gesture_arm.png'); body=np.array(im); hm=np.array(head.getchannel('A')); am=np.array(arm.getchannel('A')); body[:,:,3]=np.where((hm>127)|(am>127),0,body[:,:,3]); valid=body[:,:,3]>127; dist,ix=distance_transform_edt(~valid,return_indices=True); yy,xx=np.indices(valid.shape); cover=(dist<23)&(np.array(im.getchannel('A'))>127)&~valid&(((am>127)&(yy<(420 if name=='elisha' else 365)))|((hm>127)&(yy>(175 if name=='elisha' else 160)))); body[cover]=body[ix[0][cover],ix[1][cover]]; Image.fromarray(body).save(p/'body.png');
 # reference turnarounds / expression sheet, original artwork (not newly drawn)
 b=(110,5,981,237) if name=='elisha' else (130,246,981,469); crop(S,b).save(p/'character_sheet.png')
 for pose,(x,y) in {'rest':(0,0),'A':(.6,.12),'B':(.85,.30),'C':(.82,.65),'D':(.9,1),'E':(.58,.78),'F':(.43,.56),'G':(.95,.22),'H':(.78,.38),'X':(0,0)}.items():
  mouth=Image.new('RGBA',im.size); d=ImageDraw.Draw(mouth); cx,cy=v['mouth']; w,h=v['mouth_size'];
  if x:
   # keep original moustache and beard; overlay only the existing mouth aperture
   ww=w*x*.70; hh=h*y*.74+1; d.ellipse((cx-ww,cy-hh*.5,cx+ww,cy+hh),fill=(53,23,19,255));
   if pose in 'BCDHG':d.ellipse((cx-ww*.68,cy-hh*.45,cx+ww*.68,cy-hh*.02+1),fill=(249,220,180,255))
   if pose in 'CDE':d.ellipse((cx-ww*.40,cy+hh*.52,cx+ww*.40,cy+hh*.88),fill=(181,75,58,255))
  mouth.save(p/f'mouth_{pose}.png')
for name,b in [('worker_blue',(65,484,163,654)),('worker_green',(328,489,419,654))]:
 p=A/'characters'/name;p.mkdir(exist_ok=True); im=matte(crop(S,b));im.save(p/'full.png');crop(S,(65,482,321,657) if name=='worker_blue' else (328,482,538,657)).save(p/'character_sheet.png')
crop(S,(553,480,993,659)).save(A/'environments'/'riverbank.png');crop(T,(462,480,999,749)).save(A/'environments'/'river_detail.png');
# iron head extracted by silhouette from actual style reference, not drawn from geometry
p=crop(T,(660,266,785,374)); m=Image.new('L',p.size);d=ImageDraw.Draw(m); sc=p.width/125;d.polygon([(round(x*sc),round(y*sc)) for x,y in [(7,36),(106,2),(118,7),(121,36),(87,48),(60,77),(41,101),(18,70)]],fill=255);p.putalpha(m);p.save(A/'props'/'axe_head.png');
(R/'characters.json').write_text(json.dumps(spec,indent=2))
