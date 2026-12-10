// Renderer-independent director contract. Seconds, metres, degrees, +Y up, +Z forward.
export const CLIPS=Object.freeze(['idle','walk','run','wave','sit','kneel','talk_gesture','bless']);
export const EXPRESSIONS=Object.freeze(['neutral','happy','sad','angry','surprised']);
export const VISEMES=Object.freeze(['neutral','aa','ee','ih','oh','ou']);
const idRE=/^[a-z][a-z0-9_-]{0,63}$/;
const own=(o,k)=>Object.hasOwn(o,k);
function fail(p,msg){throw new Error(p+': '+msg);}
function obj(v,p){if(!v||typeof v!=='object'||Array.isArray(v))fail(p,'expected object');return v;}
function arr(v,p){if(!Array.isArray(v))fail(p,'expected array');return v;}
function str(v,p,max=2000){if(typeof v!=='string'||!v.trim()||v.length>max)fail(p,'expected nonempty string');return v;}
function id(v,p){if(typeof v!=='string'||!idRE.test(v)||['constructor','prototype','__proto__'].includes(v))fail(p,'invalid ID');return v;}
function num(v,p,min=-Infinity,max=Infinity){if(!Number.isFinite(v)||v<min||v>max)fail(p,'expected finite number in range '+min+'..'+max);return v;}
function vec(v,p){if(!Array.isArray(v)||v.length!==3)fail(p,'expected xyz triple');return v.map((x,i)=>num(x,p+'['+i+']',-10000,10000));}
function choice(v,p,list){if(!list.includes(v))fail(p,'expected '+list.join(', '));return v;}
function asset(v,p){const s=str(v,p,512);if(!/^[a-zA-Z0-9][a-zA-Z0-9_./-]*$/.test(s)||s.split('/').some(x=>!x||x==='..'||x==='.'))fail(p,'expected relative asset catalog key');return s;}
function unique(a,p){const seen=new Set();for(const x of a){if(seen.has(x.id))fail(p,'duplicate ID '+x.id);seen.add(x.id);}return a;}
function timed(v,p,duration,fn){let last=-1;return arr(v??[],p).map((x,i)=>{const path=p+'['+i+']';obj(x,path);const t=num(x.t,path+'.t',0,duration);if(t<=last)fail(path,'times must strictly increase');last=t;return {t,...fn(x,path)};});}
function interval(x,p,duration){const start=num(x.start,p+'.start',0,duration),end=num(x.end,p+'.end',0,duration);if(end<=start)fail(p,'end must exceed start');return {start,end};}
function intervals(v,p,duration,fn){let last=0;return arr(v??[],p).map((x,i)=>{const path=p+'['+i+']';obj(x,path);const q=interval(x,path,duration);if(q.start<last)fail(path,'intervals overlap or are out of order');last=q.end;return {...q,...fn(x,path,q)};});}
function known(v,p,set){const s=id(v,p);if(!set.has(s))fail(p,'unknown reference '+s);return s;}
export function validateProject(raw){const v=obj(raw,'project');if(v.version!==1)fail('version','expected 1');const fps=choice(v.fps,'fps',[24,25,30,60]);const format=choice(v.format,'format',['9:16','16:9','1:1']);
const actors=unique(arr(v.actors,'actors').map((a,i)=>{const p='actors['+i+']';obj(a,p);return {id:id(a.id,p+'.id'),name:str(a.name,p+'.name',100),character:asset(a.character,p+'.character'),voice:a.voice==null?null:id(a.voice,p+'.voice')};}),'actors');
if(!actors.length||actors.length>32)fail('actors','expected 1..32 actors');const actorIds=new Set(actors.map(a=>a.id));
const scenes=unique(arr(v.scenes,'scenes').map((s,i)=>{const p='scenes['+i+']';obj(s,p);const duration=num(s.duration,p+'.duration',1/fps,600);if(Math.abs(duration*fps-Math.round(duration*fps))>1e-7)fail(p+'.duration','must be whole frames');
const tracks=unique(arr(s.actors,p+'.actors').map((a,j)=>{const q=p+'.actors['+j+']';obj(a,q);return {id:known(a.id,q+'.id',actorIds),position:timed(a.position,q+'.position',duration,(x,r)=>({value:vec(x.value,r+'.value')})),heading:timed(a.heading,q+'.heading',duration,(x,r)=>({value:num(x.value,r+'.value',-3600,3600)})),motion:timed(a.motion,q+'.motion',duration,(x,r)=>({clip:choice(x.clip,r+'.clip',CLIPS),fade:num(x.fade??.25,r+'.fade',0,2)})),expression:timed(a.expression,q+'.expression',duration,(x,r)=>({value:choice(x.value,r+'.value',EXPRESSIONS)})),gaze:timed(a.gaze,q+'.gaze',duration,(x,r)=>({target:x.target==null?null:known(x.target,r+'.target',actorIds)}))};}),p+'.actors');
const active=new Set(tracks.map(a=>a.id));for(const a of tracks)for(const g of a.gaze)if(g.target!==null&&(!active.has(g.target)||g.target===a.id))fail(p+'.actors','gaze target must be another active actor');
const shots=intervals(s.shots,p+'.shots',duration,(x,r)=>({id:id(x.id,r+'.id'),from:{position:vec(x.from?.position,r+'.from.position'),target:vec(x.from?.target,r+'.from.target'),fov:num(x.from?.fov??40,r+'.from.fov',15,90)},to:x.to==null?null:{position:vec(x.to.position,r+'.to.position'),target:vec(x.to.target,r+'.to.target'),fov:num(x.to.fov??40,r+'.to.fov',15,90)},ease:choice(x.ease??'smooth',r+'.ease',['linear','smooth'])}));unique(shots,p+'.shots');if(!shots.length||shots[0].start!==0||Math.abs(shots.at(-1).end-duration)>1e-7||shots.some((x,j)=>j&&Math.abs(x.start-shots[j-1].end)>1e-7))fail(p+'.shots','shots must cover entire scene without gaps');
for(const shot of shots)for(const camera of [shot.from,shot.to].filter(Boolean))if(camera.position.every((x,j)=>x===camera.target[j]))fail(p+'.shots','camera position equals target');
const dialogue=arr(s.dialogue??[],p+'.dialogue').map((x,j)=>{const r=p+'.dialogue['+j+']';obj(x,r);const q=interval(x,r,duration);const actor=known(x.actor,r+'.actor',active);const visemes=timed(x.visemes,r+'.visemes',q.end-q.start,(v,k)=>({value:choice(v.value,k+'.value',VISEMES)}));return {...q,id:id(x.id,r+'.id'),actor,text:str(x.text,r+'.text'),audio:x.audio==null?null:asset(x.audio,r+'.audio'),visemes};});unique(dialogue,p+'.dialogue');for(const a of active){const lines=dialogue.filter(d=>d.actor===a).sort((x,y)=>x.start-y.start);if(lines.some((d,j)=>j&&d.start<lines[j-1].end))fail(p+'.dialogue','same actor dialogue overlaps');}
const wind=timed(s.wind,p+'.wind',duration,(x,r)=>({windStrength:num(x.windStrength,r+'.windStrength',0,2),windDirectionDeg:num(x.windDirectionDeg,r+'.windDirectionDeg',0,360),gustFrequency:num(x.gustFrequency??.6,r+'.gustFrequency',0,3),turbulence:num(x.turbulence??.3,r+'.turbulence',0,1)}));
const props=unique(arr(s.props??[],p+'.props').map((x,j)=>{const r=p+'.props['+j+']';obj(x,r);return {id:id(x.id,r+'.id'),asset:asset(x.asset,r+'.asset'),position:vec(x.position,r+'.position'),heading:num(x.heading??0,r+'.heading',-3600,3600)};}),p+'.props');
return {id:id(s.id,p+'.id'),duration,environment:asset(s.environment,p+'.environment'),actors:tracks,shots,dialogue,wind,props};}),'scenes');
if(!scenes.length||scenes.length>100)fail('scenes','expected 1..100 scenes');return {version:1,id:id(v.id,'id'),title:str(v.title,'title',200),fps,format,source:v.source==null?null:str(v.source,'source',200),scenes,actors};}
