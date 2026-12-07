"""Script-to-scene compiler for a Fountain screenplay subset.

Input is ordinary screenplay text: scene headings (``EXT. RIVERBANK - DAY``),
action paragraphs, character cues with parentheticals and dialogue, plus
``[[directive: ...]]`` notes for staging the writer wants to pin down
(cast marks, props, camera). Output is one scene *plan* per heading
(see plan.py): timed actions, prop events, recorded dialogue and shots.

Action lines are read as simple subject-verb-object sentences. The verb
lexicon (library/verbs.json) maps phrases to reusable actions, so new verbs
can be taught without code. Sentences the compiler cannot understand are
reported as warnings, never silently invented.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from .character import EXPRESSIONS
from .performance import plan_walk
from .rig import leg_length
from .validation import ManifestError, require

HEADING = re.compile(r"^(INT\.?/EXT\.?|INT\.|EXT\.|EST\.|I/E\.?)\s+.+|^\.[A-Z0-9].*")
CUE = re.compile(r"^([A-Z][A-Z0-9 '\-]*?)\s*(\((V\.O\.|O\.S\.|O\.C\.|CONT'D)\))?\s*(\^)?$")
NOTE = re.compile(r"\[\[(.*?)\]\]", re.S)
GAP = 0.3          # breath between consecutive lines
NARRATOR = "narrator"


@dataclass
class Beat:
    start: float
    end: float
    kind: str                      # establish | action | line | narration
    actors: list[str]
    points: list[tuple[float, float]] = field(default_factory=list)
    speaker: str | None = None
    camera: str | None = None      # explicit directive
    emotion: str | None = None


@dataclass
class ActorState:
    x: float
    facing: int
    present: bool = True


class ScriptError(ManifestError):
    pass


class Compiler:
    def __init__(self, project, voice=None, animatic: bool = False, lexicon: str | Path | None = None):
        self.project = project
        self.voice = voice
        self.animatic = animatic
        require(voice is not None or animatic, "A voice engine is required unless compiling a silent animatic")
        lex = json.loads(Path(lexicon or (project.root / project.data.get("verbs", "library/verbs.json"))).read_text())
        self.verbs = sorted(((f, v) for v in lex["verbs"] for f in v["forms"]), key=lambda q: -len(q[0]))
        self.prop_verbs = sorted(((f, v) for v in lex["prop_verbs"] for f in v["forms"]), key=lambda q: -len(q[0]))
        self.emotions = lex["emotions"]
        self.warnings: list[str] = []
        self.height = 300.0
        self.fps = project.fps
        res = project.resolution
        self.aspect = res[0] / res[1]

    # ================================================================ parsing
    def compile(self, text: str) -> tuple[dict, list[dict]]:
        text = text.replace("\r\n", "\n")
        title, body = self._title_page(text)
        paragraphs = [p.strip("\n") for p in re.split(r"\n\s*\n", body) if p.strip()]
        plans: list[dict] = []
        self.state: dict[str, ActorState] = {}
        self.prop_state: dict[str, dict] = {}
        self.scene = None
        pending_transition = "cut"
        for para in paragraphs:
            first = para.split("\n", 1)[0].strip()
            if HEADING.match(first):
                if self.scene:
                    plans.append(self._finish())
                self._start_scene(first, para, len(plans) + 1, pending_transition)
                pending_transition = "cut"
                continue
            if re.fullmatch(r"[A-Z ]+TO:|FADE OUT\.?|FADE IN:?", first):
                pending_transition = "fade" if "FADE" in first else "cut"
                continue
            require(self.scene is not None, f"Text before the first scene heading: {first[:40]!r}")
            notes = NOTE.findall(para)
            rest = NOTE.sub("", para).strip()
            for n in notes:
                self._directive(n.strip())
            if not rest:
                continue
            lines = rest.split("\n")
            m = CUE.match(lines[0].strip())
            if m and len(lines) > 1 and self._speaker(m.group(1)) is not None:
                self._dialogue(m.group(1), lines[1:])
            else:
                self._action(" ".join(l.strip() for l in lines))
        if self.scene:
            plans.append(self._finish())
        require(plans, "Script has no scenes")
        return title, plans

    def _title_page(self, text: str):
        title, lines = {}, text.lstrip().split("\n")
        i = 0
        while i < len(lines) and re.match(r"^[A-Za-z ]+:\s*\S", lines[i]) and not HEADING.match(lines[i]):
            k, v = lines[i].split(":", 1)
            title[k.strip().lower()] = v.strip()
            i += 1
        return title, "\n".join(lines[i:])

    def _speaker(self, name: str) -> str | None:
        key = name.strip().lower().replace(" ", "_")
        if key == NARRATOR:
            return NARRATOR
        return key if key in self.project.characters else None

    # ================================================================ scenes
    def _start_scene(self, heading: str, para: str, index: int, transition: str):
        loc_note = re.search(r"\[\[\s*location\s*:\s*([A-Za-z0-9_-]+)\s*\]\]", para)
        slug = heading.lstrip(".")
        slug = re.sub(r"^(INT\.?/EXT\.?|INT\.|EXT\.|EST\.|I/E\.?)\s+", "", slug)
        place = slug.split(" - ")[0].strip().lower().replace(" ", "_")
        lid = loc_note.group(1) if loc_note else place
        require(lid in self.project.location_files, f"Scene {heading!r}: unknown location {lid!r} (add [[location: id]])")
        prev = self.scene
        self.loc = self.project.location(lid, load_pixels=False)
        if prev is None or prev["location"] != lid:
            self.state = {}
            self.prop_state = {}
        self.scene = {"id": f"scene_{index:02d}", "heading": slug.strip(), "location": lid, "fps": self.fps, "transition": transition,
                      "actors": {}, "actions": [], "props": {}, "dialogue": [], "shots": []}
        self.t = 0.0
        self.beats: list[Beat] = []
        self.narration: tuple[float, float] | None = None
        self.next_camera: str | None = None
        self.holds: dict[str, dict] = {}
        self.line_count = 0
        # actors and props persist across consecutive scenes in the same location
        for aid, st in self.state.items():
            self._declare_actor(aid, st.x, st.facing)
        for name, ps in self.prop_state.items():
            self._declare_prop(name, ps)
        for n in NOTE.findall(para):
            if not n.strip().lower().startswith("location"):
                self._directive(n.strip())

    def _declare_actor(self, aid: str, x: float, facing: int):
        char = self.project.characters[aid]
        self.state[aid] = ActorState(x, facing)
        self.scene["actors"][aid] = {"character": aid, "mark": [x, self.loc.ground(x)], "facing": facing,
                                     "scale": float(self.project.data.get("actor_scale", {}).get(aid, 1.0))}
        self.height = char.rig.height

    def _declare_prop(self, name: str, ps: dict):
        p = {"prop": ps["prop"], "scale": 1.0, "events": []}
        if ps["mode"] == "world":
            p["events"].append({"t": 0.0, "type": "place", "at": list(ps["pos"])})
            if ps.get("floating"):
                p["events"].append({"t": 0.0, "type": "float", "bob": 3.0})
        else:
            p["events"].append({"t": 0.0, "type": "attach", "actor": ps["actor"], "hand": ps.get("hand", "near"), "worn": ps["mode"] == "worn"})
        self.scene["props"][name] = p

    def _finish(self) -> dict:
        s = self.scene
        end = max([self.t] + ([self.narration[1]] if self.narration else []))
        for b in self.beats:
            end = max(end, b.end)
        dur = math.ceil((end + 0.9) * self.fps) / self.fps
        for h in self.holds.values():
            h["end"] = dur
        s["duration"] = dur
        s["shots"] = self._plan_camera(dur)
        for name, p in s["props"].items():
            p["events"].sort(key=lambda e: e["t"])
        s["warnings"] = list(self.warnings)
        self.warnings = []
        return s

    # ================================================================ directives
    def _directive(self, note: str):
        key, _, value = note.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "location":
            return
        if key == "cast":
            for item in [v.strip() for v in value.split(",") if v.strip()]:
                m = re.match(r"([A-Za-z_ ]+?)\s+at\s+([A-Za-z0-9_.\-]+)(?:\s+facing\s+(left|right))?$", item, re.I)
                require(m, f"Cannot read cast entry {item!r} (use: NAME at mark [facing left|right])")
                aid = self._speaker(m.group(1))
                require(aid and aid != NARRATOR, f"Unknown cast member {m.group(1)!r}")
                x = self._x_of(m.group(2))
                facing = {"left": -1, "right": 1}.get((m.group(3) or "").lower(), 1 if x < self.loc.width / 2 else -1)
                self._declare_actor(aid, x, facing)
        elif key == "prop":
            m = re.match(r"([a-z0-9_]+)\s+(worn by|held by|at)\s+(.+)$", value, re.I)
            require(m, f"Cannot read prop directive {value!r} (use: name worn by NAME | held by NAME | at place)")
            name, how, where = m.group(1).lower(), m.group(2).lower(), m.group(3).strip()
            require(name in self.project.props, f"Unknown prop {name!r}")
            if how == "at":
                ps = {"prop": name, "mode": "world", "pos": self._point_of(where)}
            else:
                aid = self._speaker(where)
                require(aid in self.state, f"Prop {name}: {where!r} is not on stage")
                if how == "worn by":
                    require(self.project.props[name].wear, f"Prop {name} has no wear slot")
                ps = {"prop": name, "mode": "worn" if how == "worn by" else "held", "actor": aid, "hand": "near"}
            self.prop_state[name] = ps
            self._declare_prop(name, ps)
        elif key == "camera":
            self.next_camera = value.lower()
        elif key == "pause":
            self.t += float(value)
        else:
            self.warnings.append(f"Ignored unknown directive [[{note}]]")

    # ================================================================ lookups
    def _x_of(self, word: str) -> float:
        w = word.strip().lower().replace(" ", "_")
        if re.fullmatch(r"-?\d+(\.\d+)?", w):
            return float(w)
        if w in self.loc.marks:
            return self.loc.marks[w]
        if w in self.loc.objects:
            return self.loc.objects[w][0]
        raise ScriptError(f"Unknown place {word!r} in location {self.loc.id}")

    def _point_of(self, word: str) -> tuple[float, float]:
        w = word.strip().lower().replace(" ", "_")
        if w in self.loc.objects:
            return self.loc.objects[w]
        x = self._x_of(w)
        return (x, self.loc.ground(x))

    def _find_target(self, words: str):
        """Return (kind, id, point) for the first known actor, prop, object or mark in a phrase."""
        text = " " + re.sub(r"[^a-z0-9_' ]", " ", words.lower()) + " "
        cands = []
        for aid in self.state:
            for form in {aid, aid.replace("_", " ")}:
                i = text.find(f" {form} ")
                if i < 0:
                    i = text.find(f" {form}'s ")
                if i >= 0:
                    cands.append((i, "actor", aid))
        for pid in self.prop_state:
            i = text.find(f" {pid} ")
            if i >= 0:
                cands.append((i, "prop", pid))
        for oid in self.loc.objects:
            for form in {oid, oid.replace("_", " ")}:
                i = text.find(f" {form} ")
                if i >= 0:
                    cands.append((i, "object", oid))
        for mk in self.loc.marks:
            for form in {mk, mk.replace("_", " ")}:
                i = text.find(f" {form} ")
                if i >= 0:
                    cands.append((i, "mark", mk))
        if not cands:
            return None
        _, kind, ident = min(cands)
        return kind, ident, self._target_point(kind, ident)

    def _target_point(self, kind: str, ident: str) -> tuple[float, float]:
        if kind == "actor":
            st = self.state[ident]
            return (st.x, self.loc.ground(st.x) - self.height * 0.55)
        if kind == "prop":
            ps = self.prop_state[ident]
            if ps["mode"] == "world":
                return tuple(ps["pos"])
            st = self.state[ps["actor"]]
            return (st.x + st.facing * self.height * 0.25, self.loc.ground(st.x) - self.height * 0.45)
        if kind == "object":
            return self.loc.objects[ident]
        x = self.loc.marks[ident]
        return (x, self.loc.ground(x))

    def _in_water(self, pt) -> bool:
        import cv2
        import numpy as np
        poly = self.loc.data.get("water", {}).get("polygon")
        return bool(poly) and cv2.pointPolygonTest(np.array(poly, np.float32), (float(pt[0]), float(pt[1])), False) >= 0

    # ================================================================ actions
    def _act(self, **a):
        self.scene["actions"].append(a)
        return a

    def _face(self, aid: str, x: float, t: float):
        st = self.state[aid]
        want = 1 if x >= st.x else -1
        if want != st.facing and abs(x - st.x) > 2:
            self._act(type="turn", actor=aid, start=t, facing=want)
            st.facing = want

    def _walk(self, aid: str, x: float, t: float) -> float:
        st = self.state[aid]
        if abs(x - st.x) < 2:
            return t
        held = self.holds.pop(aid, None)
        if held is not None:          # stand up before walking; never shuffle along crouched
            held["end"] = t + 0.6
            t += 0.7
        char = self.project.characters[aid]
        scale = self.scene["actors"][aid].get("scale", 1.0)
        feet = {c.name: st.x + st.facing * (1 if c.name.endswith("near") else -1) * char.rig.stance * scale / 2 for c in char.rig.leg_chains()}
        facing = 1 if x > st.x else -1
        w = plan_walk(t, st.x, x, facing, feet, char.rig.stance, leg_length(char.rig), scale)
        self._act(type="walk", actor=aid, start=t, end=w.end, to=x)
        st.x, st.facing = x, facing
        return w.end

    def _sentences(self, text: str) -> list[str]:
        return [s.strip() for s in re.split(r"(?<=[.!?;])\s+|\s+(?:and then|then)\s+", text) if s.strip()]

    def _action(self, text: str):
        start = self.narration[0] if self.narration else self.t
        t = start
        involved, points = set(), []
        cam = self.next_camera
        self.next_camera = None
        for sent in self._sentences(text):
            res = self._sentence(sent.rstrip(".!?;"), t)
            if res is None:
                self.warnings.append(f"Could not stage: {sent!r}")
                continue
            t_end, actors, pts = res
            involved |= set(actors)
            points += pts
            t = max(t, t_end)
        end = max(t, self.narration[1] if self.narration else t)
        if t > start:
            # keep everyone on stage in an action shot so entrances read against the scene
            on = {a for a in self.state if self._on_stage(a)} | involved
            self.beats.append(Beat(start, t, "action", sorted(on), points, camera=cam))
        self.narration = None
        self.t = end + 0.15

    def _match(self, text: str, table):
        low = " " + text.lower() + " "
        best = None
        for form, entry in table:
            i = low.find(" " + form + " ")
            if i >= 0 and (best is None or i < best[0] or (i == best[0] and len(form) > len(best[1]))):
                best = (i, form, entry)
        return best

    def _sentence(self, sent: str, t: float):
        low = sent.lower()
        words = re.sub(r"[^a-z0-9_' ]", " ", low).split()
        subject = None
        for w in words[:4]:
            w = w.removesuffix("'s")
            if w in self.state:
                subject = ("actor", w)
                break
            if w in self.prop_state:
                subject = ("prop", w)
                break
        if subject is None:
            return None
        if subject[0] == "prop":
            return self._prop_sentence(subject[1], sent, t)
        aid = subject[1]
        hit = self._match(re.sub(r"[^a-z0-9_' ]", " ", low), self.verbs)
        if hit is None:
            return None
        _, form, verb = hit
        after = low[low.find(form) + len(form):]
        return self._do(aid, verb, after, t)

    def _do(self, aid: str, verb: dict, after: str, t: float, during_line: bool = False):
        kind = verb["do"]
        st = self.state[aid]
        H = self.height
        tgt = self._find_target(after) if after.strip() else None
        pts = [(st.x, self.loc.ground(st.x) - H * 0.5)]
        if kind == "walk":
            if tgt is None and verb.get("default_target") == "offscreen":
                x = self.loc.marks.get("offscreen_left" if st.facing < 0 else "offscreen_right", -400.0 if st.facing < 0 else self.loc.width + 400)
            elif tgt is None:
                return None
            else:
                x = tgt[2][0]
                if tgt[0] == "actor":   # stop beside the other actor, not on top of them
                    x = tgt[2][0] - (1 if tgt[2][0] > st.x else -1) * H * 0.42
                if tgt[0] in ("object",) and self._in_water(tgt[2]):
                    x = self.loc.marks.get("bank", x)
            x0 = st.x
            end = self._walk(aid, x, t)
            return end, [aid], pts + [(x, self.loc.ground(x) - H * 0.5), (x0, self.loc.ground(x0) - H * 0.5)]
        if kind == "turn":
            if verb.get("reverse"):
                self._act(type="turn", actor=aid, start=t, facing=-st.facing)
                st.facing = -st.facing
            elif tgt:
                self._face(aid, tgt[2][0], t)
                self._act(type="look", actor=aid, start=t, target=tgt[1] if tgt[0] == "actor" else list(tgt[2]))
            return t + 0.45, [aid], pts
        if kind == "look":
            if tgt:
                self._act(type="look", actor=aid, start=t, target=tgt[1] if tgt[0] == "actor" else list(tgt[2]))
                if not during_line:
                    self._face(aid, tgt[2][0], t)
            return t + 0.7, [aid], pts + ([tgt[2]] if tgt else [])
        if kind == "clip":
            clip = self.project.clips[verb["clip"]]
            if verb.get("look") and tgt:
                self._face(aid, tgt[2][0], t)
                self._act(type="look", actor=aid, start=t, target=tgt[1] if tgt[0] == "actor" else list(tgt[2]))
                pts.append(tgt[2])
            if verb.get("expression"):
                self._act(type="expression", actor=aid, start=t, expression=verb["expression"])
            self._act(type="clip", actor=aid, start=t + (0.1 if during_line else 0), clip=clip.name)
            return t + clip.duration * 0.85, [aid], pts
        if kind == "expression":
            self._act(type="expression", actor=aid, start=t, expression=verb["expression"])
            return t + 0.6, [aid], pts
        if kind == "wait":
            return t + 1.0, [aid], pts
        if kind == "crouch":
            if aid not in self.holds:
                self.holds[aid] = self._act(type="clip", actor=aid, start=t, clip="crouch", end=None)
            return t + 0.9, [aid], pts
        if kind == "stand":
            h = self.holds.pop(aid, None)
            if h:
                h["end"] = t + 0.7
            return t + 0.8, [aid], pts
        if kind == "reach":
            if tgt is None:
                return None
            self._face(aid, tgt[2][0], t)
            self._act(type="reach", actor=aid, start=t, end=t + 2.2, target=list(tgt[2]), hand="near")
            self._act(type="look", actor=aid, start=t, target=list(tgt[2]))
            return t + 1.4, [aid], pts + [tgt[2]]
        if kind == "pickup":
            if tgt is None or tgt[0] != "prop":
                return None
            return self._pickup(aid, tgt[1], t)
        if kind == "give":
            if tgt is None or tgt[0] != "prop":
                return None
            other = self._find_target(after.replace(tgt[1], " "))
            if other is None or other[0] != "actor":
                return None
            return self._give(aid, tgt[1], other[1], t)
        if kind == "throw":
            if tgt is None or tgt[0] != "prop":
                return None
            dest = self._find_target(after.replace(tgt[1], " "))
            if dest is None:
                return None
            self._face(aid, dest[2][0], t)
            self._act(type="clip", actor=aid, start=t, clip="throw")
            end = self._fly(tgt[1], dest[2], t + 0.45, arc=150, duration=1.0)
            return max(t + 1.1, end), [aid], pts + [dest[2]]
        return None

    # ---------------------------------------------------------------- interactions
    def _pickup(self, aid: str, prop: str, t: float):
        st, H = self.state[aid], self.height
        ps = self.prop_state[prop]
        if ps["mode"] != "world":
            self.warnings.append(f"{aid} cannot pick up {prop}: it is not lying anywhere")
            return None
        px, py = ps["pos"]
        reach = H * 0.24
        pts = [(px, py)]
        if abs(px - st.x) > reach:
            stop = px - (1 if px > st.x else -1) * H * 0.2
            if self._in_water((stop, self.loc.ground(stop))):
                stop = self.loc.marks.get("bank", stop)
            t = self._walk(aid, stop, t)
        self._face(aid, px, t)
        low = py > self.loc.ground(st.x) - H * 0.4
        if low and aid not in self.holds:
            self._act(type="clip", actor=aid, start=t, clip="crouch", end=t + 2.6)
        self._act(type="look", actor=aid, start=t, target=[px, py])
        # the wrist sits ~10 units above the grip point of the prop
        self._act(type="reach", actor=aid, start=t + 0.35, end=t + 1.6, target=[px, py - 10], hand="near")
        self._attach(prop, aid, t + 1.05)
        return t + (2.9 if low else 1.8), [aid], pts

    def _give(self, giver: str, prop: str, taker: str, t: float):
        ps = self.prop_state[prop]
        if ps.get("actor") != giver:
            self.warnings.append(f"{giver} cannot give {prop}: not holding it")
            return None
        H = self.height
        g, r = self.state[giver], self.state[taker]
        if abs(g.x - r.x) > H * 0.62:
            stop = r.x - (1 if r.x > g.x else -1) * H * 0.5
            t = self._walk(giver, stop, t)
        self._face(giver, r.x, t)
        self._face(taker, g.x, t)
        mid = ((g.x + r.x) / 2, self.loc.ground(g.x) - H * 0.47)
        self._act(type="look", actor=giver, start=t, target=taker)
        self._act(type="look", actor=taker, start=t, target=list(mid))
        self._act(type="reach", actor=giver, start=t, end=t + 1.9, target=list(mid), hand="near")
        self._act(type="reach", actor=taker, start=t + 0.45, end=t + 1.7, target=list(mid), hand="near")
        self._attach(prop, taker, t + 1.15)
        return t + 2.1, [giver, taker], [mid]

    def _attach(self, prop: str, aid: str, t: float, worn: bool = False):
        self.scene["props"][prop]["events"].append({"t": round(t, 4), "type": "attach", "actor": aid, "hand": "near", "worn": worn})
        self.prop_state[prop] = {"prop": self.prop_state[prop]["prop"], "mode": "worn" if worn else "held", "actor": aid, "hand": "near"}

    def _fly(self, prop: str, dest, t: float, arc=140, duration=1.3) -> float:
        water = self._in_water(dest)
        ev = self.scene["props"][prop]["events"]
        ev.append({"t": round(t, 4), "type": "throw", "to": list(dest), "arc": arc, "duration": duration, "spin": 320, "splash": water})
        if water:
            ev.append({"t": round(t + duration, 4), "type": "float", "bob": 3.0})
        self.prop_state[prop] = {"prop": self.prop_state[prop]["prop"], "mode": "world", "pos": tuple(dest), "floating": water}
        return t + duration

    def _prop_sentence(self, prop: str, sent: str, t: float):
        hit = self._match(re.sub(r"[^a-z0-9_' ]", " ", sent.lower()), self.prop_verbs)
        if hit is None:
            return None
        _, form, verb = hit
        after = sent.lower()[sent.lower().find(form) + len(form):]
        dest = self._find_target(after)
        if dest is None:
            return None
        owner = self.prop_state[prop].get("actor")
        if verb["do"] == "fly":
            end = self._fly(prop, dest[2], t, arc=170, duration=1.5)
            actors = [owner] if owner else []
            for aid in self.state:
                self._act(type="look", actor=aid, start=t + 0.2, target=list(dest[2]))
            return end + 0.2, actors, [dest[2], self._target_point("prop", prop)]
        if verb["do"] == "drift":
            ps = self.prop_state[prop]
            if ps["mode"] != "world":
                return None
            to = dest[2]
            self.scene["props"][prop]["events"].append({"t": round(t, 4), "type": "drift", "to": list(to), "duration": 3.0, "bob": 3.0})
            self.prop_state[prop] = {**ps, "pos": tuple(to), "floating": True}
            return t + 3.0, [], [ps["pos"], to]
        return None

    # ================================================================ dialogue
    def _dialogue(self, name: str, lines: list[str]):
        speaker = self._speaker(name)
        paren, text = [], []
        for l in lines:
            l = l.strip()
            if l.startswith("(") and l.endswith(")"):
                paren.append(l[1:-1])
            elif l:
                text.append(l)
        line = " ".join(text).strip()
        require(line, f"{name}: empty dialogue")
        self.line_count += 1
        lid = f"{self.scene['id']}_{self.line_count:02d}_{speaker}"
        if self.animatic:
            from .voice import estimated_duration
            take = {"audio": None, "cues": None, "duration": estimated_duration(line)}
        else:
            voice = self.project.voice_for(None if speaker == NARRATOR else speaker)
            tk = self.voice.record(lid, line, voice, lipsync=speaker != NARRATOR)
            take = {"audio": str(tk.audio), "cues": tk.cues, "duration": tk.duration}
        if speaker == NARRATOR:
            start = max(self.t, self.narration[1] + GAP if self.narration else 0.0)
            self.scene["dialogue"].append({"id": lid, "actor": None, "text": line, "start": round(start, 4), "duration": take["duration"],
                                           "audio": take["audio"], "cues": None})
            self.narration = (start, start + take["duration"])
            self.beats.append(Beat(start, start + take["duration"], "narration", [a for a, s in self.state.items() if self._on_stage(a)], camera=self.next_camera))
            self.next_camera = None
            self.t = start
            return
        require(speaker in self.state, f"{name} speaks but is not on stage (add them to [[cast: ...]])")
        start = max(self.t, self.narration[1] + GAP if self.narration else 0.0)
        self.narration = None
        dur = take["duration"]
        listeners = [a for a in self.state if a != speaker and self._on_stage(a)]
        addressed = None
        gestures = 0
        emotion = None
        for p in paren:
            for part in [q.strip() for q in re.split(r",|;| and ", p) if q.strip()]:
                low = part.lower()
                if low.startswith("to "):
                    tg = self._find_target(low[3:])
                    if tg and tg[0] == "actor":
                        addressed = tg[1]
                    continue
                words = low.split()
                if words and words[0] in self.emotions:
                    emotion = self.emotions[words[0]]
                    self._act(type="expression", actor=speaker, start=max(0.0, start - 0.25), expression=emotion)
                    if len(words) == 1:
                        continue
                    low = " ".join(words[1:])
                hit = self._match(low, self.verbs)
                if hit:
                    _, form, verb = hit
                    if self._do(speaker, verb, low[low.find(form) + len(form):], start, during_line=True):
                        gestures += 1
                        continue
                self.warnings.append(f"Unused parenthetical ({part}) for {name}")
        target = addressed or (min(listeners, key=lambda a: abs(self.state[a].x - self.state[speaker].x)) if listeners else None)
        if target:
            self._face(speaker, self.state[target].x, max(0.0, start - 0.3))
            self._act(type="look", actor=speaker, start=max(0.0, start - 0.3), target=target)
            for a in listeners:
                self._act(type="look", actor=a, start=start + 0.15, target=speaker)
        if gestures == 0 and dur > 1.4:
            k, tt = 0, start + 0.25
            while tt + 0.9 < start + dur:
                self._act(type="clip", actor=speaker, start=tt, clip="talk_beat" if k % 2 == 0 else "talk_beat_far", weight=0.85)
                k += 1
                tt += 2.6
        if listeners and self.line_count % 2 == 0:
            self._act(type="clip", actor=listeners[0], start=start + dur - 0.2, clip="nod_small")
        self.scene["dialogue"].append({"id": lid, "actor": speaker, "text": line, "start": round(start, 4), "duration": dur,
                                       "audio": take["audio"], "cues": take["cues"]})
        self.beats.append(Beat(start, start + dur, "line", [speaker] + listeners, speaker=speaker, camera=self.next_camera, emotion=emotion))
        self.next_camera = None
        self.t = start + dur + GAP

    def _on_stage(self, aid: str) -> bool:
        return 0 <= self.state[aid].x <= self.loc.width

    # ================================================================ camera
    def _positions_at(self, t: float) -> dict[str, float]:
        """Actor x at time t, replaying this scene's walks (start x from the scene's actor marks)."""
        pos = {a: v["mark"][0] for a, v in self.scene["actors"].items()}
        for a in sorted(self.scene["actions"], key=lambda q: q["start"]):
            if a["type"] == "walk" and a["start"] < t - 1e-6:
                aid = a["actor"]
                end = a.get("end", a["start"])
                u = min(1.0, max(0.0, (t - a["start"]) / (end - a["start"]))) if end > a["start"] else 1.0
                pos[aid] += (a["to"] - pos[aid]) * u
        return pos

    def _frame(self, kind: str, actors: list[str], points, t0: float, t1: float, speaker=None):
        W_world, H_world = self.loc.width, self.loc.height
        pos0, pos1 = self._positions_at(t0), self._positions_at(t1)
        def height(aid):
            actor = self.scene["actors"][aid]
            return self.project.characters[actor["character"]].rig.height * actor.get("scale", 1.0)

        # Plan from actor-specific dimensions, not a global 300-unit height.
        # These are conservative rig-height envelopes, not exact baked pixel bounds.
        if kind in ("close", "medium") and speaker in pos1:
            h_actor = height(speaker)
            x = pos1[speaker]
            ground = self.loc.ground(x)
            if kind == "close":
                h = max(h_actor * 0.48, h_actor * 0.27 / self.aspect)
                return [x + self.state[speaker].facing * h_actor * 0.045,
                        ground - h_actor * 0.81, h]
            h = max(h_actor * 1.12, h_actor * 0.76 / self.aspect)
            return [x + self.state[speaker].facing * h_actor * 0.035,
                    ground - h_actor * 0.58, h]

        boxes = []
        visible_heights = []
        # Sample walks at endpoints and action boundaries so a mid-shot reversal is covered.
        times = {t0, t1}
        for action in self.scene["actions"]:
            if action["type"] == "walk":
                for when in (action["start"], action.get("end", action["start"])):
                    if t0 < when < t1:
                        times.add(when)
        for t in sorted(times):
            positions = self._positions_at(t)
            for aid in actors:
                x = positions[aid]
                if 0 <= x <= W_world:
                    h = height(aid)
                    y = self.loc.ground(x)
                    visible_heights.append(h)
                    boxes.append((x - h * 0.27, y - h, x + h * 0.27, y + h * 0.035))
        unit = max(visible_heights, default=self.height)
        for x, y in points:
            if 0 <= x <= W_world and 0 <= y <= H_world:
                boxes.append((x - unit * 0.10, y - unit * 0.10,
                              x + unit * 0.10, y + unit * 0.10))
        if not boxes:
            x = W_world / 2
            y = self.loc.ground(x)
            boxes = [(x - unit * 0.4, y - unit, x + unit * 0.4, y)]
        left, top = min(q[0] for q in boxes), min(q[1] for q in boxes)
        right, bottom = max(q[2] for q in boxes), max(q[3] for q in boxes)
        margin = unit * (0.13 if kind == "wide" else 0.06)
        h = max((right - left + 2 * margin) / self.aspect,
                bottom - top + 2 * margin, unit * (1.65 if kind == "wide" else 1.24))
        # Center vertically on the subject envelope instead of wasting the top half on sky.
        return [(left + right) / 2, (top + bottom) / 2, min(h, H_world, W_world / self.aspect)]

    def _plan_camera(self, duration: float) -> list[dict]:
        beats = sorted(self.beats, key=lambda b: b.start)
        shots: list[dict] = []
        on_stage = [a for a in self.state if self._on_stage(a)] or list(self.state)
        lines_seen = 0
        for i, b in enumerate(beats):
            kind = "two"
            speaker = b.speaker
            explicit = b.camera
            if explicit:
                parts = explicit.split()
                kind = parts[0]
                if len(parts) > 1:
                    speaker = self._speaker(parts[1]) or speaker
            elif i == 0 or b.kind == "narration":
                kind = "wide"
            elif b.kind == "line":
                lines_seen += 1
                # first exchange in a two-shot, then shot / reverse-shot; strong emotion earns a close-up
                if b.emotion in ("distressed", "sad", "surprised", "relieved"):
                    kind = "close"
                elif lines_seen > 1:
                    kind = "medium"
            elif b.kind == "action":
                kind = "two"
            actors = b.actors or on_stage
            cam = self._frame(kind if kind in ("wide", "close", "medium", "two") else "two", actors, b.points, b.start, b.end, speaker)
            shot = {"start": b.start, "end": b.end, "camera": [round(v, 2) for v in cam], "type": kind, "beat": b.kind}
            if b.kind == "action" and b.points:
                end_cam = self._frame("two", actors, b.points, b.end, b.end)
                if abs(end_cam[0] - cam[0]) > cam[2] * self.aspect * 0.25:
                    shot["to"] = [round(v, 2) for v in end_cam]   # follow the action with a pan
            shots.append(shot)
        if not shots:
            shots = [{"start": 0.0, "end": duration, "camera": self._frame("wide", on_stage, [], 0, duration), "type": "wide", "beat": "establish"}]
        # contiguous coverage: each shot runs until the next one starts
        shots[0]["start"] = 0.0
        merged: list[dict] = []
        for s in shots:
            if merged and (s["start"] - merged[-1]["start"] < 1.2 or (s["type"] == merged[-1]["type"] and s["camera"] == merged[-1]["camera"])):
                if s["start"] - merged[-1]["start"] < 1.2 and "to" in s and "to" not in merged[-1]:
                    merged[-1]["to"] = s["to"]
                continue
            merged.append(dict(s))
        for a, b in zip(merged, merged[1:]):
            a["end"] = b["start"]
        merged[-1]["end"] = duration
        for s in merged:
            s["start"], s["end"] = round(s["start"], 4), round(s["end"], 4)
        merged = [s for s in merged if s["end"] > s["start"]]
        for a, b in zip(merged, merged[1:]):
            b["start"] = a["end"]
        merged[0]["start"] = 0.0
        merged[-1]["end"] = duration
        return merged
