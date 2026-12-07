"""Pure scene validation, audio provenance and timeline retiming helpers."""
import hashlib
import math
import re
from pathlib import Path
from copy import deepcopy

VIS = set('ABCDEFGHX')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def pair(value, size):
    return isinstance(value, list) and len(value) == size and all(number(x) for x in value)


def safe_id(value):
    return isinstance(value, str) and bool(re.fullmatch(r'[A-Za-z0-9_-]+', value))


def local_path(root, relative):
    p = (root / relative).resolve()
    require(p.is_relative_to(root.resolve()), f'Path escapes project: {relative}')
    return p


def validate_scene(scene, lines):
    """Validate a v0.2 scene. Malformed JSON (missing keys, wrong types) raises ValueError, not KeyError."""
    try:
        return _validate_scene(scene, lines)
    except (KeyError, TypeError, IndexError, AttributeError) as e:
        raise ValueError(f'Malformed scene: {e!r}') from e


def _validate_scene(scene, lines):
    duration, fps = scene['duration'], scene['fps']
    require(number(duration) and 0 < duration <= 3600, 'Invalid duration')
    require(type(fps) is int and 1 <= fps <= 60, 'Invalid fps')
    require(pair(scene['world']['size'], 2) and min(scene['world']['size']) > 0, 'Invalid world size')
    width, height = scene['world']['size']
    require(bool(scene['shots']), 'No camera shots')
    last = 0
    for shot in scene['shots']:
        start, end, cam = shot['start'], shot['end'], shot['camera']
        require(number(start) and number(end) and abs(start-last) < 1e-6 and end > start, 'Shot gaps, overlaps or invalid timing')
        require(pair(cam,4), 'Invalid camera rectangle')
        x,y,w,h = cam
        require(x>=0 and y>=0 and w>0 and h>0 and x+w<=width+1e-6 and y+h<=height+1e-6, 'Camera outside world')
        require(abs(w/h-9/16)<.005, 'Camera must be vertical 9:16')
        last = end
    require(abs(last-duration)<1e-6, 'Shot duration mismatch')
    require(bool(scene['actors']), 'No actors')
    for name, actor in scene['actors'].items():
        require(safe_id(name), 'Invalid actor identifier')
        require(pair(actor['root'],2) and pair(actor['foot_anchor'],2), 'Invalid actor anchor')
        require(0<=actor['root'][0]<=width and 0<=actor['root'][1]<=height, 'Actor outside world')
        require(number(actor['scale']) and actor['scale']>0 and number(actor['depth']) and type(actor['flip']) is bool, 'Invalid actor transform')
        for track in ('head','arm'):
            keys=scene['acting'][name][track]
            require(bool(keys) and all(pair(k,2) and 0<=k[0]<=duration+1e-6 for k in keys), 'Invalid keyframe')
            require(all(a[0]<b[0] for a,b in zip(keys,keys[1:])), 'Keyframe times must increase')
    last=-1; used=set()
    for cue in scene['dialogue']:
        ident, actor, start=cue['id'],cue['actor'],cue['start']
        require(safe_id(ident) and ident in lines and ident not in used, 'Unknown or duplicate dialogue ID')
        require(actor in scene['actors'] and lines[ident]['speaker']==actor, 'Dialogue speaker mismatch')
        require(number(start) and 0<=start<duration and start>last, 'Dialogue starts must increase')
        last=start;used.add(ident)
    return scene


def validate_cues(data, duration, *, release=False, wav=None, transcript=None):
    require(number(duration) and duration>0, 'Invalid audio duration')
    meta=data.get('metadata',{})
    if release:
        require(wav is not None and meta.get('engine')=='rhubarb' and meta.get('voice_engine')=='kokoro', 'Required speech/alignment provenance missing')
        require(meta.get('transcript')==transcript and meta.get('audio_sha256')==hashlib.sha256(Path(wav).read_bytes()).hexdigest(), 'Transcript or WAV checksum mismatch')
    raw=data.get('mouthCues',[])
    require(isinstance(raw,list) and bool(raw), 'Missing mouth cues')
    cleaned=[];last=0.; tolerance=.00001 if not release else .025
    for cue in raw:
        a,b,v=cue['start'],cue['end'],cue['value']
        require(number(a) and number(b) and 0<=a<=b<=duration+(.011 if release else .002) and v in VIS, 'Invalid mouth cue')
        require(a>=last-1e-6, 'Overlapping or unordered mouth cues')
        if release:
            require(b>a and abs(a-last)<=tolerance, 'Gap or zero-length cue in aligned speech')
        if b>a and a<duration:
            cleaned.append({'start':a,'end':min(b,duration),'value':v})
        last=b
    require(bool(cleaned),'No usable mouth cues')
    if release:
        require(abs(last-duration)<=tolerance, 'Alignment duration mismatch')
    return cleaned


def mouth_at(tracks, actor, t):
    for track in tracks:
        if track['actor']==actor and track['start']<=t<track['start']+track['duration']:
            local=t-track['start']
            for cue in track['cues']:
                if cue['start']<=local<cue['end']:
                    return cue['value']
    return 'X'


def retime(scene, original_durations, new_durations):
    """Preserve all non-dialogue gaps; stretch/compress only spoken intervals.

    All duration maps are keyed by unique line ID. No pilot-specific constants.
    """
    s=deepcopy(scene); segments=[]; previous_end=0.; shift=0.
    for line in s['dialogue']:
        ident=line['id']; start=line['start']; old=original_durations[ident]; new=new_durations[ident]
        require(number(old) and number(new) and min(old,new)>0, 'Invalid dialogue duration')
        require(start>=previous_end-1e-8 and start+old<=scene['duration']+1e-8, 'Source dialogue overlaps or exceeds scene')
        segments.append((start,start+old,shift,new/old))
        previous_end=start+old;shift+=new-old
    def remap(t):
        delta=0.
        for start,end,offset,ratio in segments:
            if t<start: return t+offset
            if t<=end: return start+offset+(t-start)*ratio
            delta=offset+(end-start)*(ratio-1)
        return t+delta
    for shot in s['shots']:
        shot['start'],shot['end']=remap(shot['start']),remap(shot['end'])
    for line in s['dialogue']:line['start']=remap(line['start'])
    for actor in s['acting'].values():
        for keys in actor.values():
            for key in keys:key[0]=remap(key[0])
    s['duration']=remap(s['duration'])
    return s
