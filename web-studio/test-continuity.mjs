import {clip,defaults,directionalPose} from './rig-core.legacy.mjs';
import {artwork} from './rig-art.legacy.mjs';
import {mkdirSync,writeFileSync} from 'node:fs';
mkdirSync('audit',{recursive:true});const report=[];
for(const motion of ['walk','run','idle','wave','squat','shift']){
 const n=['walk','run'].includes(motion)?48:12;
 for(let i=0;i<n;i++){
  const base=clip(motion,i*(motion==='walk'?4/3:motion==='run'?.8:4)/n);
  for(const view of base.world?['front','side']:['front']){
   const q=directionalPose(base,view),name=`${motion}-${view}-${i}`;
   for(const mesh of [true,false]){
    const id=name+(mesh?'-mesh':'-curve');
    writeFileSync(`audit/${id}.svg`,`<svg xmlns="http://www.w3.org/2000/svg" width="500" height="700" viewBox="0 0 500 700">${artwork(q,defaults,{background:false,meshOptions:{enabled:mesh,blend:24,kneeBlend:24}})}</svg>`);
    report.push({id,hip:q.j.pelvis,chest:q.j.chest});
   }
  }
 }
}
writeFileSync('audit/samples.json',JSON.stringify(report));console.log(report.length+' rendered silhouette samples');
