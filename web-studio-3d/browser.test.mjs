import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
const browser=await chromium.launch({headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox']});
try{
const page=await browser.newPage({viewport:{width:1280,height:800},deviceScaleFactor:1});
const errors=[];page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
await page.goto('http://127.0.0.1:8000/web-studio-3d/',{waitUntil:'networkidle',timeout:60000});
await page.waitForFunction(()=>document.querySelector('#hud')?.textContent.includes('FPS'),{},{timeout:60000});
const diagnostic=await page.evaluate(async()=>{const {createPlaceholder,meshes}=await import('./character-assembler.mjs');const {defaults}=await import('./character-schema.mjs');const {SpringChains}=await import('./physics-wind.mjs');const s=defaults(),c=createPlaceholder(s);const sk=meshes(c.root).filter(m=>m.isSkinnedMesh);return {skinCount:sk.length,shared:sk.every(m=>m.skeleton===c.skeleton),morph:sk.some(m=>m.morphTargetDictionary?.belly!==undefined),springs:new SpringChains(c.root).chains.length};});
assert.ok(diagnostic.skinCount>0&&diagnostic.shared&&diagnostic.morph&&diagnostic.springs>0,JSON.stringify(diagnostic));
await mkdir('web-studio-3d/test-output',{recursive:true});
await page.getByRole('button',{name:'Animations',exact:true}).click();
await page.locator('#panel select').selectOption('walk');await page.waitForTimeout(1300);assert.match(await page.locator('#hud').textContent(),/walk/);
await page.screenshot({path:'web-studio-3d/test-output/walk.png'});
await page.getByRole('button',{name:'Wardrobe & Colors',exact:true}).click();await page.locator('#panel select').nth(2).selectOption('robe');
await page.getByRole('button',{name:'Body & Build',exact:true}).click();await page.locator('#panel input[type=range]').nth(1).evaluate(el=>{el.value='0.85';el.dispatchEvent(new Event('input',{bubbles:true}));});
await page.getByRole('button',{name:'Wind & Physics',exact:true}).click();await page.locator('#panel input[type=range]').first().evaluate(el=>{el.value='2';el.dispatchEvent(new Event('input',{bubbles:true}));});
await page.waitForTimeout(1000);await page.screenshot({path:'web-studio-3d/test-output/robe-wind.png'});
await page.setViewportSize({width:390,height:844});await page.waitForTimeout(1000);await page.screenshot({path:'web-studio-3d/test-output/mobile-layout.png'});
assert.deepEqual(errors,[]);console.log('Browser smoke passed',diagnostic);
}finally{await browser.close();}
