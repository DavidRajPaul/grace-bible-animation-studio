"""Original modular side-view cel-art prototype, not approved production art.
All components have local pivots; no complete illustration or cropped reference.
"""
import json, math, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import motion
FAMILY='adult_side_v1'
RECIPES={'worker':dict(family=FAMILY,palette='amber',face='angular',hair='curly',garment='vest'),'traveller':dict(family=FAMILY,palette='olive',face='round',hair='wavy',garment='wrap')}
PALETTES={'amber':('#edb17d','#bd754c','#513323','#956143','#a65b3e','#713928','#efdbaf','#d5a153'),'olive':('#d9a16f','#a96847','#332b2c','#69514a','#567d73','#32554d','#e4d7b3','#c9ac68')}
OPTIONS={'family':{FAMILY},'palette':set(PALETTES),'face':{'angular','round'},'hair':{'curly','wavy'},'garment':{'vest','wrap'}}
INK='#52382d'
ORDER=['far_thigh','far_shin','far_foot','far_upper','far_fore','far_hand','near_thigh','near_shin','near_foot','hem','torso','neck','head','hair','near_upper','near_fore','near_hand']
def validate(r):
    if not isinstance(r,dict) or set(r)!=set(OPTIONS):raise ValueError('invalid recipe fields')
    for k,v in r.items():
        if not isinstance(v,str) or v not in OPTIONS[k]:raise ValueError('incompatible '+k)
    return dict(r)
def path(d,f='none',s=INK,w=1.6):return f'<path d="{d}" fill="{f}" stroke="{s}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'
def oval(x,y,rx,ry,f,s='none'):return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{f}" stroke="{s}"/>'
def parts(recipe):
    r=validate(recipe);skin,shade,hair,hl,cloth,cd,lin,trim=PALETTES[r['palette']];out={}
    def add(n,parent,box,art):
        x,y,w,h=box;out[n]={'parent':parent,'box':box,'z':ORDER.index(n),'art':art,'svg':f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{x} {y} {w} {h}">{art}</svg>'}
    for side in ('far','near'):
        s=shade if side=='far' else skin
        add(side+'_thigh','pelvis',(-13,-19,117,38),path('M-9 -10 Q-4 -17 14 -15 L70 -12 Q99 -11 101 0 Q102 12 85 13 L12 15 Q-12 16 -9 -10Z',s)+path('M8 8 Q48 4 82 9','none',shade,2))
        add(side+'_shin',side+'_thigh',(-13,-16,114,32),path('M-8 -9 Q-5 -14 12 -12 L78 -9 Q98 -7 98 2 Q95 11 79 10 L15 13 Q-12 14 -8 -9Z',s)+path('M10 8 Q44 4 78 7','none',shade,1.8))
        add(side+'_foot',side+'_shin',(-15,-15,47,32),path('M-11 -11 Q-5 -13 2 -8 L5 0 Q18 2 27 7 Q30 10 29 14 H-13 L-12 2Z',s)+path('M-13 10 H29 V15 H-13Z','#64452f')+path('M-7 -6 L5 9 L11 9 L0 -8Z','#81543b')+path('M15 3 Q19 1 23 5 L23 10 H17Z','#81543b'))
        sleeve=path('M-7 -12 Q6 -18 21 -14 L37 -10 L34 12 Q12 15 -8 11Z',lin)+path('M29 -11 L35 -10 L33 12 L27 13Z',trim,'none') if r['garment']=='vest' else path('M-9 -13 Q9 -20 30 -16 L46 -15 L43 15 Q17 18 -8 11Z',cloth)+path('M37 -16 L45 -15 L43 15 L35 15Z',trim,'none')
        add(side+'_upper','torso',(-14,-22,78,44),path('M-8 -9 Q-12 -15 10 -14 L42 -11 Q59 -10 60 0 Q58 11 44 11 L9 13 Q-11 14 -8 -9Z',s)+sleeve)
        add(side+'_fore',side+'_upper',(-11,-14,70,28),path('M-7 -9 Q0 -13 12 -10 L39 -8 Q54 -7 56 0 Q54 8 40 8 L8 11 Q-9 12 -7 -9Z',s)+path('M6 7 Q28 4 43 6','none',shade,1.5))
        add(side+'_hand',side+'_fore',(-9,-12,34,27),path('M-5 -7 Q2 -10 9 -7 L18 -5 Q24 0 19 6 L13 10 Q10 14 6 10 L0 8 Q-8 4 -5 -7Z',s)+path('M9 -5 Q16 0 10 4 M12 5 L15 7','none',shade,1.4))
    common=path('M-15 -80 Q-3 -91 18 -79 L22 -52 Q16 -21 20 -4 L-22 -4 Q-18 -27 -23 -51Z',lin)+path('M-11 -75 L1 -62 L13 -76 M0 -62 Q-2 -39 5 -26','none','#b59773',1.6)
    if r['garment']=='vest':
        bod=common+path('M-16 -82 Q-25 -71 -24 -49 L-19 -7 L-3 -8 L-9 -47 Q-10 -64 -5 -77Z',cloth)+path('M16 -80 L23 -62 L22 -8 H10 Q9 -43 12 -59Z',cloth)+path('M-19 -52 L-14 -12 M17 -52 L18 -15','none',cd,1.7)
        hem=path('M-22 -7 L21 -7 Q22 13 32 36 Q12 42 -25 37 Q-18 15 -22 -7Z',lin)+path('M-14 5 L-11 30 M15 3 L21 31','none','#b59773',1.5)
    else:
        bod=common+path('M-18 -83 L20 -75 L18 -55 L-12 -31 L-18 -7 L19 -7 L23 -51 Q28 -72 12 -82Z',cloth)+path('M-13 -75 L18 -56 L-13 -32','none',trim,3)+path('M5 -29 L17 -14','none',cd,2)
        hem=path('M-23 -7 L22 -7 Q22 10 36 26 L9 41 L-33 30 Q-21 13 -23 -7Z',cloth)+path('M-30 28 L9 38 L34 24','none',trim,3)+path('M-16 0 L-9 26 M11 2 L20 24','none',cd,1.7)
    add('hem','pelvis',(-42,-12,85,57),hem)
    add('torso','pelvis',(-34,-91,69,97),bod+path('M-23 -10 Q0 -6 22 -10 L22 -3 Q0 2 -23 -3Z','#79543a')+path('M-3 -10 L4 -11 L7 -3 L0 0Z',trim))
    add('neck','torso',(-15,-24,31,43),path('M-10 -19 L10 -18 L11 7 Q5 16 -9 10Z',skin)+path('M-10 -12 Q0 -7 8 -12 L9 -18 H-10Z',shade,'none'))
    fp='M-26 -24 Q-14 -40 6 -34 Q24 -30 26 -9 L32 0 L27 5 L30 10 Q27 14 23 14 L24 20 Q20 35 2 34 Q-19 33 -25 13Z' if r['face']=='angular' else 'M-27 -25 Q-11 -40 8 -34 Q26 -27 25 -7 L33 1 Q34 5 25 8 L27 13 Q25 29 10 34 Q-14 40 -24 18Z'
    add('head','neck',(-39,-46,80,88),path(fp,skin)+path('M-25 -12 Q-18 4 -18 17 Q-13 29 6 33 Q-19 39 -25 13Z',shade,'none')+path('M12 -13 Q18 -17 23 -12 Q24 -4 15 -4 Q10 -7 12 -13Z','#fff3da')+oval(20,-9,3.4,4.3,'#342927')+oval(21,-11,1.2,1.2,'#fff')+path('M10 -20 Q17 -24 24 -19','none',hair,3)+path('M23 17 Q27 18 29 15','none','#864c39',1.9)+oval(-17,1,7,9,skin,INK)+path('M-19 -2 Q-12 -5 -15 5','none',shade,1.6))
    hp='M-32 11 Q-40 -1 -34 -12 Q-42 -23 -30 -30 Q-31 -43 -15 -40 Q-3 -48 6 -40 Q19 -45 24 -34 Q36 -31 28 -19 Q16 -28 6 -22 Q-1 -29 -9 -18 Q-18 -19 -20 -5 L-24 14 Q-28 18 -32 11Z' if r['hair']=='curly' else 'M-32 12 Q-38 -6 -32 -26 Q-25 -44 -6 -43 Q16 -47 29 -29 Q34 -21 25 -17 Q20 -32 5 -28 Q-5 -19 -13 -14 Q-20 -1 -19 14 L-26 25 Q-35 22 -32 12Z'
    add('hair','head',(-43,-49,85,90),path(hp,hair)+path('M-29 -22 Q-14 -38 3 -36 M-27 -9 Q-24 -21 -13 -24 M5 -38 Q18 -39 24 -28','none',hl,2.3))
    return out

def frame(p,o):
    def xy(v):return [round(o[0]+200*(v[0]-p['root']),6),round(o[1]+200*v[1],6)]
    def ang(a,b):return math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
    q={}
    def put(n,v,a):q[n]=[*xy(v),round(a,6)]
    for j,s in enumerate(('far','near')):
        leg=p['legs'][j];a,b,c=leg['points'];put(s+'_thigh',a,ang(a,b));put(s+'_shin',b,ang(b,c));put(s+'_foot',c,leg['pitch'])
        a,b,c=p['arms'][j]['points'];put(s+'_upper',a,ang(a,b));put(s+'_fore',b,ang(b,c));put(s+'_hand',c,ang(b,c))
    hip,waist,chest,neck,head=p['body']['points'];put('pelvis',hip,0);put('hem',hip,p['body']['hem_sway']*.65);put('torso',hip,ang(hip,chest)+90);put('neck',neck,p['body']['head_pitch']);put('head',head,p['body']['head_pitch']);put('hair',head,p['body']['head_pitch']);return q

def export(dest):
    actors=[{'id':n,'recipe':r,'parts':parts(r)} for n,r in RECIPES.items()];data={'version':1,'family':FAMILY,'fps':30,'actors':actors,'clips':[]}
    for g in motion.GAITS:data['clips'].append({'name':g.name,'frames':[[frame(motion.gait_pose(g,i/30),o) for o in ((330,465),(690,465))] for i in range(90)]})
    Path(dest).write_text(json.dumps(data,separators=(',',':')));return data
if __name__=='__main__':export(sys.argv[1])
