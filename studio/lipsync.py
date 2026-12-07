"""Audio-aligned mouth shapes and speech energy for any number of speakers.

Mouth cues come from Rhubarb Lip Sync run on the exact WAV that is mixed into
the film. Only the actor who owns a line receives its visemes; listeners stay
closed (their acting comes from looks and reactions instead).
"""
from __future__ import annotations

import bisect
from dataclasses import dataclass

import numpy as np

from .validation import require, number

VISEMES = set("ABCDEFGHX")


def validate_cues(cues: list[dict], duration: float, strict: bool = True) -> list[dict]:
    """Check ordering, labels and coverage of Rhubarb mouth cues for one WAV."""
    require(number(duration) and duration > 0, "Invalid audio duration")
    require(isinstance(cues, list) and cues, "Missing mouth cues")
    out, last = [], 0.0
    for c in cues:
        a, b, v = c.get("start"), c.get("end"), c.get("value")
        require(number(a) and number(b) and v in VISEMES, f"Invalid mouth cue {c!r}")
        require(0 <= a <= b <= duration + 0.03, f"Mouth cue outside audio: {c!r}")
        require(a >= last - 1e-6, "Overlapping or unordered mouth cues")
        if strict:
            require(abs(a - last) <= 0.025, f"Gap in aligned mouth cues at {a:.2f}s")
        if b > a:
            out.append({"start": float(a), "end": float(min(b, duration)), "value": v})
        last = b
    require(out, "No usable mouth cues")
    if strict:
        require(abs(last - duration) <= 0.03, "Mouth cues do not cover the audio")
    return out


def energy_envelope(samples: np.ndarray, sr: int, fps: int, floor_db: float = -38.0) -> np.ndarray:
    """Per-frame normalised loudness (0..1) used for speech accents."""
    x = samples.astype(np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    peak = np.max(np.abs(x)) or 1.0
    x = x / peak
    hop = max(1, int(sr / fps))
    n = int(np.ceil(len(x) / hop))
    rms = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(n)])
    db = 20 * np.log10(rms + 1e-12)
    e = np.clip((db - floor_db) / -floor_db, 0, 1)
    # smooth (attack fast, release slow) so accents read as phrasing, not jitter
    out = np.zeros_like(e)
    v = 0.0
    for i, cur in enumerate(e):
        v = v + (cur - v) * (0.6 if cur > v else 0.18)
        out[i] = v
    return out


@dataclass
class Line:
    actor: str | None
    start: float
    duration: float
    cues: list[dict]
    energy: np.ndarray | None
    fps: int


class Speech:
    """Callable (actor, t) -> (viseme, energy)."""

    def __init__(self, lines: list[Line], lead: float = 0.04):
        self.lines = sorted([l for l in lines if l.actor], key=lambda l: l.start)
        self.starts = [l.start for l in self.lines]
        self.lead = lead

    def __call__(self, actor: str, t: float) -> tuple[str, float]:
        tt = t + self.lead   # mouth shapes read best slightly ahead of the sound
        i = bisect.bisect_right(self.starts, tt) - 1
        for j in (i, i - 1):
            if 0 <= j < len(self.lines):
                l = self.lines[j]
                if l.actor == actor and l.start <= tt < l.start + l.duration:
                    local = tt - l.start
                    vis = "X"
                    for c in l.cues:
                        if c["start"] <= local < c["end"]:
                            vis = c["value"]
                            break
                    e = 0.0
                    if l.energy is not None and len(l.energy):
                        e = float(l.energy[min(len(l.energy) - 1, int(local * l.fps))])
                    return vis, e
        return "X", 0.0
