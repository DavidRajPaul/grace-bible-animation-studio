from pathlib import Path
from playwright.sync_api import sync_playwright
import json,time,base64,sys
ROOT=Path(__file__).resolve().parents[1]; REVIEW=ROOT/'review'; REVIEW.mkdir(exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None,headless=True,args=['--no-sandbox','--allow-file-access-from-files']); page=b.new_page(viewport={'width':1250,'height':1000},accept_downloads=True); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.set_content((ROOT/'web-studio/rig-lab-offline.html').read_text().replace('<head>','<head><base href="https://example.invalid/">'));page.wait_for_function('window.graceAssetReady===true',timeout=30000)
 page.screenshot(path=str(REVIEW/'desktop.png'),full_page=True)
 results=[]
 for motion in ['idle','wave','walk','run']:
  for view in ['front','front34','profile']:
   stats=page.evaluate('([m,v])=>graceAssetTest.render(m,1.0,v)',[motion,view]);results.append({'motion':motion,**stats});page.locator('#stage').screenshot(path=str(REVIEW/f'{motion}-{view}.png'))
 page.select_option('#view','front');page.evaluate("graceAssetTest.render('idle',0,'front')");before=page.locator('#stage').screenshot();page.locator('#color_shirt').evaluate("e=>{e.value='#c85833';e.dispatchEvent(new Event('input'))}");assert page.locator('#stage').screenshot()!=before
 before=page.locator('#stage').screenshot();page.locator('#cage_handWidth').evaluate("e=>{e.value='1.2';e.dispatchEvent(new Event('input'))}");assert page.locator('#stage').screenshot()!=before
 page.select_option('#slot_hands','open_wave');page.select_option('#slot_mouth','sad');page.select_option('#slot_outerRobe','vest');page.locator('#gx').evaluate("e=>{e.value='4';e.dispatchEvent(new Event('input'))}");page.locator('#stage').screenshot(path=str(REVIEW/'customized.png'))
 with page.expect_download() as d:page.click('#save')
 d.value.save_as(str(REVIEW/'character.json'));page.locator('#load').set_input_files(str(REVIEW/'character.json'));page.wait_for_function("document.getElementById('status').textContent==='Configuration restored.'")
 with page.expect_download() as d:page.click('#png')
 d.value.save_as(str(REVIEW/'export.png'))
 perf=page.evaluate("""()=>{let start=performance.now(),n=90,folds=0;for(let i=0;i<n;i++)folds+=graceAssetTest.render('walk',i/60,'front34').folds;return {frames:n,ms:performance.now()-start,folds}}""")
 # 24 fps actual renderer frames, lossless screenshot from canvas PNG
 frames=REVIEW/'frames';frames.mkdir(exist_ok=True)
 for i in range(0 if "--no-video" in sys.argv else 96):
  m='walk' if i<48 else 'run';t=(i%48)/24
  data=page.evaluate("([m,t])=>{const arr=[];for(const v of ['front','front34','profile']){graceAssetTest.render(m,t,v);arr.push(document.querySelector('canvas').toDataURL().split(',')[1])}return arr}",[m,t]);from PIL import Image,ImageDraw
  import io
  out=Image.new('RGB',(1200,560),'#f7f3e9');dr=ImageDraw.Draw(out)
  for k,x in enumerate(data):
   im=Image.open(io.BytesIO(base64.b64decode(x))).convert('RGB').resize((400,560));out.paste(im,(400*k,0));dr.text((400*k+12,12),['Front','3/4','Profile'][k]+' · '+m,fill='#344c40')
  out.save(frames/f'{i:04}.png')
 mob=b.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True);mob.set_content((ROOT/'web-studio/rig-lab-offline.html').read_text().replace('<head>','<head><base href="https://example.invalid/">'));mob.wait_for_function('window.graceAssetReady===true');mob.screenshot(path=str(REVIEW/'mobile.png'),full_page=True);assert mob.evaluate('document.documentElement.scrollWidth<=innerWidth')
 report={'samples':results,'performance':perf,'pageErrors':errors,'browser':'Chromium desktop and mobile viewport','checks':['tint','cage','slot picker','gaze','JSON roundtrip','PNG export','mobile layout']};(REVIEW/'browser-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));assert not errors;b.close()
