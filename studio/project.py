"""Project manifest: cast, locations, props, clip library, voices and output settings."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .character import Character
from .environment import Location
from .motion import ClipLibrary
from .props import PropDef
from .validation import require, safe_id, contained_path, number

REPO = Path(__file__).resolve().parents[1]


@dataclass
class Project:
    root: Path
    data: dict
    characters: dict[str, Character]
    location_files: dict[str, Path]
    props: dict[str, PropDef]
    clips: ClipLibrary
    _locations: dict[str, Location] = field(default_factory=dict)
    density: float | None = None    # override location raster density (low values for fast previews/tests)

    @staticmethod
    def load(path: str | Path, root: Path = REPO) -> "Project":
        path = Path(path).resolve()
        require(path.is_relative_to(root.resolve()), "Project must live inside the repository")
        d = json.loads(path.read_text())
        require(safe_id(d.get("id")), "Invalid project id")
        out = d.get("output", {})
        res = out.get("resolution", [1080, 1920])
        require(isinstance(res, list) and len(res) == 2 and all(isinstance(v, int) and 64 <= v <= 4096 and v % 2 == 0 for v in res),
                "output.resolution must be two even integers")
        require(out.get("fps", 24) in (12, 24, 25, 30, 48, 50, 60), "output.fps must be a standard frame rate")
        chars = {}
        for cid, rel in d.get("cast", {}).items():
            c = Character.load(contained_path(root, rel))
            require(c.id == cid, f"Cast entry {cid} loads character {c.id}")
            chars[cid] = c
        require(chars, "Project has no cast")
        locs = {}
        for lid, rel in d.get("locations", {}).items():
            locs[lid] = contained_path(root, rel)
            require(locs[lid].is_file(), f"Missing location manifest {rel}")
        props = {}
        for pid, rel in d.get("props", {}).items():
            props[pid] = PropDef.load(contained_path(root, rel))
            require(props[pid].id == pid, f"Prop entry {pid} loads prop {props[pid].id}")
        clips = ClipLibrary.load_dir(contained_path(root, d.get("clips", "library/clips")))
        narr = d.get("narrator")
        require(narr is None or isinstance(narr.get("voice"), str), "narrator needs a voice")
        return Project(root, d, chars, locs, props, clips)

    def location(self, lid: str, **kw) -> Location:
        require(lid in self.location_files, f"Unknown location {lid!r}")
        key = (lid, tuple(sorted(kw.items())))
        if key not in self._locations:
            self._locations[key] = Location.load(self.location_files[lid], self.root, **kw)
        return self._locations[key]

    @property
    def resolution(self) -> tuple[int, int]:
        r = self.data.get("output", {}).get("resolution", [1080, 1920])
        return int(r[0]), int(r[1])

    @property
    def fps(self) -> int:
        return int(self.data.get("output", {}).get("fps", 24))

    def voice_for(self, speaker: str | None) -> dict:
        if speaker is None:
            return self.data["narrator"]
        return self.characters[speaker].voice
