"""Opt-in painted pilot adapter; keeps original renderer/mobile format unchanged.
Requires the matching private sheet; output is a CPU render, not native Godot.
"""
import argparse, math, subprocess, json
from pathlib import Path
import numpy as np
from PIL import Image
from continuous_garment import Garment,envelope
from connected_raster import prepare_texture,warp_texture
import painted_study as legacy

# Experimental calibration in projected pixels for the one adult-side family.
# The radii are conservative bone proxies, NOT validated against the private art.
CALIBRATION={"length":135,"waist_half":48,"hem_half":55,"clearance":4,"thigh_radius":20,"shin_radius":17,"waist_offset":-9}

def connected_frame(g,t,assets,prepared,calibration=CALIBRATION):
    p=legacy.motion.gait_pose(g,t)
    q=lambda v:(480+legacy.S*(v[0]-p['root']),legacy.FLOOR+legacy.S*v[1])
    hip=q(p['hip']);c=calibration;segments=[]
    for leg in p['legs']:
        a,k,b=map(q,leg['points']);segments.extend(((a,k,c['thigh_radius']),(k,b,c['shin_radius'])))
    garment=Garment(c['length'],c['waist_half'],c['hem_half'],c['clearance'])
    rows,issues=envelope(garment,(hip[0],hip[1]+c['waist_offset']),segments,2*math.pi*t*g.speed/g.stride)
    layers=[l for l in legacy.frame(g,t) if l['asset'] not in {'rear','panel_back','panel_front'}]
    index=next(i for i,l in enumerate(layers) if l['name']=='torso')
    layers.insert(index,{'name':'connected_garment','asset':'connected_garment','m':[1,0,0,0,1,0],'far':False})
    frame_assets=dict(assets,connected_garment=warp_texture(prepared,rows,legacy.W,legacy.H))
    return legacy.render(layers,frame_assets),issues


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--sheet',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True);d=args.out/'assets';d.mkdir(exist_ok=True)
    legacy.prep(args.sheet,d);assets={}
    for f in d.glob('*.png'):
        z=np.asarray(Image.open(f).convert('RGBA')).astype(np.float32)/255;z[:,:,:3]*=z[:,:,3:];assets[f.stem]=z
    # Use the original unsplit front artwork, not panel_back/panel_front.
    prepared=prepare_texture(assets['front'][43:]);report=[]
    path=args.out/'connected_painted.mp4'
    proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{legacy.W}x{legacy.H}','-r','30','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(path)],stdin=subprocess.PIPE)
    try:
        for g in legacy.motion.GAITS:
            for i in range(60):
                im,issues=connected_frame(g,i/30,assets,prepared);proc.stdin.write(im.tobytes())
                if issues:report.append({'gait':g.name,'frame':i,'issues':issues})
    finally:
        proc.stdin.close();rc=proc.wait()
    if rc:raise RuntimeError('ffmpeg failed')
    (args.out/'clearance_report.json').write_text(json.dumps({'frames':240,'unresolved':report,'artistic_acceptance':False},indent=2))
    print(f'{path}: {len(report)} frames with unresolved constraints')

if __name__=='__main__':main()
