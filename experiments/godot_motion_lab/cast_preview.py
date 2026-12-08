"""Private painted-art gait transfer diagnostic. Uses previous art, manually marked hem and feet.
No new production rig, facing art, grip or full upper limb articulation is claimed.
"""
import math, pathlib, subprocess, json
import numpy as np, cv2
from PIL import Image,ImageDraw,ImageFont
from stance_gait import GAITS, pose, H, HEEL, TOE, verify
from dataclasses import replace
import os
P=pathlib.Path(os.environ['GRACE_CLOTHED_WORK']).resolve()
W,HPIX=1920,1080; GROUND=845; PX=365 # metres to screen px, visual scale board
# name,label, stature, pelvis x/y, hem polyline, shoe box, original floor, skin/ink, lower robe amplitude
# heel/toe sprite is reused with a reflected back shoe only in this diagnostic.
SKIRTS={
 'elisha':[(64,368),(319,368),(327,501),(301,603),(251,619),(119,620),(87,602),(63,475)],
 'woodcutter':[(90,345),(223,345),(229,430),(244,539),(215,557),(80,559),(56,535),(76,440),(98,417)],
 'villager':[(104,354),(247,354),(257,448),(294,781),(239,805),(70,810),(20,782),(6,704),(74,486)],
 'elder_woman':[(68,420),(113,420),(118,532),(177,543),(181,426),(345,425),(348,528),(374,697),(348,795),(110,806),(43,792),(26,714),(8,552)],
 'boy':[(42,151),(109,151),(109,183),(120,216),(94,229),(45,224),(35,218),(44,192)],
 'girl':[(35,135),(97,135),(100,182),(112,224),(88,235),(39,235),(13,222),(31,182)],
}
ARMS={
 'woodcutter':([(35,318),(72,325),(92,337),(85,369),(85,391),(101,406),(94,441),(80,451),(49,451),(34,433),(30,399),(36,350)],(61,328)),
 'villager':([(42,363),(79,371),(83,391),(66,441),(51,479),(45,520),(33,553),(16,552),(0,538),(3,502),(20,465),(31,422)],(59,377)),
 'elder_woman':([(116,422),(151,412),(171,431),(167,456),(179,482),(183,516),(164,550),(145,548),(127,533),(118,508),(121,478)],(139,428)),
 'boy':([(30,122),(48,125),(48,144),(51,160),(55,177),(45,189),(34,188),(28,173),(26,153),(25,139)],(38,126)),
 'girl':([(23,113),(40,116),(40,137),(45,159),(46,175),(35,186),(24,184),(19,169),(19,142)],(31,118)),
}
FAR_ARMS={
 'woodcutter':([(226,324),(248,320),(256,340),(255,374),(260,399),(260,422),(246,445),(232,447),(225,431),(230,398),(225,360)],(241,333)),
 'villager':([(254,379),(277,374),(289,394),(299,442),(312,474),(323,498),(323,528),(314,551),(301,549),(290,533),(287,507),(279,470),(266,428)],(270,389)),
 'elder_woman':([(348,419),(377,413),(390,442),(397,474),(397,502),(387,532),(373,538),(361,526),(356,506),(353,470)],(363,428)),
 'boy':([(110,123),(122,119),(130,133),(130,155),(129,174),(120,187),(111,180),(109,169),(111,146)],(118,128)),
 'girl':([(95,117),(103,114),(111,130),(114,151),(113,172),(105,181),(98,174),(97,158)],(102,124)),
}
CAST=[
 dict(id='elisha',label='Elisha',sub='Older man · approved art',height=1.65,hip=(195,372),hem=[(0,617),(78,611),(110,618),(183,621),(252,613),(302,600),(486,600)],shoe=(210,625,341,694),floor=694,skin='#dc9258',ink='#69432c',robe=1.0,elder=True),
 dict(id='woodcutter',label='Woodcutter',sub='Young man · approved art',height=1.78,hip=(154,353),hem=[(0,533),(56,533),(81,549),(169,557),(220,549),(282,542)],shoe=(160,602,282,668),floor=668,skin='#e5a060',ink='#67402c',robe=.65),
 dict(id='villager',label='Villager',sub='Young woman · concept',height=1.60,hip=(161,401),hem=[(0,777),(25,776),(75,799),(133,810),(208,800),(290,781),(323,781)],shoe=(172,820,294,886),floor=886,skin='#e6a061',ink='#704a32',robe=1.0),
 dict(id='elder_woman',label='Elder woman',sub='Older woman · concept',height=1.50,hip=(222,415),hem=[(0,783),(49,786),(105,797),(179,798),(244,804),(350,792),(397,792)],shoe=(216,801,352,863),floor=863,skin='#d99a65',ink='#67432e',robe=1.0,elder=True),
 dict(id='boy',label='Boy · age 5',sub='Concept art',height=1.10,hip=(70,159),hem=[(0,212),(35,215),(70,225),(110,218),(153,218)],shoe=(81,248,130,278),floor=279,skin='#e2a062',ink='#6a452e',robe=.65,child=True),
 dict(id='girl',label='Girl · age 5',sub='Concept art',height=1.09,hip=(62,158),hem=[(0,223),(25,228),(65,235),(105,230),(133,225)],shoe=(64,251,108,273),floor=274,skin='#e5a76d',ink='#704a34',robe=.85,child=True),
]
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; BOLD='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
fonts={n:ImageFont.truetype(BOLD if b else FONT,n) for n,b in [(16,False),(18,False),(21,False),(26,True),(35,True)]}
def rgb(s):return tuple(int(s[i:i+2],16) for i in (1,3,5))
def color(c,m):return tuple(max(0,min(255,round(x*m))) for x in c)
class Actor:
 def __init__(self,c):
  self.c=c; a=np.array(Image.open(P/'art'/f"{c['id']}.png").convert('RGBA')); h,w=a.shape[:2]; self.a=a
  # preserve the painted garment edge; discard old legs and floor
  hem=np.interp(np.arange(w),[p[0] for p in c['hem']],[p[1] for p in c['hem']]); mask=np.arange(h)[:,None]<=hem[None,:];a=a.copy();a[:,:,3]*=mask
  # Elisha's staff kept in its original hand, but remove old lower shaft from body (separate rigid overlay)
  self.staff=None
  if c['id']=='elisha':
   staff=np.zeros_like(a); staff[:,24:54]=self.a[:,24:54];staff[:410]=0;staff[694:]=0;self.staff=Image.fromarray(staff);a[410:,:,3][:,24:54]=0
  # Scale to common world height, maintain original art proportions.
  self.s=PX*c['height']/c['floor']; self.hx,self.hy=(v*self.s for v in c['hip']);self.leg_scale=(c['floor']-c['hip'][1])*self.s/.963
  self.arms=[]
  for is_far,defs in [(False,ARMS),(True,FAR_ARMS)]:
   if c['id'] not in defs:continue
   poly,pivot=defs[c['id']];am=np.zeros((h,w),np.uint8);cv2.fillPoly(am,[np.array(poly,np.int32)],255);arm=a.copy();arm[:,:,3]=np.minimum(am,a[:,:,3]);
   # Recover occluded cloth only inside the approximate garment polygon; outside is transparency.
   base_g=np.zeros((h,w),np.uint8);cv2.fillPoly(base_g,[np.array(SKIRTS[c['id']],np.int32)],255)
   holes=(am>0)&(base_g>0)&(a[:,:,3]>0);a[:,:,3][am>0]=0
   if holes.any():
    fill=cv2.inpaint(a[:,:,:3].copy(),am,7,cv2.INPAINT_TELEA);a[:,:,:3][holes]=fill[holes];a[:,:,3][holes]=255
   self.arms.append((Image.fromarray(arm).resize((round(w*self.s),round(h*self.s)),Image.Resampling.LANCZOS),tuple(v*self.s for v in pivot),is_far))
  self.body=Image.fromarray(a).resize((round(w*self.s),round(h*self.s)),Image.Resampling.LANCZOS)
  self.bodya=np.array(self.body); self.hh,self.ww=self.bodya.shape[:2]; self.mx,self.my=np.meshgrid(np.arange(self.ww,dtype=np.float32),np.arange(self.hh,dtype=np.float32));
  gm=np.zeros((h,w),np.uint8);cv2.fillPoly(gm,[np.array(SKIRTS[c['id']],np.int32)],255); gm=np.minimum(gm,a[:,:,3]); garment=a.copy();garment[:,:,3]=gm
  # This is a single lower garment drawing, not a duplicate stretched on top of the original.
  upper=a.copy();upper[:,:,3][gm>0]=0; self.upper=Image.fromarray(upper).resize(self.body.size,Image.Resampling.LANCZOS)
  self.garment=np.array(Image.fromarray(garment).resize(self.body.size,Image.Resampling.LANCZOS));
  self.gedges=[]
  for row in self.garment:
   ix=np.where(row[:,3]>200)[0]; self.gedges.append((int(ix[0]),int(ix[-1])) if len(ix)>4 else None)

  shoe=Image.fromarray(self.a).crop(c['shoe']); # remove ground shadow and any stray paper below sole or left of shoe
  # alpha preserves original sandals; in child concept, bottom ruler/shadow must be eliminated
  ar=np.array(shoe); pale=(ar[:,:,0]>220)&(ar[:,:,1]>196)&(ar[:,:,2]>153)&(ar[:,:,0].astype(int)-ar[:,:,2]<85); ar[:,:,3][pale]=0
  shoe=Image.fromarray(ar);self.shoe=shoe;self.skin=rgb(c['skin']);self.ink=rgb(c['ink'])
  # close-up foot source normalized to a heel/toe coordinate system. The source shoe is 3/4, not a new side drawing.
  self.fw=max(15,round((TOE-HEEL)*self.leg_scale)); self.fh=max(12,round(.125*self.leg_scale));self.shoe=self.shoe.resize((self.fw,self.fh),Image.Resampling.LANCZOS)
  if self.staff:self.staff=self.staff.resize(self.body.size,Image.Resampling.LANCZOS)
 def body_frame(self,sw,lean,legs,root):
  """Continuous garment-width correction using measured projected leg extents.
  Whole-source deformation is localized below the hips, with a broad smooth falloff.
  This is diagnostic cloth accommodation, not an independently authored garment mesh.
  """
  ls=self.leg_scale; angle=math.radians(lean); ca,sa=math.cos(angle),math.sin(angle)
  hp=legs[0]['points'][0][1]; chains=[]
  for l in legs:
   pts=[]
   for q in l['points']:
    xx=(q[0]-root)*ls; yy=(q[1]-hp)*ls
    pts.append((self.hx+ca*xx+sa*yy,self.hy-sa*xx+ca*yy))
   chains.append(pts)
  pad=round(ls*.42); ww=self.ww+2*pad
  xx,yy=np.meshgrid(np.arange(ww,dtype=np.float32)-pad,np.arange(self.hh,dtype=np.float32))
  # Use a continuous field instead of a detached overlay or individual warped strips.
  # Approximate garment left/right envelope at each row, from the calibrated polygon.
  left=np.zeros(self.hh,np.float32);right=np.zeros_like(left);dl=np.zeros_like(left);dr=np.zeros_like(left)
  valid=[]
  for row,edge in enumerate(self.gedges):
   if not edge:continue
   a,b=edge;left[row]=a;right[row]=b;valid.append(row)
   if row<=self.hy:continue
   tl,tr=float(a),float(b)
   for chain in chains:
    for (x0,y0),(x1,y1) in zip(chain,chain[1:]):
     if min(y0,y1)-ls*.04<=row<=max(y0,y1)+ls*.04:
      t=max(0,min(1,(row-y0)/(y1-y0))) if abs(y1-y0)>1e-5 else .5
      q=x0+(x1-x0)*t;r=ls*.078
      tl=min(tl,q-r);tr=max(tr,q+r)
   fade=min(1,max(0,(row-self.hy)/(ls*.16)))
   dl[row]=max(-ls*.31,tl-a)*fade;dr[row]=min(ls*.31,tr-b)*fade
  # Broad smoothing preserves smooth folds and prevents knee-shaped bumps.
  if valid:
   lo,hi=valid[0],valid[-1]; ix=np.array(valid); rr=np.arange(self.hh)
   left=np.interp(rr,ix,left[ix]).astype(np.float32);right=np.interp(rr,ix,right[ix]).astype(np.float32)
   # carry the hem deformation through the last row instead of snapping to zero
   dl[hi:]=dl[hi];dr[hi:]=dr[hi]
  size=max(9,round(ls*.22)//2*2+1)
  dl=cv2.GaussianBlur(dl[:,None],(1,size),0).ravel();dr=cv2.GaussianBlur(dr[:,None],(1,size),0).ravel()
  # Smoothly broaden the garment with a modest fabric sway. Shift full lower artwork
  # to avoid a seam; upper arms are outside the affected vertical range or drawn separately.
  fade=np.clip((self.my[:,0]-self.hy)/(ls*.24),0,1)**2
  dx=sw*self.c['robe']*ls*.035*fade
  a=left[:,None];b=right[:,None];aa=a+dl[:,None]+dx[:,None];bb=b+dr[:,None]+dx[:,None]
  # Linear map inside garment, constant continuation outside; staff exception preserved below.
  mapped=a+(xx-aa)*(b-a)/np.maximum(1,bb-aa)
  mapped=np.where(xx<aa,xx-(aa-a),np.where(xx>bb,xx-(bb-b),mapped))
  # no distortion in the waist/upper body
  mapped=np.where(yy<self.hy,xx,mapped)
  # premultiply RGB for warp, then unpremultiply to avoid matte fringes
  src=self.bodya.astype(np.float32);src[:,:,:3]*=src[:,:,3:4]/255
  warped=cv2.remap(src,mapped.astype('float32'),yy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=0)
  alpha=warped[:,:,3:4];warped[:,:,:3]=np.where(alpha>0,warped[:,:,:3]*255/np.maximum(alpha,1e-5),0)
  return Image.fromarray(np.clip(warped,0,255).astype(np.uint8)),pad
 def draw(self,canvas,x,t,g):
  c=self.c; # age/body-specific normalized gait: shorter steps and lower cycle speed for seniors/children
  time_scale=.80 if c.get('elder') else 1.13 if c.get('child') else 1.0
  g=actor_gait(c,g); p=pose(g,t*time_scale); ls=self.leg_scale; root=p['root'];hipy=GROUND+p['hip'][1]*ls
  # continuous diagnostic limb silhouette, original raster upper body
  # local crop reduces raster work and keeps individual parts on one layer stack
  ox=round(x-260); oy=0; lw=570; lh=GROUND+55; x=x-ox
  L=Image.new('RGBA',(lw,lh),(0,0,0,0));d=ImageDraw.Draw(L)
  d.ellipse((x-37*self.c['height'],GROUND-4,x+37*self.c['height'],GROUND+6),fill=(105,89,65,35))
  def conv(q):return (x+(q[0]-root)*ls,GROUND+q[1]*ls)
  for i,l in enumerate(p['legs']):
   pts=list(map(conv,l['points']));a,k,b=pts; # broaden thighs and taper at ankles; one continuous outline with soft shaded interior
   radius=max(4,ls*(.073 if c.get('child') else .064)); rr=[radius*1.18,radius*.89,radius*.55]; skin=color(self.skin,.80 if i==0 else 1); ink=self.ink
   # Draw skin only; robe covers upper leg where appropriate. Reconstructed hidden anatomy is diagnostic.
   def strip(points,rads,fill):
    q=np.array(points); left=[];right=[]
    for j,pt in enumerate(q):
     v=q[min(j+1,2)]-q[max(j-1,0)];v=v/max(np.linalg.norm(v),1e-6); n=np.array([-v[1],v[0]]);left.append(tuple(pt+n*rads[j]));right.append(tuple(pt-n*rads[j]));
    d.polygon(left+right[::-1],fill=fill)
    for pt,r in zip(points,rads):d.ellipse((pt[0]-r,pt[1]-r,pt[0]+r,pt[1]+r),fill=fill)
   strip(pts,[r+1.4 for r in rr],ink);strip(pts,rr,skin);d.line([tuple(np.array(a)*.15+np.array(k)*.85),tuple(np.array(k)*.35+np.array(b)*.65)],fill=color(skin,.85),width=max(1,round(ls*.015)))
   # actual sandal artwork rotates around its ankle; sole geometry is exact in the solver, approximate in painted sprite.
   foot=self.shoe.copy(); ang=l['pitch']; ax=-HEEL*ls;ay=self.fh-H*ls
   # align foot image by affine around local ankle to actual target
   M=cv2.getRotationMatrix2D((ax,ay),-math.degrees(ang),1.);M[:,2]+=np.array([b[0]-ax,b[1]-ay]);im=cv2.warpAffine(np.array(foot),M,(lw,lh),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT);L.alpha_composite(Image.fromarray(im))
  # whole painted torso and garment preserved, phase-linked body lean. Upper arm/face drawing not yet re-rigged.
  lean=p['lean']*(.60 if c.get('elder') else .8);body,pad=self.body_frame(p['hem_sway'],lean,p['legs'],root)
  # image rightward lean means clockwise in y-down coordinates; pivot at hips
  M=cv2.getRotationMatrix2D((self.hx,self.hy),-lean,1.0);M[:,2]+=np.array([x-self.hx,hipy-self.hy]);
  if self.staff:
   # staff remains rigidly attached to source hand (carry diagnostic, no staff-ground constraint)
   st=cv2.warpAffine(np.array(self.staff),M,(lw,lh),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT);L.alpha_composite(Image.fromarray(st))
  arm_ims=[]
  for arm,pivot,is_far in self.arms:
   # Pivot is inside the cuff. Small independent lower-arm rotation; no finger/grip claim.
   theta=2*math.pi*t*time_scale*g.speed/g.stride
   angle=(20 if g.name=='Run' else 3)+(13 if g.name=='Run' else 8)*math.cos(theta+.5+(math.pi if is_far else 0))
   if c.get('elder'):angle*=.48
   A=cv2.getRotationMatrix2D(pivot,angle,1.0);A=np.vstack([A,[0,0,1]])
   AM=M@A
   arm_im=cv2.warpAffine(np.array(arm),AM,(lw,lh),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
   arm_ims.append(Image.fromarray(arm_im))
  M[:,2]-=M[:,:2]@np.array([pad,0.]);out=cv2.warpAffine(np.array(body),M,(lw,lh),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT);L.alpha_composite(Image.fromarray(out));
  for arm_im in reversed(arm_ims):L.alpha_composite(arm_im)
  canvas.alpha_composite(L,(ox,oy))

def actor_gait(c,g):
 # Long, layered garments use shorter strides to avoid implausible hem stretch.
 # Children and older characters use age/garment-aware cadence; run is a gentle jog for elders.
 f=.70 if c.get('elder') else .75 if c['id'] in ('villager','girl') else .92 if c.get('child') else 1.
 return replace(g,speed=g.speed*f,stride=g.stride*f,lift=g.lift*(.48 if c.get('elder') else .60 if c['id'] in ('villager','girl') else .82 if g.name=='Run' else 1.))

def frame(actors,g,t):
 im=Image.new('RGBA',(W,HPIX),'#f8f1e3');d=ImageDraw.Draw(im)
 d.rounded_rectangle((20,20,W-20,HPIX-20),radius=20,fill='#fffaf1',outline='#dac8aa',width=2)
 d.text((45,41),'Grace Studio  /  Clothed gait study',font=fonts[35],fill='#503b2e');d.text((45,91),f'{g.name.upper()}   •   adult reference {g.speed:.2f} m/s   •   heel-to-toe support and extended stance',font=fonts[21],fill='#5e725c')
 # shared ground plane, independent tracking marks show each actor's progress; no moving camera to conceal gait
 for y in [GROUND-305,GROUND-457]:d.line((42,y,W-42,y),fill='#eee2cb',width=1)
 d.line((43,GROUND,W-43,GROUND),fill='#a49276',width=2)
 for i,a in enumerate(actors):
  x=[190,590,895,1190,1470,1745][i]
  p=pose(actor_gait(a.c,g),t*(.80 if a.c.get('elder') else 1.13 if a.c.get('child') else 1.)); step=.25*a.leg_scale
  for j in range(-8,9):
   xx=x+j*step-(p['root']*a.leg_scale)%step
   if x-104<xx<x+104:d.line((xx,GROUND+8,xx,GROUND+15),fill='#c9b69a',width=2)
  a.draw(im,x,t,g)
 d=ImageDraw.Draw(im)
 for i,a in enumerate(actors):
  x=[190,590,895,1190,1470,1745][i]; d.text((x,900),a.c['label'],font=fonts[26],fill='#563f30',anchor='mm');d.text((x,934),a.c['sub'],font=fonts[16],fill='#776a5b',anchor='mm');d.text((x,966),f"{a.c['height']:.2f} m",font=fonts[18],fill='#5d705d',anchor='mm')
 d.text((W/2,1034),'Private art transfer diagnostic  •  original torso/costume art, reconstructed legs  •  facing and full-arm rigs pending',font=fonts[16],fill='#887b6a',anchor='mm')
 return im.convert('RGB')

def render():
 cv2.setNumThreads(1); actors=[Actor(c) for c in CAST]
 for i,g in enumerate(GAITS):
  out=P/f'cast_{i}.mp4';cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{HPIX}','-r','30','-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(out)]
  proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
  for k in range(90):
   im=frame(actors,g,k/30);proc.stdin.write(im.tobytes());
   if k==20:im.save(P/f'cast_{i}_still.jpg',quality=94)
  proc.stdin.close();assert proc.wait()==0; print(out,flush=True)
if __name__=='__main__':render()
