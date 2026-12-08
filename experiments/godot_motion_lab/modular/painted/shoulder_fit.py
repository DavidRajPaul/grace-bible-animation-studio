"""Side-view shoulder calibration; preserve arm-chain geometry and artwork.
The torso affine maps a calibrated local offset into screen space; no gait changes.
"""
import json, math
from pathlib import Path
from body_fit import point

def load_calibration(path=None):
    data=json.loads(Path(path or Path(__file__).with_name('shoulder_fit.json')).read_text())
    for key in ('baseline_socket_px','corrected_socket_px'):
        v=data[key]
        if len(v)!=2 or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in v):raise ValueError('invalid socket')
    return data

def correct_layers(layers, profile, calibration=None):
    c=calibration or load_calibration()
    if c['asset_family']!=profile['asset_family'] or c['baseline_socket_px']!=profile['fit']['shoulder_px']:
        raise ValueError('uncalibrated family or baseline')
    torso=next(l['m'] for l in layers if l['name']=='torso')
    old=point(torso,c['baseline_socket_px']);new=point(torso,c['corrected_socket_px'])
    dx,dy=new[0]-old[0],new[1]-old[1];out=[]
    for layer in layers:
        l=dict(layer,m=list(layer['m']))
        if l['name'] in {f'{part}{i}' for part in ('sleeve','forearm','hand') for i in range(2)}:
            l['m'][2]+=dx;l['m'][5]+=dy
        out.append(l)
    return out
