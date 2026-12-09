from playwright.sync_api import sync_playwright
from pathlib import Path
p=Path(__file__).parent
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 page=b.new_page(viewport={'width':1280,'height':900},accept_downloads=True)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.set_content((p/'rig-lab.html').read_text());page.wait_for_function('window.graceTest !== undefined')
 page.screenshot(path=str(p/'desktop.png'),full_page=True)
 page.locator('#stage').screenshot(path=str(p/'neutral.png'))
 page.evaluate("graceTest.render('wave',1.4)");page.locator('#stage').screenshot(path=str(p/'wave.png'))
 page.evaluate("graceTest.render('squat',2)");page.locator('#stage').screenshot(path=str(p/'squat.png'))
 page.locator('[data-clip=walk]').click();page.locator('#timeline').fill('0.39');assert page.evaluate('!!graceTest.pose.world');assert '0.00000' in page.locator('#metrics').inner_text();page.locator('#stage').screenshot(path=str(p/'walk.png'))
 page.locator('[data-clip=run]').click();page.locator('#timeline').fill('0.36');assert page.evaluate("graceTest.pose.view==='frontRun'");page.locator('#stage').screenshot(path=str(p/'run.png'))
 page.locator('[data-clip=wave]').click();page.locator('#timeline').fill('1.4');page.locator('#meshEnabled').check();page.locator('#wire').check();page.locator('#blend').fill('30');assert 'valid' in page.locator('#metrics').inner_text();page.locator('#stage').screenshot(path=str(p/'mesh.png'));page.locator('#wire').uncheck();page.locator('#meshEnabled').uncheck()
 page.locator('#skin').fill('#805439');assert page.evaluate('graceTest.appearance.skin')=='#805439'
 page.locator('#hairStyle').select_option('straight');assert page.evaluate('graceTest.appearance.hairStyle')=='straight'
 page.locator('#pose').click();h=page.locator('[data-handle="wristR"]').bounding_box();page.mouse.move(h['x']+h['width']/2,h['y']+h['height']/2);page.mouse.down();page.mouse.move(h['x']+80,h['y']-120,steps=10);page.mouse.up();assert page.evaluate('graceTest.pose.j.wristR[1] < 400')
 with page.expect_download() as d:page.locator('#png').click()
 d.value.save_as(str(p/'export.png'))
 with page.expect_download() as d:page.locator('#save').click()
 d.value.save_as(str(p/'test-character.json'))
 page.set_viewport_size({'width':390,'height':844});page.locator('#reset').click();page.locator('#art').click();page.screenshot(path=str(p/'mobile.png'),full_page=True)
 assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
 assert not errors,errors
 print('Browser checks: drawing, wave, squat, front walk, color, hair, wrist drag, PNG, JSON, mobile width PASS')
 b.close()
