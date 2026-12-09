import {add,sub,mul,mix,dist,clamp,links,footPoint,projectGait,FOOT,armMesh} from './rig-core.mjs';
const ink='#382d2b';
const color=(c,f)=>{const rgb=c.match(/^#([a-f0-9]{6})$/i);if(!rgb)throw Error('Expected RGB hex');return '#'+[0,2,4].map(i=>Math.round(clamp(parseInt(rgb[1].slice(i,i+2),16)*f,0,255)).toString(16).padStart(2,'0')).join('')};
const p=a=>a.map(x=>x.toFixed(2)).join(' '), unit=a=>mul(a,1/Math.max(.001,Math.hypot(...a))), norm=a=>[-a[1],a[0]], angle=a=>Math.atan2(a[1],a[0])*180/Math.PI-90;
const path=(d,fill,stroke=ink,w=2.6)=>`<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
const ell=(x,y,rx,ry,fill,stroke='none',w=1.7)=>`<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${fill}" stroke="${stroke}" stroke-width="${w}"/>`;
const group=(at,deg,body,scale=1)=>`<g transform="translate(${p(at)}) rotate(${deg}) scale(${scale} 1)">${body}</g>`;
// Continuous outline, using tapered widths and a bounded bisector at the elbow.
function ribbon(a,b,c,w){let u=unit(sub(b,a)),v=unit(sub(c,b)),n1=norm(u),n2=norm(v),n=unit(add(n1,n2));if(Math.hypot(...n)<.1)n=n1;const scale=Math.min(1.4,1/Math.max(.65,n[0]*n1[0]+n[1]*n1[1]));let side=s=>[add(a,mul(n1,w[0]*s)),add(b,mul(n,w[1]*s*scale)),add(c,mul(n2,w[2]*s))];let [a1,b1,c1]=side(1),[a2,b2,c2]=side(-1);return `M${p(a1)} Q${p(mix(a1,b1,.58))} ${p(mix(a1,b1,.83))} Q${p(b1)} ${p(mix(b1,c1,.22))} Q${p(mix(b1,c1,.75))} ${p(c1)} L${p(c2)} Q${p(mix(c2,b2,.72))} ${p(mix(c2,b2,.8))} Q${p(b2)} ${p(mix(b2,a2,.18))} Q${p(mix(b2,a2,.62))} ${p(a2)} Q${p(sub(a,mul(u,7)))} ${p(a1)} Z`}
function hand(at,dir,side,c,open,closed=false){let s=c.skin,sh=color(s,.82);let d=closed?'M-9 -6 Q-14 0 -14 12 Q-16 21 -10 25 Q0 30 11 25 Q18 23 18 13 Q18 5 10 -6 Z':open?'M-10 -5 C-14 2 -13 11 -17 17 Q-23 25 -20 29 Q-16 31 -9 21 L-9 37 Q-8 43 -4 41 L-2 24 L1 41 Q3 46 7 42 L7 24 L11 38 Q14 42 17 37 L15 22 L20 30 Q24 32 25 28 L21 13 Q19 2 10 -5 Z':'M-10 -5 C-14 3 -13 11 -16 18 Q-21 24 -17 28 Q-13 30 -8 21 Q-7 30 -4 36 Q-1 41 3 37 L4 29 L7 38 Q11 41 13 36 L13 26 Q17 32 20 29 Q22 24 18 14 Q17 2 10 -5 Z';return group(at,angle(dir),path(d,s,'none')+path(d.replace(/ Z$/,''),'none',ink,2.6)+path(closed?'M-10 11 Q-3 8 1 13 L4 20 M1 13 Q7 10 12 15 M4 20 Q10 22 14 17':'M-8 21 Q-3 18 0 13 M4 29 L3 24 M13 26 L11 21','none',sh,1.4),side==='L'?-1:1)}
function foot(at,side,c,pitch=0){const s=c.skin,sh=color(s,.8);return group(at,0,path('M-13 -14 Q-17 0 -20 7 Q-27 16 -24 23 Q-13 29 8 28 Q24 27 26 21 Q27 11 14 5 L12 -14 Z',s)+path('M-24 15 Q-10 6 15 9 L24 16 Q24 21 20 23 Q0 17 -23 23Z','#78523b')+path('M-25 22 Q-1 29 26 21 L25 28 Q6 35 -20 30 Q-26 29 -25 22Z','#45362f')+path('M-11 3 Q-2 0 10 3 L12 11 Q0 8 -12 12Z','#a27650')+path('M-12 14 L-13 20 M-3 13 L-4 21 M6 13 L6 20 M14 14 L14 20','none',sh,1.3),side==='L'?-1:1)}
// Draw the actual rigid foot from the same transformed sole vertices used by contact checks.
function projectedFoot(state,side,c){
 const f=state.feet[side],v=(x,y,z)=>projectGait(footPoint(f,x,y,z),state),pt=(x,y,z)=>p(v(x,y,z)),skin=c.skin,sh=color(skin,.8);
 const poly=(points,fill,w=2.1)=>path('M'+points.map(q=>pt(...q)).join(' L')+' Z',fill,ink,w);
 const h=FOOT.heel,t=FOOT.toe,y=FOOT.sole;
 const outline=[[-13,y,h],[-17,y,h+11],[-19,y,t-10],[-12,y,t],[10,y,t],[18,y,t-8],[16,y,h+8],[13,y,h]];
 let art=poly(outline,'#48362e');
 // Closed sidewall prevents the edge-on sole from separating at heel strike.
 for(let i=0;i<outline.length;i++){const a=outline[i],b=outline[(i+1)%outline.length];art+=poly([a,b,[b[0],24,b[2]],[a[0],24,a[2]]],'#624733',1.1);}
 const upper=[[-12,-9,0],[-13,15,h+3],[-15,24,h+7],[-17,24,t-8],[-10,24,t],[9,24,t],[16,24,t-8],[14,15,h+6],[12,-9,0]];
 art+=poly(upper,skin);
 // Straps run across the actual foot, rather than staying screen-horizontal.
 for(const z of [3,21]){const width=z===3?14:17;art+=poly([[-width,17,z-4],[width,17,z-4],[width,24,z+5],[-width,24,z+5]],'#8a5b3d',1.7);art+=path(`M${pt(-width+3,18,z-2)} L${pt(width-3,18,z-2)}`,'none','#bc895a',1.3)}
 for(const x of [-8,0,8])art+=path(`M${pt(x,23,t-4)} L${pt(x,25,t-1)}`,'none',sh,1.3);
 return art;
}
function leg(j,s,c,pitch=0,state=null){const a=j['hip'+s],b=j['knee'+s],end=j['ankle'+s],ank=mix(b,end,.83),fill=c.pants;return (state?.feet?projectedFoot(state,s,c):foot(end,s,c,pitch))+path(ribbon(mix(b,end,.67),mix(b,end,.84),end,[15,13,12]),c.skin)+path(ribbon(a,b,ank,[23,19,15]),fill)+path(`M${p(mix(a,b,.25))} Q${p(add(b,[s==='L'?-8:8,4]))} ${p(mix(b,ank,.4))}`,'none',color(fill,.72),3)+path(`M${p(add(ank,[-14,0]))} Q${p(add(ank,[0,4]))} ${p(add(ank,[14,0]))}`,'none',color(fill,.7),2)}
function arm(j,s,c,open,meshOptions={}){const a=j['shoulder'+s],b=j['elbow'+s],e=j['wrist'+s],f=c.skin,n=norm(unit(sub(e,b)));let surface=path(ribbon(mix(a,b,.26),b,e,[18,16,10.5]),f)+path(`M${p(add(mix(b,e,.15),mul(n,8)))} Q${p(add(mix(b,e,.6),mul(n,7)))} ${p(add(e,mul(n,4)))}`,'none',color(f,.8),2.2);
 if(meshOptions.enabled){const m=armMesh(a,b,e,meshOptions.blend);if(m.valid){const v=m.vertices,edge=[...Array.from({length:m.rows},(_,i)=>v[i*3]),...Array.from({length:m.rows},(_,i)=>v[(m.rows-i-1)*3+2])];surface=path('M'+edge.map(p).join(' L')+' Z',f);const shade=[...Array.from({length:m.rows},(_,i)=>mix(v[i*3],v[i*3+1],.58)),...Array.from({length:m.rows},(_,i)=>v[(m.rows-i-1)*3])];surface+=path('M'+shade.map(p).join(' L')+' Z',color(f,.84),'none');if(meshOptions.wire)for(const tri of m.triangles)surface+=path('M'+tri.map(i=>p(v[i])).join(' L')+' Z','none','#197b81',.8)}}
 return surface+hand(e,sub(e,b),s,c,open,meshOptions.closed)}
function head(j,c,tilt){let skin=c.skin,shadow=color(skin,.78),hair=c.hair,hi=color(hair,1.32),ey=c.eyes,expr=c.mood;let h=group(j.head,tilt,'');let shape=path('M-23 27 L-24 96 Q0 106 24 96 L23 26Z',skin)+path('M-23 29 Q0 44 23 30 L24 45 Q0 56 -23 43Z',shadow,'none');
shape+=path('M-54 -40 Q-70 -47 -72 -28 Q-72 -10 -53 -6 M54 -40 Q70 -47 72 -28 Q72 -10 53 -6',skin)+path('M-63 -32 Q-56 -37 -54 -24 M63 -32 Q56 -37 54 -24','none',shadow,2);
shape+=path('M-55 -58 Q-52 -87 -17 -94 Q25 -104 50 -74 Q62 -61 57 -25 Q56 7 40 24 Q22 43 0 45 Q-26 43 -43 24 Q-59 7 -57 -29Z',skin)+path('M-54 -48 Q-57 -6 -37 19 Q-20 36 0 40 Q-28 39 -43 24 Q-59 7 -57 -29Z',shadow,'none');
let hairshape=c.hairStyle==='straight'?'M-57 -32 Q-69 -63 -51 -83 Q-28 -111 10 -103 Q56 -103 65 -68 Q71 -46 57 -29 L48 -57 Q17 -56 -4 -77 Q-21 -51 -49 -51Z':'M-57 -31 Q-67 -37 -65 -53 Q-76 -67 -61 -76 Q-64 -92 -46 -94 Q-38 -109 -20 -104 Q-6 -117 9 -105 Q27 -115 40 -100 Q59 -101 63 -84 Q79 -76 69 -61 Q77 -45 57 -31 L50 -55 Q39 -59 34 -72 Q21 -62 8 -77 Q-4 -63 -18 -75 Q-31 -62 -48 -63 L-53 -36Z';
shape+=path(hairshape,hair)+path(c.hairStyle==='straight'?'M-49 -79 Q-10 -103 33 -84 M-35 -70 Q-12 -91 3 -91':'M-49 -82 Q-35 -96 -22 -90 M-8 -94 Q4 -100 13 -91 M25 -94 Q41 -94 48 -80 M-53 -64 Q-41 -69 -36 -77','none',hi,4);
for(const sign of [-1,1]){let x=sign*25;let brow=expr==='sad'?`M${x-12} -42 Q${x} -47 ${x+12} -51`:expr==='angry'?`M${x-12} ${sign<0?-50:-42} L${x+12} ${sign<0?-42:-50}`:`M${x-13} -48 Q${x} -55 ${x+13} -47`;shape+=path(brow,'none',hair,5.5);shape+=path(`M${x-15} -29 Q${x-2} -43 ${x+12} -33 Q${x+18} -26 ${x+11} -18 Q${x-3} -13 ${x-15} -29Z`,'#fff7e9',ink,2);shape+=ell(x+1,-27,8.3,10.2,ey,ink,1.4)+ell(x+1,-27,4,6,'#241e20')+ell(x+3,-31,2.8,3,'#fff9ef');}
shape+=path('M-3 -29 Q-4 -13 -10 -6 Q-5 0 8 -4','none',shadow,2.5)+path('M-9 -5 Q-2 -1 4 -4','none',ink,1.4);
if(c.beard==='short')shape+=path('M-42 11 Q-30 28 -15 25 Q-13 35 0 37 Q12 36 16 25 Q33 27 42 11 Q36 35 12 43 Q-14 47 -33 30Z',hair,'none');
shape+=expr==='happy'?path('M-18 9 Q0 17 18 8 Q13 25 0 26 Q-13 24 -18 9Z','#6c3833')+path('M-15 11 Q0 17 15 11 L12 16 Q0 21 -12 16Z','#fff9e9','none'):expr==='sad'?path('M-13 18 Q0 7 13 18','none','#6e3c34',2.8):path('M-14 13 Q0 16 14 12','none','#6e3c34',2.8);
return group(j.head,tilt,shape)}
// One sewn-looking shirt outline, including both cuffs. Each sleeve follows the actual upper arm.
// Local chest coordinates are only used for the authored collar/torso contours, not motion generation.
function torso(j,c,tilt){const f=c.shirt,sh=color(f,.76),hi=color(f,1.13),r=tilt*Math.PI/180,cs=Math.cos(r),sn=Math.sin(r);
 const local=w=>{const [x,y]=sub(w,j.chest);return [x*cs+y*sn,-x*sn+y*cs]};
 const cuff=(side,sign)=>{const a=local(j['shoulder'+side]),b=local(j['elbow'+side]),u=unit(sub(b,a)),n=mul(norm(u),-sign),m=mix(a,b,.61),o=add(m,mul(n,24)),i=add(m,mul(n,-22));return {o,i,m,u,n,a}};
 const l=cuff('L',-1),rr=cuff('R',1);
 const arc=(v,sign)=>add(v.a,[sign*10,-17]);
 const silhouette=`M-24 -38 C${p(arc(l,-1))} ${p(add(l.o,mul(l.u,-22)))} ${p(l.o)} Q${p(add(l.m,mul(l.u,3)))} ${p(l.i)} C${p(add(l.i,mul(l.u,7)))} -58 69 -56 82 Q-55 104 -61 119 L-65 149 Q-39 158 -18 155 Q-3 151 14 156 Q40 158 65 149 L60 119 Q55 104 56 82 C58 69 ${p(add(rr.i,mul(rr.u,7)))} ${p(rr.i)} Q${p(add(rr.m,mul(rr.u,3)))} ${p(rr.o)} C${p(add(rr.o,mul(rr.u,-22)))} ${p(arc(rr,1))} 24 -38 Q18 -18 0 -3 Q-18 -18 -24 -38 Z`;
 let art=path(silhouette,f)+path('M-56 52 Q-50 75 -39 94 Q-31 108 -44 127 L-54 146 Q-41 151 -29 151 Q-33 136 -28 120 Q-23 104 -34 86 Q-43 61 -44 50Z',sh,'none');
 for(const v of [l,rr]){art+=path(`M${p(add(v.i,mul(v.u,-2)))} Q${p(add(v.m,mul(v.u,-1)))} ${p(add(v.o,mul(v.u,-2)))}`,'none',sh,2.8);art+=path(`M${p(mix(v.a,v.i,.35))} Q${p(mix(v.a,v.i,.55))} ${p(mix(v.a,v.i,.74))}`,'none',sh,2)}
 art+=path('M-24 -38 Q-18 -18 0 -3 M24 -38 Q18 -18 0 -3','none',color(f,.68),2.8)+path('M-50 104 Q-30 112 -14 110 M48 103 Q32 110 18 111 M-35 137 Q-31 145 -33 153 M33 137 Q35 145 40 151','none',sh,2.7)+path('M-52 119 Q0 132 53 119 L55 133 Q0 146 -55 133Z','#a56a43')+path('M-45 126 Q0 138 45 126','none','#d19a5b',2.5)+path('M-44 -13 Q-32 -16 -26 -21','none',hi,3);
 return group(j.chest,tilt,art)}
export function artwork(state,c,{skeleton=false,handles=false,open=false,background=true,meshOptions={}}={}){const {j,tilt}=state;let svg=background?`<rect width="500" height="700" fill="#f7f3e9"/>${state.world?'<path d="M95 650 L210 520 M405 650 L290 520" stroke="#e0dacd" stroke-width="1" fill="none"/>':'<path d="M70 630 H430" stroke="#d9d3c4" stroke-width="1"/><ellipse cx="250" cy="632" rx="113" ry="12" fill="#807760" opacity=".16"/>'}`:'';
const order=state.world?['L','R'].sort((a,b)=>state.world['ankle'+a][2]-state.world['ankle'+b][2]):['L','R'];
if(background&&state.world){for(const side of order){const foot=j['ankle'+side];const contact=state.feet?projectGait([state.feet[side].ankle[0],state.ground,state.feet[side].contact?state.feet[side].anchor+state.feet[side].pivot:state.feet[side].ankle[2]+8],state):[foot[0],foot[1]+Math.cos(12*Math.PI/180)*(595-state.world['ankle'+side][1])+31];svg+=ell(contact[0],contact[1],22,5,'#b3a58b','none');}}
for(const side of order)svg+=leg(j,side,c,state.footPitch?.[side]??0,state);
const arms=state.world?['L','R'].sort((a,b)=>state.world['wrist'+a][2]-state.world['wrist'+b][2]):['L','R'];
for(const side of arms)svg+=arm(j,side,c,side==='R'&&open,{...meshOptions,closed:state.view==='frontRun'});
svg+=head(j,c,tilt)+torso(j,c,tilt);
// The near forearm crosses in front of the shirt when its depth actually exceeds the chest.
// Keep the sleeve and upper arm in the original layer; use a closed running hand substitution.
if(state.world&&!meshOptions.enabled)for(const side of arms){const b=j['elbow'+side],e=j['wrist'+side];if(state.world['wrist'+side][2]>state.world.chest[2]+20&&state.world['elbow'+side][2]>state.world.chest[2]-18){const a=mix(j['shoulder'+side],b,.87);svg+=path(ribbon(a,b,e,[16,16,10.5]),c.skin)+hand(e,sub(e,b),side,c,false,state.view==='frontRun')}}
if(skeleton&&state.feet){for(const side of order){const f=state.feet[side];for(const z of [FOOT.heel,FOOT.toe]){const v=projectGait(footPoint(f,0,FOOT.sole,z),state);svg+=ell(v[0],v[1],4,4,f.contact&&(f.pivot===z||f.mode==='flat')?'#238765':'#c38a42','#fff',1)}}}
if(skeleton){for(const[a,b]of links)svg+=`<path d="M${p(j[a])} L${p(j[b])}" stroke="#168c96" stroke-width="2.5" opacity=".85" fill="none"/>`;for(const[k,v]of Object.entries(j))svg+=ell(v[0],v[1],4.5,4.5,'#ffffff','#187f86',2);}
if(handles){for(const k of ['wristL','wristR','ankleL','ankleR'])svg+=`<circle cx="${j[k][0]}" cy="${j[k][1]}" r="14" fill="#fff" fill-opacity=".65" stroke="#168c96" stroke-width="2" data-handle="${k}" style="cursor:grab"/>`;}
return svg}
