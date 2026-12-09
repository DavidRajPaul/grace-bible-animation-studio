"""Reusable vector drawing components for directional lab review.
These calibrated curves are review-required art, not approved replacements for
legacy painted heads. All visible skin references one SkinMaterial instance.
"""
from dataclasses import dataclass
import math
from directional_material import color, blend, SkinMaterial

@dataclass(frozen=True)
class Appearance:
    hair: str = 'waves'
    beard: str = 'none'
    jaw: float = .86
    age_detail: bool = False
    def __post_init__(self):
        if self.hair not in ('curls','waves','braids','short') or self.beard not in ('none','short','full'):
            raise ValueError('unknown reusable facial component')
        if not .68 <= self.jaw <= 1.08:raise ValueError('jaw proportions')

@dataclass(frozen=True)
class Accessory:
    kind: str
    color: str
    size: float=1.
    length: float=1.
    def __post_init__(self):
        if self.kind not in ('headband','veil','belt'):raise ValueError('unsupported accessory')
        object.__setattr__(self,'color',color(self.color))
        if not all(math.isfinite(v) and .5<=v<=1.5 for v in (self.size,self.length)):raise ValueError('accessory dimensions')
    @property
    def socket(self):return 'waist' if self.kind=='belt' else 'head'

def accessories_for(options):
    acc=tuple(Accessory(**o) if isinstance(o,dict) else o for o in options)
    if any(not isinstance(a,Accessory) for a in acc) or len({a.kind for a in acc})!=len(acc):raise ValueError('duplicate/invalid accessory')
    return {a.kind:a for a in acc}

def path(d,c,ink='none',w=1.45):
    return f'<path d="{d}" fill="{c}" stroke="{ink}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'

def ellipse(x,y,rx,ry,c,ink='none',w=1.):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{c}" stroke="{ink}" stroke-width="{w}"/>'

def neck_svg(x,y,hh,hw,skin,view):
    # Chin overlaps neck; bottom overlaps the collar. No separate neck outline
    # across the top/bottom attachment, only the exposed side edge.
    half=hw*(.21 if view=='front' else .19)
    d=f'M{x-half*.85},{y-hh*.24} Q{x-half},{y-hh*.04} {x-half*1.52},{y+hh*.34} L{x+half*1.52},{y+hh*.34} Q{x+half},{y-hh*.04} {x+half*.85},{y-hh*.24} Z'
    return path(d,skin.base)+path(f'M{x-half*.85},{y-hh*.24} Q{x-half},{y-hh*.04} {x-half*1.52},{y+hh*.34}','none',skin.outline,.9)

def head_svg(x,y,hh,hw,skin,pal,view,appearance,accessories,phase=0.,layer='all'):
    if view not in ('front','side_right'):raise ValueError('directional art not registered')
    a=appearance; acc=accessories; ink=skin.outline; hair=color(pal['hair']); hs=blend(hair,'#241815',.26); hl=blend(hair,'#f5d1a0',.28)
    s=skin.base; sh=skin.shadow; hi=skin.highlight; out=[]
    def P(d,c,st=ink,w=1.5):out.append(path(d,c,st,w))
    def E(x,y,rx,ry,c,st='none',w=1):out.append(ellipse(x,y,rx,ry,c,st,w))
    # Explicit back/face/front layers. Hanging veil/tails behind face; top
    # wrap and band are drawn once after hair. No entire-head redraw.
    veil=acc.get('veil'); band=acc.get('headband')
    side=view=='side_right'; sway=math.sin(phase-.6)*3
    if veil:
        v=veil.color; l=veil.length; width=veil.size; e=blend(v,ink,.26)
        if side:
            P(f'M-34,10 Q-59,21 -52,54 Q-50,82 {-42+sway},{95+25*l} Q-21,{105+12*l} -8,81 L-8,18 Z',v,e)
            P(f'M-40,26 Q-48,63 {-38+sway},{89+22*l}','none',blend(v,ink,.20),1.3)
        else:
            q=48*width;end=91+26*l
            P(f'M{-q*.62},9 Q{-q-7},27 {-q},65 Q{-q-5+sway},{end-18} {-q*.66+sway},{end} L{q*.66+sway},{end} Q{q+sway},{end-15} {q},65 Q{q+7},27 {q*.62},9 Z',v,e)
            for sign in (-1,1):P(f'M{sign*q*.82},32 Q{sign*q*.98},73 {sign*q*.7+sway},{end-4}','none',blend(v,ink,.18),1.4)
    if band:
        tail=band.color; l=band.length
        if side:P(f'M-43,29 Q-57,45 {-49+sway},{50+18*l} L{-57+sway},{47+20*l} Q-63,37 -43,25 Z',tail,ink)
        else:P(f'M40,24 Q52,43 {43+sway},{49+17*l} L{36+sway},{51+20*l} Q44,42 37,27 Z',tail,ink)
    # Rear hair volume and braid silhouettes, using reusable substitutions.
    if side:
        P('M-32,77 C-50,69 -55,44 -48,24 C-42,7 -26,0 -7,2 C19,-2 36,13 38,30 L26,60 Q5,88 -32,77 Z',hs)
        if a.hair in ('waves','braids'):
            P('M-38,34 Q-52,48 -44,70 Q-53,86 -38,97 Q-40,108 -24,112 L-12,83 Q-24,64 -18,42 Z',hair)
    else:
        P('M-41,68 C-56,54 -54,29 -43,15 C-30,-3 27,-5 43,15 C55,31 54,54 41,68 L28,81 L-28,81 Z',hs)
        if a.hair in ('waves','braids'):
            for sign in (-1,1):
                P(f'M{sign*32},34 Q{sign*53},50 {sign*43},66 Q{sign*53},82 {sign*37},92 Q{sign*38},106 {sign*21},108 L{sign*17},66 Z',hair)
    back=''.join(out);out=[]
    # Face paths: direction-specific drawings, not a squeezed front view.
    j=34*a.jaw
    if side:
        P(f'M-21,26 C-13,10 18,11 30,25 Q37,33 35,45 Q40,51 46,57 Q49,62 40,65 L36,65 Q39,70 35,73 Q36,82 {j*.67},88 Q5,95 -11,84 Q-24,73 -30,56 Q-38,41 -21,26 Z',s)
        P('M-28,44 Q-36,48 -30,60 Q-26,67 -18,61 Q-15,53 -20,48 Z',s)
        P('M-27,51 Q-22,48 -22,58','none',sh,1.5)
        P('M-17,77 Q7,91 29,78 Q23,90 7,90 Q-10,91 -17,77 Z',blend(s,sh,.31),'none')
        P('M12,45 Q23,35 34,43 Q26,54 15,51 Z','#fff7e6',ink,1.1)
        E(27,45.6,4.7,5.3,blend(hair,'#20150f',.3)); E(28.5,44,1.3,1.3,'#fff8e9')
        P('M11,37 Q23,31 33,35','none',hair,2.9)
        P('M34,47 Q36,55 44,59 Q41,62 36,62','none',sh,1.25)
        P('M25,69 Q32,71 36,68','none',ink,1.4)
        P('M14,70 Q20,68 25,69','none',blend(sh,s,.25),1.2)
        if a.beard!='none':
            bot=96 if a.beard=='full' else 88
            P(f'M-17,57 Q-6,66 7,66 Q18,61 29,65 Q31,68 36,69 Q40,77 32,87 Q24,{bot} 7,{bot} Q-11,92 -20,75 Z',hair)
            P('M14,70 Q24,74 34,70','none',hs,1.8)
            P(f'M-8,77 Q4,85 11,{bot-5} M9,78 Q22,85 27,{bot-6}','none',hl,1.1)
        if a.age_detail:
            P('M5,28 Q18,25 30,30 M10,54 L4,57 M7,58 L3,61','none',blend(sh,s,.3),1.1)
        # Forelock joins rear hair, leaves eye/forehead visible.
        if a.hair=='curls':
            P('M-40,45 C-53,36 -50,20 -40,18 C-43,8 -28,2 -19,8 C-12,-2 2,0 8,7 C23,1 37,10 37,22 Q35,32 27,32 Q23,17 9,25 Q2,36 -10,29 Q-25,30 -26,46 L-31,48 Z',hair)
            P('M-42,30 Q-33,18 -25,24 M-20,13 Q-9,8 -4,17 M8,13 Q22,6 28,19','none',hl,2)
        else:
            P('M-42,48 C-50,26 -38,7 -17,6 C4,-3 32,8 37,24 Q18,18 5,28 Q-8,38 -24,34 L-28,50 Z',hair)
            P('M-38,26 Q-21,9 3,14 M-26,30 Q-4,12 23,18','none',hl,1.8)
    else:
        for sign in (-1,1):
            P(f'M{sign*34},42 Q{sign*46},35 {sign*45},53 Q{sign*44},65 {sign*35},62 Z',s)
            P(f'M{sign*39},46 Q{sign*44},48 {sign*39},56','none',sh,1.4)
        P(f'M-36,27 C-32,8 32,8 36,27 Q43,44 36,65 Q{j},80 18,87 Q0,96 -18,87 Q{-j},80 -36,65 Q-43,44 -36,27 Z',s)
        P(f'M-34,60 Q-27,79 -13,84 Q0,89 13,84 Q27,79 34,60 Q{j},82 15,89 Q0,94 -15,89 Q{-j},82 -34,60 Z',blend(s,sh,.29),'none')
        P('M-23,29 Q0,23 23,29 Q2,25 -23,29 Z',hi,'none')
        for sign in (-1,1):
            # individual eye shapes with upper lid, iris and catchlight
            ex=sign*17
            P(f'M{ex-11},45 Q{ex},36 {ex+11},45 Q{ex},54 {ex-11},45 Z','#fff8ea',ink,1.1)
            E(ex+1,45,4.6,5.4,blend(hair,'#241811',.3)); E(ex+2,43.5,1.35,1.35,'#fff8ea')
            P(f'M{ex-11},45 Q{ex},36 {ex+11},45','none',ink,1.8)
            P(f'M{ex-11},35 Q{ex},29 {ex+10},34','none',hair,2.7)
        P('M-3,46 Q-5,54 -7,59 Q0,63 7,59','none',sh,1.45)
        P('M-5,64 Q0,65 5,64','none',blend(sh,s,.25),1.0)
        P('M-12,72 Q0,77 12,72','none',ink,1.5)
        P('M-5,78 Q0,80 5,78','none',sh,1.0)
        if a.beard!='none':
            bot=98 if a.beard=='full' else 90
            P(f'M-35,56 Q-29,69 -16,68 Q-9,62 0,66 Q9,62 16,68 Q29,69 35,56 L32,77 Q24,{bot} 0,{bot} Q-24,{bot} -32,77 Z',hair)
            P('M-13,72 Q0,78 13,72','none',hs,1.8)
            P(f'M-24,79 Q-20,86 -14,{bot-6} M0,83 L0,{bot-4} M24,79 Q20,86 14,{bot-6}','none',hl,1.1)
        if a.age_detail:
            P('M-22,25 Q0,20 22,25 M-32,50 l-5,3 M32,50 l5,3 M-26,58 l-5,3 M26,58 l5,3','none',blend(sh,s,.24),1.1)
        if a.hair=='curls':
            P('M-42,49 C-51,38 -48,22 -38,17 C-43,8 -28,1 -19,8 C-12,-3 2,-3 8,5 C18,-1 31,4 32,11 C44,11 50,23 43,34 L39,49 L32,36 Q26,21 13,29 Q1,38 -9,29 Q-23,20 -32,36 L-39,49 Z',hair)
            P('M-39,29 Q-31,16 -23,24 M-17,12 Q-5,6 0,17 M10,12 Q24,6 31,20 M33,25 Q40,20 41,30','none',hl,2)
        else:
            P('M-42,48 C-49,29 -40,8 -16,5 C-2,-1 23,2 35,14 Q49,25 42,48 L35,36 Q27,18 7,25 Q-15,41 -30,32 L-36,48 Z',hair)
            P('M-38,26 Q-23,8 2,13 M-23,30 Q-4,12 23,15 M22,18 Q34,23 37,34','none',hl,1.8)
        if a.hair=='braids':
            for sign in (-1,1):
                for k in range(4):
                    E(sign*(37-k*.9),69+k*8,6.5-k*.4,7,hair,ink,1.05)
                P(f'M{sign*30},98 l{sign*8},0','none',pal['trim'],3)
    if veil:
        v=veil.color; e=blend(v,ink,.24); light=blend(v,'#fff3dc',.32)
        if side:
            P('M-47,30 C-44,9 -20,-4 3,2 Q27,4 35,20 Q9,9 -15,19 Q-33,26 -40,45 Z',v,e)
            P('M-41,25 Q-19,3 9,10 Q23,12 31,19','none',light,2)
        else:
            P('M-47,38 C-47,11 -26,-2 0,0 C26,-2 47,11 47,38 L39,42 Q34,16 0,15 Q-34,16 -39,42 Z',v,e)
            P('M-41,29 Q-34,5 0,7 Q34,5 41,29','none',light,2)
    if band:
        c=band.color; h=7*band.size; e=blend(c,ink,.28); light=blend(c,'#fff0c4',.35)
        if side:
            P(f'M-46,27 Q-9,11 37,19 L36,{19+h} Q-9,{11+h} -44,{27+h} Z',c,e)
            P(f'M-42,{28+h*.42} Q-6,{13+h*.42} 34,{20+h*.42}','none',light,1.7)
        else:
            P(f'M-44,24 Q0,11 44,24 L43,{24+h} Q0,{11+h} -43,{24+h} Z',c,e)
            P(f'M-42,{25+h*.4} Q0,{12+h*.4} 42,{25+h*.4}','none',light,1.7)
    # Width/height are calibrated in metres before this drawing transform.
    if layer not in ('all','back','front'):raise ValueError('invalid head layer')
    content=(back if layer in ('all','back') else '')+(''.join(out) if layer in ('all','front') else '')
    return f'<g transform="translate({x:.3f},{y-hh:.3f}) scale({hw/100:.5f},{hh/100:.5f})">'+content+'</g>'
