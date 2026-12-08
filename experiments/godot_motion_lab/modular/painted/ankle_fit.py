"""Concealed ankle cuff calibration. Preserve sole contact and foot transforms."""
import json
from pathlib import Path
from shared_fit import fade_attachment

def prepare(assets,profile,config=None):
    c=config or json.loads(Path(__file__).with_name('ankle_fit.json').read_text())
    if c['asset_family']!=profile['asset_family']:raise ValueError('uncalibrated ankle family')
    asset=c['asset'];out=dict(assets);out[asset]=fade_attachment(assets[asset],c['fade_start'],c['fade_end']);return out
