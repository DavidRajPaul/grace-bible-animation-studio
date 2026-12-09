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
 const p=[250+shift,376+drop], angle=tilt*Math.PI/180, u=[Math.cos(angle),Math.sin(angle)],v=[Math.sin(angle),-Math.cos(angle)];
 const chest=add(p,mul(v,117)),neck=add(chest,mul(v,42)),head=add(neck,mul(v,48));
 const j={pelvis:p,chest,neck,head}; const limits={};
 for(const [side,sign] of [['L',-1],['R',1]]){
  const hip=add(p,mul(u,37*sign)),shoulder=add(chest,mul(u,68*sign));
  const ft=feet?.[side]??[250+sign*52,595];
  const at=arms?.[side]??add(shoulder,[sign*23,165]);
  const leg=ik(hip,ft,L.thigh,L.shin,-sign,105); let arm=ik(shoulder,at,L.upper,L.fore,-sign,145);
  if(armAngles?.[side]){const [upper,fore]=armAngles[side].map(x=>x*Math.PI/180);const joint=add(shoulder,[L.upper*Math.sin(upper),L.upper*Math.cos(upper)]);arm={joint,end:add(joint,[L.fore*Math.sin(fore),L.fore*Math.cos(fore)]),clamped:false}}
  Object.assign(j,{['hip'+side]:hip,['knee'+side]:leg.joint,['ankle'+side]:leg.end,['shoulder'+side]:shoulder,['elbow'+side]:arm.joint,['wrist'+side]:arm.end});
  limits['leg'+side]=leg.clamped; limits['arm'+side]=arm.clamped;
 }
 return {j,limits,tilt};
}
export function clip(name,t){
 const phase=(t%4)/4, s=Math.sin(phase*Math.PI*2),breathe=Math.sin(t*Math.PI*2/4);
 if(name==='wave'){
  const raise=smooth(t/.65)*smooth((4-t)/.65), swing=Math.sin(t*2*Math.PI*1.35)*raise;
  return pose({shift:5*raise,drop:1*raise,tilt:2*raise,armAngles:{R:[24+73*raise,-10+174*raise+16*swing]}});
 }
 if(name==='squat'){const q=(1-Math.cos(phase*Math.PI*2))/2;return pose({shift:0,drop:36*q,tilt:0,armAngles:{L:[-24-9*q,10+2*q],R:[24+9*q,-10-2*q]}})}
 if(name==='shift')return pose({shift:18*s,drop:4+3*Math.cos(phase*Math.PI*4),tilt:3*s});
 return pose({drop:2+1.5*breathe,shift:2*breathe,tilt:.7*breathe});
}
export const links=[['pelvis','chest'],['chest','neck'],['neck','head'],...['L','R'].flatMap(s=>[['chest','shoulder'+s],['shoulder'+s,'elbow'+s],['elbow'+s,'wrist'+s],['pelvis','hip'+s],['hip'+s,'knee'+s],['knee'+s,'ankle'+s]])];
