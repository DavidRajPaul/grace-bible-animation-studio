"""Shared, validated anatomy material. Directional art may reference it by slot.
Painted legacy heads lack semantic skin masks and are not certified by this contract.
"""
from dataclasses import dataclass
import math,re

HEX=re.compile(r'#[0-9a-fA-F]{6}\Z')
def color(c):
    if not isinstance(c,str) or not HEX.fullmatch(c): raise ValueError('invalid RGB material')
    return c.lower()
def blend(a,b,t):
    a,b=color(a),color(b)
    if not math.isfinite(t) or not 0<=t<=1:raise ValueError('invalid material mix')
    return '#'+''.join(f'{round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t):02x}' for i in (1,3,5))

@dataclass(frozen=True)
class SkinMaterial:
    base: str
    shadow: str
    highlight: str
    outline: str
    ambient: float=.22
    def __post_init__(self):
        for k in ('base','shadow','highlight','outline'):object.__setattr__(self,k,color(getattr(self,k)))
        if not math.isfinite(self.ambient) or not 0<=self.ambient<=1:raise ValueError('invalid ambient')
    @classmethod
    def from_palette(cls,p):
        return cls(p['skin'],p['shade'],p.get('skin_highlight',blend(p['skin'],'#fff4d9',.28)),p['ink'])
    def distant(self):return blend(self.base,self.shadow,self.ambient)
    def stops(self,far=False):
        return ((0,self.shadow),(.48,self.distant() if far else self.base),(1,blend(self.highlight,self.shadow,.28 if far else .08)))
    def gradient(self,ident,far=False):
        if not re.fullmatch(r'[A-Za-z0-9_-]+',ident):raise ValueError('unsafe gradient ID')
        return f'<linearGradient id="{ident}">'+''.join(f'<stop offset="{o}" stop-color="{c}"/>' for o,c in self.stops(far))+'</linearGradient>'
