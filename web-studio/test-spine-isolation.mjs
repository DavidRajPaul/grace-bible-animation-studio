import {ariSpineCage} from './rig-art.mjs';
import {clip,directionalPose} from './rig-core.mjs';
import assert from 'node:assert/strict';
const p={width:178,height:300,anchors:[[89,43],[91,243]]};
let count=0;
for(const view of ['front34','profile'])for(let i=0;i<121;i++){
 const j=directionalPose(clip('walk',i/90),view).j;
 const a=ariSpineCage(p,j,.66);
 assert.deepEqual(ariSpineCage(p,{...j,elbowL:[-900,90],wristL:[999,1000],elbowR:[123,456],wristR:[789,123],kneeL:[600,900]},.66),a);count++;
}
console.log(JSON.stringify({samples:count,pass:true}));
