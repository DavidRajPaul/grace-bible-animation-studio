"""Physical scale for painted scenes (documentation/WORLD_SCALE.md, library/world_scale.json).

Metres are canonical. A painted plate is calibrated once with a *ground-plane projection*: for a
level camera, pixels per metre grow linearly with the distance of a ground point below the horizon,

    px_per_m(y) = k * (y - horizon_y)

so a person standing anywhere on the ground has a screen height fixed by their physical height and
where their feet are. The plate's own reference objects (a tent, a jar, a boulder, a doorway) fit
``k`` (and the horizon, when references at two or more depths are given). The same calibration then
measures everything else painted on the plate: QC lists each reference and checked element in metres
and warns where one falls outside its world-scale range.

Characters keep one physical height (sole to crown, excluding hair volume, hats and props) for the
whole scene: their drawn ``stature_px`` maps to ``height_m``. A height outside the ordinary profile
is allowed only with an explicit ``height_reason`` (a story override), never silently.

This is deliberately small: a 2D projection model, no 3D world, no physics.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from .validation import ManifestError, number, require


def load_profile(root: Path) -> dict:
    p = Path(root) / "library" / "world_scale.json"
    try:
        d = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise ManifestError(f"{p}: {e}") from e
    require(d.get("units") == "metres", f"{p}: units must be metres")
    return d


def _pos(v) -> bool:
    return number(v) and math.isfinite(float(v)) and float(v) > 0


def child_height(profile: dict, age: float, sex: str) -> float:
    """Interpolated reference height for a child (``sex``: boy or girl) at ``age`` years."""
    key = {"male": "boy", "female": "girl"}.get(sex, sex)
    require(key in ("boy", "girl"), f"child sex must be boy/girl, not {sex!r}")
    a = profile["children"]["anchors"]
    require(_pos(age) and a[0]["age"] <= age <= a[-1]["age"], f"child age {age} outside the reference anchors {a[0]['age']}..{a[-1]['age']}")
    for lo, hi in zip(a, a[1:]):
        if lo["age"] <= age <= hi["age"]:
            u = (age - lo["age"]) / (hi["age"] - lo["age"])
            return lo[key] + (hi[key] - lo[key]) * u
    return a[-1][key]


def profile_range(profile: dict, character: dict) -> tuple[float, tuple[float, float]]:
    """Default height and ordinary design range for a character's ``sex``/``age_family``/``age``."""
    sex = character.get("sex")
    fam = character.get("age_family", "adult")
    require(fam in profile["age_families"], f"unknown age_family {fam!r} (allowed: {profile['age_families']})")
    if fam in ("young_adult", "adult", "older_adult"):
        require(sex in profile["adult"], f"adult characters need sex male/female for a height profile, not {sex!r}")
        p = profile["adult"][sex]
        return p["default"], tuple(p["ordinary_range"])
    require(_pos(character.get("age")), f"child characters need an age in years")
    h = child_height(profile, float(character["age"]), {"male": "boy", "female": "girl"}.get(sex, sex))
    return h, (h * 0.92, h * 1.08)   # ordinary individual variation around the reference anchor


def check_character(profile: dict, cid: str, character: dict) -> list[str]:
    """Validate a character's physical record. Returns warnings; raises on invalid data."""
    require(_pos(character.get("height_m")), f"{cid}: height_m must be a positive number of metres")
    bt = character.get("body_type")
    require(bt is None or bt in profile["body_types"], f"{cid}: body_type {bt!r} not in {profile['body_types']}")
    default, (lo, hi) = profile_range(profile, character)
    h = float(character["height_m"])
    if not lo <= h <= hi:
        require(isinstance(character.get("height_reason"), str) and character["height_reason"].strip(),
                f"{cid}: height {h:.2f} m is outside the ordinary {lo:.2f}-{hi:.2f} m range; "
                f"give an explicit height_reason (story override) to keep it")
        return [f"{cid}: story height override {h:.2f} m ({character['height_reason']})"]
    return []


class GroundScale:
    """px_per_m(y) = k * (y - horizon_y) on a calibrated painted plate (plate pixels)."""

    def __init__(self, spec: dict, profile: dict, where: str = "location.scale"):
        require(isinstance(spec, dict), f"{where} must be an object")
        refs = spec.get("references", [])
        require(isinstance(refs, list) and refs, f"{where}: at least one reference object of known kind is required")
        self.profile = profile
        env = profile["environment"]
        pts = []
        self.refs = []
        for i, r in enumerate(refs):
            w = f"{where}.references[{i}]"
            require(isinstance(r, dict) and r.get("kind") in env or _pos(r.get("height_m")),
                    f"{w}: kind must be a world_scale environment class or give height_m")
            require(isinstance(r.get("base"), list) and len(r["base"]) == 2 and all(number(v) for v in r["base"]), f"{w}: base [x, y] required")
            require(_pos(r.get("height_px")), f"{w}: height_px must be positive")
            h = float(r.get("height_m", env.get(r.get("kind"), {}).get("default", 0)))
            require(h > 0, f"{w}: no physical height")
            pts.append((float(r["base"][1]), float(r["height_px"]) / h))
            self.refs.append(dict(r, assumed_m=h))
        if "horizon_y" in spec:
            require(number(spec["horizon_y"]), f"{where}: horizon_y must be a number")
            self.horizon = float(spec["horizon_y"])
            num = sum(p * (y - self.horizon) for y, p in pts)
            den = sum((y - self.horizon) ** 2 for y, _ in pts)
            require(den > 0, f"{where}: references must stand below the horizon")
            self.k = num / den
        else:
            ys = {round(y) for y, _ in pts}
            require(len(ys) >= 2, f"{where}: give horizon_y, or references at two or more depths")
            n = len(pts)
            my, mp = sum(y for y, _ in pts) / n, sum(p for _, p in pts) / n
            sxx = sum((y - my) ** 2 for y, _ in pts)
            self.k = sum((y - my) * (p - mp) for y, p in pts) / sxx
            require(self.k > 0, f"{where}: references imply a camera looking up; check their sizes")
            self.horizon = my - mp / self.k
        require(self.k > 0 and math.isfinite(self.k), f"{where}: calibration failed (k={self.k})")
        self.checks = spec.get("checks", [])

    def px_per_m(self, y: float) -> float:
        d = y - self.horizon
        require(d > 1, f"ground point y={y:.1f} is at or above the calibrated horizon ({self.horizon:.1f})")
        return self.k * d

    def metres(self, base_y: float, height_px: float) -> float:
        return float(height_px) / self.px_per_m(base_y)

    def report(self) -> dict:
        """Every reference and checked plate element in metres, with out-of-range warnings."""
        env = self.profile["environment"]
        items, warnings = [], []
        for src, lst in (("reference", self.refs), ("check", self.checks)):
            for r in lst:
                m = self.metres(r["base"][1], r["height_px"])
                kind = r.get("kind")
                rng = env.get(kind, {}).get("range")
                ok = rng is None or rng[0] <= m <= rng[1]
                items.append({"name": r.get("name", kind), "kind": kind, "role": src, "metres": round(m, 2),
                              "range": rng, "ok": ok, "note": r.get("note")})
                if not ok:
                    warnings.append(f"{r.get('name', kind)} measures {m:.2f} m, outside the {kind} range {rng[0]}-{rng[1]} m"
                                    + (f" ({r['note']})" if r.get("note") else ""))
        return {"horizon_y": round(self.horizon, 2), "k": round(self.k, 5), "items": items, "warnings": warnings}
