import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';

const browser = await chromium.launch({
  headless: true,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'],
});

try {
  const page = await browser.newPage({
    viewport: { width: 1280, height: 800 },
    deviceScaleFactor: 1,
    ignoreHTTPSErrors: process.env.GRACE_IGNORE_HTTPS_ERRORS === '1',
  });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
  });

  await page.goto('http://127.0.0.1:8000/web-studio-3d/', { waitUntil: 'networkidle', timeout: 60000 });
  await page.waitForFunction(() => document.querySelector('#hud')?.textContent.includes('FPS'), {}, { timeout: 60000 });
  await page.waitForFunction(() => window.__graceStudio?.isReady(), {}, { timeout: 30000 });

  const liveStats = await page.evaluate(() => window.__graceStudio.getStats());
  assert.ok(
    liveStats.builtIn && liveStats.skinned >= 10 && liveStats.springs > 0 && liveStats.capsules >= 3,
    'Live stylized GLB rig failed: ' + JSON.stringify(liveStats)
  );

  // Verify core rig contracts (shared skeleton binding, morph sync, wind zero/gust stability, body-zone culling)
  const diagnostic = await page.evaluate(async () => {
    const { createPlaceholder, meshes, syncMorphs, bindClothing, cullZones } = await import('./character-assembler.mjs');
    const { defaults } = await import('./character-schema.mjs');
    const { SpringChains, WindController } = await import('./physics-wind.mjs');
    const T = await import('three');
    const s = defaults();
    const c = createPlaceholder(s);
    const sk = meshes(c.root).filter((m) => m.isSkinnedMesh);
    const morphMesh = sk.find((m) => m.morphTargetDictionary?.belly !== undefined);
    syncMorphs(c.root, { belly: 0.72 });
    const morph = morphMesh.morphTargetInfluences[morphMesh.morphTargetDictionary.belly] === 0.72;
    const garment = new T.Group();
    const copy = new T.SkinnedMesh(morphMesh.geometry.clone(), morphMesh.material.clone());
    copy.bind(c.skeleton, morphMesh.bindMatrix);
    garment.add(copy);
    const fitted = bindClothing(c.skeleton, garment, c.root);
    syncMorphs(c.root, { belly: 0.91 });
    const bound = meshes(fitted)[0];
    const binding =
      bound.skeleton === c.skeleton &&
      bound.morphTargetInfluences[bound.morphTargetDictionary.belly] === 0.91;
    const spring = new SpringChains(c.root);
    const wind = new WindController({ windStrength: 0 });
    const calm = wind.force().length() === 0;
    wind.windStrength = 2;
    for (let i = 0; i < 120; i++) {
      wind.update(1 / 60);
      spring.update(1 / 60, wind);
    }
    const finite = spring.chains.every((x) => x.p.toArray().every(Number.isFinite));
    cullZones(c.base, new Set(['torso']));
    const zone = meshes(c.base).find((m) => m.material.name === 'zone_torso');
    return {
      skinCount: sk.length,
      shared: sk.every((m) => m.skeleton === c.skeleton),
      morph,
      binding,
      calm,
      finite,
      zoneHidden: zone?.visible === false,
      springs: spring.chains.length,
    };
  });
  assert.ok(
    diagnostic.skinCount > 0 &&
      diagnostic.shared &&
      diagnostic.morph &&
      diagnostic.binding &&
      diagnostic.calm &&
      diagnostic.finite &&
      diagnostic.zoneHidden &&
      diagnostic.springs > 0,
    JSON.stringify(diagnostic)
  );

  await mkdir('web-studio-3d/test-output', { recursive: true });
  await page.getByRole('button', { name: 'Animations', exact: true }).click();
  await page.locator('#panel select').selectOption('walk');
  await page.waitForTimeout(1200);
  assert.match(await page.locator('#hud').textContent(), /walk/);
  await page.screenshot({ path: 'web-studio-3d/test-output/walk.png' });

  await page.getByRole('button', { name: 'Wardrobe & Colors', exact: true }).click();
  await page.locator('#panel select').nth(2).selectOption('robe');
  await page.waitForTimeout(400);

  await page.getByRole('button', { name: 'Body & Build', exact: true }).click();
  await page.locator('#panel input[type=range]').nth(1).evaluate((el) => {
    el.value = '0.85';
    el.dispatchEvent(new Event('input', { bubbles: true }));
  });

  await page.getByRole('button', { name: 'Wind & Physics', exact: true }).click();
  await page.locator('#panel input[type=range]').first().evaluate((el) => {
    el.value = '2';
    el.dispatchEvent(new Event('input', { bubbles: true }));
  });
  await page.waitForTimeout(1000);
  await page.screenshot({ path: 'web-studio-3d/test-output/robe-wind.png' });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(800);
  await page.screenshot({ path: 'web-studio-3d/test-output/mobile-layout.png' });

  assert.deepEqual(errors, []);
  console.log('Browser smoke passed', { liveStats, diagnostic });
} finally {
  await browser.close();
}
