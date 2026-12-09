// Drawing-local units. Reference height is metadata, not a calibrated world projection.
export const H=95, GROUND_Y=640;
export const L={upper:84,fore:79,thigh:116,shin:116};
export const PROPORTIONS={pelvisY:380,chest:149,neck:36,head:54,shoulder:59,hip:34};
// Anatomical presets are independently calibrated, not uniformly scaled adults.
// Lengths are stage-local; all heights use the same drawing-units-per-metre.
const PIXELS_PER_METRE=95*5.75/1.70;
function family(heightM,headsTall,lengths,shape,posture=0){
 const height=heightM*PIXELS_PER_METRE,H=height/headsTall,sole=shape.sole;
 const pelvisY=GROUND_Y-sole-lengths.thigh-lengths.shin+shape.kneeSlack;
 const headY=GROUND_Y-height+H*.53;
 const axial=pelvisY-headY,neck=shape.neck,head=shape.head;
 return Object.freeze({heightM,headsTall,H,height,scale:height/(95*5.75),lengths:Object.freeze(lengths),proportions:Object.freeze({pelvisY,chest:axial-neck-head,neck,head,shoulder:shape.shoulder,hip:shape.hip}),foot:Object.freeze({heel:-18*shape.footScale,toe:34*shape.footScale,sole,halfWidth:17*shape.footScale}),posture,torsoWidth:shape.torsoWidth,footStance:shape.footStance});
}
export const ARCHETYPES=Object.freeze({
 adult_male_ari:Object.freeze({heightM:1.70,headsTall:5.75,H:95,height:95*5.75,scale:1,lengths:L,proportions:PROPORTIONS,foot:{heel:-18,toe:34,sole:30,halfWidth:17},posture:0,torsoWidth:1,footStance:43}),
 child_boy:family(1.22,4.5,{upper:61,fore:53,thigh:73,shin:72},{sole:23,kneeSlack:7,neck:21,head:43,shoulder:34,hip:23,footScale:.72,torsoWidth:.71,footStance:30}),
 child_girl:family(1.20,4.5,{upper:59,fore:52,thigh:72,shin:71},{sole:22,kneeSlack:7,neck:21,head:43,shoulder:33,hip:24,footScale:.70,torsoWidth:.69,footStance:30}),
 adult_female:family(1.64,5.75,{upper:79,fore:74,thigh:116,shin:112},{sole:27,kneeSlack:7,neck:34,head:49,shoulder:48,hip:39,footScale:.92,torsoWidth:.9,footStance:40}),
 adult_male_heavy:family(1.72,5.6,{upper:87,fore:79,thigh:109,shin:110},{sole:31,kneeSlack:10,neck:33,head:50,shoulder:70,hip:46,footScale:1.05,torsoWidth:1.25,footStance:50}),
 elder_male:family(1.62,5.4,{upper:81,fore:76,thigh:105,shin:108},{sole:28,kneeSlack:9,neck:32,head:49,shoulder:53,hip:34,footScale:.93,torsoWidth:.92,footStance:40},7),
 elder_female:family(1.56,5.3,{upper:77,fore:70,thigh:100,shin:101},{sole:27,kneeSlack:8,neck:30,head:48,shoulder:48,hip:41,footScale:.89,torsoWidth:1.02,footStance:41},6)
});
export const defaults={name:'Ari',heightM:1.70,skin:'#bc8054',hair:'#392d27',shirt:'#648b88',pants:'#534f67',eyes:'#49352b',hairStyle:'curly',beard:'short',mood:'happy'};
export const dist=(a,b)=>Math.hypot(b[0]-a[0],b[1]-a[1]);
export const mix=(a,b,t)=>a.map((x,i)=>x+(b[i]-x)*t);
export const add=(a,b)=>a.map((x,i)=>x+b[i]);
export const sub=(a,b)=>a.map((x,i)=>x-b[i]);
export const mul=(a,k)=>a.map(x=>x*k);
export const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
export const smooth=t=>{t=clamp(t,0,1);return t*t*(3-2*t)};
export function ik(a,target,l1,l2,bend,maxBend=145){
 if(!(l1>0&&l2>0&&Number.isFinite(maxBend)&&maxBend>0&&maxBend<180&&[...a,...target].every(Number.isFinite)))throw Error('Invalid joint geometry');
 const delta=sub(target,a),r=Math.hypot(...delta),u=r>1e-9?mul(delta,1/r):[0,1],n=[-u[1],u[0]];
 const min=Math.sqrt(l1*l1+l2*l2+2*l1*l2*Math.cos(maxBend*Math.PI/180));
 const d=clamp(r,min,l1+l2-.0001),x=(l1*l1-l2*l2+d*d)/(2*d),h=Math.sqrt(Math.max(0,l1*l1-x*x));
 return {joint:add(add(a,mul(u,x)),mul(n,h*bend)),end:add(a,mul(u,d)),clamped:Math.abs(d-r)>1e-4};
}
export function pose({shift=0,drop=0,tilt=0,arms,feet,armAngles,archetype='adult_male_ari'}={}){
 const A=ARCHETYPES[archetype];if(!A)throw Error("Unknown archetype "+archetype);const P=A.proportions,B=A.lengths;
 const p=[250+shift,P.pelvisY+drop], angle=tilt*Math.PI/180, u=[Math.cos(angle),Math.sin(angle)],v=[Math.sin(angle),-Math.cos(angle)];
 const chest=add(p,mul(v,P.chest)),neck=add(chest,mul(v,P.neck)),head=add(neck,mul(v,P.head));
 const j={pelvis:p,chest,neck,head}; const limits={};
 for(const [side,sign] of [['L',-1],['R',1]]){
  const hip=add(p,mul(u,P.hip*sign)),shoulder=add(chest,mul(u,P.shoulder*sign));
  const ft=feet?.[side]??[250+sign*(A.footStance+2*A.scale),GROUND_Y-A.foot.sole];
  const at=arms?.[side]??add(shoulder,[sign*18*A.scale,(B.upper+B.fore)*158/163]);
  const leg=ik(hip,ft,B.thigh,B.shin,-sign,105); let arm=ik(shoulder,at,B.upper,B.fore,-sign,145);
  if(armAngles?.[side]){const [upper,fore]=armAngles[side].map(x=>x*Math.PI/180);const joint=add(shoulder,[B.upper*Math.sin(upper),B.upper*Math.cos(upper)]);arm={joint,end:add(joint,[B.fore*Math.sin(fore),B.fore*Math.cos(fore)]),clamped:false}}
  Object.assign(j,{['hip'+side]:hip,['knee'+side]:leg.joint,['ankle'+side]:leg.end,['shoulder'+side]:shoulder,['elbow'+side]:arm.joint,['wrist'+side]:arm.end});
  limits['leg'+side]=leg.clamped; limits['arm'+side]=arm.clamped;
 }
 return {j,limits,tilt,archetype};
}
export function clip(name,t,archetype='adult_male_ari'){
 const A=ARCHETYPES[archetype];if(!A)throw Error("Unknown archetype");const make=o=>pose({...o,archetype,shift:(o.shift??0)*A.scale,drop:(o.drop??0)*A.scale});
 const phase=(t%4)/4, s=Math.sin(phase*Math.PI*2),breathe=Math.sin(t*Math.PI*2/4);
 if(name==='walk')return soleWalkingPose(t,archetypeGait(archetype,false));
 if(name==='run')return soleWalkingPose(t,archetypeGait(archetype,true));
 if(name==='wave'){
  const raise=smooth(t/.85)*smooth((4-t)/.85), swing=Math.sin((t-.85)*2*Math.PI*1.05)*raise;
  return make({shift:-7*raise,drop:2*raise,tilt:-2.5*raise,armAngles:{R:[14+66*raise,-4+150*raise+13*swing]}});
 }
 if(name==='squat'){const q=(1-Math.cos(phase*Math.PI*2))/2;return make({shift:0,drop:36*q,tilt:0,armAngles:{L:[-16-14*q,3+7*q],R:[16+14*q,-3-7*q]}})}
 if(name==='shift')return make({shift:18*s,drop:5+1*Math.cos(phase*Math.PI*4),tilt:3*s});
 return make({drop:1.0+.65*breathe,shift:2*breathe,tilt:.7*breathe});
}
export const links=[['pelvis','chest'],['chest','neck'],['neck','head'],...['L','R'].flatMap(s=>[['chest','shoulder'+s],['shoulder'+s,'elbow'+s],['elbow'+s,'wrist'+s],['pelvis','hip'+s],['hip'+s,'knee'+s],['knee'+s,'ankle'+s]])];

// World gait: x lateral, y down, z forward. The camera follows the root in z.
// Lengths are measured in drawing units; metres derive from the character height.
// The foot anchors are fixed in world coordinates for the complete stance interval.
export const WALK={period:4/3,stride:128,stance:.60,ground:GROUND_Y-30};
export const dot=(a,b)=>a.reduce((n,v,i)=>n+v*b[i],0);
export function ik3(a,b,l1,l2,pole){
 const delta=sub(b,a),d=dist3(a,b);if(d>l1+l2+1e-7||d<Math.abs(l1-l2)+1e-7)throw Error('Unreachable walking target');
 const u=mul(delta,1/d),v0=sub(pole,mul(u,dot(pole,u))),v=mul(v0,1/Math.hypot(...v0));
 const x=(l1*l1-l2*l2+d*d)/(2*d),h=Math.sqrt(Math.max(0,l1*l1-x*x));
 return add(add(a,mul(u,x)),mul(v,h));
}
export const dist3=(a,b)=>Math.hypot(...sub(a,b));
export function walkingPose(t){
 const {period,stride,stance,ground}=WALK, phase=t/period, rootZ=phase*stride;
 const shift=-10*Math.sin(phase*2*Math.PI), bob=8+4*Math.cos(phase*4*Math.PI), tilt=-1.3*Math.sin(phase*2*Math.PI);
 const base=pose({shift,drop:bob,tilt}), world={}, contact={}, footPitch={};
 for(const [key,v] of Object.entries(base.j))world[key]=[v[0],v[1],rootZ];
 for(const [s,sign,offset] of [['L',-1,0],['R',1,.5]]){
  const k=Math.floor(phase+offset),f=phase+offset-k,anchor=(k-offset)*stride+stance*stride/2;
  const q=clamp((f-stance)/(1-stance),0,1), swing=f>=stance;
  const lift=swing?31*Math.sin(Math.PI*q)**2:0;
  const z=anchor+(swing?stride*smooth(q):0),x=250+sign*46;
  const ankle=[x,ground-lift,z],hip=world['hip'+s];
  world['ankle'+s]=ankle;world['knee'+s]=ik3(hip,ankle,L.thigh,L.shin,[0,0,1]);
  contact[s]=!swing;footPitch[s]=swing?Math.sin(2*Math.PI*q)*12:0;
  // Opposite arm swing, forward forearm flexion. Fixed length in 3D, lateral clearance.
  const a=world['shoulder'+s], u=(-22*Math.cos(2*Math.PI*f))*Math.PI/180, v=u+(.16+.14*Math.max(0,Math.sin(2*Math.PI*f)));
  const vec=(theta,len,lat)=>{let x=lat*sign;let yz=Math.sqrt(len*len-x*x);return [x,yz*Math.cos(theta),yz*Math.sin(theta)]};
  world['elbow'+s]=add(a,vec(u,L.upper,11));world['wrist'+s]=add(world['elbow'+s],vec(v,L.fore,3));
 }
 const rad=12*Math.PI/180,project=v=>[v[0],ground+(v[1]-ground)*Math.cos(rad)+(v[2]-rootZ)*Math.sin(rad)];
 const j=Object.fromEntries(Object.entries(world).map(([k,v])=>[k,project(v)]));
 return {j,world,contact,footPitch,rootZ,tilt,limits:{},view:'frontWalk',projection:'orthographic 12deg down'};
}

// Sole-space gait model: two physical contact points and a rigid foot, with a
// heel strike, flat-foot interval, toe-off and a continuous swing trajectory.
// All units are drawing units; no claim of calibrated human dynamics.
export const FOOT={heel:-18,toe:34,sole:30,halfWidth:17};
export const GAIT={period:4/3,stride:124,stance:.62,ground:GROUND_Y};
export const RUN={period:.8,stride:184,stance:.40,ground:GROUND_Y,running:true};
export function archetypeGait(id='adult_male_ari',running=false){const a=ARCHETYPES[id];if(!a)throw Error('Unknown archetype');const g=running?RUN:GAIT;if(id==='adult_male_ari')return g;const ratio=(a.lengths.thigh+a.lengths.shin)/(L.thigh+L.shin);return {...g,archetype:id,stride:g.stride*ratio*(a.posture?.86:1),period:g.period*(a.posture?1.14:Math.sqrt(a.scale)),liftScale:ratio,foot:a.foot,footStance:a.footStance};}
export function footOffset(x,y,z,pitch){const r=pitch*Math.PI/180;return [x,y*Math.cos(r)+z*Math.sin(r),z*Math.cos(r)-y*Math.sin(r)]}
export function footPoint(foot,x,y,z){return add(foot.ankle,footOffset(x,y,z,foot.pitch))}
function anchoredFoot(x,anchor,pitch,pivot,ground,foot=FOOT){const d=footOffset(0,foot.sole,pivot,pitch);return {ankle:sub([x,ground,anchor+pivot],d),pitch,pivot}}
export function gaitFoot(phase,side,config=GAIT){
 const foot=config.foot??FOOT;
 const {stride,stance,ground}=config,sign=side==='L'?-1:1,offset=side==='L'?0:.5,k=Math.floor(phase+offset),f=phase+offset-k;
 const anchor=(k-offset)*stride+stance*stride/2,x=250+sign*(config.footStance??43);
 const strike=config.running?0:-17,release=config.running?32:25,heelEnd=.10,toeStart=stance-.15;
 if(f<stance){
  let pitch=f<heelEnd?strike*(1-smooth(f/heelEnd)):f>toeStart?release*smooth((f-toeStart)/(stance-toeStart)):0;
  const pivot=pitch<0?foot.heel:pitch>0?foot.toe:0;
  return {...anchoredFoot(x,anchor,pitch,pivot,ground,foot),contact:true,phase:f,anchor,toeFlex:Math.max(0,pitch)/release,mode:pitch<0?'heel':pitch>0?'toe':'flat'};
 }
 const q=clamp((f-stance)/(1-stance),0,1),a=anchoredFoot(x,anchor,release,foot.toe,ground,foot),b=anchoredFoot(x,anchor+stride,strike,foot.heel,ground,foot);
 const pitch=release+(strike-release)*smooth(q),z=a.ankle[2]+(b.ankle[2]-a.ankle[2])*smooth(q),lift=(config.running?67:34)*(config.liftScale??1)*Math.sin(Math.PI*q)**2;
 const lowest=Math.max(...[foot.heel,foot.toe].map(z=>footOffset(0,foot.sole,z,pitch)[1]));
 return {ankle:[x,ground-lowest-lift,z],pitch,contact:false,phase:f,anchor,toeFlex:Math.max(0,pitch)/release,mode:'swing'};
}
// A camera change projects the same world pose; it never regenerates motion.
export function projectGait(v,state){const rad=state.cameraPitch*Math.PI/180, yaw=(state.cameraYaw||0)*Math.PI/180, x=v[0]-250,z=v[2]-state.rootZ;return [250+x*Math.cos(yaw)+z*Math.sin(yaw),state.screenGround+(v[1]-state.ground)*Math.cos(rad)+(z*Math.cos(yaw)-x*Math.sin(yaw))*Math.sin(rad)]}
export function directionalPose(state,view='front'){
 if(view==='front')return state;
 if(!['side','profile','front34'].includes(view))throw Error('Unknown view '+view);
 const world=state.world??Object.fromEntries(Object.entries(state.j).map(([k,v])=>[k,[...v,0]]));
 const q={...state,world,rootZ:state.rootZ??0,ground:state.ground??GROUND_Y,screenGround:state.screenGround??GROUND_Y,cameraYaw:view==='front34'?25:90,cameraPitch:view==='front34'?12:6,direction:view==='front34'?'front34':'side'};
 q.j=Object.fromEntries(Object.entries(world).map(([k,v])=>[k,projectGait(v,q)]));
 q.tilt=Math.atan2(q.j.chest[0]-q.j.pelvis[0],q.j.pelvis[1]-q.j.chest[1])*180/Math.PI;
 return q;
}
export function soleWalkingPose(t,config=GAIT){
 const A=ARCHETYPES[config.archetype??'adult_male_ari'],P=A.proportions,B=A.lengths;
 const {period,stride,stance,ground,running=false}=config,phase=t/period,rootZ=phase*stride,feet={L:gaitFoot(phase,'L',config),R:gaitFoot(phase,'R',config)};
 // Transfer pelvis toward the supporting foot; cross-fade during double support.
 const support=s=>{const f=feet[s].phase;if(!feet[s].contact)return 0;return smooth(f/.105)*smooth((stance-f)/.105)};
 const wL=support('L'),wR=support('R'),sum=wL+wR||1,shift=running?-8*A.scale*Math.sin(phase*2*Math.PI):13*A.scale*(wR-wL)/sum;
 const yaw=(running?11:9)*Math.sin(phase*2*Math.PI),roll=running?-2*Math.sin(phase*2*Math.PI):2.1*(wR-wL)/sum;
 const stepPhase=((phase%0.5)+0.5)%0.5, flight=running&&stepPhase>stance;
 // Authored compression during stance, parabolic lift during aerial interval.
 // No claim of force integration. Reach correction below remains authoritative.
 const q=flight?(stepPhase-stance)/(.5-stance):0;
 const bob=running?(flight?5-22*4*q*(1-q):5+12*Math.sin(Math.PI*stepPhase/stance)**2):7+4*Math.cos(phase*4*Math.PI);
 const state={rootZ,ground,screenGround:GROUND_Y,cameraPitch:17,feet,world:{},contact:{L:feet.L.contact,R:feet.R.contact},tilt:roll,limits:{},view:running?'frontRun':'frontWalk',projection:'orthographic 17deg down',supportProxy:shift};
 const rad=yaw*Math.PI/180,rollRad=roll*Math.PI/180;
 const pelvis=[250+shift,P.pelvisY+bob*A.scale,rootZ];
 // Solve the vertical pelvis reach margin before constructing the fixed skeleton.
 for(const [s,sign] of [['L',-1],['R',1]]){
  const dx=feet[s].ankle[0]-(pelvis[0]+sign*P.hip*Math.cos(rad)),dz=feet[s].ankle[2]-(rootZ+sign*P.hip*Math.sin(rad));
  const maxVertical=Math.sqrt(Math.max(0,(B.thigh+B.shin-2)**2-dx*dx-dz*dz));
  pelvis[1]=Math.max(pelvis[1],feet[s].ankle[1]-maxVertical-sign*P.hip*Math.sin(rollRad));
 }
 const w=state.world;w.pelvis=pelvis;const lean=((running?12:4)+A.posture)*Math.PI/180;const spine=[Math.sin(rollRad)*Math.cos(lean),-Math.cos(rollRad)*Math.cos(lean),Math.sin(lean)];w.chest=add(pelvis,mul(spine,P.chest));w.neck=add(w.chest,mul(spine,P.neck));w.head=add(w.neck,mul(spine,P.head));
 for(const [s,sign] of [['L',-1],['R',1]]){
  const hipOffset=[P.hip*sign*Math.cos(rad)*Math.cos(rollRad),P.hip*sign*Math.sin(rollRad),P.hip*sign*Math.sin(rad)*Math.cos(rollRad)];
  const shoulderOffset=[P.shoulder*sign*Math.cos(rad)*Math.cos(rollRad),P.shoulder*sign*Math.sin(rollRad),-P.shoulder*sign*Math.sin(rad)*Math.cos(rollRad)];
  w['hip'+s]=add(pelvis,hipOffset);w['shoulder'+s]=add(w.chest,shoulderOffset);w['ankle'+s]=feet[s].ankle;w['knee'+s]=ik3(w['hip'+s],feet[s].ankle,B.thigh,B.shin,[0,0,1]);
  const f=feet[s].phase,a=-(running?44:30)*Math.cos(2*Math.PI*f)*Math.PI/180,b=a+(running?1.30:.34)+(running?.12:.19)*Math.max(0,Math.sin(2*Math.PI*f));
  const vec=(theta,len,lat)=>{const x=lat*sign,yz=Math.sqrt(len*len-x*x);return [x,yz*Math.cos(theta),yz*Math.sin(theta)]};
  w['elbow'+s]=add(w['shoulder'+s],vec(a,B.upper,10*A.scale));w['wrist'+s]=add(w['elbow'+s],vec(b,B.fore,3*A.scale));
 }
 state.j=Object.fromEntries(Object.entries(w).map(([k,v])=>[k,projectGait(v,state)]));state.archetype=config.archetype??'adult_male_ari';return state;
}

// Two-bone linear blend skinning on an authored strip, in local bind units.
// Weight edits are bounded and deterministic; folded triangles are rejected.
// Authored strip skinning for all four limbs. First try LBS. If it folds,
// build a tangent-aligned corrective surface with a rounded quadratic bend.
// This is pose-space corrective geometry, not a claim of full rigid-body physics.
export function limbMesh(a,b,c,blend=24,kind='arm',rowWeights={}){
 const l1=kind==='arm'?L.upper:L.thigh,l2=kind==='arm'?L.fore:L.shin;
 const widths=kind==='arm'?[18,18,17.6,17,16.5,16,15.5,15.2,15,14.4,13,11.5,10]:[24,23,22,21,20,19,18,17.8,17,16.5,15.8,15,14];
 const rows=[.29,.44,.59,.73,.84,.94,1,1+.08,1+.20,1+.35,1+.56,1+.78,2].map(v=>v<=1?v*l1:l1+(v-1)*l2);
 blend=clamp(blend,8,38);
 const vertices=[],weights=[],triangles=[];
 const transform=(o,e,len,x,y)=>{const d=sub(e,o),r=Math.hypot(...d);if(r<1e-6)return o;const u=mul(d,1/r),n=[u[1],-u[0]];return add(o,add(mul(u,y*r/len),mul(n,x)))};
 for(let i=0;i<rows.length;i++)for(const side of [-1,0,1]){const y=rows[i],x=widths[i]*side,w=Number.isFinite(rowWeights[i])?clamp(rowWeights[i],0,1):smooth((y-l1+blend)/(2*blend));vertices.push(mix(transform(a,b,l1,x,y),transform(b,c,l2,x,y-l1),w));weights.push(w)}
 for(let i=0;i<rows.length-1;i++)for(let k=0;k<2;k++){let q=i*3+k;triangles.push([q,q+1,q+3],[q+1,q+4,q+3]);}
 const area=(vs,[i,j,k])=>{const u=sub(vs[j],vs[i]),v=sub(vs[k],vs[i]);return u[0]*v[1]-u[1]*v[0]};
 const min=vs=>Math.min(...triangles.map(t=>area(vs,t)));
 let result=vertices,method='weighted',minArea=min(result);
 if(minArea<=1e-5){
  const nrm=v=>mul(v,1/Math.max(1e-9,Math.hypot(...v))),u=nrm(sub(b,a)),v=nrm(sub(c,b));
  const d1=dist(a,b),d2=dist(b,c),radius=Math.min(d1*.52,d2*.65,Math.max(14,blend));
  const before=sub(b,mul(u,radius)),after=add(b,mul(v,radius));
  // Smooth centreline with tangent-matched entry and exit; reduce only the
  // joint envelope if projection causes local foldover. Do not alter bones.
  const centers=[],normals=[];
  for(const y of rows){let pt,tan;if(y<=l1-blend){pt=mix(a,before,(y/l1)/(1-blend/l1));tan=u}else if(y>=l1+blend){pt=mix(after,c,(y-l1-blend)/(l2-blend));tan=v}else{const t=(y-l1+blend)/(2*blend);pt=mix(mix(before,b,t),mix(b,after,t),t);tan=nrm(mix(sub(b,before),sub(after,b),t));}centers.push(pt);normals.push([tan[1],-tan[0]]);}
  for(const factor of [1,.82,.64,.46,.28,.12,.04]){const trial=centers.flatMap((pt,i)=>[-1,0,1].map(sign=>add(pt,mul(normals[i],sign*widths[i]*(1-(1-factor)*Math.exp(-(((rows[i]-l1)/35)**2)))))));const m=min(trial);if(m>1e-5){result=trial;minArea=m;method='corrected';break;}}
 }
 // A foreshortened limb can reverse in projection even with a valid spatial
 // skeleton. Represent overlapping upper and lower surfaces separately then.
 // This is explicit occlusion, not a successful continuous weighted strip.
 if(minArea<=1e-5){
  const segments=[];
  for(const [o,e,w0,w1,weight] of [[mix(a,b,.29),b,widths[0],widths[6],0],[b,c,widths[6],widths[12],1]]){
   const d=sub(e,o),r=Math.hypot(...d);if(r<1e-5)continue;
   const n=[d[1]/r,-d[0]/r];const vs=[add(o,mul(n,-w0)),add(o,mul(n,w0)),add(e,mul(n,-w1)),add(e,mul(n,w1))];
   const ts=[[0,1,2],[1,3,2]];segments.push({vertices:vs,triangles:ts,minArea:Math.min(...ts.map(t=>area(vs,t))),weight});
  }
  return {vertices:result,weights,triangles,minArea,valid:false,rows:rows.length,method:'segmented',segments,joint:b,jointRadius:widths[6],segmentedValid:segments.length===2&&segments.every(s=>s.minArea>1e-5)};
 }
 return {vertices:result,weights,triangles,minArea,valid:true,rows:rows.length,method};
}
export function armMesh(a,b,c,blend=24,rowWeights={}){return limbMesh(a,b,c,blend,'arm',rowWeights)}
