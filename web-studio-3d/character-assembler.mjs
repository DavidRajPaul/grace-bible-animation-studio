import * as T from 'three';
import { bodyMorphs, morphs } from './character-schema.mjs';

export const boneNames = [
  'Hips', 'Spine', 'Chest', 'Neck', 'Head',
  'LeftShoulder', 'LeftUpperArm', 'LeftLowerArm', 'LeftHand',
  'RightShoulder', 'RightUpperArm', 'RightLowerArm', 'RightHand',
  'LeftUpperLeg', 'LeftLowerLeg', 'LeftFoot',
  'RightUpperLeg', 'RightLowerLeg', 'RightFoot',
];

export const vrmNames = Object.fromEntries(boneNames.map((n) => [n, n[0].toLowerCase() + n.slice(1)]));

export const coverage = {
  top: ['torso', 'upperArms'],
  bottom: ['thighs', 'shins'],
  robe: ['torso', 'upperArms', 'thighs', 'shins'],
  footwear: ['feet'],
};

const HEAD_SCALE_BY_ARCH = {
  adult_male: 1.0,
  adult_female: 0.96 * (1.64 / 1.76),
  child_boy: 1.16 * (1.2 / 1.76),
  child_girl: 1.16 * (1.16 / 1.76),
  elder_male: 1.0 * (1.67 / 1.76),
  elder_female: 0.97 * (1.56 / 1.76),
};

export function meshes(root) {
  const a = [];
  root.traverse((o) => {
    if (o.isMesh && !o.userData.ink) a.push(o);
  });
  return a;
}

export function boneMap(root, vrm) {
  const result = {};
  for (const n of boneNames) {
    const b = vrm?.humanoid.getNormalizedBoneNode(vrmNames[n]) || root.getObjectByName(n);
    if (b) result[n] = b;
  }
  return result;
}

export function syncMorphs(root, values) {
  for (const m of meshes(root)) {
    for (const [k, v] of Object.entries(values)) {
      const i = m.morphTargetDictionary?.[k];
      if (i !== undefined) m.morphTargetInfluences[i] = v;
    }
  }
}

export function cullZones(base, covered) {
  for (const m of meshes(base)) {
    const names = (Array.isArray(m.material) ? m.material : [m.material]).map((x) => x.name);
    const flags = names.map((n) => n.startsWith('zone_') && covered.has(n.slice(5)));
    if (flags.some(Boolean) && !flags.every(Boolean)) {
      throw Error('Body zones must be separate mesh objects: ' + m.name);
    }
    if (names.some((n) => n.startsWith('zone_'))) {
      m.visible = !flags.every(Boolean);
    }
  }
}

export function bindClothing(baseSkeleton, garmentRoot, baseRoot) {
  const names = new Map(baseSkeleton.bones.map((b, i) => [b.name, i]));
  const prepared = [];
  baseRoot.updateMatrixWorld(true);
  garmentRoot.updateMatrixWorld(true);

  for (const m of meshes(garmentRoot)) {
    if (!m.isSkinnedMesh) throw Error('Clothing must be skinned: ' + m.name);
    const old = m.skeleton;
    const map = old.bones.map((b, i) => {
      const idx = names.get(b.name);
      if (idx === undefined) throw Error('Unknown clothing joint ' + b.name);
      const a = old.boneInverses[i].elements;
      const c = baseSkeleton.boneInverses[idx].elements;
      if (a.some((v, j) => Math.abs(v - c[j]) > 0.015)) {
        throw Error('Bind pose mismatch ' + b.name);
      }
      return idx;
    });
    for (const k of bodyMorphs) {
      if (m.morphTargetDictionary?.[k] === undefined) {
        throw Error('Missing garment morph ' + k);
      }
    }
    const g = m.geometry.clone();
    const indices = g.getAttribute('skinIndex');
    for (let i = 0; i < indices.count; i++) {
      const a = [indices.getX(i), indices.getY(i), indices.getZ(i), indices.getW(i)].map((x) => map[x]);
      indices.setXYZW(i, ...a);
    }
    indices.needsUpdate = true;
    prepared.push({ m, g, matrix: m.bindMatrix.clone() });
  }
  if (!prepared.length) throw Error('No clothing meshes');
  const group = new T.Group();
  baseRoot.add(group);
  for (const { m, g, matrix } of prepared) {
    group.attach(m);
    m.geometry = g;
    m.bind(baseSkeleton, matrix);
    m.frustumCulled = false;
  }
  return group;
}

/**
 * Load a production stylized Blender GLB character + modular garments + head accessories
 * using the exact same shared-skeleton binding and body-zone culling pipeline.
 */
export async function loadStylizedCharacter(state, loader, assetRoot = './assets') {
  const arch = state.archetype;
  const loadGLB = (url) =>
    new Promise((resolve, reject) => loader.load(url, resolve, undefined, reject));

  const baseGltf = await loadGLB(`${assetRoot}/bases/${arch}.glb`);
  const root = new T.Group();
  const base = baseGltf.scene;
  root.add(base);

  const bones = boneMap(base, null);
  const baseSkinned = meshes(base).find((m) => m.isSkinnedMesh);
  if (!baseSkinned) throw Error('Stylized base asset missing SkinnedMesh: ' + arch);
  const skeleton = baseSkinned.skeleton;

  const covered = new Set();
  const wardrobeJobs = [];
  const fullRobe = state.wardrobe.robe === 'robe';

  if (state.wardrobe.top === 'tunic' && !fullRobe) {
    wardrobeJobs.push({ url: `${assetRoot}/wardrobe/${arch}/top_tunic.glb`, slot: 'top' });
    for (const z of coverage.top) covered.add(z);
  }
  if (state.wardrobe.bottom === 'trousers' && !fullRobe) {
    wardrobeJobs.push({ url: `${assetRoot}/wardrobe/${arch}/bottom_trousers.glb`, slot: 'bottom' });
    for (const z of coverage.bottom) covered.add(z);
  }
  if (state.wardrobe.robe === 'mantle') {
    wardrobeJobs.push({ url: `${assetRoot}/wardrobe/${arch}/robe_mantle.glb`, slot: 'mantle' });
  } else if (fullRobe) {
    wardrobeJobs.push({ url: `${assetRoot}/wardrobe/${arch}/robe_full.glb`, slot: 'robe' });
    for (const z of coverage.robe) covered.add(z);
  }
  if (state.wardrobe.footwear === 'sandals') {
    wardrobeJobs.push({ url: `${assetRoot}/wardrobe/${arch}/footwear_sandals.glb`, slot: 'footwear' });
  }

  const accessoryJobs = [];
  if (state.hair !== 'none') {
    accessoryJobs.push(`${assetRoot}/hair/hair_${state.hair}.glb`);
  }
  if (state.beard !== 'none') {
    accessoryJobs.push(`${assetRoot}/beards/beard_${state.beard}.glb`);
  }
  if (state.wardrobe.hat !== 'none') {
    accessoryJobs.push(`${assetRoot}/hats/hat_${state.wardrobe.hat}.glb`);
  }

  const [garmentGltfs, accGltfs] = await Promise.all([
    Promise.all(wardrobeJobs.map((j) => loadGLB(j.url))),
    Promise.all(accessoryJobs.map((u) => loadGLB(u))),
  ]);

  for (const gltf of garmentGltfs) {
    bindClothing(skeleton, gltf.scene, root);
  }

  const headBone = bones.Head;
  const hScale = HEAD_SCALE_BY_ARCH[arch] ?? 1.0;
  if (headBone) {
    for (const gltf of accGltfs) {
      const acc = gltf.scene;
      acc.scale.setScalar(hScale);
      headBone.add(acc);
    }
  }

  cullZones(base, covered);
  syncMorphs(root, state.body);
  root.scale.setScalar(state.body.heightScale);

  return {
    root,
    base,
    bones,
    eyes: [],
    mouth: null,
    face: null,
    skeleton,
    vrm: null,
    clips: [],
    placeholder: false,
    builtIn: true,
  };
}

// =============================================================================
// Diagnostic Procedural Placeholder Rig (preserved for tests & offline fallback)
// =============================================================================

function part(parent, name, geom, color, pos, scale = [1, 1, 1]) {
  const mat = new T.MeshStandardMaterial({ color });
  mat.name = name;
  const m = new T.Mesh(geom, mat);
  m.position.set(...pos);
  m.scale.set(...scale);
  parent.add(m);
  return m;
}
const sphere = () => new T.SphereGeometry(1, 20, 14);
function ell(parent, name, color, pos, scale) {
  return part(parent, name, sphere(), color, pos, scale);
}
function bone(parent, name, x, y, z) {
  const b = new T.Bone();
  b.name = name;
  b.position.set(x, y, z);
  parent.add(b);
  return b;
}
function tube(parent, name, color, pos, top, bottom, h) {
  return part(parent, name, new T.CylinderGeometry(top, bottom, h, 24, 3), color, pos);
}
function shape(m, names, fn) {
  const p = m.geometry.attributes.position;
  m.geometry.morphTargetsRelative = true;
  m.geometry.morphAttributes.position = names.map((n) => {
    const a = new Float32Array(p.count * 3);
    for (let i = 0; i < p.count; i++) {
      const d = fn(n, p.getX(i), p.getY(i), p.getZ(i));
      a.set(d, i * 3);
    }
    const attr = new T.BufferAttribute(a, 3);
    attr.name = n;
    return attr;
  });
  m.updateMorphTargets();
  return m;
}
function torsoMorph(m) {
  return shape(m, bodyMorphs, (n, x, y, z) => [
    x * { belly: 0.13, shoulderWidth: 0.14, chestBuild: 0.12, hipWidth: 0.12 }[n],
    0,
    z * { belly: 0.42, shoulderWidth: 0.03, chestBuild: 0.23, hipWidth: 0.12 }[n],
  ]);
}

export function createPlaceholder(s) {
  const root = new T.Group(),
    base = new T.Group(),
    clothes = new T.Group();
  root.add(base, clothes);
  const c = s.colors,
    child = s.archetype.startsWith('child'),
    female = s.archetype.endsWith('female') || s.archetype.endsWith('girl'),
    elder = s.archetype.startsWith('elder');
  const H = bone(base, 'Hips', 0, 0.91, 0),
    S = bone(H, 'Spine', 0, 0.13, 0),
    C = bone(S, 'Chest', 0, 0.25, 0),
    N = bone(C, 'Neck', 0, 0.23, 0),
    head = bone(N, 'Head', 0, 0.12, 0);
  const skin = 'skin',
    covered = new Set();
  for (const [k, v] of Object.entries(s.wardrobe))
    if (v !== 'none' && coverage[k] && !(k === 'robe' && v === 'mantle'))
      for (const z of coverage[k]) covered.add(z);
  const chest = female ? 0.22 : 0.24;
  torsoMorph(ell(S, 'zone_torso', c.skin, [0, 0.13, 0], [chest, 0.29, 0.14]));
  ell(N, skin, c.skin, [0, -0.035, 0], [0.085, 0.14, 0.08]);
  const face = shape(ell(head, skin, c.skin, [0, 0.13, 0], [0.165, 0.205, 0.145]), ['jawWidth', 'age'], (n, x, y, z) => [
    n === 'jawWidth' ? x * 0.2 * Math.max(0, -y) : x * 0.05,
    0,
    n === 'age' ? z * 0.06 : 0,
  ]);
  ell(head, skin, c.skin, [0, 0.12, 0.145], [0.041, 0.045, 0.046]);
  for (const d of [-1, 1]) ell(head, skin, c.skin, [d * 0.16, 0.13, 0], [0.033, 0.057, 0.036]);
  const eyes = [];
  for (const d of [-1, 1]) {
    const e = new T.Group();
    e.position.set(d * 0.063, 0.17, 0.125);
    head.add(e);
    ell(e, 'sclera', '#fff8eb', [0, 0, 0.005], [0.045, 0.026, 0.021]);
    ell(e, 'eyes', c.eyes, [0, 0, 0.023], [0.016, 0.019, 0.008]);
    eyes.push(e);
    ell(head, 'hair', c.hair, [d * 0.064, 0.216, 0.13], [0.047, 0.009, 0.012]);
  }
  const mouth = shape(
    ell(head, 'mouth', '#713e36', [0, 0.055, 0.133], [0.047, 0.012, 0.013]),
    ['happy', 'sad', 'angry', 'surprised', 'aa', 'ee', 'ih', 'oh', 'ou'],
    (n, x, y, z) => [
      x * (['ee', 'happy'].includes(n) ? 0.35 : ['oh', 'ou'].includes(n) ? -0.35 : 0),
      y * (['aa', 'surprised', 'oh'].includes(n) ? 2.6 : 0.3),
      0,
    ]
  );
  mouth.userData.face = true;
  for (const [side, d] of [
    ['Left', 1],
    ['Right', -1],
  ]) {
    const sh = bone(C, side + 'Shoulder', d * chest, 0.1, 0),
      u = bone(sh, side + 'UpperArm', d * 0.035, 0, 0),
      l = bone(u, side + 'LowerArm', 0, -0.29, 0),
      hand = bone(l, side + 'Hand', 0, -0.25, 0);
    ell(u, 'zone_upperArms', c.skin, [0, -0.135, 0], [0.077, 0.17, 0.075]);
    ell(l, skin, c.skin, [0, -0.12, 0], [0.06, 0.15, 0.06]);
    ell(hand, skin, c.skin, [0, -0.055, 0], [0.065, 0.09, 0.044]);
    const leg = bone(H, side + 'UpperLeg', d * 0.105, -0.035, 0),
      shin = bone(leg, side + 'LowerLeg', 0, -0.39, 0),
      foot = bone(shin, side + 'Foot', 0, -0.39, 0);
    ell(leg, 'zone_thighs', c.skin, [0, -0.19, 0], [0.1, 0.22, 0.095]);
    ell(shin, 'zone_shins', c.skin, [0, -0.19, 0], [0.078, 0.22, 0.076]);
    ell(foot, 'zone_feet', c.skin, [0, -0.035, 0.045], [0.085, 0.064, 0.14]);
    if (s.wardrobe.bottom !== 'none' || s.wardrobe.robe === 'robe') {
      torsoMorph(ell(leg, 'bottom', c.bottom, [0, -0.19, 0], [0.112, 0.23, 0.108]));
      torsoMorph(ell(shin, 'bottom', c.bottom, [0, -0.19, 0], [0.089, 0.23, 0.087]));
    }
    if (s.wardrobe.footwear !== 'none') ell(foot, 'footwear', c.footwear, [0, -0.046, 0.045], [0.09, 0.05, 0.145]);
    if (s.wardrobe.top !== 'none' || s.wardrobe.robe === 'robe') {
      torsoMorph(ell(u, 'top', c.top, [0, -0.072, 0], [0.09, 0.116, 0.09]));
    }
  }
  if (s.wardrobe.top !== 'none' || s.wardrobe.robe === 'robe') {
    const r = s.wardrobe.robe === 'robe';
    torsoMorph(tube(S, r ? 'robe' : 'top', r ? c.robe : c.top, [0, 0.085, 0], 0.245, 0.265, 0.61));
    torsoMorph(tube(H, 'belt', c.belt, [0, 0.025, 0], 0.252, 0.252, 0.065));
  }
  if (s.wardrobe.robe === 'robe') torsoMorph(tube(H, 'robe', c.robe, [0, -0.34, 0], 0.25, 0.36, 0.72));
  if (s.hair !== 'none') {
    ell(head, 'hair', c.hair, [0, 0.244, -0.035], [0.174, 0.132, 0.145]);
    if (s.hair === 'updo') ell(head, 'hair', c.hair, [0, 0.34, -0.075], [0.11, 0.1, 0.1]);
    if (['long', 'braids'].includes(s.hair)) {
      for (const d of [-1, 1]) {
        for (let i = 0; i < 3; i++) {
          const b = bone(head, 'sb_hair_' + d + '_' + i, d * (0.13 + i * 0.009), 0.19 - i * 0.018, -0.072 - i * 0.023);
          const tail = bone(b, 'sb_hair_tail_' + d + '_' + i, 0, -0.19, -0.02);
          ell(b, 'hair', c.hair, [0, -0.095, -0.01], [0.052, 0.12, 0.054]);
          ell(tail, 'hair', c.hair, [0, -0.105, -0.012], [0.043, 0.13, 0.043]);
        }
      }
    }
  }
  if (s.beard !== 'none') {
    ell(head, 'beard', c.beard, [0, 0.011, 0.095], [0.112, 0.082, 0.067]);
    if (s.beard === 'full') {
      const b = bone(head, 'sb_beard_main', 0, -0.025, 0.105);
      ell(b, 'beard', c.beard, [0, -0.058, 0], [0.083, 0.1, 0.045]);
    }
  }
  if (s.wardrobe.robe === 'mantle' || s.wardrobe.robe === 'robe') {
    for (const d of [-1, 1]) {
      const b = bone(C, 'sb_cloth_mantle_' + d, d * 0.18, 0.12, -0.13);
      const end = bone(b, 'sb_cloth_hem_' + d, 0, -0.32, 0);
      ell(b, 'robe', c.robe, [0, -0.16, -0.025], [0.16, 0.24, 0.035]);
      ell(end, 'robe', c.robe, [0, -0.15, 0], [0.16, 0.2, 0.035]);
    }
  }
  if (s.wardrobe.hat === 'headband') ell(head, 'belt', c.belt, [0, 0.235, 0], [0.177, 0.027, 0.15]);
  if (s.wardrobe.hat === 'veil') ell(head, 'robe', c.robe, [0, 0.21, -0.09], [0.19, 0.19, 0.09]);
  if (s.wardrobe.robe === 'mantle') {
    for (const z of coverage.robe) covered.delete(z);
    if (s.wardrobe.top !== 'none') for (const z of coverage.top) covered.add(z);
    if (s.wardrobe.bottom !== 'none') for (const z of coverage.bottom) covered.add(z);
  }
  cullZones(base, covered);
  const skeleton = skinDiagnosticParts(root, base);
  root.scale.setScalar(child ? 0.68 : elder ? 0.94 : 1);
  root.scale.multiplyScalar(s.body.heightScale);
  if (child) head.scale.setScalar(1.18);
  const bones = boneMap(root);
  syncMorphs(root, s.body);
  return { root, base, bones, eyes, mouth, face, skeleton, vrm: null, clips: [], placeholder: true };
}

export function skinDiagnosticParts(root, base) {
  root.updateMatrixWorld(true);
  const bones = [];
  base.traverse((o) => {
    if (o.isBone) bones.push(o);
  });
  const skeleton = new T.Skeleton(bones);
  const candidates = meshes(base).filter(
    (m) => /^(zone_|top$|bottom$|robe$|belt$|footwear$)/.test(m.material.name) && m.parent.isBone
  );
  for (const m of candidates) {
    const parent = m.parent,
      index = bones.indexOf(parent);
    const matrix = m.matrixWorld.clone(),
      g = m.geometry.clone(),
      linear = new T.Matrix3().setFromMatrix4(matrix);
    g.applyMatrix4(matrix);
    for (const attr of g.morphAttributes.position ?? []) {
      const v = new T.Vector3();
      for (let i = 0; i < attr.count; i++) {
        v.fromBufferAttribute(attr, i).applyMatrix3(linear);
        attr.setXYZ(i, v.x, v.y, v.z);
      }
      attr.needsUpdate = true;
    }
    const count = g.attributes.position.count,
      ids = new Uint16Array(count * 4),
      weights = new Float32Array(count * 4);
    for (let i = 0; i < count; i++) {
      ids[i * 4] = index;
      weights[i * 4] = 1;
    }
    g.setAttribute('skinIndex', new T.Uint16BufferAttribute(ids, 4));
    g.setAttribute('skinWeight', new T.Float32BufferAttribute(weights, 4));
    const sk = new T.SkinnedMesh(g, m.material);
    sk.name = m.name;
    sk.visible = m.visible;
    sk.frustumCulled = false;
    base.add(sk);
    sk.bind(skeleton, new T.Matrix4());
    if (m.morphTargetInfluences) sk.morphTargetInfluences = [...m.morphTargetInfluences];
    m.removeFromParent();
    m.geometry.dispose();
  }
  return skeleton;
}
