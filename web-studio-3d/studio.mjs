import * as T from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import { defaults, normalize, serialize, archetypes, clips, expressions, presets } from './character-schema.mjs';
import {
  createPlaceholder,
  loadStylizedCharacter,
  boneMap,
  meshes,
  bindClothing,
  syncMorphs,
  cullZones,
  coverage,
} from './character-assembler.mjs';
import { stylize, tint, updateInk } from './toon-material.mjs';
import { WindController, SpringChains, updateVRMWind } from './physics-wind.mjs';
import { AnimationController } from './animation-controller.mjs';

const $ = (s) => document.querySelector(s);
const stage = $('#stage');
const hud = $('#hud');
const panel = $('#panel');
const status = $('#status');

const scene = new T.Scene();
scene.background = new T.Color('#d7e0da');

const camera = new T.PerspectiveCamera(34, 1, 0.05, 50);
const renderer = new T.WebGLRenderer({
  antialias: true,
  alpha: false,
  preserveDrawingBuffer: true,
  powerPreference: 'high-performance',
});
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
renderer.outputColorSpace = T.SRGBColorSpace;
renderer.toneMapping = T.NoToneMapping;
stage.prepend(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.minDistance = 0.85;
controls.maxDistance = 7;
controls.maxPolarAngle = Math.PI * 0.58;

function setCameraView(view = 'threeQuarter') {
  const h = character?.root ? new T.Box3().setFromObject(character.root).max.y || 1.76 : 1.76;
  const midY = h * 0.53;
  const dist = Math.max(2.6, h * 1.95);
  if (view === 'front') {
    camera.position.set(0, midY + 0.08, dist);
    controls.target.set(0, midY, 0);
  } else if (view === 'side') {
    camera.position.set(dist, midY + 0.06, 0);
    controls.target.set(0, midY, 0);
  } else if (view === 'back') {
    camera.position.set(0, midY + 0.08, -dist);
    controls.target.set(0, midY, 0);
  } else if (view === 'face') {
    camera.position.set(0.18, h * 0.88, 0.92);
    controls.target.set(0, h * 0.86, 0);
  } else {
    camera.position.set(dist * 0.48, midY + 0.22, dist * 0.88);
    controls.target.set(0, midY, 0);
  }
  controls.update();
}

// Warm classic animated-film key + cool-neutral sky fill lighting
scene.add(new T.HemisphereLight('#fff7e8', '#7d746b', 0.78));
const keyLight = new T.DirectionalLight('#fff4de', 1.15);
keyLight.position.set(2.8, 4.8, 4.2);
scene.add(keyLight);

const ground = new T.Mesh(
  new T.CircleGeometry(1.25, 64),
  new T.MeshBasicMaterial({ color: '#b8c5bc' })
);
ground.rotation.x = -Math.PI / 2;
ground.position.y = -0.004;
scene.add(ground);

const observer = new ResizeObserver(() => {
  const w = stage.clientWidth;
  const h = stage.clientHeight;
  if (w && h) {
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
});
observer.observe(stage);

let state = defaults();
let character = null;
let controller = null;
let springs = null;
let wind = new WindController(state.wind);
let tab = 0;
let external = false;
let useProceduralFallback = false;
let loaded = new Map();
let externalAnimations = [];
let busy = false;
let buildSeq = 0;

const loader = new GLTFLoader();
loader.register((parser) => new VRMLoaderPlugin(parser));

const say = (text, error = false) => {
  status.textContent = text;
  status.className = error ? 'error' : '';
};

function disposeRoot(root) {
  const gs = new Set();
  const ms = new Set();
  root.traverse((o) => {
    if (o.isMesh) {
      gs.add(o.geometry);
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) ms.add(m);
    }
  });
  for (const g of gs) g.dispose();
  for (const m of ms) m.dispose();
}

function registerSprings() {
  const exclude = new Set(Array.from(character.vrm?.springBoneManager?.joints ?? [], (j) => j.bone));
  springs = new SpringChains(character.root, { exclude });
  const b = character.bones;
  for (const [n, o, r] of [
    ['Head', [0, 0.11, 0], 0.115],
    ['Neck', [0, 0.04, 0], 0.075],
    ['Chest', [0, 0.08, 0], 0.17],
    ['LeftShoulder', [0, 0, 0], 0.09],
    ['RightShoulder', [0, 0, 0], 0.09],
  ]) {
    springs.addSphere(b[n], o, r);
  }
  // Capsule colliders for torso and upper arms to prevent hair/cloth penetration
  springs.addCapsule(b.Hips, [0, 0.02, 0], b.Chest, [0, 0.12, 0], 0.155);
  springs.addCapsule(b.LeftUpperArm, [0, 0, 0], b.LeftLowerArm, [0, 0, 0], 0.075);
  springs.addCapsule(b.RightUpperArm, [0, 0, 0], b.RightLowerArm, [0, 0, 0], 0.075);
}

function mount(c) {
  if (character) {
    controller.dispose();
    scene.remove(character.root);
    disposeRoot(character.root);
  }
  character = c;
  scene.add(c.root);
  stylize(c.root, state.colors, state.outline, { keepMToon: !!c.vrm });
  controller = new AnimationController(c);
  for (const clip of externalAnimations) {
    try {
      controller.add(clip);
    } catch (e) {
      say(e.message, true);
    }
  }
  registerSprings();
  applyState();
}

async function rebuild() {
  const seq = ++buildSeq;
  external = false;
  loaded.clear();
  state.assets = {};
  if (useProceduralFallback) {
    mount(createPlaceholder(state));
    return;
  }
  try {
    const built = await loadStylizedCharacter(state, loader, './assets');
    if (seq !== buildSeq) {
      disposeRoot(built.root);
      return;
    }
    mount(built);
    say(`Stylized 3D ${state.archetype.replace('_', ' ')} ready.`);
  } catch (err) {
    if (seq !== buildSeq) return;
    console.warn('Falling back to procedural test rig:', err);
    mount(createPlaceholder(state));
    say('Stylized GLB unavailable; using procedural test rig.', true);
  }
}

function applyState() {
  if (!character) return;
  const factor = character.placeholder
    ? state.archetype.startsWith('child')
      ? 0.68
      : state.archetype.startsWith('elder')
        ? 0.94
        : 1
    : 1;
  character.root.scale.setScalar(factor * state.body.heightScale);
  syncMorphs(character.root, state.body);
  tint(character.root, state.colors);
  Object.assign(wind, state.wind);
  if (!controller.play(state.animation) && external) {
    say('Clip unavailable on this model; import a canonical animation GLB.');
  }
  controller.setExpression(state.expression);
}

function changed(recreate = false) {
  state = normalize(state);
  if (recreate && !external) {
    rebuild();
  } else {
    applyState();
  }
}

const tabNames = [
  'Body & Build',
  'Face & Expressions',
  'Hair & Beard',
  'Wardrobe & Colors',
  'Animations',
  'Wind & Physics',
];

function node(tag, text) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  return e;
}

function select(label, values, current, set, labels = null) {
  const l = node('label', label);
  const s = node('select');
  for (const v of values) {
    const o = node('option', labels?.[v] ?? v.replaceAll('_', ' '));
    o.value = v;
    s.append(o);
  }
  s.value = current;
  s.onchange = () => set(s.value);
  l.append(s);
  panel.append(l);
}

function range(label, current, min, max, step, set) {
  const l = node('label', label);
  const out = node('span', String(current));
  const i = node('input');
  i.type = 'range';
  i.min = min;
  i.max = max;
  i.step = step;
  i.value = current;
  i.oninput = () => {
    out.textContent = i.value;
    set(Number(i.value));
  };
  l.append(out, i);
  panel.append(l);
}

function color(s) {
  const l = node('label', s);
  const i = node('input');
  i.type = 'color';
  i.value = state.colors[s];
  i.oninput = () => {
    state.colors[s] = i.value;
    changed();
  };
  l.append(i);
  panel.append(l);
}

function bodyRange(k, min = 0, max = 1) {
  range(k, state.body[k], min, max, 0.01, (v) => {
    state.body[k] = v;
    changed();
  });
}

function chooseTab(i) {
  tab = i;
  renderPanel();
}

function applyPreset(key) {
  const p = presets[key];
  if (!p) return;
  useProceduralFallback = false;
  state = normalize(p);
  rebuild().then(() => {
        renderPanel();
    say(`Loaded preset: ${p.label}`);
  });
}

function renderPanel() {
  panel.replaceChildren();
  $('#tabs').replaceChildren();
  tabNames.forEach((n, i) => {
    const b = node('button', n);
    b.className = i === tab ? 'active' : '';
    b.onclick = () => chooseTab(i);
    $('#tabs').append(b);
  });
  panel.append(node('h2', tabNames[tab]));
  if (external) {
    panel.append(
      node(
        'p',
        'Imported model: sliders and colors depend on supported morphs/materials. Equip custom assets using the import selector.'
      )
    );
  }
  if (tab === 0) {
    const presetLabels = Object.fromEntries(Object.entries(presets).map(([k, v]) => [k, v.label]));
    select('Preset', ['custom', ...Object.keys(presets)], 'custom', (v) => {
      if (v !== 'custom') applyPreset(v);
    }, { custom: 'Select cast preset…', ...presetLabels });
    select('Archetype', archetypes, state.archetype, (v) => {
      if (external) {
        say('Restore stylized rig or import another base to change archetype.', true);
        renderPanel();
        return;
      }
      state.archetype = v;
      state.beard = ['adult_male', 'elder_male'].includes(v) ? 'full' : 'none';
      changed(true);
    });
    bodyRange('heightScale', 0.65, 1.35);
    for (const k of ['belly', 'shoulderWidth', 'chestBuild', 'hipWidth']) bodyRange(k);
    color('skin');
  }
  if (tab === 1) {
    bodyRange('jawWidth');
    bodyRange('age');
    select('Expression / viseme', expressions, state.expression, (v) => {
      state.expression = v;
      changed();
    });
    color('eyes');
    const b = node('button', 'Toggle camera gaze');
    b.onclick = () => {
      controller.lookAt(controller.target ? null : camera);
    };
    panel.append(b);
  }
  if (tab === 2) {
    select('Hair', ['none', 'short', 'long', 'braids', 'updo'], state.hair, (v) => {
      if (external) {
        say('Use the hair asset importer for custom models.', true);
        renderPanel();
        return;
      }
      state.hair = v;
      changed(true);
    });
    select('Beard', ['none', 'short', 'full'], state.beard, (v) => {
      if (external) {
        say('Use the beard asset importer for custom models.', true);
        renderPanel();
        return;
      }
      state.beard = v;
      changed(true);
    });
    color('hair');
    color('beard');
  }
  if (tab === 3) {
    for (const [k, values] of Object.entries({
      top: ['none', 'tunic'],
      bottom: ['none', 'trousers'],
      robe: ['none', 'robe', 'mantle'],
      footwear: ['none', 'sandals'],
      hat: ['none', 'headband', 'veil'],
    })) {
      select(k, values, state.wardrobe[k], (v) => {
        if (external) {
          if (v === 'none' && loaded.has(k)) {
            removeAsset(k);
            renderPanel();
            return;
          }
          say('Choose an imported asset for this slot.', true);
          renderPanel();
          return;
        }
        state.wardrobe[k] = v;
        changed(true);
      });
    }
    for (const s of ['top', 'bottom', 'belt', 'robe', 'footwear']) color(s);
  }
  if (tab === 4) {
    select('Motion', clips, state.animation, (v) => {
      if (controller.play(v)) {
        state.animation = v;
      } else {
        say('Animation unavailable. Import a compatible clip.', true);
        renderPanel();
      }
    });
    panel.append(
      node(
        'p',
        'Built-in canonical clips drive both stylized GLB rigs and procedural rigs. Import custom quaternion GLB clips for production scenes.'
      )
    );
  }
  if (tab === 5) {
    for (const [k, max] of Object.entries({
      windStrength: 2,
      windDirectionDeg: 360,
      gustFrequency: 3,
      turbulence: 1,
    })) {
      range(k, state.wind[k], 0, max, k === 'windDirectionDeg' ? 1 : 0.01, (v) => {
        state.wind[k] = v;
        changed();
      });
    }
    range('Ink width', state.outline, 0, 0.012, 0.0005, (v) => {
      state.outline = v;
      changed();
    });
  }
}

function updateCoverage() {
  const zones = new Set();
  for (const k of loaded.keys()) for (const z of coverage[k] ?? []) zones.add(z);
  cullZones(character.base, zones);
}

function removeAsset(k) {
  const old = loaded.get(k);
  if (!old) return;
  old.removeFromParent();
  disposeRoot(old);
  loaded.delete(k);
  delete state.assets[k];
  state.wardrobe[k] = 'none';
  updateCoverage();
  registerSprings();
}

async function importAsset(file, target) {
  if (!file || busy) return;
  if (!/\.(glb|vrm)$/i.test(file.name)) {
    say('Choose a self-contained GLB or VRM.', true);
    return;
  }
  if (file.size > 60 * 1024 * 1024) {
    say('Asset exceeds 60 MB mobile safety limit.', true);
    return;
  }
  busy = true;
  say('Reading ' + file.name + '…');
  let gltf;
  try {
    gltf = await loader.parseAsync(await file.arrayBuffer(), '');
    const vrm = gltf.userData.vrm;
    const root = vrm?.scene ?? gltf.scene;
    if (target === 'base') {
      if (vrm) VRMUtils.rotateVRM0(vrm);
      const bones = boneMap(root, vrm);
      if (!bones.Head || !bones.Hips) throw Error('No canonical Head/Hips or VRM humanoid.');
      const missing = ['Spine', 'Chest', 'LeftUpperArm', 'RightUpperArm', 'LeftUpperLeg', 'RightUpperLeg'].filter(
        (k) => !bones[k]
      );
      if (missing.length) throw Error('Missing humanoid bones: ' + missing.join(', '));
      external = true;
      loaded.clear();
      state.assets = { base: file.name };
      mount({ root, base: root, bones, vrm, clips: gltf.animations, placeholder: false, builtIn: false });
    } else if (target === 'animation') {
      if (!gltf.animations.length) throw Error('No animation clips in asset.');
      let count = 0;
      for (const clip of gltf.animations) {
        try {
          controller.add(clip);
          externalAnimations.push(clip);
          count++;
        } catch {}
      }
      if (!count) throw Error('No canonical quaternion tracks.');
      state.assets.animation = file.name;
      disposeRoot(root);
    } else {
      if (!external) throw Error('Import a skinned canonical base before external clothing or hair.');
      let equipped;
      if (target === 'hair' || target === 'beard' || target === 'hat') {
        if (meshes(root).some((m) => m.isSkinnedMesh)) {
          if (root.getObjectByName('Hips') || vrm) throw Error('Hair accessory cannot contain a second humanoid rig.');
        }
        const head = character.vrm?.humanoid.getRawBoneNode('head') ?? character.bones.Head;
        head.add(root);
        equipped = root;
      } else {
        const baseMesh = meshes(character.base).find(
          (m) =>
            m.isSkinnedMesh &&
            !Array.from(loaded.values()).some((g) => {
              let p = m;
              while (p) {
                if (p === g) return true;
                p = p.parent;
              }
              return false;
            })
        );
        if (!baseMesh) throw Error('Base has no skinned mesh.');
        const sc = character.root.scale.clone();
        try {
          character.root.scale.setScalar(1);
          character.root.updateMatrixWorld(true);
          equipped = bindClothing(baseMesh.skeleton, root, character.root);
        } finally {
          character.root.scale.copy(sc);
          character.root.updateMatrixWorld(true);
        }
      }
      if (loaded.has(target)) removeAsset(target);
      loaded.set(target, equipped);
      state.assets[target] = file.name;
      stylize(equipped, state.colors, state.outline);
      updateCoverage();
      registerSprings();
      applyState();
    }
    renderPanel();
    say('Loaded ' + file.name + ' as ' + target + '.');
  } catch (e) {
    say(e.message || String(e), true);
  } finally {
    busy = false;
  }
}

$('#resetCamera').onclick = () => document.querySelectorAll('[data-cam]').forEach((btn) => {
  btn.onclick = () => setCameraView(btn.dataset.cam);
});
$('#restore').onclick = () => {
  useProceduralFallback = false;
  state = defaults();
  externalAnimations = [];
  rebuild().then(() => {
        renderPanel();
    say('Stylized 3D Jesus showcase restored.');
  });
};
$('#loadAsset').onclick = () => $('#asset').click();
$('#asset').onchange = (e) => {
  importAsset(e.target.files[0], $('#target').value);
  e.target.value = '';
};
stage.ondragover = (e) => e.preventDefault();
stage.ondrop = (e) => {
  e.preventDefault();
  importAsset(e.dataTransfer.files[0], $('#target').value);
};
$('#export').onclick = () => {
  const url = URL.createObjectURL(new Blob([serialize(state)], { type: 'application/json' }));
  const a = node('a');
  a.href = url;
  a.download = 'grace-character.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  say('Character JSON exported.');
};
$('#import').onclick = () => $('#json').click();
$('#json').onchange = async (e) => {
  try {
    const next = normalize(JSON.parse(await e.target.files[0].text()));
    const refs = { ...next.assets };
    state = next;
    externalAnimations = [];
    await rebuild();
    state.assets = refs;
    renderPanel();
    say(
      Object.keys(refs).length
        ? 'JSON loaded; re-import referenced assets: ' + Object.values(refs).join(', ')
        : 'Character JSON loaded.'
    );
  } catch (err) {
    say(err.message, true);
  }
  e.target.value = '';
};

// Expose deterministic inspection & capture API for automated QA and preview generation
window.__graceStudio = {
  getState: () => normalize(state),
  isReady: () => !!character && !character.placeholder,
  setState: async (patch, recreate = true) => {
    state = normalize({
      ...state,
      ...patch,
      body: { ...state.body, ...(patch.body || {}) },
      wardrobe: { ...state.wardrobe, ...(patch.wardrobe || {}) },
      colors: { ...state.colors, ...(patch.colors || {}) },
      wind: { ...state.wind, ...(patch.wind || {}) },
    });
    if (recreate) await rebuild();
    else applyState();
    renderPanel();
  },
  applyPreset: async (key) => {
    const p = presets[key];
    if (!p) throw Error('Unknown preset: ' + key);
    useProceduralFallback = false;
    state = normalize(p);
    await rebuild();
    renderPanel();
  },
  setCameraView,
  setOrbitAngle: (angleRad, elev = 1.05, dist = 3.15, targetY = 0.94) => {
    camera.position.set(Math.sin(angleRad) * dist, elev, Math.cos(angleRad) * dist);
    controls.target.set(0, targetY, 0);
    controls.update();
    if (character) updateInk(character.root, camera, state.outline);
    renderer.render(scene, camera);
  },
  step: (dt = 1 / 60, steps = 1) => {
    if (!character) return;
    for (let i = 0; i < steps; i++) {
      controller.update(dt);
      wind.update(dt);
      if (character.vrm) updateVRMWind(character.vrm, dt, wind);
      springs.update(dt, wind);
      syncMorphs(character.root, state.body);
    }
    controls.update();
    updateInk(character.root, camera, state.outline);
    renderer.render(scene, camera);
  },
  getStats: () => ({
    builtIn: !!character?.builtIn,
    placeholder: !!character?.placeholder,
    meshes: character ? meshes(character.root).length : 0,
    skinned: character ? meshes(character.root).filter((m) => m.isSkinnedMesh).length : 0,
    springs: springs?.chains.length ?? 0,
    capsules: springs?.capsules.length ?? 0,
  }),
};

setCameraView('threeQuarter');
renderPanel();
rebuild().then(() => setCameraView('threeQuarter'));

let last = performance.now();
let frames = 0;
let windowStart = last;
let acc = 0;

function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;
  if (character) {
    controller.update(dt);
    wind.update(dt);
    if (character.vrm) updateVRMWind(character.vrm, dt, wind);
    acc = Math.min(acc + dt, 0.1);
    while (acc >= 1 / 60) {
      springs.update(1 / 60, wind);
      acc -= 1 / 60;
    }
    syncMorphs(character.root, state.body);
    controls.update();
    updateInk(character.root, camera, state.outline);
    renderer.render(scene, camera);
  }
  frames++;
  if (now - windowStart >= 1000) {
    const mode = external ? 'Imported rig' : character?.builtIn ? 'Stylized 3D rig' : 'Procedural test rig';
    hud.textContent = `${((frames * 1000) / (now - windowStart)).toFixed(0)} FPS · ${mode} · ${state.animation}`;
    frames = 0;
    windowStart = now;
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
