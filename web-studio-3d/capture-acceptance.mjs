/**
 * Grace Studio 3D — Acceptance Evidence Capture Script
 * Captures all Priority 5 screenshots and videos directly from the live Three.js WebGL canvas.
 */
import { chromium } from 'playwright';
import { mkdir, rm, writeFile } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
import path from 'node:path';

const OUT = path.resolve('web-studio-3d/test-output/acceptance');
const FRAMES_TURN = path.join(OUT, '_frames_turntable');
const FRAMES_ANIM = path.join(OUT, '_frames_anim');

await mkdir(OUT, { recursive: true });
await rm(FRAMES_TURN, { recursive: true, force: true });
await rm(FRAMES_ANIM, { recursive: true, force: true });
await mkdir(FRAMES_TURN, { recursive: true });
await mkdir(FRAMES_ANIM, { recursive: true });

async function grabCanvas(page, outPath) {
  const b64 = await page.evaluate(() => {
    const c = document.querySelector('#stage canvas');
    return c.toDataURL('image/png').split(',')[1];
  });
  await writeFile(outPath, Buffer.from(b64, 'base64'));
}

const browser = await chromium.launch({
  headless: true,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'],
});

try {
  const page = await browser.newPage({
    viewport: { width: 1080, height: 720 },
    deviceScaleFactor: 1,
    ignoreHTTPSErrors: true,
  });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
  });

  await page.goto('http://127.0.0.1:8000/web-studio-3d/', { waitUntil: 'networkidle', timeout: 60000 });
  await page.waitForFunction(() => window.__graceStudio?.isReady(), {}, { timeout: 30000 });
  await page.waitForTimeout(250);

  // 1-4: Front, Side, Rear, Three-Quarter of Jesus showcase
  for (const [view, file] of [
    ['front', '01-front.png'],
    ['side', '02-side.png'],
    ['back', '03-rear.png'],
    ['threeQuarter', '04-three-quarter.png'],
  ]) {
    await page.evaluate((v) => {
      window.__graceStudio.setCameraView(v);
      window.__graceStudio.step(1 / 60, 6);
    }, view);
    await grabCanvas(page, path.join(OUT, file));
  }

  // 5: Facial expressions comparison
  for (const ex of ['neutral', 'happy', 'sad', 'angry', 'surprised', 'aa']) {
    await page.evaluate(async (e) => {
      await window.__graceStudio.setState({ expression: e, animation: 'idle' }, false);
      window.__graceStudio.setCameraView('face');
      window.__graceStudio.step(1 / 60, 6);
    }, ex);
    await grabCanvas(page, path.join(OUT, `_expr_${ex}.png`));
  }

  // 6: Thin, Average, Heavy build comparison
  for (const [tag, body] of [
    ['thin', { heightScale: 0.98, belly: 0.0, shoulderWidth: 0.0, chestBuild: 0.0, hipWidth: 0.0 }],
    ['average', { heightScale: 1.0, belly: 0.35, shoulderWidth: 0.35, chestBuild: 0.35, hipWidth: 0.25 }],
    ['heavy', { heightScale: 1.02, belly: 1.0, shoulderWidth: 0.85, chestBuild: 0.9, hipWidth: 0.85 }],
  ]) {
    await page.evaluate(async (b) => {
      await window.__graceStudio.applyPreset('jesus');
      await window.__graceStudio.setState({ body: b, wardrobe: { robe: 'none' }, expression: 'neutral' }, true);
      window.__graceStudio.setCameraView('threeQuarter');
      window.__graceStudio.step(1 / 60, 6);
    }, body);
    await grabCanvas(page, path.join(OUT, `_build_${tag}.png`));
  }

  // 7: Wardrobe comparison (Tunic, Tunic+Mantle, Full Robe)
  for (const [tag, preset, robe] of [
    ['tunic', 'ari', 'none'],
    ['mantle', 'jesus', 'mantle'],
    ['robe', 'simeon', 'robe'],
  ]) {
    await page.evaluate(async ({ p, r }) => {
      await window.__graceStudio.applyPreset(p);
      await window.__graceStudio.setState({ wardrobe: { robe: r } }, true);
      window.__graceStudio.setCameraView('threeQuarter');
      window.__graceStudio.step(1 / 60, 6);
    }, { p: preset, r: robe });
    await grabCanvas(page, path.join(OUT, `_wardrobe_${tag}.png`));
  }

  // 8: Wind disabled (0.0) vs Strong wind (2.0)
  for (const [tag, strength] of [['calm', 0], ['strong', 2.0]]) {
    await page.evaluate(async (w) => {
      await window.__graceStudio.applyPreset('jesus');
      await window.__graceStudio.setState({ wind: { windStrength: w, windDirectionDeg: 75, gustFrequency: 1.2, turbulence: 0.6 } }, false);
      window.__graceStudio.setCameraView('threeQuarter');
      window.__graceStudio.step(1 / 60, 90);
    }, strength);
    await grabCanvas(page, path.join(OUT, `_wind_${tag}.png`));
  }

  // 9: Multi-archetype cast lineup
  for (const pkey of ['jesus', 'miriam', 'simeon', 'samuel']) {
    await page.evaluate(async (p) => {
      await window.__graceStudio.applyPreset(p);
      window.__graceStudio.setCameraView('front');
      window.__graceStudio.step(1 / 60, 10);
    }, pkey);
    await grabCanvas(page, path.join(OUT, `_cast_${pkey}.png`));
  }

  // 10: 360-degree turntable video (90 frames @ 15fps = 6.0s smooth full rotation)
  await page.evaluate(async () => {
    await window.__graceStudio.applyPreset('jesus');
    await window.__graceStudio.setState({ animation: 'idle', wind: { windStrength: 0.6, windDirectionDeg: 60 } }, false);
    window.__graceStudio.step(1 / 60, 30);
  });
  const turnFrames = 90;
  for (let i = 0; i < turnFrames; i++) {
    const angle = (i / turnFrames) * Math.PI * 2;
    await page.evaluate((a) => {
      window.__graceStudio.step(1 / 15, 1);
      window.__graceStudio.setOrbitAngle(a, 1.08, 3.15, 0.94);
    }, angle);
    await grabCanvas(page, path.join(FRAMES_TURN, `f_${String(i).padStart(4, '0')}.png`));
  }

  // 11: 12-second animation preview (180 frames @ 15fps: walk -> wave -> talk_gesture -> bless with strong wind)
  const phases = [
    { frames: 45, anim: 'walk', expr: 'neutral', wind: 0.5, angle: 0.45 },
    { frames: 45, anim: 'wave', expr: 'happy', wind: 0.7, angle: 0.25 },
    { frames: 45, anim: 'talk_gesture', expr: 'neutral', wind: 0.9, angle: -0.2 },
    { frames: 45, anim: 'bless', expr: 'happy', wind: 1.8, angle: 0.35 },
  ];
  let idx = 0;
  for (const ph of phases) {
    await page.evaluate(async (cfg) => {
      await window.__graceStudio.setState(
        { animation: cfg.anim, expression: cfg.expr, wind: { windStrength: cfg.wind, windDirectionDeg: 70, gustFrequency: 1.0, turbulence: 0.45 } },
        false
      );
    }, ph);
    for (let k = 0; k < ph.frames; k++) {
      const a = ph.angle + Math.sin(idx * 0.04) * 0.18;
      await page.evaluate((ang) => {
        window.__graceStudio.step(1 / 15, 1);
        window.__graceStudio.setOrbitAngle(ang, 1.08, 3.05, 0.96);
      }, a);
      await grabCanvas(page, path.join(FRAMES_ANIM, `f_${String(idx).padStart(4, '0')}.png`));
      idx++;
    }
  }

  if (errors.length) {
    throw Error('Console/Page errors during capture: ' + JSON.stringify(errors));
  }
} finally {
  await browser.close();
}

execFileSync('ffmpeg', [
  '-y', '-framerate', '15', '-i', path.join(FRAMES_TURN, 'f_%04d.png'),
  '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2',
  '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '21', '-movflags', '+faststart',
  path.join(OUT, '10-turntable-360.mp4'),
], { stdio: 'inherit' });

execFileSync('ffmpeg', [
  '-y', '-framerate', '15', '-i', path.join(FRAMES_ANIM, 'f_%04d.png'),
  '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2',
  '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '21', '-movflags', '+faststart',
  path.join(OUT, '11-animation-preview.mp4'),
], { stdio: 'inherit' });

await rm(FRAMES_TURN, { recursive: true, force: true });
await rm(FRAMES_ANIM, { recursive: true, force: true });
console.log('Acceptance capture complete in', OUT);
