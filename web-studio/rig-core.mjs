// Drawing-local units. Reference height is metadata, not a calibrated world projection.
export const L={upper:91,fore:83,thigh:111,shin:112};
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
export function pose({shift=0,drop=0,tilt=0,arms,feet,armAngles}={}){
 const p=[250+shift,374.5+drop], angle=tilt*Math.PI/180, u=[Math.cos(angle),Math.sin(angle)],v=[Math.sin(angle),-Math.cos(angle)];
 const chest=add(p,mul(v,117)),neck=add(chest,mul(v,42)),head=add(neck,mul(v,48));
 const j={pelvis:p,chest,neck,head}; const limits={};
 for(const [side,sign] of [['L',-1],['R',1]]){
  const hip=add(p,mul(u,37*sign)),shoulder=add(chest,mul(u,68*sign));
  const ft=feet?.[side]??[250+sign*52,595];
  const at=arms?.[side]??add(shoulder,[sign*23,171]);
  const leg=ik(hip,ft,L.thigh,L.shin,-sign,105); let arm=ik(shoulder,at,L.upper,L.fore,-sign,145);
  if(armAngles?.[side]){const [upper,fore]=armAngles[side].map(x=>x*Math.PI/180);const joint=add(shoulder,[L.upper*Math.sin(upper),L.upper*Math.cos(upper)]);arm={joint,end:add(joint,[L.fore*Math.sin(fore),L.fore*Math.cos(fore)]),clamped:false}}
  Object.assign(j,{['hip'+side]:hip,['knee'+side]:leg.joint,['ankle'+side]:leg.end,['shoulder'+side]:shoulder,['elbow'+side]:arm.joint,['wrist'+side]:arm.end});
  limits['leg'+side]=leg.clamped; limits['arm'+side]=arm.clamped;
 }
 return {j,limits,tilt};
}
export function clip(name,t){
 const phase=(t%4)/4, s=Math.sin(phase*Math.PI*2),breathe=Math.sin(t*Math.PI*2/4);
 if(name==='walk')return soleWalkingPose(t);
 if(name==='run')return soleWalkingPose(t,RUN);
 if(name==='wave'){
  const raise=smooth(t/.85)*smooth((4-t)/.85), swing=Math.sin((t-.85)*2*Math.PI*1.05)*raise;
  return pose({shift:-7*raise,drop:2*raise,tilt:-2.5*raise,armAngles:{R:[14+66*raise,-4+150*raise+13*swing]}});
 }
 if(name==='squat'){const q=(1-Math.cos(phase*Math.PI*2))/2;return pose({shift:0,drop:36*q,tilt:0,armAngles:{L:[-16-14*q,3+7*q],R:[16+14*q,-3-7*q]}})}
 if(name==='shift')return pose({shift:18*s,drop:5+1*Math.cos(phase*Math.PI*4),tilt:3*s});
 return pose({drop:1.0+.65*breathe,shift:2*breathe,tilt:.7*breathe});
}
export const links=[['pelvis','chest'],['chest','neck'],['neck','head'],...['L','R'].flatMap(s=>[['chest','shoulder'+s],['shoulder'+s,'elbow'+s],['elbow'+s,'wrist'+s],['pelvis','hip'+s],['hip'+s,'knee'+s],['knee'+s,'ankle'+s]])];

// World gait: x lateral, y down, z forward. The camera follows the root in z.
// Lengths are measured in drawing units; metres derive from the character height.
// The foot anchors are fixed in world coordinates for the complete stance interval.
export const WALK={period:4/3,stride:128,stance:.60,ground:595};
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
export const GAIT={period:4/3,stride:124,stance:.62,ground:625};
export const RUN={period:.8,stride:184,stance:.40,ground:625,running:true};
export function footOffset(x,y,z,pitch){const r=pitch*Math.PI/180;return [x,y*Math.cos(r)+z*Math.sin(r),z*Math.cos(r)-y*Math.sin(r)]}
export function footPoint(foot,x,y,z){return add(foot.ankle,footOffset(x,y,z,foot.pitch))}
function anchoredFoot(x,anchor,pitch,pivot,ground){const d=footOffset(0,FOOT.sole,pivot,pitch);return {ankle:sub([x,ground,anchor+pivot],d),pitch,pivot}}
export function gaitFoot(phase,side,config=GAIT){
 const {stride,stance,ground}=config,sign=side==='L'?-1:1,offset=side==='L'?0:.5,k=Math.floor(phase+offset),f=phase+offset-k;
 const anchor=(k-offset)*stride+stance*stride/2,x=250+sign*43;
 const strike=config.running?0:-17,release=config.running?32:25,heelEnd=.10,toeStart=stance-.15;
 if(f<stance){
  let pitch=f<heelEnd?strike*(1-smooth(f/heelEnd)):f>toeStart?release*smooth((f-toeStart)/(stance-toeStart)):0;
  const pivot=pitch<0?FOOT.heel:pitch>0?FOOT.toe:0;
  return {...anchoredFoot(x,anchor,pitch,pivot,ground),contact:true,phase:f,anchor,mode:pitch<0?'heel':pitch>0?'toe':'flat'};
 }
 const q=clamp((f-stance)/(1-stance),0,1),a=anchoredFoot(x,anchor,release,FOOT.toe,ground),b=anchoredFoot(x,anchor+stride,strike,FOOT.heel,ground);
 const pitch=release+(strike-release)*smooth(q),z=a.ankle[2]+(b.ankle[2]-a.ankle[2])*smooth(q),lift=(config.running?67:34)*Math.sin(Math.PI*q)**2;
 const lowest=Math.max(...[FOOT.heel,FOOT.toe].map(z=>footOffset(0,FOOT.sole,z,pitch)[1]));
 return {ankle:[x,ground-lowest-lift,z],pitch,contact:false,phase:f,anchor,mode:'swing'};
}
export function projectGait(v,state){const rad=state.cameraPitch*Math.PI/180;return [v[0],state.screenGround+(v[1]-state.ground)*Math.cos(rad)+(v[2]-state.rootZ)*Math.sin(rad)]}
export function soleWalkingPose(t,config=GAIT){
 const {period,stride,stance,ground,running=false}=config,phase=t/period,rootZ=phase*stride,feet={L:gaitFoot(phase,'L',config),R:gaitFoot(phase,'R',config)};
 // Transfer pelvis toward the supporting foot; cross-fade during double support.
 const support=s=>{const f=feet[s].phase;if(!feet[s].contact)return 0;return smooth(f/.105)*smooth((stance-f)/.105)};
 const wL=support('L'),wR=support('R'),sum=wL+wR||1,shift=running?-8*Math.sin(phase*2*Math.PI):13*(wR-wL)/sum;
 const yaw=(running?11:9)*Math.sin(phase*2*Math.PI),roll=running?-2*Math.sin(phase*2*Math.PI):2.1*(wR-wL)/sum;
 const stepPhase=((phase%0.5)+0.5)%0.5, flight=running&&stepPhase>stance;
 // Authored compression during stance, parabolic lift during aerial interval.
 // No claim of force integration. Reach correction below remains authoritative.
 const q=flight?(stepPhase-stance)/(.5-stance):0;
 const bob=running?(flight?5-22*4*q*(1-q):5+12*Math.sin(Math.PI*stepPhase/stance)**2):7+4*Math.cos(phase*4*Math.PI);
 const state={rootZ,ground,screenGround:625,cameraPitch:17,feet,world:{},contact:{L:feet.L.contact,R:feet.R.contact},tilt:roll,limits:{},view:running?'frontRun':'frontWalk',projection:'orthographic 17deg down',supportProxy:shift};
 const rad=yaw*Math.PI/180,rollRad=roll*Math.PI/180;
 const pelvis=[250+shift,374.5+bob,rootZ];
 // Solve the vertical pelvis reach margin before constructing the fixed skeleton.
 for(const [s,sign] of [['L',-1],['R',1]]){
  const dx=feet[s].ankle[0]-(pelvis[0]+sign*37*Math.cos(rad)),dz=feet[s].ankle[2]-(rootZ+sign*37*Math.sin(rad));
  const maxVertical=Math.sqrt(Math.max(0,(L.thigh+L.shin-2)**2-dx*dx-dz*dz));
  pelvis[1]=Math.max(pelvis[1],feet[s].ankle[1]-maxVertical-sign*37*Math.sin(rollRad));
 }
 const w=state.world;w.pelvis=pelvis;const lean=(running?12:4)*Math.PI/180;const spine=[Math.sin(rollRad)*Math.cos(lean),-Math.cos(rollRad)*Math.cos(lean),Math.sin(lean)];w.chest=add(pelvis,mul(spine,117));w.neck=add(w.chest,mul(spine,42));w.head=add(w.neck,mul(spine,48));
 for(const [s,sign] of [['L',-1],['R',1]]){
  const hipOffset=[37*sign*Math.cos(rad)*Math.cos(rollRad),37*sign*Math.sin(rollRad),37*sign*Math.sin(rad)*Math.cos(rollRad)];
  const shoulderOffset=[68*sign*Math.cos(rad)*Math.cos(rollRad),68*sign*Math.sin(rollRad),-68*sign*Math.sin(rad)*Math.cos(rollRad)];
  w['hip'+s]=add(pelvis,hipOffset);w['shoulder'+s]=add(w.chest,shoulderOffset);w['ankle'+s]=feet[s].ankle;w['knee'+s]=ik3(w['hip'+s],feet[s].ankle,L.thigh,L.shin,[0,0,1]);
  const f=feet[s].phase,a=-(running?39:29)*Math.cos(2*Math.PI*f)*Math.PI/180,b=a+(running?1.05:.28)+(running?.28:.17)*Math.max(0,Math.sin(2*Math.PI*f));
  const vec=(theta,len,lat)=>{const x=lat*sign,yz=Math.sqrt(len*len-x*x);return [x,yz*Math.cos(theta),yz*Math.sin(theta)]};
  w['elbow'+s]=add(w['shoulder'+s],vec(a,L.upper,10));w['wrist'+s]=add(w['elbow'+s],vec(b,L.fore,3));
 }
 state.j=Object.fromEntries(Object.entries(w).map(([k,v])=>[k,projectGait(v,state)]));return state;
}

// Two-bone linear blend skinning on an authored strip, in local bind units.
// Weight edits are bounded and deterministic; folded triangles are rejected.
export function armMesh(a,b,c,blend=24){
 blend=clamp(blend,8,38);const rows=[26,40,54,66,76,85,91,98,108,120,138,156,174];
 const widths=[18,18,17.6,17,16.5,16,15.5,15.2,15,14.4,13,11.5,10];
 const transform=(o,e,len,x,y)=>{const d=sub(e,o),r=Math.hypot(...d);if(r<1e-6)return o;const u=mul(d,1/r),n=[u[1],-u[0]];return add(o,add(mul(u,y*r/len),mul(n,x)))};
 const vertices=[],weights=[],triangles=[];
 for(let i=0;i<rows.length;i++)for(const side of [-1,0,1]){const y=rows[i],x=widths[i]*side,w=smooth((y-L.upper+blend)/(2*blend));vertices.push(mix(transform(a,b,L.upper,x,y),transform(b,c,L.fore,x,y-L.upper),w));weights.push(w)}
 for(let i=0;i<rows.length-1;i++)for(let k=0;k<2;k++){let q=i*3+k;triangles.push([q,q+1,q+3],[q+1,q+4,q+3]);}
 const area=([i,j,k])=>{const u=sub(vertices[j],vertices[i]),v=sub(vertices[k],vertices[i]);return u[0]*v[1]-u[1]*v[0]};
 const minArea=Math.min(...triangles.map(area));return {vertices,weights,triangles,minArea,valid:minArea>1e-5,rows:rows.length};
}
