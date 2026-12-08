"""Family-calibrated concealed wrist overlap for existing illustrated hands."""
import json
from pathlib import Path
from body_fit import point
import numpy as np

def calibration():return json.loads(Path(__file__).with_name('wrist_fit.json').read_text())

def prepare(assets,config=None):
    config=config or calibration();result=dict(assets)
    for asset,fit in config['hands'].items():
        a=assets[asset].copy();y=np.arange(a.shape[0])[:,None,None]
        a*=np.clip((y-fit['fade_start'])/(fit['fade_end']-fit['fade_start']),0,1)
        result[asset+'_wrist_fit']=a
    return result

def correct_layers(layers,profile,config=None):
    c=config or calibration()
    if profile['asset_family']!=c['asset_family']:raise ValueError('uncalibrated hand family')
    out=[]
    for layer in layers:
        l=dict(layer,m=list(layer['m']));asset=l['asset']
        if l['name'] in ('hand0','hand1') and asset in c['hands']:
            f=c['hands'][asset];old=point(l['m'],f['old']);new=point(l['m'],f['new']);l['m'][2]+=old[0]-new[0];l['m'][5]+=old[1]-new[1];l['asset']=asset+'_wrist_fit'
        out.append(l)
    return out
