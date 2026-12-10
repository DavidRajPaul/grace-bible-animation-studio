import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {join} from 'node:path';
import {compileProject,sampleFrame,audioManifest,toWebVTT} from './timeline.mjs';
const [input,out]=process.argv.slice(2);
if(!input||!out){console.error('Usage: node compile.mjs input.json output-directory');process.exit(1);}
try{const c=compileProject(JSON.parse(await readFile(input,'utf8')));await mkdir(out,{recursive:true});const save=(n,data)=>writeFile(join(out,n),JSON.stringify(data,null,2)+'\n');await Promise.all([save('timeline.json',c),save('audio-manifest.json',audioManifest(c)),save('frame-samples.json',Array.from(new Set([0,Math.floor(c.totalFrames/2),c.totalFrames-1])).map(i=>sampleFrame(c,i))),writeFile(join(out,'captions.vtt'),toWebVTT(c))]);console.log('Compiled '+c.totalFrames+' frames / '+c.duration+' seconds. No video or audio rendered.');}catch(e){console.error(e.message);process.exitCode=1;}
