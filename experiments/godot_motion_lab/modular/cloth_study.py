"""Independent modular garment/limb experiment. No reference-image extraction.
Run python cloth_study.py --out preview (CairoSVG, FFmpeg). Not production art.
"""
import math,json,argparse,subprocess
from pathlib import Path
from components import parts,RECIPES,PALETTES,path,oval,motion
S=218

def add(a,b):return (a[0]+b[0],a[1]+b[1])
def sub(a,b):return (a[0]-b[0],a[1]-b[1])
def mul(a,k):return (a[0]*k,a[1]*k)
def unit(a):return mul(a,1/math.hypot(*a))
def norm(a):return (-a[1],a[0])
def fmt(a):return f'{a[0]:.3f},{a[1]:.3f}'
def ang(a,b):return math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
def tr(art,p,a=0):return f'<g transform="translate({fmt(p)}) rotate({a:.3f})">{art}</g>'
def ribbon(a,b,c,ws,fill,shade):
    u=unit(sub(b,a));v=unit(sub(c,b));n=norm(u);m=norm(v);j=unit(add(n,m));d=max(.60,j[0]*n[0]+j[1]*n[1]);w0,w1,w2=ws
    left=[add(a,mul(n,w0)),add(b,mul(j,w1/d)),add(c,mul(m,w2))];right=[add(a,mul(n,-w0)),add(b,mul(j,-w1/d)),add(c,mul(m,-w2))]
    def corner(x,y,z):
        before=add(y,mul(unit(sub(x,y)),min(8,math.dist(x,y)*.3)));after=add(y,mul(unit(sub(z,y)),min(8,math.dist(z,y)*.3)))
        return f'L{fmt(before)} Q{fmt(y)} {fmt(after)} L{fmt(z)}'
    return path('M'+fmt(left[0])+corner(*left)+' L'+fmt(right[2])+corner(*right[::-1])+' Q'+fmt(add(a,mul(u,-5)))+' '+fmt(left[0])+'Z',fill)+path(f'M{fmt(add(a,mul(n,w0*.45)))} Q{fmt(add(b,mul(j,w1*.45)))} {fmt(add(c,mul(m,w2*.55)))}','none',shade,2)
def panel(hip,knee,side,length,cloth,trim,lag,phase):
    # separate front/back panels, fixed length and width. Anchor tracks pelvis; no knee-driven scale.
    tilt=math.radians(max(-25,min(25,ang(hip,knee)-90))*.60+lag*math.sin(phase-.75+side*.6));d=(-math.sin(tilt),math.cos(tilt));n=norm(d);a=add(hip,(side*10,-3));b=add(a,mul(d,length*.56));c=add(a,mul(d,length))
    def e(p,w):return add(p,mul(n,w))
    a0,a1=e(a,12),e(a,-12);b0,b1=e(b,15),e(b,-15);c0,c1=e(c,17),e(c,-17)
    art=path(f'M{fmt(a0)} Q{fmt(b0)} {fmt(c0)} Q{fmt(add(c,(0,3)))} {fmt(c1)} Q{fmt(b1)} {fmt(a1)}Z',cloth)+path(f'M{fmt(e(b,8))} Q{fmt(e(c,5))} {fmt(e(c,10))}','none',trim,1.8)+path(f'M{fmt(add(c0,mul(d,-5)))} Q{fmt(add(c,mul(d,-2)))} {fmt(add(c1,mul(d,-5)))}','none',trim,2.5)
    return art,dict(anchor=a,end=c,length=length,angle=math.degrees(tilt),halfwidth=17)
def actor(r,g,t,o):
    p=motion.gait_pose(g,t);skin,shade,hair,hl,cloth,cd,lin,trim=PALETTES[r['palette']];s=parts(r);phase=2*math.pi*t*g.speed/g.stride;long=r['garment']=='wrap'
    def xy(q):return (o[0]+S*(q[0]-p['root']),o[1]+S*q[1])
    hip,waist,chest,neck,head=map(xy,p['body']['points']);legs=[list(map(xy,l['points'])) for l in p['legs']];arms=[list(map(xy,a['points'])) for a in p['arms']]
    # Two genuinely different garment lengths. Split over-robe intentionally does not cover knees.
    length=80 if long else 47
    back,bm=panel(hip,legs[0][1],-1,length,cd,trim,3,phase);front,fm=panel(hip,legs[1][1],1,length,cloth if long else lin,trim,4,phase)
    def limb(j,isarm):
        far=j==0;col=shade if far else skin;key='far' if far else 'near'
        if isarm:
            a,b,c=arms[j];u=unit(sub(b,a));n=norm(u);w=14 if long else 13;cu=add(a,mul(u,32 if long else 24))
            sleeve=path(f'M{fmt(add(a,mul(n,w)))} Q{fmt(add(a,mul(u,-8)))} {fmt(add(a,mul(n,-w)))} L{fmt(add(cu,mul(n,-w+2)))} Q{fmt(add(cu,mul(u,4)))} {fmt(add(cu,mul(n,w-2)))}Z',cloth if long else lin)+path(f'M{fmt(add(cu,mul(n,-w+3)))} L{fmt(add(cu,mul(n,w-3)))}','none',trim,3)
            return ribbon(a,b,c,(11,10,7),col,shade)+sleeve+tr(s[key+'_hand']['art'],c,ang(b,c))
        a,b,c=legs[j];return ribbon(a,b,c,(15,11,8),col,shade)+tr(s[key+'_foot']['art'],c,p['legs'][j]['pitch'])
    a=ang(hip,chest)+90
    torso=tr(s['torso']['art'],hip,a)+tr(path('M-17 -67 Q-13 -42 -15 -20 M14 -63 Q17 -43 15 -22','none',cd,1.6)+path('M-20 -15 Q0 -12 20 -15','none',trim,1.4),hip,a)
    # independently authored face embellishments and hair, not extracted from illustration
    headart=s['head']['art'];hairart=s['hair']['art']
    if r['face']=='angular':
        headart+=path('M-17 12 Q-13 26 8 29 Q20 26 27 18 L27 23 Q22 35 7 36 Q-14 38 -23 21Z',hair)+path('M-12 20 Q-5 29 10 31 M4 26 Q17 28 21 23','none',hl,1.4)+path('M14 15 Q23 12 28 15 Q24 18 18 18Z',hair,'none')
        hairart+=path('M-34 -8 Q-8 -22 27 -27 L30 -20 Q-1 -15 -30 0Z','#e8cda1')+path('M-29 -6 Q-5 -16 25 -21','none','#b28a58',1.4)
    else:
        hairart+=path('M-29 -24 Q-12 -41 8 -36 M-27 -11 Q-19 -27 -7 -29','none',hl,1.8)
    pitch=p['body']['head_pitch'];out=oval(o[0],o[1]+1,49,6,'#b2a284')+limb(0,False)+back+limb(0,True)+limb(1,False)+front+torso+tr(s['neck']['art'],neck,pitch)+tr(headart,head,pitch)+tr(hairart,head,pitch)+limb(1,True)
    return out,[bm,fm]
def svg(g,t):
    bg='<rect width="1024" height="576" fill="#f4ead7"/><path d="M0 472H1024V576H0Z" fill="#ded2b4"/><path d="M0 472H1024" stroke="#b1a082" stroke-width="2"/>'
    bg+=f'<text x="32" y="42" font-family="sans-serif" font-size="25" font-weight="bold" fill="#493629">Grace / modular wardrobe study — {g.name}</text><text x="32" y="69" font-family="sans-serif" font-size="15" fill="#735d48">Independent sleeves · continuous limb contours · split cloth panels · shared gait</text>'
    for (name,r),x in zip(RECIPES.items(),(323,701)):
        art,_=actor(r,g,t,(x,472));bg+=art+f'<text x="{x}" y="510" font-family="sans-serif" text-anchor="middle" font-size="18" fill="#493629">{name.title()} — {"split over-robe" if r["garment"]=="wrap" else "short tunic"}</text>'
    return '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="576">'+bg+'</svg>'
def verify():
    n=0;err=0;angle=0
    for g in motion.GAITS:
        for i in range(120):
            for r in RECIPES.values():
                _,ms=actor(r,g,i/60,(300,472))
                for m in ms:err=max(err,abs(math.dist(m['anchor'],m['end'])-m['length']));angle=max(angle,abs(m['angle']));assert m['halfwidth']==17;n+=1
    assert err<1e-8 and angle<=19.0001
    return {'panel_samples':n,'max_length_error_px':err,'max_abs_panel_angle_deg':angle,'fixed_halfwidth_px':17,'note':'Geometry guard only; not cloth collision or human visual approval.'}
if __name__=='__main__':
    import cairosvg
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    q=verify();(a.out/'qc.json').write_text(json.dumps(q,indent=2));print(q,flush=True)
    for i,g in enumerate(motion.GAITS):cairosvg.svg2png(bytestring=svg(g,.42).encode(),write_to=str(a.out/f'pose_{i}.png'))
    f=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-vcodec','png','-r','30','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(a.out/'wardrobe_motion.mp4')],stdin=subprocess.PIPE)
    for g in motion.GAITS:
        for i in range(60):f.stdin.write(cairosvg.svg2png(bytestring=svg(g,i/30).encode()))
    f.stdin.close();assert f.wait()==0
