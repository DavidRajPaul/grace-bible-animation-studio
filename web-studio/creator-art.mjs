import {ARCHETYPES,clip,directionalPose,links,clamp,GROUND_Y} from './rig-core.mjs';
import {loadArticulatedAri,renderArticulatedAri} from './rig-art.mjs';
const cv=(w,h)=>Object.assign(document.createElement('canvas'),{width:w,height:h});
const img=async s=>{const i=new Image();i.src=s;await i.decode();return i};
const vadd=(a,b)=>a.map((x,i)=>x+b[i]),vsub=(a,b)=>a.map((x,i)=>x-b[i]),vmul=(a,k)=>a.map(x=>x*k),dot2=(a,b)=>a[0]*b[0]+a[1]*b[1],cross=(a,b)=>a[0]*b[1]-a[1]*b[0],len=a=>Math.hypot(...a);
const faceSlots=['eyes','eyebrows','nose','mouth','ears','hairFront','beard','headBase'];
export const colorsDefault={skin:'#d8a177',eyes:'#6a412a',hair:'#493124',beard:'#493124',shirt:'#648b88',pants:'#534f67',belt:'#9b693e',footwear:'#865837',nails:'#d8a177'};
export const slidersDefault={eyeSpacing:1,eyeScale:1,noseY:0,mouthY:0,jawWidth:1,handWidth:1,handLength:1,fingerLength:1,footLength:1,footWidth:1,bellyWidth:1,shoulderWidth:1,age:0};
export const cast={Ari:{id:'adult_male_ari',slots:{},colors:{}},'Young Girl':{id:'child_girl',slots:{eyes:'soft',eyebrows:'thin',nose:'button',mouth:'happy',hairFront:'twin_braids'},colors:{}},'Heavy Merchant':{id:'adult_male_heavy',slots:{eyes:'soft',eyebrows:'soft',nose:'broad',mouth:'happy',hairFront:'swept',beard:'short'},colors:{}},'Wise Elder':{id:'elder_male',slots:{eyes:'mature',eyebrows:'mature',nose:'long',mouth:'neutral',hairFront:'receding',beard:'silver'},colors:{hair:'#a5a0a0',beard:'#a5a0a0'}}};
export function defaultCharacter(id){if(!ARCHETYPES[id])throw Error('Unknown archetype');const e=Object.values(cast).find(x=>x.id===id);return {version:4,id,view:'front34',motion:'idle',slots:{...(e?.slots??(id==='adult_male_ari'?{}:{eyes:'soft',eyebrows:'soft',nose:'straight',mouth:'happy',hairFront:id==='adult_female'?'shoulder_wavy':id==='elder_female'?'silver_bun':'curly'}))},colors:{...(e?.colors??{})},sliders:{...slidersDefault}}}
export function validateCharacter(raw,pack){if(raw?.version!==4||!ARCHETYPES[raw.id]||!pack.bodies[raw.id])throw Error('Unsupported character');const out=defaultCharacter(raw.id);if(!pack.bodies[raw.id].views.some(v=>v.view===raw.view))throw Error('Artwork unavailable for this view');out.view=raw.view;if(!['idle','wave','walk','run'].includes(raw.motion))throw Error('Unknown motion');out.motion=raw.motion;out.slots={};for(const [k,v] of Object.entries(raw.slots??{})){if(v!=='none'&&!pack.catalog.some(p=>p.slot===k&&p.variant===v))throw Error('Unknown part '+k+': '+v);out.slots[k]=v;}out.colors={};for(const [k,v] of Object.entries(raw.colors??{})){if(!(k in colorsDefault)||!/^#[0-9a-f]{6}$/i.test(v))throw Error('Invalid color');out.colors[k]=v;}for(const [k,v] of Object.entries(raw.sliders??{})){const signed=['noseY','mouthY'].includes(k);if(!(k in slidersDefault)||!Number.isFinite(v)||v<(signed?-.2:k==='age'?0:.8)||v>(signed?.2:k==='age'?1:1.2))throw Error('Invalid slider '+k);out.sliders[k]=v;}return out;}
export async function loadCreatorPack(data){for(const body of Object.values(data.bodies))for(const v of body.views)v.texture=await img(v.image);await Promise.all(data.catalog.map(async p=>{p.texture=await img(p.image);p.base=await img(p.baseImage);p.ink=await img(p.inkImage);}));return await loadArticulatedAri(data);}
function bounds(image){const c=cv(image.width,image.height),x=c.getContext('2d');x.drawImage(image,0,0);const a=x.getImageData(0,0,c.width,c.height).data;let x0=c.width,y0=c.height,x1=0,y1=0;for(let j=0;j<c.height;j++)for(let i=0;i<c.width;i++)if(a[(j*c.width+i)*4+3]>80){x0=Math.min(i,x0);x1=Math.max(i,x1);y0=Math.min(j,y0);y1=Math.max(j,y1);}return [x0,y0,x1+1,y1+1]}
function triangle(ctx,texture,s,d){const a=vsub(s[1],s[0]),b=vsub(s[2],s[0]),det=cross(a,b);if(Math.abs(det)<1e-8)return;const A=vsub(d[1],d[0]),B=vsub(d[2],d[0]),m00=(A[0]*b[1]-B[0]*a[1])/det,m01=(-A[0]*b[0]+B[0]*a[0])/det,m10=(A[1]*b[1]-B[1]*a[1])/det,m11=(-A[1]*b[0]+B[1]*a[0])/det,tx=d[0][0]-m00*s[0][0]-m01*s[0][1],ty=d[0][1]-m10*s[0][0]-m11*s[0][1];const center=vmul(vadd(vadd(d[0],d[1]),d[2]),1/3);ctx.save();ctx.beginPath();for(let i=0;i<3;i++){const a=vsub(d[i],center),q=vadd(d[i],vmul(a,1.45/Math.max(1,len(a))));i?ctx.lineTo(...q):ctx.moveTo(...q);}ctx.closePath();ctx.clip();ctx.transform(m00,m10,m01,m11,tx,ty);ctx.drawImage(texture,0,0);ctx.restore();}
function boneWeight(p,a,b){const d=vsub(b,a),t=clamp(dot2(vsub(p,a),d)/Math.max(.001,dot2(d,d)),0,1);return [len(vsub(p,vadd(a,vmul(d,t)))),t];}
// Build a continuous reference-image cage. Each vertex is influenced by the nearest
// anatomical segment endpoints. This is a calibration-preview rig, not layered production skinning.
function cage(body,texture,offset,scale){const grid=24,rows=Math.ceil(texture.height/grid),cols=Math.ceil(texture.width/grid),uv=[],pts=[],tris=[],weights=[];const bind=Object.fromEntries(Object.entries(body.bind).map(([k,p])=>[k,vadd(p,offset)]));const g=texture.getContext('2d').getImageData(0,0,texture.width,texture.height).data;const bones=links.map(([a,b])=>[a,b,bind[a],bind[b]]);for(let j=0;j<=rows;j++)for(let i=0;i<=cols;i++){const p=[i*texture.width/cols,j*texture.height/rows];uv.push(p);pts.push(p.map(x=>x*scale));const nearest=bones.map(([a,b,x,y])=>{let [d,t]=boneWeight(p,x,y);return {a,b,t,d};}).sort((a,b)=>a.d-b.d).slice(0,3);const sum=nearest.reduce((s,v)=>s+1/(v.d+12)**3,0);weights.push(nearest.map(v=>({...v,w:1/(v.d+12)**3/sum})));}
 for(let j=0;j<rows;j++)for(let i=0;i<cols;i++){const q=j*(cols+1)+i,x0=Math.floor(uv[q][0]),y0=Math.floor(uv[q][1]),x1=Math.min(texture.width,Math.ceil(uv[q+cols+2][0])),y1=Math.min(texture.height,Math.ceil(uv[q+cols+2][1]));let nonempty=false;for(let y=y0;y<y1&&!nonempty;y+=2)for(let x=x0;x<x1;x+=2)if(g[(y*texture.width+x)*4+3]>10){nonempty=true;break;}if(nonempty)tris.push([q,q+1,q+cols+1],[q+1,q+cols+2,q+cols+1]);}
 return {uv,pts,tris,weights,bind};}
function rgb(s){return [1,3,5].map(i=>parseInt(s.slice(i,i+2),16))}
// Preserve original ink and multicolor content. Mask-specific recolor is optional; not
// every white-matted multicolor crop has an artist-authored channel separation.
function colorizeBody(ctx,w,h,col,bodyJ,ari){if(!Object.keys(col).length)return;let im=ctx.getImageData(0,0,w,h),a=im.data;const target=Object.fromEntries(Object.entries(col).map(([k,v])=>[k,rgb(v)])),refs={skin:[219,163,122],shirt:ari?[100,139,136]:[216,205,183],pants:ari?[83,79,103]:[216,205,183],hair:[66,45,33],beard:[66,45,33],belt:[141,95,58],footwear:[130,85,52]};
 for(let i=0;i<a.length;i+=4){if(!a[i+3])continue;let [r,g,b]=[a[i],a[i+1],a[i+2]],y=Math.floor(i/4/w),x=i/4%w,k=null;const head=y<bodyJ.neck[1]-5,leg=y>bodyJ.pelvis[1],warm=r>g+12&&g>b+9&&r>110&&r-b>30&&r<249;
 if(head&&r<125&&r>g&&g>=b&&r-b>12)k=y>bodyJ.head[1]+25?'beard':'hair';
 else if(ari&&y>bodyJ.ankleL[1]-8&&r>g+13&&g>b&&r<180)k='footwear';
 else if(ari&&y>bodyJ.pelvis[1]-85&&y<bodyJ.pelvis[1]-25&&r>g+16&&g>b+10&&r<180)k='belt';
 else if(warm)k='skin';
 else if(ari&&g>r+7&&b>r+7&&y>bodyJ.neck[1]&&y<bodyJ.pelvis[1]+25)k='shirt';
 else if(ari&&leg&&b>r+5&&r>40&&g>35&&b<155)k='pants';
 else if(!ari&&r>130&&g>120&&b>95&&r-g<25&&g-b<35&&y>bodyJ.neck[1]&&y<bodyJ.kneeL[1])k=leg?'pants':'shirt';
 if(k&&target[k])for(let n=0;n<3;n++)a[i+n]=clamp(target[k][n]*(a[i+n]/refs[k][n]),0,255);
 }ctx.putImageData(im,0,0);}

export class CreatorRenderer{
 constructor(pack){this.pack=pack;this.cache=new Map;this.tintCache=new Map;this.stats={};}
 find(slot,variant){return this.pack.catalog.find(p=>p.slot===slot&&p.variant===variant)}
 texture(p,color){if(!color||!p.tintChannel)return p.texture;const key=p.id+color;if(this.tintCache.has(key))return this.tintCache.get(key);const c=cv(p.width,p.height),x=c.getContext('2d');if(p.tintChannel==='eyes'){x.drawImage(p.texture,0,0);const im=x.getImageData(0,0,c.width,c.height),a=im.data,target=rgb(color);for(let i=0;i<a.length;i+=4){const [r,g,b]=[a[i],a[i+1],a[i+2]];if(a[i+3]&&r>50&&r<180&&r>g+10&&g>b+7){const shade=(r+g+b)/3/95;for(let k=0;k<3;k++)a[i+k]=clamp(target[k]*shade,0,255)}}x.putImageData(im,0,0);}else{x.drawImage(p.base,0,0);x.globalCompositeOperation='source-in';x.fillStyle=color;x.fillRect(0,0,c.width,c.height);x.globalCompositeOperation='source-atop';x.drawImage(p.ink,0,0);}this.tintCache.set(key,c);if(this.tintCache.size>120)this.tintCache.delete(this.tintCache.keys().next().value);return c;}
 compose(config){const key=JSON.stringify([config.id,config.view,config.slots,config.colors,config.sliders]);if(this.cache.has(key))return this.cache.get(key);const body=this.pack.bodies[config.id].views.find(v=>v.view===config.view);if(!body)throw Error('No authored view');const A=ARCHETYPES[config.id],pad=[100,90],base=body.texture,bb=bounds(base),s=A.height/(bb[3]-bb[1]),w=base.width+2*pad[0],h=base.height+2*pad[1],c=cv(w,h),ctx=c.getContext('2d'),j=Object.fromEntries(Object.entries(body.bind).map(([k,p])=>[k,vadd(p,pad)])),sl=config.sliders,slots=config.slots,colors=config.colors;
 const draw=(slot,variant,x,y,w,h,colorChannel)=>{const p=this.find(slot,variant);if(!p||variant==='none')return;const tex=this.texture(p,colors[colorChannel??p.tintChannel]);ctx.drawImage(tex,x,y,w,h);};
 // Original reference is retained as the continuous body texture. No procedural substitute.
 ctx.drawImage(base,...pad);colorizeBody(ctx,w,h,colors,j,config.id==='adult_male_ari');
 const head=j.head,neck=j.neck,shL=j.shoulderL,shR=j.shoulderR,hips=j.pelvis,hipL=j.hipL,hipR=j.hipR;const H=A.H/s,headW=H*.71*sl.jawWidth;
 const faceChanged=faceSlots.some(k=>slots[k]&&slots[k]!=='none');
 if(config.view==='front34'&&(config.id!=='adult_male_ari'||faceChanged)){
  if(config.id==='adult_male_ari'&&faceChanged){ctx.clearRect(head[0]-H*.68,pad[1],H*1.36,neck[1]-pad[1]+H*.08);draw('headBase','blank',head[0]-headW*.57,head[1]-H*.49,headW*1.14,H*1.28,'skin');}
  const x=head[0]+H*.04,y=head[1]+H*.015;
  // Pair crops use a shared face anchor. The source kit is front-ish; individual
  // 3/4 eye perspective is a known artistic calibration gate.
  const ew=headW*.84*sl.eyeSpacing,eh=H*.19*sl.eyeScale,eyeV=slots.eyes??'soft';const eyeW=headW*.35*sl.eyeScale;
  if(this.find('eyesL',eyeV)&&this.find('eyesR',eyeV)){draw('eyesL',eyeV,x-ew*.29-eyeW/2,y-eh*.5,eyeW,eh,'eyes');draw('eyesR',eyeV,x+ew*.29-eyeW/2,y-eh*.5,eyeW*.93,eh,'eyes');}else draw('eyes',eyeV,x-ew/2,y-eh*.5,ew,eh,'eyes');
  draw('eyebrows',slots.eyebrows??'soft',x-ew*.5,y-H*.17,ew,H*.07,'hair');
  draw('nose',slots.nose??'straight',x-H*.095,y+H*(.03+sl.noseY),H*.19,H*.25,'skin');
  draw('mouth',slots.mouth??'happy',x-H*.19,y+H*(.23+sl.mouthY),H*.38,H*.15);
  if(slots.ears&&slots.ears!=='none')draw('ears',slots.ears,head[0]-headW*.6,head[1]+H*.02,H*.16,H*.29,'skin');
  const hv=slots.hairFront;if(hv&&hv!=='none'){const p=this.find('hairFront',hv);if(p){let long=['long_wavy','shoulder_wavy','twin_braids','headscarf'].includes(hv),hh=H*(long?1.5:hv.includes('bun')?1.12:.83),ww=headW*1.38;draw('hairFront',hv,head[0]-ww*.5,head[1]-H*.57,ww,hh,'hair');}}
  if(slots.beard&&slots.beard!=='none'){const bv=slots.beard,hh=H*(bv==='silver'||bv==='full'?.55:.31);draw('beard',bv,x-headW*.53,y+H*.17,headW*1.06,hh,'beard');draw('mouth',slots.mouth??'happy',x-H*.19,y+H*(.23+sl.mouthY),H*.38,H*.15);}
  if(sl.age>0){ctx.save();ctx.globalAlpha=.45*sl.age;ctx.strokeStyle='#77513b';ctx.lineWidth=1.6;ctx.beginPath();ctx.moveTo(x-H*.17,y-H*.25);ctx.quadraticCurveTo(x,y-H*.28,x+H*.17,y-H*.25);ctx.stroke();ctx.restore();}
 }
 // Garments are source-art fitting previews, composited into the neutral body cage.
 // No claim of independently weighted sleeve/pelvis seams: a separate pattern pass is needed.
 const shoulderSpan=Math.abs(shR[0]-shL[0]),hipSpan=Math.abs(hipR[0]-hipL[0]),torsoTop=neck[1]-H*.13;
 if(config.view==='front34'){
  if(slots.bottomPelvis&&slots.bottomPelvis!=='none'){const v=slots.bottomPelvis,top=hips[1]-H*.12,bottom=v==='shorts'?(j.kneeL[1]+j.kneeR[1])/2-H*.2:Math.max(j.ankleL[1],j.ankleR[1])+H*.02;draw('bottomPelvis',v,hips[0]-hipSpan*1.04,top,hipSpan*2.08,bottom-top,'pants');}
  if(slots.skirt&&slots.skirt!=='none'){let top=hips[1]-H*.25;draw('skirt',slots.skirt,hips[0]-hipSpan*1.2,top,hipSpan*2.4,(j.kneeL[1]+j.kneeR[1])/2+H*.48-top,'pants');}
  if(slots.topTorso&&slots.topTorso!=='none'){const long=['shirt','jacket','vest'].includes(slots.topTorso),span=Math.max(shoulderSpan*(long?1.52:1.52),long?Math.abs(j.wristR[0]-j.wristL[0])+H*.5:shoulderSpan)*sl.shoulderWidth;const height=long?Math.max(hips[1]-torsoTop+H*.12,(j.wristL[1]+j.wristR[1])/2-torsoTop+H*.05):hips[1]-torsoTop+H*.15;draw('topTorso',slots.topTorso,(shL[0]+shR[0])/2-span/2,torsoTop,span,height,'shirt');}
  if(slots.belt&&slots.belt!=='none')draw('belt',slots.belt,hips[0]-hipSpan*.87,hips[1]-H*.32,hipSpan*1.74,H*.27,'belt');
  if(slots.outerRobe&&slots.outerRobe!=='none')draw('outerRobe',slots.outerRobe,(shL[0]+shR[0])/2-shoulderSpan*.76,torsoTop,shoulderSpan*1.52,H*1.1,'shirt');
  if(slots.hat&&slots.hat!=='none')draw('hat',slots.hat,head[0]-H*.67,head[1]-H*.72,H*1.34,H*.43,'shirt');
  // A hand substitution is a source pose preview. The opposite hand remains drawn on the base.
  if(slots.hands&&slots.hands!=='none'){const wrist=j.wristR;ctx.clearRect(wrist[0]-H*.18,wrist[1]-H*.04,H*.37,H*.42);draw('hands',slots.hands,wrist[0]-H*.16,wrist[1]-H*.06,H*.36*sl.handWidth,H*.43*sl.handLength,'skin');}
 }
 const mesh=cage(body,c,pad,s),origin=[250-(bb[0]+bb[2]+2*pad[0])*s/2,GROUND_Y-(bb[3]+pad[1])*s];const result={body,texture:c,mesh,origin,scale:s,ref:directionalPose(clip('idle',0,config.id),config.view)};this.cache.clear();this.cache.set(key,result);return result;
 }
 render(ctx,config,t,{bones=false,wire=false,background=true}={}){if(config.id==='adult_male_ari'&&this.pack.articulated?.adult_male_ari?.[config.view])return this.stats=renderArticulatedAri(ctx,this.pack,config,t,{bones,wire,background});const q=this.compose(config),{mesh,origin,scale}=q,state=directionalPose(clip(config.motion,t,config.id),config.view),deltas=Object.fromEntries(Object.entries(state.j).map(([k,p])=>[k,vsub(p,q.ref.j[k])]));const sl=config.sliders;const hip=mesh.bind.pelvis,ch=mesh.bind.chest,head=mesh.bind.head,H=ARCHETYPES[config.id].H/scale;
 let pts=mesh.uv.map((p,i)=>{const ds=mesh.weights[i].reduce((a,w)=>vadd(a,vmul(vadd(vmul(deltas[w.a],1-w.t),vmul(deltas[w.b],w.t)),w.w)),[0,0]);let x=0,y=0;const belly=Math.max(0,1-Math.abs(p[1]-(hip[1]-H*.7))/(H*.72));x+=(p[0]-hip[0])*(sl.bellyWidth-1)*belly;const shoulders=Math.max(0,1-Math.abs(p[1]-ch[1])/(H*.65));x+=(p[0]-ch[0])*(sl.shoulderWidth-1)*shoulders;const jaw=Math.max(0,1-Math.abs(p[1]-(head[1]+H*.22))/(H*.35));x+=(p[0]-head[0])*(sl.jawWidth-1)*jaw;for(const side of ['L','R']){const wr=mesh.bind['wrist'+side],an=mesh.bind['ankle'+side],hand=Math.max(0,1-len(vsub(p,vadd(wr,[0,H*.18])))/(H*.45)),foot=Math.max(0,1-len(vsub(p,vadd(an,[0,H*.13])))/(H*.45));x+=(p[0]-wr[0])*(sl.handWidth-1)*hand;y+=Math.max(0,p[1]-wr[1])*(sl.handLength-1+(sl.fingerLength-1)*clamp((p[1]-wr[1])/H/.35,0,1))*hand;x+=(p[0]-an[0])*(sl.footWidth-1)*foot;y+=Math.max(0,p[1]-an[1])*(sl.footLength-1)*foot;}
 return vadd(vmul(vadd(p,[x,y]),scale),ds);});
 const base=mesh.pts;const minArea=p=>Math.min(...mesh.tris.map(([a,b,c])=>cross(vsub(p[b],p[a]),vsub(p[c],p[a]))));let factor=1;while(minArea(pts)<=.01&&factor>.06){factor*=.75;pts=base.map((p,i)=>vadd(p,vmul(vsub(pts[i],p),.75)));}if(minArea(pts)<=.01){pts=base;factor=0;}
 ctx.clearRect(0,0,500,700);if(background){ctx.fillStyle='#f7f4ee';ctx.fillRect(0,0,500,700);ctx.strokeStyle='#ccc5b6';ctx.beginPath();ctx.moveTo(20,GROUND_Y);ctx.lineTo(480,GROUND_Y);ctx.stroke();}
 const dst=pts.map(p=>vadd(p,origin));if(config.motion==='idle'&&t===0&&Object.entries(sl).every(([k,v])=>v===slidersDefault[k]))ctx.drawImage(q.texture,origin[0],origin[1],q.texture.width*scale,q.texture.height*scale);else for(const tr of mesh.tris)triangle(ctx,q.texture,tr.map(i=>mesh.uv[i]),tr.map(i=>dst[i]));
 if(wire){ctx.strokeStyle='#1b958c';ctx.lineWidth=.6;for(const tr of mesh.tris){ctx.beginPath();tr.forEach((i,k)=>k?ctx.lineTo(...dst[i]):ctx.moveTo(...dst[i]));ctx.closePath();ctx.stroke();}}
 if(bones){ctx.strokeStyle='#13857c';ctx.fillStyle='#fff';ctx.lineWidth=2;const bind=Object.fromEntries(Object.entries(mesh.bind).map(([k,p])=>[k,vadd(vadd(vmul(p,scale),origin),vmul(deltas[k],factor))]));for(const [a,b] of links){ctx.beginPath();ctx.moveTo(...bind[a]);ctx.lineTo(...bind[b]);ctx.stroke();}for(const p of Object.values(bind)){ctx.beginPath();ctx.arc(...p,3,0,Math.PI*2);ctx.fill();ctx.stroke();}}
 return this.stats={triangles:mesh.tris.length,guardFactor:factor,folds:minArea(pts)<=.01?1:0,view:config.view,mode:'reference-image cage calibration'};}
}
