"""Fail-closed family/view registration; independent of character names."""
import json
from pathlib import Path
from dataclasses import dataclass
from shared_fit import Family,positive,pair,finite
from continuous_garment import Garment
REQUIRED={'head','torso','arm','leg','hand','foot','garment'}
@dataclass(frozen=True)
class Registered:
    family: Family
    view: str
    art_status: str
    sockets: dict
    wardrobe: dict
    gait: dict
    art: dict
    gaits: dict

def register(data):
    f=Family(**data['metric']);view=data['view'];status=data['art_status']
    if view not in ('side_right','side_left','front','three_quarter_right','three_quarter_left','rear') or status not in ('diagnostic','review_required','approved'):raise ValueError('view/status')
    sockets=data['sockets'];art=data['art'];wardrobe=data['wardrobe'];gait=data['gait']
    if set(sockets)!={'hip','shoulder','neck','wrist','ankle'}:raise ValueError('missing sockets')
    for v in sockets.values():pair(v)
    if set(art)!=REQUIRED:raise ValueError('missing artwork slots')
    for slot,part in art.items():
        if part['family']!=f.id or part['view']!=view or not isinstance(part['asset'],str) or not part['asset']:raise ValueError('incompatible artwork')
    if wardrobe['family']!=f.id or wardrobe['view']!=view:raise ValueError('incompatible wardrobe')
    Garment(**wardrobe['geometry'])
    gaits=data.get('gaits',{'walk':gait})
    if gaits.get('walk')!=gait:raise ValueError('default gait mismatch')
    for mode,profile in gaits.items():
        if mode not in ('slow','walk','brisk','run'):raise ValueError('unknown gait mode')
        for key in ('speed','stride','lift','heel','toe','foot_heel','foot_toe','ankle_height','hip_twist','load','lean','swing'):
            if not positive(profile[key]):raise ValueError('invalid gait '+key)
        duty=profile['duty']
        if not finite(duty) or not (0<duty<.5 if mode=='run' else .5<=duty<1):raise ValueError('invalid gait duty')
        if profile['stride']*duty/2>=f.thigh_m+f.shin_m:raise ValueError('unreachable stride')
    if set(wardrobe['sway'])!=set(gaits):raise ValueError('missing garment sway profile')
    for cfg in wardrobe['sway'].values():
        if not all(finite(cfg[k]) and abs(cfg[k])<=30 for k in ('bias_deg','amplitude_deg')):raise ValueError('invalid sway')
    return Registered(f,view,status,sockets,wardrobe,gait,art,gaits)

def asset_paths(record,root):
    root=Path(root).resolve();paths={}
    for slot,part in record.art.items():
        p=(root/part['asset']).resolve()
        if root not in p.parents or not p.is_file():raise ValueError('missing or unsafe asset '+slot)
        paths[slot]=p
    return paths

def load(path):
    records={}
    for data in json.loads(Path(path).read_text()):
        r=register(data);key=(r.family.id,r.view)
        if key in records:raise ValueError('duplicate family/view')
        records[key]=r
    return records

def require(records,family,view,production=False):
    try:r=records[family,view]
    except KeyError:raise ValueError('unregistered family/view') from None
    if production and r.art_status!='approved':raise ValueError('art not approved')
    return r
