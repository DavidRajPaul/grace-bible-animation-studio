import * as T from 'three';

export class WindController {
  constructor(settings = {}) {
    Object.assign(
      this,
      { windStrength: 0.4, windDirectionDeg: 45, gustFrequency: 0.6, turbulence: 0.3 },
      settings
    );
    this.time = 0;
  }

  update(dt) {
    this.time += dt;
  }

  force(phase = 0) {
    if (this.windStrength <= 0) return new T.Vector3(0, 0, 0);
    const a = (this.windDirectionDeg * Math.PI) / 180;
    const t = this.time;
    const g = this.windStrength * (1 + 0.32 * Math.sin(t * this.gustFrequency * 2 * Math.PI + phase * 0.4));
    const turb = this.windStrength * this.turbulence * 0.22;
    return new T.Vector3(
      Math.sin(a) * g + turb * Math.sin(t * 5.0 + phase),
      0.08 * g + turb * 0.25 * Math.sin(t * 3.7 + phase),
      Math.cos(a) * g + turb * Math.cos(t * 4.2 + phase)
    );
  }
}

const _tmpA = new T.Vector3();
const _tmpB = new T.Vector3();
const _tmpAB = new T.Vector3();
const _tmpAP = new T.Vector3();
const _tmpClosest = new T.Vector3();
const _tmpScale = new T.Vector3();

export class SpringChains {
  constructor(root, { exclude = new Set() } = {}) {
    this.root = root;
    this.chains = [];
    this.colliders = [];
    this.capsules = [];
    root.updateMatrixWorld(true);
    root.traverse((b) => {
      if (exclude.has(b) || !b.isBone || !/^sb_(hair|cloth|beard)_/.test(b.name)) return;
      const child = b.children.find((c) => c.isBone);
      const axis = child ? child.position.clone() : new T.Vector3(0, -0.13, 0);
      if (axis.length() < 0.001) return;
      const p = b.localToWorld(axis.clone());
      const isCloth = b.name.startsWith('sb_cloth_');
      this.chains.push({
        b,
        axis,
        rest: b.quaternion.clone(),
        p,
        prev: p.clone(),
        damping: isCloth ? 0.86 : 0.82,
        stiffness: isCloth ? 11 : 15,
        windMul: isCloth ? 11.5 : 8.5,
      });
    });
  }

  addSphere(bone, offset, radius) {
    if (bone) this.colliders.push({ bone, offset: new T.Vector3(...offset), radius });
  }

  addCapsule(boneA, offsetA, boneB, offsetB, radius) {
    if (boneA && boneB) {
      this.capsules.push({
        boneA,
        offsetA: new T.Vector3(...offsetA),
        boneB,
        offsetB: new T.Vector3(...offsetB),
        radius,
      });
    }
  }

  update(dt, wind) {
    if (!dt) return;
    this.root.updateMatrixWorld(true);
    for (const [i, c] of this.chains.entries()) {
      const b = c.b;
      b.quaternion.copy(c.rest);
      b.updateWorldMatrix(true, false);
      const o = b.getWorldPosition(new T.Vector3());
      const target = b.localToWorld(c.axis.clone());
      const len = target.distanceTo(o);
      if (len < 1e-5) continue;

      if (c.p.distanceTo(o) > len * 3) {
        c.p.copy(target);
        c.prev.copy(target);
      }

      const vel = c.p.clone().sub(c.prev).multiplyScalar(c.damping);
      const restore = target.clone().sub(c.p).multiplyScalar(Math.min(0.65, dt * c.stiffness));
      const f = wind.force(i).add(new T.Vector3(0, -0.45, 0));
      const next = c.p.clone().add(vel).add(restore).addScaledVector(f, dt * dt * c.windMul);

      for (let j = 0; j < 3; j++) {
        next.sub(o).normalize().multiplyScalar(len).add(o);

        // Sphere colliders
        for (const col of this.colliders) {
          const center = col.bone.localToWorld(col.offset.clone());
          col.bone.getWorldScale(_tmpScale);
          const r = col.radius * Math.max(_tmpScale.x, _tmpScale.y, _tmpScale.z);
          const d = next.clone().sub(center);
          if (d.length() < r) {
            next.copy(center).add(
              d.lengthSq() > 1e-10 ? d.normalize().multiplyScalar(r) : new T.Vector3(0, 0, r)
            );
          }
        }

        // Capsule colliders (prevents hair & mantle clipping through arms/neck/torso)
        for (const cap of this.capsules) {
          _tmpA.copy(cap.offsetA);
          cap.boneA.localToWorld(_tmpA);
          _tmpB.copy(cap.offsetB);
          cap.boneB.localToWorld(_tmpB);
          _tmpAB.subVectors(_tmpB, _tmpA);
          const abLenSq = _tmpAB.lengthSq();
          let t = 0;
          if (abLenSq > 1e-8) {
            _tmpAP.subVectors(next, _tmpA);
            t = T.MathUtils.clamp(_tmpAP.dot(_tmpAB) / abLenSq, 0, 1);
          }
          _tmpClosest.copy(_tmpA).addScaledVector(_tmpAB, t);
          cap.boneA.getWorldScale(_tmpScale);
          const r = cap.radius * Math.max(_tmpScale.x, _tmpScale.y, _tmpScale.z);
          const d = next.clone().sub(_tmpClosest);
          if (d.length() < r) {
            next.copy(_tmpClosest).add(
              d.lengthSq() > 1e-10 ? d.normalize().multiplyScalar(r) : new T.Vector3(0, 0, r)
            );
          }
        }
      }

      c.prev.copy(c.p);
      c.p.copy(next);
      const local = b.worldToLocal(next.clone()).normalize();
      if (local.lengthSq() > 1e-8) {
        b.quaternion.multiply(new T.Quaternion().setFromUnitVectors(c.axis.clone().normalize(), local));
        b.updateMatrixWorld(true);
      }
    }
  }
}

export function updateVRMWind(vrm, dt, wind) {
  const f = wind.force();
  for (const joint of vrm.springBoneManager?.joints ?? []) {
    const s = joint.settings;
    if (!s) continue;
    if (!joint.userData) joint.userData = {};
    if (!joint.userData.graceGravity) {
      joint.userData.graceGravity = s.gravityDir.clone().multiplyScalar(s.gravityPower);
    }
    const g = joint.userData.graceGravity.clone().addScaledVector(f, 0.12);
    s.gravityPower = g.length();
    if (g.lengthSq() > 0) s.gravityDir.copy(g.normalize());
  }
  vrm.update(dt);
}
