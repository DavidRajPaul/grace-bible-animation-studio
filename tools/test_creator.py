from pathlib import Path
from playwright.sync_api import sync_playwright
import json,base64,io
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1];rev=ROOT/'review';rev.mkdir(exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=b.new_page(viewport={'width':1240,'height':1000},accept_downloads=True);err=[];page.on('pageerror',lambda e:err.append(str(e)))
 page.set_content((ROOT/'web-studio/creator-offline.html').read_text());page.wait_for_function('window.graceCreatorReady===true',timeout=30000)
 page.screenshot(path=str(rev/'desktop.png'),full_page=True)
 ids=['adult_male_ari','child_boy','child_girl','adult_female','adult_male_heavy','elder_male','elder_female'];results=[]
 board=Image.new('RGB',(7*250,385),'#f7f4ee');d=ImageDraw.Draw(board)
 for i,id in enumerate(ids):
  page.evaluate('(id)=>creatorTest.setCharacter(id)',id);png=page.locator('#stage').evaluate('e=>e.toDataURL().split(",")[1]');im=Image.open(io.BytesIO(base64.b64decode(png)));im.save(rev/(id+'.png'));board.paste(im.resize((250,350)),(i*250,0));d.text((i*250+7,355),id,fill='#243833')
  for m in ['idle','wave','walk','run']:
   for t in [0,.2,.5,.9,1.2,1.7]:results.append(dict(id=id,motion=m,t=t,**page.evaluate('([i,m,t])=>creatorTest.render(i,m,t)',[id,m,t])))
 board.save(rev/'cast.png')
 page.evaluate("creatorTest.setCharacter('adult_male_ari')");page.evaluate("creatorTest.render('adult_male_ari','walk',0.25,'profile')");page.locator('#stage').screenshot(path=str(rev/'profile-walk.png'))
 page.evaluate("creatorTest.setCharacter('adult_male_heavy')");page.get_by_role('button',name='Wardrobe & Colors').click();page.select_option('#slot_topTorso','shirt');page.select_option('#slot_bottomPelvis','loose');page.locator('#stage').screenshot(path=str(rev/'wardrobe-preview.png'))
 with page.expect_download() as dl:page.click('#save')
 dl.value.save_as(str(rev/'character.json'));page.locator('#load').set_input_files(str(rev/'character.json'));page.wait_for_function("document.getElementById('error').textContent==='Character restored.'")
 with page.expect_download() as dl:page.click('#png')
 dl.value.save_as(str(rev/'export.png'))
 page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(rev/'mobile.png'),full_page=True)
 frames=rev/'frames';frames.mkdir(exist_ok=True);page.evaluate("creatorTest.setCharacter('adult_male_ari')")
 for n in range(96):
  m='walk' if n<48 else 'run';t=(n%48)/24;ims=page.evaluate('([m,t])=>["front34","profile"].map(v=>{creatorTest.render("adult_male_ari",m,t,v);return document.querySelector("canvas").toDataURL().split(",")[1]})',[m,t]);out=Image.new('RGB',(1000,700))
  for i,data in enumerate(ims):out.paste(Image.open(io.BytesIO(base64.b64decode(data))).convert('RGB'),(500*i,0))
  out.save(frames/f'{n:04}.png')
 assert not err,err
 (rev/'browser-report.json').write_text(json.dumps({'samples':len(results),'folds':sum(r['folds'] for r in results),'guarded':sum(r['guardFactor']<1 for r in results),'minimumRetention':min(r['guardFactor'] for r in results),'results':results,'errors':err},indent=2));print('Browser samples',len(results),'guarded',sum(r['guardFactor']<1 for r in results),'errors',err);b.close()
