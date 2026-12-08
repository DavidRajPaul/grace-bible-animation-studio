"""Conservative 2D closed-garment corrective silhouette, not cloth physics."""
import math
import numpy as np
from family_gait import rot
from fillet_joint import fillet_grid

def leg_profile(n=49):
    return np.interp(np.linspace(0,1,n),[0,.18,.49,.62,.90,1],[.98,1,.70,.80,.52,.43])

def foot_polygon(leg,g):
    a=np.asarray(leg['points'][-1]);h=g['ankle_height'];heel=g['foot_heel'];toe=g['foot_toe']
    coords=[(-heel,-h*.45),(-heel,h*.82),(-heel*.8,h),(toe,h),(toe,h*.74),(toe*.72,h*.29),(0,-h*.12)]
    return np.array([a+rot(x,y,leg['pitch']) for x,y in coords])

def leg_polygons(p,body,g=None):
    result=[]
    for leg in p['legs']:
        radii=body.leg_radius*leg_profile()
        l,r,bad,_=fillet_grid(leg['points'],np.stack((-radii,radii),axis=1))
        if bad: raise ValueError('invalid leg geometry')
        result.append(np.r_[l,r[::-1]])
        if g is not None:result.append(foot_polygon(leg,g))
    return result

def band_bounds(poly,lo,hi):
    """Exact extrema of polygon intersection with a horizontal closed band."""
    a=np.asarray(poly);b=np.roll(a,-1,axis=0)
    x=list(a[(a[:,1]>=lo)&(a[:,1]<=hi),0])
    for y in (lo,hi):
        dy=b[:,1]-a[:,1]
        ix=(np.minimum(a[:,1],b[:,1])<=y)&(np.maximum(a[:,1],b[:,1])>=y)&(abs(dy)>1e-12)
        x.extend(a[ix,0]+(y-a[ix,1])*(b[ix,0]-a[ix,0])/dy[ix])
    return (min(x),max(x)) if x else None

def fit_rows(polys,length,waist,hem,clearance,phase,rows=41):
    if min(length,waist,hem,clearance)<=0 or rows<3:raise ValueError('invalid garment')
    y=np.linspace(0,length,rows)
    center=.025*length*(y/length)**2*math.sin(phase-.7)
    half=waist+(hem-waist)*(y/length)
    left=center-half;right=center+half
    # Each row covers BOTH neighboring bands. Linear interpolation therefore
    # covers every point of the polygons in each band, not just row samples.
    for i in range(rows-1):
        for poly in polys:
            b=band_bounds(poly,y[i]-clearance,y[i+1]+clearance)
            if b:
                left[i:i+2]=np.minimum(left[i:i+2],b[0]-clearance)
                right[i:i+2]=np.maximum(right[i:i+2],b[1]+clearance)
    # Outward-only smoothing; never erase required coverage.
    # Limit local side gradients so lifted knees cannot create a narrow spike.
    step=(y[1]-y[0])*1.2
    for i in range(rows-2,-1,-1):
        left[i]=min(left[i],left[i+1]+step)
        right[i]=max(right[i],right[i+1]-step)
    for i in range(1,rows):
        left[i]=min(left[i],left[i-1]);right[i]=max(right[i],right[i-1])
    for _ in range(8):
        l=left.copy();r=right.copy()
        left[1:-1]=np.minimum(l[1:-1],(l[:-2]+2*l[1:-1]+l[2:])/4)
        right[1:-1]=np.maximum(r[1:-1],(r[:-2]+2*r[1:-1]+r[2:])/4)
    issues=[]
    if left[0]<-waist-1e-8 or right[0]>waist+1e-8:issues.append('waist_corrective_required')
    # Preserve exact waist; if conflicting, keep the failure visible.
    left[0],right[0]=-waist,waist
    return np.column_stack((y,left,right)),issues

def audit_rows(rows,polys,clearance):
    worst=0.
    for i in range(len(rows)-1):
        y,l,r=rows[i];yn,ln,rn=rows[i+1]
        for poly in polys:
            b=band_bounds(poly,y-clearance,yn+clearance)
            if b:worst=max(worst,max(l,ln)-b[0]+clearance,b[1]+clearance-min(r,rn))
    return worst

def garment(r,p,body,design):
    from procedural_tailor import fitted_record
    w=fitted_record(r,body,design).wardrobe
    # continuous deterministic tilt; use the same calibrated sway as earlier renderer.
    mode=p.get('mode','walk')
    cfg=w['sway'][mode];a=math.radians(cfg['bias_deg']+cfg['amplitude_deg']*math.sin(p['phase']-.7))
    hip=np.array(p['hip']);co=math.cos(a);si=math.sin(a);R=np.array([[co,-si],[si,co]])
    polys=[(v-hip)@R for v in leg_polygons(p,body,r.gaits[mode])]
    g=w['geometry'];waist=max(g['waist_half'],body.hip/2+design.ease/2)
    rows,flags=fit_rows(polys,g['length'],waist,g['hem_half'],g['clearance'],p['phase'])
    if (rows[:,2]-rows[:,1]).max()>2*max(waist,g['hem_half'])*g.get('max_width_ratio',1.45):flags.append('corrective_width')
    error=audit_rows(rows,polys,g['clearance'])
    if error>1e-8:flags.append('coverage_conflict')
    # Round both bottom corners OUTSIDE the covered interval, never cutting a thigh.
    radius=min(.018,g['length']*.04,(rows[-1,2]-rows[-1,1])*.12)
    def world(x,y):return hip+R@np.array([x,y])
    L=[world(l,y) for y,l,r in rows];RR=[world(r,y) for y,l,r in rows]
    y,l,r=rows[-1]
    # Quadratic controls and endpoints, followed by a shallow curved hem.
    hem=[world(l,y+radius),world(l+radius,y+radius),
         world((l+r)/2,y+radius*1.35),world(r-radius,y+radius),
         world(r,y+radius),world(r,y)]
    return np.array(L),np.array(RR),np.array(hem),flags,{'coverage_error_m':float(error),'max_width_m':float(max(rows[:,2]-rows[:,1])),'hem_extension_m':radius*1.175}
