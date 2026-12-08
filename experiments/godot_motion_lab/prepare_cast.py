from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np,cv2
import os
P=Path(os.environ['GRACE_CLOTHED_WORK']).resolve(); A=P/'private'; D=P/'art'; D.mkdir(parents=True,exist_ok=True)
# select approved original figures and prior concepts, not newly generated identities
for name in ['elisha','woodcutter']:
 im=Image.open(A/f'approved_pack/assets/characters/{name}/full.png').convert('RGBA'); im.save(D/f'{name}.png')
# isolate light paper using background connectivity, preserve interior pale paint
# GrabCut with sure exterior paper and strong dark/saturated foreground, conservative mask.
def extract(src,box,name):
 im=Image.open(src).convert('RGB').crop(box); a=np.array(im); h,w=a.shape[:2]; hsv=cv2.cvtColor(a,cv2.COLOR_RGB2HSV)
 paper=(a[:,:,0]>213)&(a[:,:,1]>191)&(a[:,:,2]>153)&(a[:,:,0].astype(int)-a[:,:,2]<87)
 # conservative foreground shape via largest dark/saturated connected component and hole filling
 fg=(~paper).astype('uint8'); fg[:2]=0;fg[-2:]=0;fg[:,:2]=0;fg[:,-2:]=0
 fg=cv2.morphologyEx(fg,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8)); n,l,stats,_=cv2.connectedComponentsWithStats(fg); fg=(l==1+np.argmax(stats[1:,4])).astype('uint8'); contours,_=cv2.findContours(fg,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE); solid=np.zeros_like(fg);cv2.drawContours(solid,contours,-1,1,-1)
 # GrabCut around silhouette, retain interior
 mask=np.full((h,w),cv2.GC_BGD,np.uint8); mask[cv2.dilate(solid,np.ones((9,9),np.uint8))>0]=cv2.GC_PR_BGD;mask[solid>0]=cv2.GC_PR_FGD;mask[cv2.erode(solid,np.ones((9,9),np.uint8))>0]=cv2.GC_FGD
 cv2.grabCut(a,mask,None,np.zeros((1,65),np.float64),np.zeros((1,65),np.float64),3,cv2.GC_INIT_WITH_MASK)
 alpha=(np.isin(mask,[cv2.GC_FGD,cv2.GC_PR_FGD])*255).astype('uint8'); n,l,stats,_=cv2.connectedComponentsWithStats(alpha);alpha[l!=1+np.argmax(stats[1:,4])]=0
 out=Image.fromarray(np.dstack([a,alpha]));out=out.crop(out.getbbox());out.save(D/f'{name}.png')
extract(A/'concepts/female_character_sheet.png',(12,8,365,925),'villager')
extract(A/'concepts/female_character_sheet.png',(1240,15,1669,925),'elder_woman')
# five-year-old pair from prior lineup, exclude ruler/labels
extract(A/'character_lineup_scale_v06.png',(1547,298,1700,588),'boy')
extract(A/'character_lineup_scale_v06.png',(1700,306,1833,588),'girl')
ims=[]
for f in D.glob('*.png'):
 im=Image.open(f); print(f.stem,im.size); sc=600/im.height; im=im.resize((round(im.width*sc),600)); panel=Image.new('RGB',(im.width+20,630),'#adb9ae');panel.paste(im,(10,20),im);d=ImageDraw.Draw(panel);d.text((10,0),f.stem,fill='black');
 for y in range(0,601,50):d.line((0,y+20,im.width+20,y+20),fill='#b0a298',width=1);d.text((0,y+20),str(round(y/sc)),fill='black')
 ims.append(panel)
can=Image.new('RGB',(sum(i.width for i in ims),630),'white');x=0
for i in ims:can.paste(i,(x,0));x+=i.width
can.save(P/'art_grid.jpg')
