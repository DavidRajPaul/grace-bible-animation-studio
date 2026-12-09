"""Actual synchronized CPU evidence through the existing procedural_review.actor.
Private artwork/palettes remain external; review curves are not accepted art.
"""
import argparse,json,subprocess
from pathlib import Path
from html import escape
import cairosvg
from directional_pose import sample
from directional_art import Appearance,accessories_for
from procedural_review import actor,W,H
from procedural_tailor import from_record,design_for
from family_registry import load


def load_looks(records,art,appearance_path):
    data=json.loads(Path(appearance_path).read_text());looks={}
    for r in records:
        rid=r.family.id;pal=json.loads((art/rid/'palette.json').read_text());cfg=data[rid]
        opts=[]
        for a in cfg['accessories']:
            a=dict(a);a['color']=pal[a.pop('color_key')];opts.append(a)
        looks[rid]=pal,Appearance(**cfg['appearance']),accessories_for(opts)
    return looks

def mode_for(r,requested):
    if requested in r.gaits:return requested
    if requested=='run' and 'brisk' in r.gaits:return 'brisk'
    raise ValueError('unsupported motion for review')

def frame(records,looks,t,requested,views=('front','side_right'),cuts=None,donor=''):
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W*len(views)}" height="{H}"><rect width="100%" height="100%" fill="#f6efe1"/>'];flags=[]
    for j,r in enumerate(records):
        rid=r.family.id;mode=mode_for(r,requested);p=sample(r,t,mode,arm_clearance=cuts is not None);pal,app,acc=looks[rid];b=from_record(r);d=design_for(r);cut=None
        if cuts:
            from hybrid_wardrobe import fitted
            r,d,cut=fitted(r,d,cuts[rid])
        for k,view in enumerate(views):
            x=k*W+j%3*400;y=j//3*540
            s,e=actor(r,pal,b,d,t,mode,x+195,y+488,covered=True,metric=p,view=view,appearance=app,accessories=acc,cut=cut,donor=donor)
            flags.extend((rid,view,v) for v in e)
            label=escape(rid.split('_illustrated')[0].replace('_',' '));note='brisk (no run profile)' if mode!=requested else mode
            out.append(f'<rect x="{x+6}" y="{y+6}" width="388" height="528" rx="10" fill="#faf5e9" stroke="#d7c9b3"/><path d="M{x+15},{y+488}h370" stroke="#c8b79f"/><text x="{x+18}" y="{y+28}" font-size="17" fill="#564234">{label} / {escape(note)}</text>'+s+f'<text x="{x+18}" y="{y+521}" font-size="14" fill="#665747">{view.replace("_"," ")} · shared metric pose · review only</text>')
    return ''.join(out)+'</svg>',flags

def main():
    a=argparse.ArgumentParser();a.add_argument('--registry',type=Path,required=True);a.add_argument('--art',type=Path,required=True);a.add_argument('--appearances',type=Path,default=Path(__file__).with_name('directional_appearances.json'));a.add_argument('--cuts',type=Path);a.add_argument('--donor',default='');a.add_argument('--out',type=Path,required=True);a.add_argument('--frames',type=int,default=72);a.add_argument('--fps',type=int,default=24);a.add_argument('--modes',nargs='+',default=['walk','run']);args=a.parse_args()
    args.out.mkdir(parents=True,exist_ok=True); records=list(load(args.registry).values());looks=load_looks(records,args.art,args.appearances);report={};cuts=json.loads(args.cuts.read_text()) if args.cuts else None
    for mode in args.modes:
        target=args.out/f'paired_{mode}.mp4';flags=[]
        p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-vcodec','png','-framerate',str(args.fps),'-i','-','-c:v','libx264','-threads','2','-preset','fast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(target)],stdin=subprocess.PIPE)
        try:
            for i in range(args.frames):
                svg,e=frame(records,looks,i/args.fps,mode,cuts=cuts,donor=args.donor);flags.extend(e);png=cairosvg.svg2png(bytestring=svg.encode());p.stdin.write(png)
                if i in (0,8,16,24,48): (args.out/f'paired_{mode}_{i:03d}.png').write_bytes(png)
        finally:
            p.stdin.close()
        if p.wait():raise RuntimeError('ffmpeg failed')
        for k,view in enumerate(('front','side')):
            subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(target),'-vf',f'crop={W}:{H}:{k*W}:0','-c:v','libx264','-threads','2','-preset','fast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(args.out/f'{view}_{mode}.mp4')],check=True)
        report[mode]={'frames':args.frames,'fps':args.fps,'flags':flags,'profiles':{r.family.id:mode_for(r,mode) for r in records}}
    (args.out/'directional_report.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:{'frames':v['frames'],'flags':len(v['flags']),'profiles':v['profiles']} for k,v in report.items()},indent=2))
if __name__=='__main__':main()
