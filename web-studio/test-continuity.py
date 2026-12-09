from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import cairosvg,cv2,numpy as np,json
from PIL import Image
from io import BytesIO
root=Path(__file__).parent

def audit(q):
 im=np.asarray(Image.open(BytesIO(cairosvg.svg2png(url=str(root/'audit'/f'{q["id"]}.svg')))).convert('RGBA'))
 a=(im[...,3]>127).astype('uint8');n,l,stats,_=cv2.connectedComponentsWithStats(a,8)
 areas=sorted(stats[1:,4].tolist(),reverse=True);disconnected=[v for v in areas[1:] if v>=12]
 hip=np.array(q['hip']);chest=np.array(q['chest']);down=(hip-chest)/np.linalg.norm(hip-chest)
 uncovered=sum(not a[round(y),round(x)] for x,y in [hip+down*t for t in range(-45,16)])
 return {**q,'disconnectedAreas':disconnected,'uncoveredCenterPixels':uncovered}
if __name__=='__main__':
 samples=json.loads((root/'audit/samples.json').read_text())
 with ProcessPoolExecutor(max_workers=4) as ex: rows=list(ex.map(audit,samples))
 failures=[r for r in rows if r['disconnectedAreas'] or r['uncoveredCenterPixels']]
 out={'samples':len(rows),'waistCenterPasses':sum(not r['uncoveredCenterPixels'] for r in rows),'connectedSilhouettes':sum(not r['disconnectedAreas'] for r in rows),'failures':failures}
 (root/'continuity-report.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items() if k!='failures'}));print('Failure examples:',failures[:4])
 if failures: raise SystemExit(1)
