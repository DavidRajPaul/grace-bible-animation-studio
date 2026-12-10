import * as T from 'three';

const gradient = new T.DataTexture(
  new Uint8Array([148, 148, 148, 255, 255, 255, 255, 255]),
  2,
  1,
  T.RGBAFormat
);
gradient.minFilter = gradient.magFilter = T.NearestFilter;
gradient.generateMipmaps = false;
gradient.needsUpdate = true;

export const inkColor = '#2b1e18';

const NO_OUTLINE_PARTS = /(sclera|iris|pupil|highlight|mouth_inner|eyelids_skin|eyebrows_hair)/i;

export function toon(color, source = {}) {
  return new T.MeshToonMaterial({
    color,
    map: source.map ?? null,
    gradientMap: gradient,
    alphaMap: source.alphaMap ?? null,
    alphaTest: source.alphaTest ?? 0,
    transparent: source.transparent ?? false,
    opacity: source.opacity ?? 1,
    side: source.side ?? T.FrontSide,
  });
}

export function slotOf(material, mesh) {
  const n = (material?.name || mesh.name || '').toLowerCase();
  if (/^(sclera|pupil|mouth|highlight)/.test(n)) return null;
  return (
    ['skin', 'hair', 'beard', 'eyes', 'top', 'bottom', 'belt', 'robe', 'footwear'].find(
      (s) => n === s || n.startsWith(s + '_') || n.startsWith(s + '.')
    ) || (/^zone_/.test(n) ? 'skin' : null)
  );
}

/**
 * Compute position-welded smooth normals for clean, crack-free inverted-hull ink outlines
 * without altering the mesh's shading normals.
 */
function buildSmoothOutlineGeometry(srcGeom) {
  const g = srcGeom.clone();
  const pos = g.attributes.position;
  const norm = g.attributes.normal;
  if (!pos || !norm) return g;

  const acc = new Map();
  const keyOf = (i) =>
    `${Math.round(pos.getX(i) * 2000)},${Math.round(pos.getY(i) * 2000)},${Math.round(pos.getZ(i) * 2000)}`;

  for (let i = 0; i < pos.count; i++) {
    const k = keyOf(i);
    let v = acc.get(k);
    if (!v) {
      v = [0, 0, 0];
      acc.set(k, v);
    }
    v[0] += norm.getX(i);
    v[1] += norm.getY(i);
    v[2] += norm.getZ(i);
  }

  const out = new Float32Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) {
    const v = acc.get(keyOf(i));
    const len = Math.hypot(v[0], v[1], v[2]) || 1;
    out[i * 3] = v[0] / len;
    out[i * 3 + 1] = v[1] / len;
    out[i * 3 + 2] = v[2] / len;
  }
  g.setAttribute('normal', new T.BufferAttribute(out, 3));
  return g;
}

export function stylize(root, colors, outline = 0.004, { keepMToon = false } = {}) {
  const meshes = [];
  root.traverse((o) => {
    if (o.isMesh && !o.userData.ink) meshes.push(o);
  });

  for (const m of meshes) {
    if (m.userData.stylized) continue;
    m.userData.stylized = true;
    const originals = Array.isArray(m.material) ? m.material : [m.material];
    const mats = originals.map((x) => {
      const s = slotOf(x, m);
      const c = colors[s] ?? x.color ?? '#ffffff';
      const matName = (x?.name || m.name || '').toLowerCase();
      // Keep crisp flat unlit highlights/pupils/sclera clean
      if (matName.includes('pupil') || matName.includes('highlight')) {
        const basic = new T.MeshBasicMaterial({
          color: matName.includes('pupil') ? '#1a110d' : '#fffdf8',
        });
        basic.name = x.name;
        return basic;
      }
      const out = keepMToon && x.isMToonMaterial ? x : toon(c, x);
      out.name = x.name;
      out.userData.slot = s;
      if (s && colors[s]) out.color?.set(colors[s]);
      else if (matName.includes('sclera')) out.color?.set('#fffaf0');
      else if (matName.includes('mouth')) out.color?.set('#6b362e');
      return out;
    });
    m.material = Array.isArray(m.material) ? mats : mats[0];

    if (keepMToon && originals.some((x) => x.isMToonMaterial)) continue;
    if (NO_OUTLINE_PARTS.test(m.name) || originals.some((x) => NO_OUTLINE_PARTS.test(x?.name || ''))) {
      continue;
    }

    const u = { value: outline };
    const ink = new T.MeshToonMaterial({
      color: 0x000000,
      emissive: inkColor,
      emissiveIntensity: 1,
      side: T.BackSide,
      toneMapped: false,
      polygonOffset: true,
      polygonOffsetFactor: 1,
      polygonOffsetUnits: 1,
    });
    ink.onBeforeCompile = (shader) => {
      shader.uniforms.inkWidth = u;
      shader.vertexShader =
        'uniform float inkWidth;\n' +
        shader.vertexShader.replace(
          '#include <project_vertex>',
          'transformed += normalize(objectNormal) * inkWidth;\n#include <project_vertex>'
        );
    };
    ink.customProgramCacheKey = () => 'grace-ink-v2';

    const outlineGeom = buildSmoothOutlineGeometry(m.geometry);
    const hull = m.isSkinnedMesh
      ? new T.SkinnedMesh(outlineGeom, ink)
      : new T.Mesh(outlineGeom, ink);
    hull.userData.ink = true;
    hull.userData.width = u;
    hull.frustumCulled = false;
    if (m.isSkinnedMesh) {
      hull.bind(m.skeleton, m.bindMatrix);
      hull.bindMode = m.bindMode;
    }
    if (m.morphTargetInfluences) {
      hull.morphTargetInfluences = m.morphTargetInfluences;
      hull.morphTargetDictionary = m.morphTargetDictionary;
    }
    m.add(hull);
  }
}

export function tint(root, colors) {
  root.traverse((m) => {
    if (!m.isMesh || m.userData.ink) return;
    for (const mat of Array.isArray(m.material) ? m.material : [m.material]) {
      const s = mat.userData.slot;
      if (s && colors[s]) mat.color?.set(colors[s]);
    }
  });
}

const pos = new T.Vector3();
const scale = new T.Vector3();

export function updateInk(root, camera, width) {
  root.traverse((m) => {
    if (m.userData.ink) {
      m.getWorldPosition(pos);
      m.getWorldScale(scale);
      const maxS = Math.max(0.025, scale.x, scale.y, scale.z);
      m.userData.width.value =
        (width * T.MathUtils.clamp(camera.position.distanceTo(pos) / 3.0, 0.55, 2.0)) / maxS;
      m.visible = width > 0;
    }
  });
}
