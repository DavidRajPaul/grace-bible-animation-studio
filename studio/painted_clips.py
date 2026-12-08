"""Reusable acting clips for painted rigs, retargeted through a shared skeleton contract.

A *skeleton contract* (``library/skeletons/<id>.json``) names the bones a painted rig may
provide and groups them into capabilities (``torso``, ``head``, ``arm_r``, ``arm_l``, ``legs``).
Bone names and the sign convention are shared: ``_r`` is the arm on the screen-right side of the
drawing, and a positive ``rot`` turns a bone clockwise on screen.

A *clip* (``library/painted_clips/<id>.json``) is a short additive performance written in
contract bone names, relative to whatever rest pose the drawing has:

```json
{"id": "offer_open_palm_r", "needs": ["arm_r"], "duration": 1.6,
 "channels": {"shoulder_r.rot": [[0, 0], [0.35, 4, "in"], [0.7, -18, "overshoot"], [1.6, 0]]},
 "hand.r": [[0, "relaxed"], [0.55, "open"], [1.4, "relaxed"]],
 "face": {"face.raise": [[0, 0], [0.6, 0.4], [1.6, 0]]}}
```

A scene uses it with ``"clips": [{"clip": "offer_open_palm_r", "at": 3.2, "gain": 1.0}]`` in an
actor's acting block. Retargeting is deliberately simple and checked:

* the rig must declare the same ``skeleton`` and provide every bone of every capability the clip
  ``needs``; otherwise loading fails with a clear refusal (no fake walk on a rig without legs);
* each rig may scale a channel (``retarget.gain``) because limb lengths and rest angles differ;
* each rig clamps channels to its calibrated range (``retarget.limits``), so a clip can never bend
  a painted sleeve further than the drawing was checked for.

Hand-pose keys are merged into the actor's ``hand.<side>`` tracks (and their drawn
substitutions); face keys add to the face channels.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from .motion import ease
from .validation import ManifestError, number, require

CHANNEL_SUFFIXES = ("rot", "x", "y", "sx", "sy")
GAIN_RANGE = (0.0, 4.0)   # per-use and per-rig gains: positive, finite and at most 4x


def _finite(v) -> bool:
    return number(v) and math.isfinite(float(v))


def check_channel_name(ch: str, bones, where: str):
    bone, _, suffix = ch.partition(".")
    require(suffix in CHANNEL_SUFFIXES, f"{where}: channel {ch!r} must be <bone>.{{{','.join(CHANNEL_SUFFIXES)}}}")
    require(bone in bones, f"{where}: channel {ch!r} names unknown bone {bone!r}")


def _check_gain(g, where: str) -> float:
    require(_finite(g) and GAIN_RANGE[0] < float(g) <= GAIN_RANGE[1], f"{where}: gain {g!r} must be a finite number in (0, 4]")
    return float(g)


def check_retarget(m: dict) -> tuple[dict, dict]:
    """Validate a rig's ``retarget`` block: finite gains in (0, 4] and ordered, finite limits on real channels."""
    rt = m.get("retarget", {})
    require(isinstance(rt, dict) and set(rt) <= {"gain", "limits", "note"}, f"{m['id']}: retarget allows only gain, limits and note")
    gains, limits = rt.get("gain", {}), rt.get("limits", {})
    for ch, g in gains.items():
        check_channel_name(ch, m["bones"], f"{m['id']}.retarget.gain")
        _check_gain(g, f"{m['id']}.retarget.gain.{ch}")
    for ch, lim in limits.items():
        check_channel_name(ch, m["bones"], f"{m['id']}.retarget.limits")
        require(isinstance(lim, list) and len(lim) == 2 and all(_finite(v) for v in lim) and lim[0] <= lim[1],
                f"{m['id']}.retarget.limits.{ch}: needs finite [low, high] with low <= high")
    return gains, {ch: (float(a), float(b)) for ch, (a, b) in limits.items()}


def clamp_to_limits(ch: dict, limits: dict) -> tuple[dict, list]:
    """Guard the *final* pose (explicit acting + clips + hand poses + weight) with the rig's calibrated limits.
    Returns the clamped channels and the names that hit a limit (for QC)."""
    hit = []
    for c, (lo, hi) in limits.items():
        if c in ch and not lo <= ch[c] <= hi:
            ch[c] = min(hi, max(lo, ch[c]))
            hit.append(c)
    return ch, hit


FACE_KEYS = {"face.worry": "worry", "face.raise": "raise_", "face.smile": "smile", "face.squint": "squint"}


def _curve(keys: list, t: float) -> float:
    if not keys:
        return 0.0
    if t <= keys[0][0]:
        return float(keys[0][1])
    for a, b in zip(keys, keys[1:]):
        if t <= b[0]:
            e = a[2] if len(a) > 2 else "ease"
            return float(a[1] + (b[1] - a[1]) * ease(e, (t - a[0]) / max(1e-6, b[0] - a[0])))
    return float(keys[-1][1])


def check_curve(keys, where, t1: float | None = None):
    """A numeric animation curve: [[time, value(, ease)], ...] with finite values, strictly increasing times,
    and (when ``t1`` is given) every time inside [0, t1]. Shared by clips and scene plans."""
    require(isinstance(keys, list) and keys, f"{where}: empty curve")
    for k in keys:
        require(isinstance(k, list) and 2 <= len(k) <= 3 and number(k[0]) and number(k[1]) and (len(k) == 2 or isinstance(k[2], str)),
                f"{where}: bad key {k!r}")
        require(t1 is None or -1e-6 <= k[0] <= t1 + 1e-6, f"{where}: key time {k[0]} is outside 0..{t1}")
    require(all(a[0] < b[0] for a, b in zip(keys, keys[1:])), f"{where}: key times must increase")


def check_step_track(keys, where, t1: float | None = None, value_ok=lambda v: isinstance(v, str), what="a name"):
    """A discrete track (hand poses, expressions, look targets): [[time, value], ...] in strictly increasing
    time order, inside [0, t1] when given, each value accepted by ``value_ok``."""
    require(isinstance(keys, list) and keys, f"{where}: empty track")
    last = -math.inf
    for k in keys:
        require(isinstance(k, list) and len(k) == 2 and number(k[0]) and k[0] > last,
                f"{where}: keys must be [time, value] in increasing time order")
        require(t1 is None or -1e-6 <= k[0] <= t1 + 1e-6, f"{where}: key time {k[0]} is outside 0..{t1}")
        require(value_ok(k[1]), f"{where}: value {k[1]!r} must be {what}")
        last = k[0]




def load_json(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise ManifestError(f"{path}: {e}") from e


def load_skeleton(root: Path, sid: str) -> dict:
    sk = load_json(Path(root) / "library" / "skeletons" / f"{sid}.json")
    require(sk.get("id") == sid and isinstance(sk.get("capabilities"), dict), f"skeleton {sid}: invalid contract")
    return sk


def capabilities(rig_manifest: dict, skeleton: dict) -> set[str]:
    bones = set(rig_manifest["bones"])
    return {cap for cap, need in skeleton["capabilities"].items() if set(need) <= bones}


def check_contract(rig_manifest: dict, skeleton: dict):
    """A rig that declares a skeleton must use its parent structure for every contract bone it has."""
    parents = skeleton.get("parents", {})
    for b, spec in rig_manifest["bones"].items():
        if b in parents:
            require(spec.get("parent") == parents[b],
                    f"{rig_manifest['id']}: bone {b} must have parent {parents[b]!r} under {skeleton['id']}")
    core = skeleton.get("required", [])
    missing = [b for b in core if b not in rig_manifest["bones"]]
    require(not missing, f"{rig_manifest['id']}: missing contract bones {missing} for {skeleton['id']}")


def load_clip(root: Path, cid: str) -> dict:
    require(isinstance(cid, str) and cid.replace("_", "").isalnum(), f"invalid clip id {cid!r}")
    c = load_json(Path(root) / "library" / "painted_clips" / f"{cid}.json")
    require(c.get("id") == cid, f"clip {cid}: id mismatch")
    require(number(c.get("duration")) and 0 < c["duration"] <= 30, f"clip {cid}: invalid duration")
    require(isinstance(c.get("needs"), list), f"clip {cid}: needs must list capabilities")
    for ch, keys in c.get("channels", {}).items():
        require(ch.partition(".")[2] in CHANNEL_SUFFIXES, f"clip {cid}: bad channel {ch}")
        check_curve(keys, f"clip {cid}.{ch}", c["duration"])
    opt = c.get("optional", [])
    require(isinstance(opt, list) and set(opt) <= {"hand.r", "hand.l"},
            f"clip {cid}: optional may list only hand.r / hand.l (pose keys a character may lack)")
    for side in ("hand.r", "hand.l"):
        if side in c:
            check_step_track(c[side], f"clip {cid}.{side}", c["duration"], lambda v: isinstance(v, str) and v, "a pose name")
    require(isinstance(c.get("face", {}), dict), f"clip {cid}: face must map channels to curves")
    for ch, keys in c.get("face", {}).items():
        require(ch in FACE_KEYS, f"clip {cid}: unknown face channel {ch}")
        check_curve(keys, f"clip {cid}.{ch}", c["duration"])
    if "face.expression" in c:   # drawn-expression track; null returns to the base face
        check_step_track(c["face.expression"], f"clip {cid}.face.expression", c["duration"],
                         lambda v: v is None or (isinstance(v, str) and bool(v)), "an expression name or null")
    return c


def retarget_clips(uses: list, rig, root: Path, duration: float) -> list[dict]:
    """Resolve an actor's clip uses against its rig. Returns concrete, time-placed instances."""
    m = rig.m
    sid = m.get("skeleton")
    require(sid, f"{rig.id}: clips need a rig that declares a skeleton contract")
    sk = load_skeleton(root, sid)
    check_contract(m, sk)
    caps = capabilities(m, sk)
    gains, limits = check_retarget(m)
    out = []
    require(isinstance(uses, list), f"{rig.id}: clips must be a list")
    for u in uses:
        require(isinstance(u, dict) and number(u.get("at")), f"{rig.id}: clip use needs 'clip' and 'at'")
        c = load_clip(root, u.get("clip"))
        require(c.get("skeleton", sid) == sid, f"clip {c['id']} is written for skeleton {c.get('skeleton')}, not {sid}")
        lacking = [n for n in c["needs"] if n not in caps]
        require(not lacking, f"{rig.id} cannot perform clip {c['id']}: it lacks {lacking} (rig capabilities: {sorted(caps)})")
        speed = float(u.get("speed", 1.0))
        require(0.25 <= speed <= 4, f"clip {c['id']}: speed must be 0.25..4")
        require(set(u) <= {"clip", "at", "gain", "speed"}, f"{rig.id}: clip use {u.get('clip')} has unknown fields {sorted(set(u) - {'clip', 'at', 'gain', 'speed'})}")
        require(_finite(u.get("speed", 1.0)), f"clip {c['id']}: speed must be finite")
        at, gain = float(u["at"]), _check_gain(u.get("gain", 1.0), f"{rig.id}: clip {c['id']}")
        require(0 <= at and at + c["duration"] / speed <= duration + 1e-6, f"clip {c['id']} at {at}: runs outside the scene")
        chans = {}
        for ch, keys in c.get("channels", {}).items():
            check_channel_name(ch, m["bones"], f"{rig.id}: clip {c['id']}")
            g = gain * float(gains.get(ch, 1.0))
            chans[ch] = ([[k[0] / speed, k[1] * g] + list(k[2:]) for k in keys], limits.get(ch))
        face = {FACE_KEYS[ch]: [[k[0] / speed, k[1] * gain] + list(k[2:]) for k in keys] for ch, keys in c.get("face", {}).items()}
        tracks = {}
        for side in ("r", "l"):
            if f"hand.{side}" in c:
                tracks[f"hand.{side}"] = [[at + k[0] / speed, k[1]] for k in c[f"hand.{side}"]]
        if "face.expression" in c:
            tracks["face.expression"] = [[at + k[0] / speed, k[1]] for k in c["face.expression"]]
        out.append(dict(id=c["id"], optional=set(c.get("optional", [])), at=at, end=at + c["duration"] / speed, channels=chans, face=face, tracks=tracks))
    return out


def clip_channels(instances: list, t: float) -> dict:
    out: dict[str, float] = {}
    lims = {}
    for c in instances:
        if not (c["at"] <= t <= c["end"]):
            continue
        for ch, (keys, lim) in c["channels"].items():
            out[ch] = out.get(ch, 0.0) + _curve(keys, t - c["at"])
            if lim:
                lims[ch] = lim
    for ch, (lo, hi) in lims.items():
        out[ch] = min(hi, max(lo, out[ch]))
    return out


def clip_face(instances: list, t: float) -> dict:
    out: dict[str, float] = {}
    for c in instances:
        if c["at"] <= t <= c["end"]:
            for k, keys in c["face"].items():
                out[k] = out.get(k, 0.0) + _curve(keys, t - c["at"])
    return out


def merged_clip_tracks(instances: list, known_poses=None) -> dict:
    """Step tracks from all clip uses. ``known_poses(side)`` gives the hand poses a character lists. A pose the
    character does not list is refused, unless the clip declares that hand ``optional`` (an embellishment such as
    an open palm that only some drawings have); then those keys are dropped for this character."""
    out: dict[str, list] = {}
    for c in instances:
        for name, keys in c["tracks"].items():
            if name.startswith("hand.") and known_poses is not None:
                known = known_poses(name.split(".", 1)[1])
                unknown = sorted({k[1] for k in keys if k[1] not in known})
                if unknown:
                    require(name in c["optional"],
                            f"clip {c['id']} needs hand pose(s) {unknown} on {name}, which this character does not list; "
                            f"mark {name} optional in the clip or add the pose to the asset manifest")
                    keys = [k for k in keys if k[1] in known]
            out.setdefault(name, []).extend(keys)
    return out


def merge_step_track(existing: list | None, new: list) -> list:
    """Step tracks (hand poses, expressions): a clip's keys take over from the actor's own keys at the same time."""
    keys = {round(float(k[0]), 4): k[1] for k in (existing or [])}
    for k in new:
        keys[round(float(k[0]), 4)] = k[1]
    return [[t, keys[t]] for t in sorted(keys)]
