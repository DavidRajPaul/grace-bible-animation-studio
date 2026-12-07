"""One shared, time-dependent wind for a scene.

Clothing, hair and painted vegetation all read the same ``Wind`` so a gust visibly travels
through the location: it starts in the trees on the upwind side, reaches the characters,
then the reeds and canopy on the far side, and settles.

Everything here is a pure function of ``(t, x)``: there is no hidden state, no wall clock
and no unseeded randomness, so identical plans give identical frames in any process and
in any frame order. Turbulence phases come from a CRC32 of the scene's ``seed`` string.

Plan format (all keys optional)::

    "wind": {
      "direction": -1,            # +1 blows toward +x (screen right), -1 toward -x
      "base": 0.15,               # steady breeze, 0 = still air
      "front_speed": 160,         # world units per second a gust front travels
      "origin_x": 778,            # where gust fronts enter (world x)
      "turbulence": 0.25,         # relative flutter on top of the envelope
      "seed": "riverbank",
      "gusts": [{"t": 0.4, "peak": 1.0, "attack": 0.7, "hold": 0.8, "release": 1.6}]
    }

The value is a strength in "wind units": 1.0 is a clearly visible gust for the lightest
material. Materials (see ``studio.secondary``) say how strongly they respond.
"""
from __future__ import annotations

import math
import zlib

import numpy as np

from .validation import require, number


def _smooth(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)


class Wind:
    def __init__(self, spec: dict | None = None):
        require(spec is None or isinstance(spec, dict), "wind must be an object")
        spec = dict(spec or {})
        for key in ("direction", "base", "front_speed", "origin_x", "turbulence"):
            if key in spec:
                require(number(spec[key]), f"wind.{key} must be finite")
        self.spec = spec
        self.direction = float(spec.get("direction", 1))
        require(self.direction in (-1.0, 1.0), "wind.direction must be +1 or -1")
        self.base = float(spec.get("base", 0.0))
        self.front_speed = float(spec.get("front_speed", 150.0))
        self.origin_x = float(spec.get("origin_x", 0.0 if self.direction > 0 else 800.0))
        self.turbulence = float(spec.get("turbulence", 0.25))
        require(0 <= self.base <= 3 and 0 <= self.turbulence <= 1 and self.front_speed > 0, "wind: base 0..3, turbulence 0..1, front_speed > 0")
        self.gusts = []
        require(isinstance(spec.get("gusts", []), list), "wind.gusts must be a list")
        for i, g in enumerate(spec.get("gusts", [])):
            require(isinstance(g, dict), f"wind.gusts[{i}] must be an object")
            for k in ("t", "peak"):
                require(number(g.get(k)), f"wind.gusts[{i}].{k} must be a number")
            g = {"attack": 0.6, "hold": 0.5, "release": 1.2, **g}
            require(all(number(g[k]) for k in ("attack", "hold", "release")), f"wind.gusts[{i}]: envelope must be finite")
            require(g["attack"] > 0 and g["release"] > 0 and g["hold"] >= 0 and 0 <= g["peak"] <= 3, f"wind.gusts[{i}]: invalid envelope")
            self.gusts.append(g)
        seed = zlib.crc32(str(spec.get("seed", "wind")).encode("utf-8"))
        rng = np.random.default_rng(seed)
        # a few incommensurate partials: slow swell + mid flutter; fixed per scene
        self._freq = np.array([0.23, 0.61, 1.37, 2.9])
        self._k = np.array([0.004, 0.011, 0.023, 0.051])
        self._phase = rng.uniform(0, 2 * math.pi, 4)
        self._amp = np.array([0.45, 0.30, 0.17, 0.08])

    @property
    def still(self) -> bool:
        return self.base == 0 and not self.gusts

    def envelope(self, t, x=0.0):
        """Gust strength (no turbulence) at time t for world x. Accepts arrays."""
        t = np.asarray(t, np.float64)
        x = np.asarray(x, np.float64)
        delay = np.abs(x - self.origin_x) / self.front_speed
        local = t - delay
        e = np.full(np.broadcast(t, x).shape, self.base, np.float64)
        for g in self.gusts:
            u = local - g["t"]
            up = _smooth(u / g["attack"])
            down = 1 - _smooth((u - g["attack"] - g["hold"]) / g["release"])
            e = e + g["peak"] * up * down
        return e

    def strength(self, t, x=0.0):
        """Signed wind along x (positive = toward screen right), with turbulence."""
        if self.still:
            return np.zeros(np.broadcast(np.asarray(t), np.asarray(x)).shape) if np.ndim(t) or np.ndim(x) else 0.0
        t = np.asarray(t, np.float64)
        x = np.asarray(x, np.float64)
        env = self.envelope(t, x)
        turb = 0.0
        for f, k, p, a in zip(self._freq, self._k, self._phase, self._amp):
            # the pattern travels downwind with the front so neighbours move coherently
            turb = turb + a * np.sin(2 * math.pi * f * t - k * self.direction * x * 6.0 + p)
        s = self.direction * env * (1 + self.turbulence * turb)
        return float(s) if s.ndim == 0 else s

    def vector(self, t, x=0.0) -> np.ndarray:
        """2D force direction in world space (gusts lift slightly as well as push)."""
        s = self.strength(t, x)
        return np.array([s, -0.12 * abs(s)], np.float64)

    def lagged(self, t, x, lag: float):
        """Strength seen by a slow, heavy receiver (e.g. a tree canopy): a short moving average."""
        n = 5
        acc = 0.0
        for i in range(n):
            acc = acc + self.strength(t - lag * i / (n - 1), x)
        return acc / n
