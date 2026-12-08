"""Recompute sampled strain and leg proxy penetration from saved solver geometry."""
import argparse,json
from pathlib import Path
import numpy as np
from sewn_drape import Sewn,from_body,proxies
from procedural_tailor import from_record,design_for
from family_registry import load
from family_gait import pose

def audit(registry,mesh,mode,fps=24,strain_limit=.10,penetration_limit=.001):
    data=json.loads(Path(mesh).read_text());report={}
    for r in load(Path(registry)).values():
        k=r.family.id;actual=mode if mode in r.gaits else 'walk';s=Sewn(from_body(from_record(r),design_for(r),r.wardrobe['geometry']['length']));metrics=[]
        for i,x in enumerate(data[k]['positions_m']):
            s.x=np.asarray(x);metrics.append(s.metrics(proxies(r,pose(r,i/fps,actual))))
        report[k]={'samples':len(metrics),'max_strain':max(m['max_strain'] for m in metrics),'max_p95_strain':max(m['p95_strain'] for m in metrics),'max_sampled_penetration_m':max(m['max_sampled_penetration_m'] for m in metrics),'finite':all(m['finite'] for m in metrics),'frames_exceeding_10pct_strain':sum(m['max_strain']>strain_limit for m in metrics),'frames_exceeding_1mm_penetration':sum(m['max_sampled_penetration_m']>penetration_limit for m in metrics)}
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--registry',required=True);p.add_argument('--mesh',required=True);p.add_argument('--mode',choices=('walk','run'),required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.write_text(json.dumps(audit(a.registry,a.mesh,a.mode),indent=2)+'\n')
