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


RESIDUAL_TOLERANCE = 0.15   # default: a reference may disagree with the fit by at most 15% of its assumed height


def _finite(v) -> bool:
    return number(v) and math.isfinite(float(v))


def _record(r, w: str, env: dict, role: str) -> dict:
    """Validate one reference or check record. Known kinds take their profile default; anything else is
    ``"kind": "custom"`` (or no kind) with an explicit ``height_m`` for a reference, or an explicit
    ``"kind": "custom"`` for an unprofiled check (reported without a range, never silently)."""
    require(isinstance(r, dict), f"{w} must be an object")
    kind = r.get("kind", "custom")
    require(isinstance(kind, str) and (kind in env or kind == "custom"),
            f"{w}: kind {kind!r} is not a world_scale environment class; use \"custom\" for an unprofiled item")
    if "height_m" in r or (role == "reference" and kind == "custom"):
        require(_pos(r.get("height_m")), f"{w}: height_m must be a finite positive number of metres")
    if role == "check" and kind == "custom":
        require("kind" in r, f"{w}: an unprofiled check must say \"kind\": \"custom\"")
    b = r.get("base")
    require(isinstance(b, list) and len(b) == 2 and all(_finite(v) for v in b), f"{w}: base must be [x, y] finite numbers")
    require(_pos(r.get("height_px")), f"{w}: height_px must be a finite positive number")
    require(r.get("name") is None or isinstance(r["name"], str), f"{w}: name must be a string")
    return r


class GroundScale:
    """px_per_m(y) = k * (y - horizon_y) on a calibrated painted plate (plate pixels).

    Every measurement is conditional on the references' assumed heights (profile defaults or explicit
    ``height_m``): ``report()`` lists them under ``anchors``. References that contradict each other by more than
    ``residual_tolerance`` (default 15% of the assumed height) are refused rather than averaged away."""

    def __init__(self, spec: dict, profile: dict, where: str = "location.scale"):
        require(isinstance(spec, dict), f"{where} must be an object")
        refs = spec.get("references", [])
        require(isinstance(refs, list) and refs, f"{where}: at least one reference object of known kind is required")
        checks = spec.get("checks", [])
        require(isinstance(checks, list), f"{where}: checks must be a list")
        tol = spec.get("residual_tolerance", RESIDUAL_TOLERANCE)
        require(_pos(tol) and float(tol) <= 0.5, f"{where}: residual_tolerance must be in (0, 0.5]")
        self.tolerance = float(tol)
        self.profile = profile
        env = profile["environment"]
        pts = []
        self.refs = []
        for i, r in enumerate(refs):
            w = f"{where}.references[{i}]"
            _record(r, w, env, "reference")
            kind = r.get("kind", "custom")
            h = float(r["height_m"]) if "height_m" in r else float(env[kind]["default"])
            pts.append((float(r["base"][1]), float(r["height_px"]) / h))
            self.refs.append(dict(r, assumed_m=h))
        self.checks = [_record(c, f"{where}.checks[{i}]", env, "check") for i, c in enumerate(checks)]
        if "horizon_y" in spec:
            require(_finite(spec["horizon_y"]), f"{where}: horizon_y must be a finite number")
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
            require(math.isfinite(self.k) and self.k > 0, f"{where}: references imply a camera looking up; check their sizes")
            self.horizon = my - mp / self.k
        require(math.isfinite(self.k) and self.k > 0 and math.isfinite(self.horizon), f"{where}: calibration failed (k={self.k}, horizon={self.horizon})")
        for role, lst in (("references", self.refs), ("checks", self.checks)):
            for i, r in enumerate(lst):
                require(float(r["base"][1]) - self.horizon > 1,
                        f"{where}.{role}[{i}] ({r.get('name', r.get('kind'))}): ground point y={r['base'][1]} is at or above "
                        f"the horizon ({self.horizon:.1f})")
        for r in self.refs:   # contradictory anchors: each must agree with the shared fit
            r["fitted_m"] = self.metres(r["base"][1], r["height_px"])
            r["residual"] = r["fitted_m"] / r["assumed_m"] - 1
            require(abs(r["residual"]) <= self.tolerance,
                    f"{where}: reference {r.get('name', r.get('kind'))!r} measures {r['fitted_m']:.2f} m against its assumed "
                    f"{r['assumed_m']:.2f} m ({r['residual']:+.0%}); the references contradict each other beyond the "
                    f"{self.tolerance:.0%} residual tolerance. Check their sizes and bases, or drop one")

    def px_per_m(self, y: float) -> float:
        require(_finite(y), f"ground point y={y!r} must be a finite number")
        d = y - self.horizon
        require(d > 1, f"ground point y={y:.1f} is at or above the calibrated horizon ({self.horizon:.1f})")
        return self.k * d

    def metres(self, base_y: float, height_px: float) -> float:
        return float(height_px) / self.px_per_m(base_y)

    def report(self) -> dict:
        """Every reference and checked plate element in metres, with out-of-range warnings. The numbers hold only
        if the anchors' assumed heights are right; ``anchors`` states them so QC never reads as absolute truth."""
        env = self.profile["environment"]
        items, warnings = [], []
        for src, lst in (("reference", self.refs), ("check", self.checks)):
            for r in lst:
                m = self.metres(r["base"][1], r["height_px"])
                kind = r.get("kind", "custom")
                rng = env.get(kind, {}).get("range")
                ok = rng is None or rng[0] <= m <= rng[1]
                item = {"name": r.get("name", kind), "kind": kind, "role": src, "metres": round(m, 2),
                        "range": rng, "ok": ok, "note": r.get("note")}
                if rng is None:
                    item["unprofiled"] = True
                if src == "reference":
                    item["assumed_m"] = round(r["assumed_m"], 3)
                    item["residual"] = round(r["residual"], 3)
                items.append(item)
                if not ok:
                    warnings.append(f"{r.get('name', kind)} measures {m:.2f} m, outside the {kind} range {rng[0]}-{rng[1]} m"
                                    + (f" ({r['note']})" if r.get("note") else ""))
        anchors = [f"{r.get('name', r.get('kind', 'custom'))} = {r['assumed_m']:g} m"
                   + (" (explicit)" if "height_m" in r else f" ({r['kind']} default)") for r in self.refs]
        return {"horizon_y": round(self.horizon, 2), "k": round(self.k, 5), "items": items, "warnings": warnings,
                "anchors": anchors, "residual_tolerance": self.tolerance,
                "conditional": "All metres assume the anchors' heights above; with different anchor heights every "
                               "measurement changes with them."}
