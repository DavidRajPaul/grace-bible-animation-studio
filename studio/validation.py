"""Small validation helpers shared by every manifest loader."""
from __future__ import annotations

import math
import re
from pathlib import Path


class ManifestError(ValueError):
    """Raised for any invalid project, rig, clip, location or script data."""


def require(condition, message: str):
    if not condition:
        raise ManifestError(message)


def number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def pair(value, size: int = 2) -> bool:
    return isinstance(value, (list, tuple)) and len(value) == size and all(number(x) for x in value)


def safe_id(value) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value))


def contained_path(root: Path, relative: str) -> Path:
    """Resolve ``relative`` under ``root`` and refuse paths that escape it."""
    require(isinstance(relative, str) and relative, "Empty path")
    p = (root / relative).resolve()
    require(p.is_relative_to(root.resolve()), f"Path escapes project: {relative}")
    return p


def get(obj: dict, key: str, kind, where: str):
    require(isinstance(obj, dict) and key in obj, f"{where}: missing '{key}'")
    value = obj[key]
    require(isinstance(value, kind), f"{where}: '{key}' has the wrong type")
    return value
