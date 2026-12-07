"""Natural dialogue with Kokoro (Apache-2.0 TTS) and Rhubarb Lip Sync (MIT).

Each line is synthesized once and cached by a content hash of the text, voice
settings and model files, so re-renders are reproducible and cheap. Rhubarb
then aligns the *exact* cached WAV with the known transcript. Results are
written transactionally (temp file + atomic rename): an interrupted run never
leaves a WAV without matching cues. There is deliberately no robotic
fallback: without the models the build stops, unless the caller explicitly
asks for a silent animatic, which is watermarked as such.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from .lipsync import validate_cues
from .validation import require, number, safe_id

KOKORO_LANGS = {"en-us", "en-gb", "es", "fr-fr", "hi", "it", "pt-br", "ja", "cmn"}


def file_digest(path: Path, chunk: int = 1 << 22) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def spoken_text(text: str) -> str:
    """Text sent to TTS: collapse whitespace, drop bracketed stage directions."""
    text = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", text)
    return re.sub(r"\s+", " ", text).strip()


@dataclass
class Take:
    audio: Path
    cues: list[dict] | None
    duration: float
    metadata: dict


class VoiceEngine:
    def __init__(self, model: str | Path, voices: str | Path, rhubarb: str = "rhubarb", cache: str | Path = "build/voice"):
        self.model, self.voices = Path(model), Path(voices)
        require(self.model.is_file() and self.voices.is_file(), "Kokoro model and voices files are required (no robotic fallback is permitted)")
        exe = shutil.which(rhubarb) or (rhubarb if Path(rhubarb).is_file() else None)
        require(exe is not None, "Rhubarb Lip Sync executable is required for character dialogue")
        self.rhubarb = exe
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self._kokoro = None
        self._model_id = None
        self._aligner_id = file_digest(Path(exe))

    @property
    def model_id(self) -> str:
        if self._model_id is None:
            self._model_id = file_digest(self.model)[:16] + "-" + file_digest(self.voices)[:16]
        return self._model_id

    def _engine(self):
        if self._kokoro is None:
            from kokoro_onnx import Kokoro
            self._kokoro = Kokoro(str(self.model), str(self.voices))
        return self._kokoro

    def record(self, line_id: str, text: str, voice: dict, lipsync: bool = True) -> Take:
        require(safe_id(line_id), f"Invalid line id {line_id!r}")
        v, speed, lang = voice.get("voice"), voice.get("speed", 1.0), voice.get("lang", "en-us")
        require(isinstance(v, str) and number(speed) and 0.5 <= speed <= 2.0 and lang in KOKORO_LANGS, f"{line_id}: invalid voice profile {voice!r}")
        spoken = spoken_text(text)
        require(spoken, f"{line_id}: nothing to say")
        key = hashlib.sha256(json.dumps([spoken, v, speed, lang, self.model_id, lipsync, self._aligner_id, "v2"]).encode()).hexdigest()[:20]
        wav, meta_path = self.cache / f"{line_id}-{key}.wav", self.cache / f"{line_id}-{key}.json"
        if wav.is_file() and meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text())
                expected = {"engine": "kokoro", "model_id": self.model_id, "voice": v, "speed": speed,
                            "lang": lang, "transcript": spoken, "aligner_id": self._aligner_id}
                require(isinstance(meta, dict) and all(meta.get(k) == val for k, val in expected.items()),
                        "Cached voice metadata mismatch")
                require(meta.get("audio_sha256") == file_digest(wav), "Cached audio checksum mismatch")
                sr, data = wavfile.read(wav)
                duration = len(data) / sr
                require(number(meta.get("duration")) and abs(meta["duration"] - duration) <= 1 / sr
                        and meta.get("sample_rate") == sr, "Cached audio duration or rate mismatch")
                require(data.size and np.isfinite(data).all() and np.max(np.abs(data.astype(np.float64))) > 0,
                        "Cached audio is silent or invalid")
                if lipsync:
                    require(meta.get("aligner") == "rhubarb", "Cached alignment engine mismatch")
                    cues = validate_cues(meta.get("mouthCues"), duration, strict=True)
                else:
                    cues = None
                return Take(wav, cues, duration, meta)
            except (ValueError, OSError, TypeError, KeyError, IndexError, AttributeError, ZeroDivisionError):
                # A damaged or stale cache is not a final speech take. Regenerate it.
                pass
        samples, sr = self._engine().create(spoken, voice=v, speed=float(speed), lang=lang)
        x = np.asarray(samples, dtype=np.float64)
        require(x.size and np.isfinite(x).all() and np.max(np.abs(x)) > 1e-3, f"{line_id}: Kokoro returned silence")
        x = _trim(x, sr)
        pad = np.zeros(int(0.06 * sr))
        x = np.concatenate([pad, x, pad])
        x = x / np.max(np.abs(x)) * 0.89
        duration = len(x) / sr
        with tempfile.TemporaryDirectory(dir=self.cache) as tmp:
            tmp = Path(tmp)
            tw = tmp / "take.wav"
            wavfile.write(tw, sr, (x * 32767).astype(np.int16))
            meta = {"engine": "kokoro", "model_id": self.model_id, "voice": v, "speed": speed, "lang": lang, "transcript": spoken,
                    "duration": duration, "sample_rate": sr, "audio_sha256": file_digest(tw), "aligner_id": self._aligner_id}
            if lipsync:
                (tmp / "line.txt").write_text(spoken)
                rec = "pocketSphinx" if lang.startswith("en") else "phonetic"
                subprocess.run([self.rhubarb, "-q", "-f", "json", "-r", rec, "-d", str(tmp / "line.txt"), "-o", str(tmp / "cues.json"), str(tw)],
                               check=True, capture_output=True)
                cues = json.loads((tmp / "cues.json").read_text())["mouthCues"]
                meta["mouthCues"] = validate_cues(cues, duration, strict=True)
                meta["aligner"] = "rhubarb"
            (tmp / "meta.json").write_text(json.dumps(meta, indent=1))
            os.replace(tw, wav)
            os.replace(tmp / "meta.json", meta_path)
        return Take(wav, meta.get("mouthCues"), duration, meta)


def _trim(x: np.ndarray, sr: int, threshold_db: float = -45.0) -> np.ndarray:
    """Trim leading/trailing silence so dialogue timing reflects speech, not padding."""
    env = np.abs(x)
    thr = np.max(env) * 10 ** (threshold_db / 20)
    idx = np.nonzero(env > thr)[0]
    if idx.size == 0:
        return x
    a = max(0, idx[0] - int(0.02 * sr))
    b = min(len(x), idx[-1] + int(0.05 * sr))
    return x[a:b]


def estimated_duration(text: str, speed: float = 1.0) -> float:
    """Animatic timing only (no audio): ~2.6 words per second plus punctuation pauses."""
    words = len(spoken_text(text).split())
    pauses = len(re.findall(r"[,;:]", text)) * 0.18 + len(re.findall(r"[.!?]", text)) * 0.3
    return max(0.8, (words / 2.6 + pauses) / speed)
