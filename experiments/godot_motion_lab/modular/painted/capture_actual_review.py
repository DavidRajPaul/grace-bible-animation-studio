"""Export factual CPU renderer screenshots and unretouched per-family crops.
No generative art or synthetic completion graphics. Provenance is recorded per frame.
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from PIL import Image
from render_mesh_review import frame


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def capture(project, out, indices=(0,8,16)):
    project,out=Path(project),Path(out)
    out.mkdir(parents=True,exist_ok=True)
    mesh=project/'mesh_frames.json'
    data=json.loads(mesh.read_text())
    if data.get('fixture') is not False:
        raise ValueError('actual character review requires non-fixture mesh data')
    textures={}; hashes={}
    for p in sorted((project/'textures').glob('*/*.png')):
        key=str(p.relative_to(project/'textures').with_suffix(''))
        a=np.asarray(Image.open(p).convert('RGBA'),np.float32)/255
        a[:,:,:3]*=a[:,:,3:]; textures[key]=a; hashes[key]=digest(p)
    manifest={'renderer':'CPU render_mesh_review.frame (not Godot viewport)',
              'mesh_sha256':digest(mesh),'texture_sha256':hashes,
              'fixture':False,'artistic_acceptance':False,'captures':[]}
    for mode,frames in data['modes'].items():
        for i in indices:
            if not 0<=i<len(frames):raise ValueError('frame outside prepared sequence')
            fr=frames[i]; families=list(dict.fromkeys(c['texture'].split('/')[0] for c in fr['commands']))
            if len(families)!=len(fr['labels']):raise ValueError('family/label mismatch')
            im=frame(data,fr,textures); dest=out/f'{mode}_{i:03d}.png'; im.save(dest)
            entry={'file':dest.name,'sha256':digest(dest),'mode':mode,'frame':i,'seconds':i/data['fps'],'families':[]}
            for j,(label,family) in enumerate(zip(fr['labels'],families)):
                cmds=[c for c in fr['commands'] if c['texture'].startswith(family+'/')]
                xy=np.concatenate([np.asarray(c['vertices']) for c in cmds]); lo=np.maximum(0,np.floor(xy.min(0)-8).astype(int)); hi=np.minimum(im.size,np.ceil(xy.max(0)+8).astype(int)); box=(*lo,*hi)
                crop=out/f'{mode}_{i:03d}_{family}.png'; im.crop(box).save(crop)
                entry['families'].append({'id':family,'actual_gait':label['mode'],'crop':crop.name,'crop_box':list(map(int,box)),'sha256':digest(crop)})
            manifest['captures'].append(entry)
    (out/'capture_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return manifest


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--project',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--frames',type=int,nargs='+',default=[0,8,16]);a=ap.parse_args();m=capture(a.project,a.out,a.frames);print(f"Captured {len(m['captures'])} frames and {sum(len(x['families']) for x in m['captures'])} exact pixel crops")
