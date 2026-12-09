from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw
import json,base64,io,math
root=Path(__file__).resolve().parents[1];out=root/'review'/'articulated';out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=b.new_page();err=[];page.on('pageerror',lambda e:err.append(str(e)));page.set_content((root/'web-studio'/'creator-offline.html').read_text());page.wait_for_function('window.graceCreatorReady===true',timeout=30000)
 phases=[0,.16,.32,.62,.82];sheet=Image.new('RGB',(5*400,2*560+52),'#f7f4ee');d=ImageDraw.Draw(sheet);results=[]
 for i,f in enumerate(phases):
  for r,v in enumerate(['profile','front34']):
   stats=page.evaluate('([t,v])=>creatorTest.render("adult_male_ari","walk",t,v)',[f*4/3,v]);assert stats['wholeBodyWarp'] is False;results.append(stats);data=page.locator('#stage').evaluate('e=>e.toDataURL().split(",")[1]');im=Image.open(io.BytesIO(base64.b64decode(data))).convert('RGB');im.save(out/f'{v}-{i}.png');sheet.paste(im.resize((400,560)),(i*400,r*586+26));d.text((i*400+10,r*586+5),f'{v} | phase {f:.2f} | '+','.join(x['slot'].replace('foot_','') for x in stats['feet'].values()),fill='#223e38')
 sheet.save(out/'five-phase-walk.png')
 for aid in ['child_boy','child_girl','adult_female','adult_male_heavy','elder_male','elder_female']:
  page.evaluate('id=>creatorTest.render(id,"idle",0,"profile")',aid);page.locator('#stage').screenshot(path=str(out/f'{aid}-profile.png'))
 # Sample the full gait for both views and check use of actual independent layers.
 full=[]
 for i in range(61):
  for v in ['profile','front34']:
   r=page.evaluate('([t,v])=>creatorTest.render("adult_male_ari","walk",t,v)',[i/60*4/3,v]);assert not r['wholeBodyWarp'];assert r['guardFactor']==1
   assert all(x['slot']==('foot_toe_off' if x['toeFlex']>.2 else 'foot_flat') for x in r['feet'].values());full.append(r)
 profile=[r for r in full if r['view']=='profile'];span=max(abs(r['joints']['ankleL'][0]-r['joints']['ankleR'][0]) for r in profile)
 assert span>45
 # Physical sole contact remains on ground in world coordinates, not a flat screen line in a tilted camera.
 contacts=[x['worldContact'] for r in full for x in r['feet'].values() if x['worldContact'] is not None];assert max(abs(x[1]-640) for x in contacts)<1e-8
 (out/'full-cycle-report.json').write_text(json.dumps({'samples':len(full),'contactSamples':len(contacts),'maxProfileAnkleSeparation':span,'maxWorldContactError':max(abs(x[1]-640) for x in contacts),'footVariants':sorted({x['slot'] for r in full for x in r['feet'].values()}),'artworkFidelity':'visual approval pending'},indent=2))
 assert not err,err
 (out/'report.json').write_text(json.dumps({'walkSamples':len(results),'states':results,'errors':err},indent=2));b.close()
