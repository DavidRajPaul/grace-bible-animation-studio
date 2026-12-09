import assert from 'node:assert/strict';import {clip,pose,L,dist,ik} from './rig-core.mjs';
let samples=0,maxBoneError=0,maxFootError=0;for(const name of ['idle','wave','shift','squat'])for(let i=0;i<96;i++){const q=clip(name,i/24),j=q.j;samples++;for(const s of ['L','R']){for(const [a,b,l]of [['shoulder','elbow',L.upper],['elbow','wrist',L.fore],['hip','knee',L.thigh],['knee','ankle',L.shin]])maxBoneError=Math.max(maxBoneError,Math.abs(dist(j[a+s],j[b+s])-l));maxFootError=Math.max(maxFootError,dist(j['ankle'+s],[250+(s==='L'?-52:52),595]));}assert(!Object.values(q.limits).some(Boolean));}assert(maxBoneError<1e-8);assert(maxFootError<1e-8);for(let i=0;i<96;i++){const a=[0,0],q=ik(a,[500*Math.sin(i),500*Math.cos(i)],91,83,1);assert(Math.abs(dist(a,q.joint)-91)<1e-7);assert(Math.abs(dist(q.joint,q.end)-83)<1e-7);}console.log(JSON.stringify({samples,extremeReachTests:96,maxBoneError,maxFootError,pass:true},null,2));
const {walkingPose,dist3,WALK}=await import('./rig-core.mjs');let worldSamples=0,stanceIntervals=0,maxWorldBoneError=0,maxStanceDrift=0,prior=null,minGroundClearance=Infinity,airborne=0,periodError=0;
for(let i=0;i<=960;i++){
 const t=i/240,q=walkingPose(t),r=walkingPose(t+WALK.period);worldSamples++;
 if(!q.contact.L&&!q.contact.R)airborne++;
 for(const s of ['L','R']){
  for(const [a,b,l] of [['hip','knee',L.thigh],['knee','ankle',L.shin],['shoulder','elbow',L.upper],['elbow','wrist',L.fore]])maxWorldBoneError=Math.max(maxWorldBoneError,Math.abs(dist3(q.world[a+s],q.world[b+s])-l));
  const ankle=q.world['ankle'+s];minGroundClearance=Math.min(minGroundClearance,WALK.ground-ankle[1]);
  if(q.contact[s])assert(Math.abs(ankle[1]-WALK.ground)<1e-8);
  if(prior?.contact[s]&&q.contact[s]){maxStanceDrift=Math.max(maxStanceDrift,dist3(prior.world['ankle'+s],ankle));stanceIntervals++}
 }
 for(const k of Object.keys(q.j))periodError=Math.max(periodError,dist(q.j[k],r.j[k]));
 prior=q;
}
assert(maxWorldBoneError<1e-8);assert(maxStanceDrift<1e-8);assert(airborne===0);assert(minGroundClearance>=-1e-8);assert(periodError<1e-7);
console.log(JSON.stringify({worldSamples,stanceIntervals,maxWorldBoneError,maxStanceDrift,minGroundClearance,airborne,periodError,pass:true},null,2));
