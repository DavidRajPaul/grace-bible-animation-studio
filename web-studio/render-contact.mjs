// Debug diagram of the same gait state (not a directional character illustration).
import {soleWalkingPose,footPoint,FOOT,GAIT,links} from './rig-core.legacy.mjs';
import {writeFileSync} from 'node:fs';
const W=1100,H=760, tileW=275,tileH=380;
let svg=`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><rect width="100%" height="100%" fill="#f7f3e9"/>`;
for(let i=0;i<8;i++){
 const q=soleWalkingPose(GAIT.period*i/8), x=(i%4)*tileW,y=Math.floor(i/4)*tileH;
 const p=v=>[137+(v[2]-q.rootZ)*.89,335+(v[1]-q.ground)*.61];
 const line=(a,b,c,w=2)=>`<path d="M${p(a).join(' ')} L${p(b).join(' ')}" stroke="${c}" stroke-width="${w}" stroke-linecap="round" fill="none"/>`;
 svg+=`<g transform="translate(${x},${y})"><rect x="5" y="5" width="265" height="370" rx="8" stroke="#ded6c7" fill="none"/><text x="14" y="23" font-size="13" fill="#263a38" font-family="sans-serif">${i+1} · L ${q.feet.L.mode} / R ${q.feet.R.mode}</text><path d="M15 335 H260" stroke="#9b9383"/>`;
 for(const [a,b]of links){const side=b.endsWith('L')?'L':b.endsWith('R')?'R':null;svg+=line(q.world[a],q.world[b],side==='L'?'#27857a':side==='R'?'#a16a44':'#454c47',side?3:4)}
 for(const s of ['L','R']){const f=q.feet[s],heel=footPoint(f,0,FOOT.sole,FOOT.heel),toe=footPoint(f,0,FOOT.sole,FOOT.toe);svg+=line(f.ankle,heel,'#696458',2)+line(f.ankle,toe,'#696458',2)+line(heel,toe,s==='L'?'#27857a':'#a16a44',4);for(const [v,z]of [[heel,FOOT.heel],[toe,FOOT.toe]]){const [cx,cy]=p(v),active=f.contact&&(f.mode==='flat'||f.pivot===z);svg+=`<circle cx="${cx}" cy="${cy}" r="4" fill="${active?'#238765':'#c38a42'}" stroke="white"/>`}}
 for(const v of Object.values(q.world)){const [cx,cy]=p(v);svg+=`<circle cx="${cx}" cy="${cy}" r="3" fill="#fff" stroke="#4b625b"/>`}
 svg+='</g>';
}
writeFileSync('contact-mechanics.svg',svg+'</svg>');
