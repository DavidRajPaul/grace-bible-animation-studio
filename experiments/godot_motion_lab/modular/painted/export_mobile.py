"""Export private native Polygon2D playback; no Godot runtime required to package."""
import argparse,json,shutil
from pathlib import Path
import numpy as np
from PIL import Image
import painted_study as legacy
from painted_continuity import load_assets,source_texture,garment_rows

def straight(p):
    out=p.copy();a=out[:,:,3:];out[:,:,:3]=np.divide(out[:,:,:3],a,out=np.zeros_like(out[:,:,:3]),where=a>1e-6);return np.uint8(np.clip(out,0,1)*255+.5)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--assets',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args();o=args.out;o.mkdir(parents=True,exist_ok=True);d=o/'assets';d.mkdir(exist_ok=True)
    assets=load_assets(args.assets);tex,bounds=source_texture(assets);Image.fromarray(straight(tex)).save(d/'continuous.png')
    for name in ('head','torso','sleeve','forearm','relaxed','fist','thigh','shin','foot'):shutil.copy2(args.assets/(name+'.png'),d/(name+'.png'))
    frames=[];uv=[];polys=[];n=65
    for i in range(n):
        sy=i*(len(bounds)-1)/(n-1);l,r=[float(np.interp(sy,np.arange(len(bounds)),bounds[:,j])) for j in (0,1)];uv.extend([[l,sy],[r,sy]])
        if i<n-1:polys.extend([[2*i,2*i+1,2*i+3],[2*i,2*i+3,2*i+2]])
    for g in legacy.motion.GAITS:
        for i in range(60):
            t=i/30;rows,issues=garment_rows(g,t);ls=[l for l in legacy.frame(g,t) if l['asset'] not in {'rear','panel_back','panel_front'}];idx=next(i for i,l in enumerate(ls) if l['name']=='torso')
            frames.append({'gait':g.name,'layers':ls,'garment_z':idx+1,'vertices':[[x,y] for y,l,r in rows for x in (l,r)],'flags':issues})
    (o/'poses.json').write_text(json.dumps({'fps':30,'uv':uv,'triangles':polys,'frames':frames},separators=(',',':')))
    for f in ('project.godot','painted.tscn'):shutil.copy2(Path(__file__).parent/'mobile'/f,o/f)
    shutil.copy2(Path(__file__).parent/'connected_mobile.gd',o/'painted.gd')
    (o/'README.md').write_text('# Grace v0.7C private mobile diagnostic\nUnzip and import project.godot into Xogot. Run the project; the native Polygon2D updates one textured garment surface using sampled pose data. No Python required. This package is not native-runtime verified in the current environment. Keep private. No grip or joint-ribbon test in this mobile package.\n')
if __name__=='__main__':main()
