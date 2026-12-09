import assert from 'node:assert/strict';import {clip,pose,L,dist,ik} from './rig-core.mjs';
let samples=0,maxBoneError=0,maxFootError=0;for(const name of ['idle','wave','shift','squat'])for(let i=0;i<96;i++){const q=clip(name,i/24),j=q.j;samples++;for(const s of ['L','R']){for(const [a,b,l]of [['shoulder','elbow',L.upper],['elbow','wrist',L.fore],['hip','knee',L.thigh],['knee','ankle',L.shin]])maxBoneError=Math.max(maxBoneError,Math.abs(dist(j[a+s],j[b+s])-l));maxFootError=Math.max(maxFootError,dist(j['ankle'+s],[250+(s==='L'?-45:45),610]));}assert(!Object.values(q.limits).some(Boolean));}assert(maxBoneError<1e-8);assert(maxFootError<1e-8);for(let i=0;i<96;i++){const a=[0,0],q=ik(a,[500*Math.sin(i),500*Math.cos(i)],91,83,1);assert(Math.abs(dist(a,q.joint)-91)<1e-7);assert(Math.abs(dist(q.joint,q.end)-83)<1e-7);}console.log(JSON.stringify({samples,extremeReachTests:96,maxBoneError,maxFootError,pass:true},null,2));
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
const {soleWalkingPose,footPoint,GAIT,FOOT}=await import('./rig-core.mjs');
let count=0,contactSamples=0,heel=0,toe=0,flat=0,air=0,err=0,penetration=0,anchorErr=0,cycleErr=0,previous=null,maxStep=0;
for(let i=0;i<=1680;i++){
 const t=i/240,q=soleWalkingPose(t),next=soleWalkingPose(t+GAIT.period);count++;
 if(!q.contact.L&&!q.contact.R)air++;
 for(const s of ['L','R']){
 const w=q.world,f=q.feet[s],p=[footPoint(f,0,FOOT.sole,FOOT.heel),footPoint(f,0,FOOT.sole,FOOT.toe)];
 for(const [a,b,l]of [['hip','knee',L.thigh],['knee','ankle',L.shin],['shoulder','elbow',L.upper],['elbow','wrist',L.fore]])err=Math.max(err,Math.abs(dist3(w[a+s],w[b+s])-l));
 penetration=Math.max(penetration,...p.map(v=>v[1]-GAIT.ground));
 if(f.contact){contactSamples++;if(f.mode==='heel')heel++;if(f.mode==='toe')toe++;if(f.mode==='flat')flat++;let active=f.mode==='heel'?[0]:f.mode==='toe'?[1]:[0,1];for(const n of active){anchorErr=Math.max(anchorErr,Math.abs(p[n][1]-GAIT.ground),Math.abs(p[n][2]-(f.anchor+(n===0?FOOT.heel:FOOT.toe))))}}
 if(previous)maxStep=Math.max(maxStep,dist3(previous.world['ankle'+s],w['ankle'+s]));
 }
 for(const k in q.j)cycleErr=Math.max(cycleErr,dist(q.j[k],next.j[k]));previous=q;
}
assert(err<1e-7);assert(penetration<1e-7);assert(anchorErr<1e-7);assert(air===0);assert(cycleErr<1e-7);assert(maxStep<5);assert(heel&&toe&&flat);
console.log(JSON.stringify({soleSamples:count,contactSamples,heel,toe,flat,air,err,penetration,anchorErr,cycleErr,maxStep,pass:true},null,2));
const {RUN,armMesh}=await import('./rig-core.mjs');
let runSamples=0,runFlight=0,runContact=0,runErr=0,runPen=0,runAnchor=0,runCycle=0,runStep=0,lastRun=null,meshValid=0,meshRejected=0;
for(let i=0;i<=1920;i++){
 const t=i/480,q=soleWalkingPose(t,RUN),r=soleWalkingPose(t+RUN.period,RUN);runSamples++;
 if(!q.contact.L&&!q.contact.R)runFlight++;assert(!(q.contact.L&&q.contact.R));
 for(const s of ['L','R']){const f=q.feet[s],w=q.world;
 for(const [a,b,l]of [['hip','knee',L.thigh],['knee','ankle',L.shin],['shoulder','elbow',L.upper],['elbow','wrist',L.fore]])runErr=Math.max(runErr,Math.abs(dist3(w[a+s],w[b+s])-l));
 for(const z of [FOOT.heel,FOOT.toe]){const p=footPoint(f,0,FOOT.sole,z);runPen=Math.max(runPen,p[1]-RUN.ground);if(f.contact&&(f.mode==='flat'||f.pivot===z)){runContact++;runAnchor=Math.max(runAnchor,Math.abs(p[1]-RUN.ground),Math.abs(p[2]-f.anchor-z))}}
 if(lastRun)runStep=Math.max(runStep,dist3(w['ankle'+s],lastRun.world['ankle'+s]));
 const m=armMesh(q.j['shoulder'+s],q.j['elbow'+s],q.j['wrist'+s]);assert(m.weights.every(x=>x>=0&&x<=1));assert(m.vertices.flat().every(Number.isFinite));if(m.valid)meshValid++;else meshRejected++;
 }
 for(const k in q.j)runCycle=Math.max(runCycle,dist(q.j[k],r.j[k]));lastRun=q;
}
assert(runFlight>0&&runErr<1e-7&&runPen<1e-7&&runAnchor<1e-7&&runCycle<1e-7&&runStep<3);
assert(meshValid>0&&meshRejected>0);console.log(JSON.stringify({runSamples,runFlight,runContact,runErr,runPen,runAnchor,runCycle,runStep,meshValid,meshRejected,pass:true},null,2));
