import {pose,clip,defaults} from './rig-core.legacy.mjs';
import {artwork} from './rig-art.legacy.mjs';
import {mkdirSync,writeFileSync} from 'node:fs';
mkdirSync('review',{recursive:true});
const samples=[['neutral',pose(),false],['arm-raise',pose({drop:3,armAngles:{R:[85,140]}}),true],['arm-bend',pose({drop:3,armAngles:{R:[24,115]}}),true],['side-lean',pose({shift:15,drop:9,tilt:4}),false],['knee-bend',clip('squat',2),false],['wave',clip('wave',1.5),true]];
for(const [name,state,open] of samples){for(const bones of [false,true]){const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="540" height="756" viewBox="0 0 500 700">${artwork(state,defaults,{skeleton:bones,open})}</svg>`;writeFileSync(`review/${name}${bones?'-bones':''}.svg`,svg);}}
