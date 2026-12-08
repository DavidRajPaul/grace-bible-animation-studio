"""Three enlarged private-art wrist overlap comparisons. Static evidence only."""
import argparse
from pathlib import Path
import painted_study as l,painted_continuity as p,continuity_next as c,shoulder_fit as s,wrist_fit as w
from PIL import Image,ImageDraw
from body_fit import point

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--assets',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    A=p.load_assets(a.assets);P=c.prepare(A);C=p.source_texture(A)
    b=Image.new('RGB',(640,720),'white');d=ImageDraw.Draw(b)
    for j,(g,t) in enumerate([(l.motion.GAITS[1],.32),(l.motion.GAITS[3],.14),(l.motion.GAITS[3],.73)]):
        ls=s.correct_layers(l.frame(g,t),l.PROFILE);ls=[x for x in ls if x['asset'] not in {'rear','panel_back','panel_front'}];rows,_=p.garment_rows(g,t);pix,(x,y)=p.warp(C,rows);idx=next(i for i,v in enumerate(ls) if v['name']=='torso');ls.insert(idx,dict(name='connected',asset='connected',m=[1.,0.,x,0.,1.,y],far=False));aa=dict(A,connected=pix);out,aa,_,_=c.apply(g,t,ls,aa,P);h=next(x for x in out if x['name']=='hand1');cx,cy=point(h['m'],w.calibration()['hands'][h['asset']]['old']);box=(int(cx-45),int(cy-32),int(cx+55),int(cy+42))
        for k,im in enumerate([l.render(out,aa),l.render(w.correct_layers(out,l.PROFILE),w.prepare(aa))]):
            b.paste(Image.fromarray(im).crop(box).resize((300,222)),(k*320,j*240+18));d.text((k*320+4,j*240+2),g.name+(' old' if k==0 else ' corrected'),fill='black')
    b.save(a.out/'wrist_compare.png')
if __name__=='__main__':main()
