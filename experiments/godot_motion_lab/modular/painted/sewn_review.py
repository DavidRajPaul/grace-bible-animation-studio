"""Actual projected sewn mesh preview, optional path in existing procedural renderer."""
import argparse,base64,json,subprocess
from pathlib import Path
import numpy as np
import cairosvg
from PIL import Image
from family_registry import load
from sewn_drape import simulate
from procedural_review import render,shade,poly

def draw_lower(raw,faces,n,Q,hip,cloth,ink):
    points=np.array([Q(hip+p[:2]) for p in raw]);tris=raw[faces];normal=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]);normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-9);light=np.array([-.45,-.45,.77]);order=np.argsort(tris[:,:,2].mean(1));out=[]
    for i in order:
        c=shade(cloth,.72+.36*max(0,float(normal[i]@light)));out.append(f'<path d="{poly(points[faces[i]])}" fill="{c}" stroke="{c}" stroke-width=".45"/>')
    hem=points[-n:];out.append(f'<path d="M'+ ' L'.join(f'{x:.2f},{y:.2f}' for x,y in hem[:n//2+1])+f'" fill="none" stroke="{ink}" stroke-width="1.5"/>');return ''.join(out)

def main():
    p=argparse.ArgumentParser();p.add_argument('--registry',type=Path,required=True);p.add_argument('--art',type=Path,required=True);p.add_argument('--heads',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--frames',type=int,default=24);p.add_argument('--mode',choices=('walk','run','both'),default='both');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);records=list(load(a.registry).values());heads={};report={}
    for r in records:
        x=a.heads/r.family.id/'head.png';heads[r.family.id]=(base64.b64encode(x.read_bytes()).decode(),*Image.open(x).size)
    for mode in (('walk','run') if a.mode=='both' else (a.mode,)):
        simulations={};report[mode]={};prepared={}
        for r in records:
            actual=mode if mode in r.gaits else 'walk';s,frames,metrics=simulate(r,actual,a.frames);simulations[r.family.id]=(s,frames);report[mode][r.family.id]={'actual_mode':actual,'max_strain':max(x['max_strain'] for x in metrics),'max_p95_strain':max(x['p95_strain'] for x in metrics),'max_sampled_penetration_m':max(x['max_sampled_penetration_m'] for x in metrics),'finite':all(x['finite'] for x in metrics)};prepared[r.family.id]={'faces':s.faces.tolist(),'panel_mapping':s.mapping.tolist(),'flat_panel':s.panel.tolist(),'positions_m':frames.round(6).tolist()}
        (a.out/f'{mode}_mesh.json').write_text(json.dumps(prepared,separators=(',',':')))
        proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-vcodec','png','-framerate','24','-i','-','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(a.out/f'{mode}_sewn.mp4')],stdin=subprocess.PIPE)
        for i in range(a.frames):
            mesh={k:(frames[i],s.faces,s.n) for k,(s,frames) in simulations.items()};svg,flags=render(records,a.art,heads,i/24,mode,mesh);png=cairosvg.svg2png(bytestring=svg.encode());proc.stdin.write(png)
            if i in (0,8,16):(a.out/f'{mode}_{i:03d}.png').write_bytes(png)
        proc.stdin.close();assert proc.wait()==0
        (a.out/f'{mode}_simulation_report.json').write_text(json.dumps(report[mode],indent=2))
    (a.out/'sewing_report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
