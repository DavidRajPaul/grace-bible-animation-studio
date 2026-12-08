"""Adaptive painted joint ribbon: increase bend radius before rejecting a pose.
Preserves endpoint cross sections and never silently narrows the limb.
"""
import numpy as np

def grid(points,radii,trim_fraction):
    a,b,c=np.asarray(points,float); ab=b-a;bc=c-b;L=np.linalg.norm(ab);M=np.linalg.norm(bc)
    if min(L,M)<1e-8: raise ValueError('zero length bone')
    u=ab/L;v=bc/M;trim=min(L,M)*trim_fraction
    start=.5-trim/(2*L);end=.5+trim/(2*M)
    left=b-u*trim;right=b+v*trim
    path=[];normals=[]
    for x in np.linspace(0,1,len(radii)):
        if x<start:p=a+u*(2*x*L);t=u
        elif x>end:p=b+v*((2*x-1)*M);t=v
        else:
            k=(x-start)/(end-start);p=(1-k)**2*left+2*k*(1-k)*b+k*k*right;t=(1-k)*u+k*v
        t=t/max(np.linalg.norm(t),1e-12);path.append(p);normals.append([t[1],-t[0]])
    path=np.array(path);normal=np.array(normals);radii=np.asarray(radii)
    l=path+normal*radii[:,0,None];r=path+normal*radii[:,1,None]
    def cross(a,b):return a[:,0]*b[:,1]-a[:,1]*b[:,0]
    areas=np.r_[cross(r[:-1]-l[:-1],l[1:]-l[:-1]),cross(r[1:]-l[1:],r[1:]-r[:-1])]
    return l,r,float(areas.min())

def adaptive_grid(points,radii, fractions=(.23,.32,.42,.52,.62,.72,.82)):
    """Use the smallest valid rounding radius. Reject if even broad correction fails."""
    for fraction in fractions:
        l,r,area=grid(points,radii,fraction)
        if area>1e-5:return l,r,False,fraction
    return l,r,True,fraction

def smooth_grid(points,radii):
    """Angle-continuous radius selection; retain the same cross-section widths."""
    a,b,c=np.asarray(points,float);u=b-a;v=c-b
    length=np.linalg.norm(u)*np.linalg.norm(v)
    if length<1e-8:raise ValueError('zero length bone')
    angle=np.degrees(np.arccos(np.clip(u@v/length,-1,1)))
    fraction=.23+.38*np.clip((angle-25)/90,0,1)**1.1
    l,r,area=grid(points,radii,fraction)
    return l,r,area<=1e-5,float(fraction)
