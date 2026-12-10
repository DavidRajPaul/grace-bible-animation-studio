import * as T from 'three';
import { expressions } from './character-schema.mjs';

const _deltaQ = new T.Quaternion();
const _euler = new T.Euler();

/**
 * Build rest-pose-relative quaternion tracks so the same canonical clips
 * animate both procedural placeholder rigs and Blender-exported GLB rigs cleanly.
 */
export function proceduralClips(bones) {
  const rest = {};
  for (const [name, b] of Object.entries(bones)) {
    if (b) rest[name] = b.quaternion.clone();
  }

  const qRel = (boneName, x, y, z) => {
    _euler.set(x, y, z, 'XYZ');
    _deltaQ.setFromEuler(_euler);
    const base = rest[boneName] ?? new T.Quaternion();
    return base.clone().multiply(_deltaQ).toArray();
  };

  const make = (name, duration, poses) =>
    new T.AnimationClip(
      name,
      duration,
      Object.entries(poses)
        .filter(([n]) => bones[n])
        .map(([n, values]) =>
          new T.QuaternionKeyframeTrack(
            bones[n].uuid + '.quaternion',
            values.map((_, i) => (duration * i) / (values.length - 1)),
            values.flatMap((v) => qRel(n, ...v))
          )
        )
    );

  const z = [0, 0, 0];
  const swing = (a) => [z, [a, 0, 0], z, [-a, 0, 0], z];
  const gait = (n, t, a) =>
    make(n, t, {
      Spine: [z, [0.03, 0.06, 0.02], z, [0.03, -0.06, -0.02], z],
      Chest: [z, [0.02, -0.08, 0], z, [0.02, 0.08, 0], z],
      LeftUpperLeg: swing(a),
      RightUpperLeg: swing(-a),
      LeftUpperArm: swing(-a * 0.65),
      RightUpperArm: swing(a * 0.65),
      LeftLowerArm: [[0.15, 0, 0], [0.35, 0, 0], [0.15, 0, 0], [0.08, 0, 0], [0.15, 0, 0]],
      RightLowerArm: [[0.15, 0, 0], [0.08, 0, 0], [0.15, 0, 0], [0.35, 0, 0], [0.15, 0, 0]],
      LeftLowerLeg: [z, [0.18, 0, 0], z, [0.58, 0, 0], z],
      RightLowerLeg: [z, [0.58, 0, 0], z, [0.18, 0, 0], z],
    });

  return [
    make('idle', 3.2, {
      Spine: [z, [0.02, 0.01, 0], z],
      Chest: [z, [0.025, 0, 0.012], z],
      Head: [z, [0.015, 0.03, 0], z, [0.01, -0.02, 0], z],
      LeftUpperArm: [z, [0.02, 0, 0.03], z],
      RightUpperArm: [z, [0.02, 0, -0.03], z],
    }),
    gait('walk', 1.15, 0.42),
    gait('run', 0.65, 0.78),
    make('wave', 2.0, {
      Chest: [z, [0.02, -0.08, 0.03], [0.02, -0.08, 0.03], z],
      Head: [z, [-0.02, 0.06, -0.04], [-0.02, 0.06, 0.04], z],
      RightUpperArm: [z, [-0.35, 0, -1.85], [-0.35, 0, -1.85], z],
      RightLowerArm: [z, [0.1, 0, -0.95], [0.1, 0, -0.35], [0.1, 0, -0.95], z],
    }),
    make('sit', 2.0, {
      Spine: [[0.06, 0, 0], [0.08, 0, 0]],
      LeftUpperLeg: [[-1.35, 0, 0], [-1.35, 0, 0]],
      RightUpperLeg: [[-1.35, 0, 0], [-1.35, 0, 0]],
      LeftLowerLeg: [[1.35, 0, 0], [1.35, 0, 0]],
      RightLowerLeg: [[1.35, 0, 0], [1.35, 0, 0]],
    }),
    make('kneel', 2.0, {
      Spine: [[0.08, 0, 0], [0.10, 0, 0]],
      LeftUpperLeg: [[-0.85, 0, 0], [-0.85, 0, 0]],
      RightUpperLeg: [[-0.85, 0, 0], [-0.85, 0, 0]],
      LeftLowerLeg: [[1.85, 0, 0], [1.85, 0, 0]],
      RightLowerLeg: [[1.85, 0, 0], [1.85, 0, 0]],
    }),
    make('talk_gesture', 2.4, {
      Chest: [z, [0.03, 0.05, 0], [0.02, -0.05, 0], z],
      Head: [z, [0.04, -0.07, 0.03], [-0.02, 0.08, -0.03], z],
      LeftUpperArm: [z, [-0.45, 0.12, 0.32], [-0.30, 0.06, 0.18], z],
      LeftLowerArm: [z, [-0.55, 0, 0.18], [-0.35, 0, 0.12], z],
      RightUpperArm: [z, [-0.32, -0.10, -0.25], [-0.52, -0.14, -0.38], z],
      RightLowerArm: [z, [-0.40, 0, -0.14], [-0.62, 0, -0.22], z],
    }),
    make('bless', 2.6, {
      Chest: [z, [-0.04, 0, 0], [-0.04, 0, 0], z],
      Head: [z, [-0.04, 0.03, 0], [-0.04, -0.03, 0], z],
      RightUpperArm: [z, [-1.15, -0.12, -0.32], [-1.15, -0.12, -0.32], z],
      RightLowerArm: [z, [-0.42, 0, -0.12], [-0.35, 0, -0.08], z],
      LeftUpperArm: [z, [-0.25, 0.08, 0.15], [-0.25, 0.08, 0.15], z],
    }),
  ];
}

export function retargetCanonical(clip, bones) {
  const tracks = clip.tracks
    .map((t) => {
      const dot = t.name.lastIndexOf('.');
      const name = t.name.slice(0, dot);
      const property = t.name.slice(dot + 1);
      const b = bones[name];
      if (!b || property !== 'quaternion') return null;
      const copy = t.clone();
      copy.name = b.uuid + '.quaternion';
      return copy;
    })
    .filter(Boolean);
  if (!tracks.length) throw Error('No canonical quaternion tracks: ' + clip.name);
  return new T.AnimationClip(clip.name, clip.duration, tracks);
}

const vrmExpression = {
  happy: 'happy',
  sad: 'sad',
  angry: 'angry',
  surprised: 'surprised',
  aa: 'aa',
  ee: 'ee',
  ih: 'ih',
  oh: 'oh',
  ou: 'ou',
};

const TALK_VISEMES = ['aa', 'ee', 'oh', 'ih', 'ou'];

export class AnimationController {
  constructor(character) {
    this.c = character;
    this.mixer = new T.AnimationMixer(character.root);
    const useProcedural = character.placeholder || character.builtIn;
    this.library = new Map((useProcedural ? proceduralClips(character.bones) : []).map((x) => [x.name, x]));
    for (const c of character.clips ?? []) {
      try {
        this.library.set(c.name, retargetCanonical(c, character.bones));
      } catch {}
    }
    this.current = null;
    this.currentName = 'idle';
    this.elapsed = 0;
    this.nextBlink = 2.2;
    this.expression = 'neutral';
  }

  add(clip) {
    const c = retargetCanonical(clip, this.c.bones);
    this.library.set(c.name, c);
  }

  play(name) {
    const clip = this.library.get(name);
    if (!clip) return false;
    const next = this.mixer.clipAction(clip);
    this.currentName = name;
    if (next === this.current) return true;
    next.reset().fadeIn(0.25).play();
    this.current?.fadeOut(0.25);
    this.current = next;
    return true;
  }

  setExpression(name) {
    this.expression = name;
  }

  lookAt(target) {
    this.target = target;
  }

  update(dt) {
    this.mixer.update(dt);
    this.elapsed += dt;
    if (this.elapsed > this.nextBlink + 0.16) {
      this.nextBlink = this.elapsed + 2.2 + Math.random() * 3.5;
    }
    const blink = Math.max(0, 1 - Math.abs(this.elapsed - this.nextBlink - 0.08) / 0.08);

    // Automatic rhythmic lip-sync when playing talk_gesture in neutral expression
    let activeExpr = this.expression;
    let exprWeight = 1.0;
    if (this.currentName === 'talk_gesture' && this.expression === 'neutral') {
      const beat = this.elapsed * 5.2;
      activeExpr = TALK_VISEMES[Math.floor(beat) % TALK_VISEMES.length];
      exprWeight = 0.45 + 0.45 * Math.sin(beat * Math.PI);
    }

    const e = this.c.vrm?.expressionManager;
    if (e) {
      for (const n of Object.values(vrmExpression)) {
        e.setValue(n, vrmExpression[activeExpr] === n ? exprWeight : 0);
      }
      e.setValue('blink', blink);
      if (this.target && this.c.vrm.lookAt) this.c.vrm.lookAt.target = this.target;
    } else {
      for (const o of this.c.eyes ?? []) o.scale.y = 1 - 0.95 * blink;
      this.c.root.traverse((m) => {
        if (!m.isMesh || m.userData.ink || !m.morphTargetDictionary) return;
        for (const n of expressions) {
          const i = m.morphTargetDictionary[n];
          if (i !== undefined) {
            m.morphTargetInfluences[i] = n === activeExpr ? exprWeight : 0;
          }
        }
        const bi = m.morphTargetDictionary.blink;
        if (bi !== undefined) m.morphTargetInfluences[bi] = blink;
      });

      const h = this.c.bones.Head;
      if (h && this.target) {
        const p = h.parent.worldToLocal(this.target.getWorldPosition(new T.Vector3()));
        p.sub(h.position);
        h.rotation.y = T.MathUtils.clamp(Math.atan2(p.x, p.z), -0.55, 0.55);
        h.rotation.x = T.MathUtils.clamp(-Math.atan2(p.y, Math.hypot(p.x, p.z)), -0.3, 0.3);
      }
    }
  }

  dispose() {
    this.mixer.stopAllAction();
    this.mixer.uncacheRoot(this.c.root);
  }
}
