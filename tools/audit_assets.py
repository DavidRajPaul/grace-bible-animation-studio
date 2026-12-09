from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image
from scipy.ndimage import label
import numpy as np,io,base64,json
ROOT=Path(__file__).resolve().parents[1]; report=[]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None,headless=True,args=['--no-sandbox']); page=b.new_page();page.set_content((ROOT/'web-studio/rig-lab-offline.html').read_text().replace('<head>','<head><base href="https://example.invalid/">'));page.wait_for_function('window.graceAssetReady===true')
 # Render without ground; use exact same app renderer. Use normal color and default cage.
 for m in ['idle','wave','shift','squat','walk','run']:
  for v in ['front','front34','profile']:
   data=page.evaluate('''([m,v])=>{let arr=[];for(let i=0;i<24;i++){graceAssetTest.render(m,i/12,v);const r=graceAssetTest.renderer, cfg=graceAssetTest.config, st=window.graceAssetTest; /* app export uses same renderer but strips background */ const c=document.querySelector('canvas'),ctx=c.getContext('2d');arr.push({stats:st.stats,data:c.toDataURL().split(',')[1]});}return arr}''',[m,v])
   # canvas includes neutral background; exact background and ground color mask excluded
   for i,x in enumerate(data):
    a=np.array(Image.open(io.BytesIO(base64.b64decode(x['data']))).convert('RGB'));mask=np.max(np.abs(a.astype(int)-np.array([247,243,233])),axis=2)>40;lab,n=label(mask);size=np.bincount(lab.ravel())[1:];regions=int((size>=12).sum());report.append({'motion':m,'view':v,'time':i/12,'regions':regions,**x['stats']})
 b.close()
agg={'samples':len(report),'frames_with_disconnected_regions':sum(x['regions']>1 for x in report),'max_regions':max(x['regions'] for x in report),'folded_surfaces':sum(x['folds'] for x in report),'corrected_surfaces':sum(x['corrected'] for x in report),'surfaces':sum(x['surfaces'] for x in report),'worst':[x for x in report if x['regions']>1 or x['folds']>0][:25]};(ROOT/'review/raster-audit.json').write_text(json.dumps(agg,indent=2));print(json.dumps(agg,indent=2))
