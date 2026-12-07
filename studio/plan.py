"""Scene plans: the inspectable, editable intermediate form between a script and pixels.

A plan holds world-space staging (actor marks and facing), timed actions,
prop events, dialogue with audio/cue files, and camera shots. Plans can be
written by hand or produced by the script compiler; the renderer only ever
consumes plans. Cameras are stored as (centre x, centre y, height) in world
units, so one plan can render at 9:16 or 16:9 without restaging.
"""
from __future__ import annotations

from .geometry import ease_value
from .props import validate_events
from .validation import require, number, pair, safe_id

ACTION_TYPES = {"clip", "walk", "turn", "expression", "look", "reach"}


def validate_plan(plan: dict, characters: dict, clips, location, props: dict) -> dict:
    sid = plan.get("id")
    require(safe_id(sid), f"Invalid scene id {sid!r}")
    fps, dur = plan.get("fps"), plan.get("duration")
    require(type(fps) is int and 6 <= fps <= 60, f"{sid}: fps must be an integer 6-60")
    require(number(dur) and 0 < dur <= 1800, f"{sid}: invalid duration")
    actors = plan.get("actors", {})
    require(isinstance(actors, dict), f"{sid}: actors must be an object")
    for aid, a in actors.items():
        require(safe_id(aid), f"{sid}: invalid actor id {aid!r}")
        require(a.get("character") in characters, f"{sid}: actor {aid} uses unknown character {a.get('character')!r}")
        require(pair(a.get("mark")), f"{sid}: actor {aid} needs mark [x, y]")
        require(a.get("facing", 1) in (1, -1), f"{sid}: actor {aid} facing must be 1 or -1")
        require(number(a.get("scale", 1.0)) and a.get("scale", 1.0) > 0, f"{sid}: actor {aid} invalid scale")
    for i, a in enumerate(plan.get("actions", [])):
        where = f"{sid}.actions[{i}]"
        require(a.get("type") in ACTION_TYPES, f"{where}: unknown action {a.get('type')!r}")
        require(a.get("actor") in actors, f"{where}: unknown actor {a.get('actor')!r}")
        require(number(a.get("start")) and 0 <= a["start"] <= dur, f"{where}: start outside scene")
        if a["type"] == "clip":
            require(a.get("clip") in clips, f"{where}: unknown clip {a.get('clip')!r}")
        if a["type"] == "walk":
            require(number(a.get("to")), f"{where}: walk needs an x target")
        if a["type"] == "turn":
            require(a.get("facing") in (1, -1), f"{where}: turn needs facing 1 or -1")
        if a["type"] == "reach":
            require(number(a.get("end")) and a["end"] > a["start"], f"{where}: reach needs an end after start")
            tg = a.get("target")
            require(pair(tg) or (isinstance(tg, str) and tg in actors), f"{where}: reach target must be [x, y] or an actor")
        if a["type"] == "look":
            tg = a.get("target")
            require(pair(tg) or (isinstance(tg, str) and tg in actors), f"{where}: look target must be [x, y] or an actor")
    for name, p in plan.get("props", {}).items():
        require(safe_id(name) and p.get("prop") in props, f"{sid}: prop {name!r} uses unknown prop {p.get('prop')!r}")
        validate_events(name, p.get("events"), set(actors))
        for event in p["events"]:
            require(0 <= event["t"] <= dur, f"{sid}: prop {name} event outside scene")
            if event.get("worn"):
                require(event["type"] == "attach" and props[p["prop"]].wear is not None, f"{sid}: prop {name} has no wear slot")
    last = 0.0
    line_ids = set()
    for i, d in enumerate(plan.get("dialogue", [])):
        where = f"{sid}.dialogue[{i}]"
        require(safe_id(d.get("id")), f"{where}: invalid id")
        require(d["id"] not in line_ids, f"{where}: duplicate line id")
        line_ids.add(d["id"])
        require(d.get("actor") is None or d.get("actor") in actors, f"{where}: unknown speaker {d.get('actor')!r}")
        require(number(d.get("start")) and 0 <= d["start"] and d["start"] >= last, f"{where}: dialogue must be in time order")
        require(isinstance(d.get("text"), str) and d["text"].strip(), f"{where}: empty text")
        require(number(d.get("duration")) and d["duration"] > 0 and d["start"] + d["duration"] <= dur + 1e-6, f"{where}: line exceeds scene")
        last = d["start"] + d["duration"] - 1e-6
    shots = plan.get("shots")
    require(isinstance(shots, list) and shots, f"{sid}: no shots")
    t = 0.0
    for i, s in enumerate(shots):
        where = f"{sid}.shots[{i}]"
        require(number(s.get("start")) and number(s.get("end")) and abs(s["start"] - t) < 1e-6 and s["end"] > s["start"], f"{where}: shots must be contiguous")
        for k in ("camera", "to"):
            if k in s or k == "camera":
                c = s.get(k)
                require(pair(c, 3) and c[2] > 0, f"{where}: {k} must be [centre_x, centre_y, height]")
        t = s["end"]
    require(abs(t - dur) < 1e-6, f"{sid}: shots must cover the whole scene")
    return plan


def camera_at(plan: dict, t: float, aspect: float, world: tuple[float, float]) -> tuple[float, float, float, float]:
    """Camera rectangle (x, y, w, h) in world units at time t, clamped inside the world."""
    shots = plan["shots"]
    shot = next((s for s in shots if s["start"] <= t < s["end"]), shots[-1])
    c = shot["camera"]
    if "to" in shot:
        u = ease_value(shot.get("ease", "ease"), (t - shot["start"]) / (shot["end"] - shot["start"]))
        c = [a + (b - a) * u for a, b in zip(shot["camera"], shot["to"])]
    cx, cy, h = c
    W, H = world
    h = min(h, H, W / aspect)
    w = h * aspect
    x = min(max(cx - w / 2, 0.0), W - w)
    y = min(max(cy - h / 2, 0.0), H - h)
    return (x, y, w, h)
