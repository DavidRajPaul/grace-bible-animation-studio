from joint_skin import *
from drawing import *
from preview import render2

def frame(t):
    angle=90*(.5-.5*math.cos(math.pi*t/2))
    a=pose(angle); r=math.radians(-angle); end=(110+110*math.cos(r),110*math.sin(r))
    s=bg('Joint skinning / continuous elbow','Two fixed bones • normalized blend weights • controlled local skin deformation')
    def arm(x,y,grid):
        pts=[(x+px*1.65,y+py*1.65) for px,py in a]
        q=path('M '+' L '.join(P(p) for p in pts)+' Z',SKIN,INK,3)
        if grid:
            for tri in TRIANGLES:q+=path('M '+' L '.join(P(pts[i]) for i in tri)+' Z','none','#926e52',.7)
        q+=group(path('M -8 -24 Q 22 -30 67 -23 L 67 23 Q 25 29 -8 24 Z',CLOTH),f'translate({x} {y}) scale(1.65)')
        q+=group(path('M -4 -10 Q 9 -13 22 -8 Q 35 -7 36 3 Q 33 14 18 14 L -4 10 Z',SKIN),f'translate({x+end[0]*1.65} {y+end[1]*1.65}) rotate({-angle}) scale(1.65)')
        if grid:
            p0=(x,y);p1=(x+110*1.65,y);p2=(x+end[0]*1.65,y+end[1]*1.65)
            q+=path('M '+' L '.join(P(p) for p in (p0,p1,p2)),'none','#4b8c6e',3)
            for p in (p0,p1,p2):q+=circle(*p,5,'#4b8c6e','#fff',1)
        return q
    s+=txt(70,140,'Surface silhouette',18,weight='bold')+txt(520,140,'Same mesh and joint weights',18,weight='bold')
    s+=arm(70,380,False)+arm(520,380,True)
    s+=txt(70,463,f'Elbow flexion: {angle:.0f}°',18,weight='bold')+txt(70,489,'Prototype skin only; no painted texture, hand collision, or extreme-bend corrective poses.',13)
    return svg(s)
if __name__=='__main__':
    render2('joint_skin_preview',frame,120)
    cairosvg.svg2png(bytestring=frame(1.6).encode(),write_to=str(ROOT/'joint_skin_still.png'))
