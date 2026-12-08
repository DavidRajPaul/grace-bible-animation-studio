"""Side-view shoulder calibration; preserve arm-chain geometry and artwork.
The torso affine maps a calibrated local offset into screen space; no gait changes.
"""
import json, math
from pathlib import Path
from shared_fit import translate_chain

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
    names={f'{part}{i}' for part in ('sleeve','forearm','hand') for i in range(2)}
    return translate_chain(layers,names,torso,c['baseline_socket_px'],c['corrected_socket_px'])
