"""Deterministic reusable 2D material images; external diffuse maps optional.
Actor-relative pattern origin; not full mesh UVs or motion-stable cloth coordinates.
"""
import base64,io
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image,ImageFilter

@lru_cache(maxsize=128)
def tile(color, textile='linen', donor='', external=''):
    size=192; rng=np.random.default_rng(23 if textile=='linen' else 57)
    y,x=np.mgrid[:size,:size]; freq=4 if textile=='linen' else 7
    weave=.035*(np.sin(x*2*np.pi/freq)*np.cos(y*2*np.pi/freq))+.022*rng.normal(size=(size,size))
    noise=Image.fromarray(np.uint8(np.clip(128+rng.normal(0,34,(32,32)),0,255))).resize((size,size),Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(2))
    relief=(np.asarray(noise,dtype=float)-128)/128*.12+weave*.65
    src=external or donor
    if src:
        im=Image.open(src).convert('RGB')
        if not external: im=im.crop((90,96,155,192)) # interior of private painted vest
        g=np.asarray(im.convert('L').resize((size,size),Image.Resampling.BICUBIC),float)
        relief+=np.clip((g-g.mean())/max(g.std(),8),-2,2)*.024
    rgb=np.array([int(color[i:i+2],16) for i in (1,3,5)],float)
    # Low contrast so the material remains illustrated rather than photographic.
    out=np.uint8(np.clip(rgb[None,None,:]*(1+relief[...,None]),0,255)); b=io.BytesIO();Image.fromarray(out).save(b,format='PNG')
    return base64.b64encode(b.getvalue()).decode()

def pattern(tag,color,textile,donor='',external='',origin=(0,0)):
    data=tile(color,textile,donor,external)
    return (f'<defs><pattern id="{tag}" patternUnits="userSpaceOnUse" x="{origin[0]}" y="{origin[1]}" width="96" height="96"><image width="96" height="96" preserveAspectRatio="none" href="data:image/png;base64,{data}"/></pattern></defs>',f'url(#{tag})')


def overlay(tag, outline, color, textile, donor, bounds, opacity=.38):
    """Raster diffuse clipped to the exact garment contour, fitted local bounds."""
    x,y,w,h=bounds; data=tile(color,textile,donor)
    return f'<defs><clipPath id="{tag}"><path d="{outline}"/></clipPath></defs><g clip-path="url(#{tag})" opacity="{opacity}"><image x="{x}" y="{y}" width="{max(w,1)}" height="{max(h,1)}" preserveAspectRatio="none" href="data:image/png;base64,{data}"/></g>'
