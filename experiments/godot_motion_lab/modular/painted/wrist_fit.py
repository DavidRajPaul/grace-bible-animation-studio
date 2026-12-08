"""Family-calibrated concealed wrist overlap for existing illustrated hands."""
import json
from pathlib import Path
from shared_fit import align_socket,fade_attachment
import numpy as np

def calibration():return json.loads(Path(__file__).with_name('wrist_fit.json').read_text())

def prepare(assets,config=None):
    config=config or calibration();result=dict(assets)
    for asset,fit in config['hands'].items():
        a=fade_attachment(assets[asset],fit['fade_start'],fit['fade_end'])
        result[asset+'_wrist_fit']=a
    return result

def correct_layers(layers,profile,config=None):
    c=config or calibration()
    if profile['asset_family']!=c['asset_family']:raise ValueError('uncalibrated hand family')
    out=[]
    for layer in layers:
        l=dict(layer,m=list(layer['m']));asset=l['asset']
        if l['name'] in ('hand0','hand1') and asset in c['hands']:
            f=c['hands'][asset];l['m']=align_socket(l['m'],f['old'],f['new']);l['asset']=asset+'_wrist_fit'
        out.append(l)
    return out
