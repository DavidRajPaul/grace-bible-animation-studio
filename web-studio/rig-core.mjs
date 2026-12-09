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
 if(name==='walk')return walkingPose(t);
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
