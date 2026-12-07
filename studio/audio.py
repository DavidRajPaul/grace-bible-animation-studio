"""Film sound: dialogue placement, procedural ambience and foley, loudness mastering.

Everything here is synthesized or comes from recorded dialogue takes, so no
third-party sound library is needed. Mastering uses FFmpeg's EBU R128
``loudnorm`` filter in two passes (measure, then linear normalisation) and
reports integrated loudness and true peak for QC.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfilt

SR = 48000


def read_wav(path: str | Path) -> tuple[np.ndarray, int]:
    sr, raw = wavfile.read(path)
    x = raw.astype(np.float64)
    if raw.dtype.kind in "iu":
        x = x / float(np.iinfo(raw.dtype).max + 1)
    if x.ndim > 1:
        x = x.mean(axis=1)
    return x, sr


def to_sr(x: np.ndarray, sr: int) -> np.ndarray:
    if sr == SR:
        return x
    from math import gcd
    g = gcd(SR, sr)
    return resample_poly(x, SR // g, sr // g)


def _noise(rng, n, lo, hi):
    s = sosfilt(butter(3, [lo, hi], fs=SR, btype="bandpass", output="sos"), rng.normal(size=n))
    return s / (np.std(s) + 1e-9)


def ambience(duration: float, params: dict, seed: int = 1, wind_env: np.ndarray | None = None) -> np.ndarray:
    """Location bed: wind, water babble and occasional birds, scaled by manifest params (0..1)."""
    n = int(round(duration * SR))
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    out = np.zeros(n)
    wind = float(params.get("wind", 0.0))
    if wind > 0:
        gust = 0.6 + 0.4 * np.sin(2 * np.pi * t / 7.3 + 1.0) * np.sin(2 * np.pi * t / 3.1)
        if wind_env is not None:      # a scene wind controller drives the gusts instead
            gust = 0.35 + 1.1 * np.clip(np.asarray(wind_env, np.float64)[:n], 0, 1.6)
        out += 0.020 * wind * _noise(rng, n, 120, 900) * gust
    water = float(params.get("water", 0.0))
    if water > 0:
        bab = _noise(rng, n, 400, 3200)
        mod = 0.7 + 0.3 * np.abs(sosfilt(butter(2, 6, fs=SR, output="sos"), rng.normal(size=n))) * 3
        out += 0.012 * water * bab * np.clip(mod, 0, 1.6)
    birds = float(params.get("birds", 0.0))
    if birds > 0:
        tt = rng.uniform(0.5, 2.5)
        while tt < duration - 0.5:
            f0 = rng.uniform(2100, 3400)
            for k in range(rng.integers(1, 4)):
                j = int((tt + k * 0.17) * SR)
                L = int(0.11 * SR)
                if j + L >= n:
                    break
                u = np.arange(L) / SR
                chirp = np.sin(2 * np.pi * (f0 * u + rng.uniform(2000, 6000) * u * u)) * np.sin(np.pi * u / 0.11) ** 2
                out[j:j + L] += 0.010 * birds * chirp
            tt += rng.uniform(2.5, 6.0) / max(birds, 0.1)
    return out


def footstep(rng, strength: float = 1.0) -> np.ndarray:
    L = int(0.09 * SR)
    u = np.arange(L) / SR
    thump = np.sin(2 * np.pi * 95 * u) * np.exp(-u * 60)
    scuff = _noise(rng, L, 600, 4000) * np.exp(-u * 45) * 0.35
    return 0.06 * strength * (thump + scuff)


def splash(rng, size: float = 1.0) -> np.ndarray:
    L = int(0.9 * SR)
    u = np.arange(L) / SR
    body = _noise(rng, L, 300, 6000) * (np.exp(-u * 7) * (1 - np.exp(-u * 300)))
    plop = np.sin(2 * np.pi * (380 - 220 * u) * u) * np.exp(-u * 18)
    return 0.12 * size * (body + 0.8 * plop)


def mix_scene(duration: float, dialogue: list[dict], location_ambience: dict, footsteps: list[float],
              splashes: list[float], seed: int, fade: float = 0.4, wind_env: np.ndarray | None = None) -> np.ndarray:
    n = int(round(duration * SR))
    rng = np.random.default_rng(seed)
    bed = ambience(duration, location_ambience, seed, wind_env)
    fx = np.zeros(n)
    for t in footsteps:
        j = int(t * SR)
        s = footstep(rng, rng.uniform(0.7, 1.0))
        s = s[:max(0, n - j)]
        fx[j:j + len(s)] += s
    for t in splashes:
        j = int(t * SR)
        s = splash(rng)[:max(0, n - j)]
        fx[j:j + len(s)] += s
    voice = np.zeros(n)
    for d in dialogue:
        x, sr = read_wav(d["audio"])
        x = to_sr(x, sr)
        x = x / (np.max(np.abs(x)) + 1e-9) * 0.5
        j = int(round(d["start"] * SR))
        x = x[:max(0, n - j)]
        voice[j:j + len(x)] += x
    # duck the bed under dialogue (smoothed sidechain)
    env = np.abs(voice)
    env = sosfilt(butter(1, 4, fs=SR, output="sos"), env)
    duck = 1 - 0.45 * np.clip(env / 0.08, 0, 1)
    out = bed * duck + fx + voice
    f = min(int(fade * SR), n // 2)
    if f > 0:
        out[:f] *= np.linspace(0, 1, f)
        out[-f:] *= np.linspace(1, 0, f)
    return out


def write_wav(path: Path, x: np.ndarray):
    wavfile.write(path, SR, (np.clip(x, -1, 1) * 32767).astype(np.int16))


def loudnorm(src: Path, dst: Path, target_lufs: float = -16.0, true_peak: float = -1.5, lra: float = 11.0) -> dict:
    """Master to a loudness target with FFmpeg, then verify.

    Pass 1 measures EBU R128 loudness. Pass 2 applies the exact linear gain and a
    look-ahead true-peak limiter (``loudnorm`` in linear mode silently gives up
    the target when the gain would exceed the peak ceiling, which is what
    happened with speech-heavy mixes). Pass 3 corrects the small loudness loss
    caused by limiting. Returns the first measurement plus the applied gain.
    """
    spec = f"loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra}:print_format=json"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-af", spec, "-f", "null", "-"],
                       capture_output=True, text=True, check=True)
    m = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    gain = target_lufs - float(m["input_i"])
    ceiling = 10 ** ((true_peak - 0.5) / 20)
    for _ in range(3):
        chain = f"volume={gain:.3f}dB,alimiter=limit={ceiling:.5f}:attack=4:release=60:level=false"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", chain, "-ar", str(SR), str(dst)], check=True)
        got = measure_loudness(dst)["integrated_lufs"]
        if got is None or abs(got - target_lufs) <= 0.3:
            break
        gain += target_lufs - got
    m["applied_gain_db"] = round(gain, 2)
    return m


def measure_loudness(path: Path) -> dict:
    """Integrated loudness (LUFS) and true peak (dBTP) of a file's audio, via ebur128."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, check=True)
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    p = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", tail)
    return {"integrated_lufs": float(i.group(1)) if i else None, "true_peak_dbtp": float(p.group(1)) if p and p.group(1) != "-inf" else None}
