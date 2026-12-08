"""Experimental continuous textured two-bone strip, in projected pixels.
Art sampling is calibrated per family; no general anatomy guarantee.
"""
import numpy as np, cv2

def strip(asset, start, end, n, width=96):
    """Sample original illustrated cross-sections normal to the rest bone."""
    a=np.array(start,dtype=float);b=np.array(end,dtype=float);v=b-a;v/=np.linalg.norm(v);normal=np.array([v[1],-v[0]])
    t=np.linspace(0,1,n);centers=a+(b-a)*t[:,None]
    offsets=np.linspace(-asset.shape[1],asset.shape[1],width*3)
    xy=centers[:,None,:]+offsets[None,:,None]*normal
    sample=cv2.remap(asset,xy[:,:,0].astype('float32'),xy[:,:,1].astype('float32'),cv2.INTER_LINEAR)
    rows=[];radius=[]
    for i,row in enumerate(sample):
        xs=np.flatnonzero(row[:,3]>.5)
        if not len(xs):raise ValueError('bone passes outside artwork')
        l,r=offsets[xs[0]],offsets[xs[-1]]
        coords=centers[i]+np.linspace(l,r,width)[:,None]*normal
        rows.append(cv2.remap(asset,coords[:,0].astype('float32')[None,:],coords[:,1].astype('float32')[None,:],cv2.INTER_LINEAR)[0]);radius.append((l,r))
    return np.array(rows),np.array(radius)

def build_texture(upper,lower,upper_axis,lower_axis,width_scale=(1.,1.),n=64):
    """Rest-pose strip with a crossfade over the shared joint; side ink retained."""
    u,ur=strip(upper,*upper_axis,n);l,lr=strip(lower,*lower_axis,n)
    ur*=width_scale[0];lr*=width_scale[1]
    fade=5;mix=np.linspace(0,1,2*fade+1)[:,None,None]
    blend=u[-fade-1:];blend=np.concatenate((blend,np.repeat(blend[-1:],fade,axis=0)),axis=0)
    other=np.concatenate((np.repeat(l[:1],fade,axis=0),l[:fade+1]),axis=0)
    middle=blend*(1-mix)+other*mix
    tex=np.concatenate((u[:-fade-1],middle,l[fade+1:]),axis=0)
    r0=np.concatenate((ur[:-fade-1],np.linspace(ur[-fade-1],lr[fade],2*fade+1),lr[fade+1:]),axis=0)
    return tex,r0

def bent_grid(points,radii,n=64):
    """Round the interior joint centerline using a tangent-continuous quadratic.
    Widths are preserved in cross sections; tight-bend inversions are reported.
    """
    a,b,c=np.asarray(points,float);ab=b-a;bc=c-b;L=np.linalg.norm(ab);M=np.linalg.norm(bc);u=ab/L;v=bc/M
    trim=min(L,M)*.23;left=b-u*trim;right=b+v*trim
    s=np.linspace(0,1,len(radii));path=[];normals=[]
    for x in s:
        if x<.5-trim/(2*L):
            p=a+u*(2*x*L);t=u
        elif x>.5+trim/(2*M):
            p=b+v*((2*x-1)*M);t=v
        else:
            k=(x-(.5-trim/(2*L)))/(trim/(2*L)+trim/(2*M));p=(1-k)**2*left+2*k*(1-k)*b+k*k*right;t=(1-k)*u+k*v;t/=max(np.linalg.norm(t),1e-8)
        path.append(p);normals.append([t[1],-t[0]])
    path=np.array(path);normal=np.array(normals);left=path+normal*radii[:,0,None];right=path+normal*radii[:,1,None]
    def cross(a,b):return a[:,0]*b[:,1]-a[:,1]*b[:,0]
    signs=np.concatenate([cross(right[:-1]-left[:-1],left[1:]-left[:-1]),cross(right[1:]-left[1:],right[1:]-right[:-1])]);return left,right,bool(np.any(signs<=0))

def render_strip(texture,left,right):
    """Rasterize a continuous indexed ribbon by inverse triangle interpolation."""
    lo=np.floor(np.minimum(left.min(0),right.min(0))).astype(int)-2;hi=np.ceil(np.maximum(left.max(0),right.max(0))).astype(int)+3
    w,h=hi-lo; out=np.zeros((h,w,4),np.float32);n,tw=texture.shape[:2]
    for i in range(n-1):
        dest=np.array([left[i],right[i],right[i+1],left[i+1]],np.float32)-lo
        src=np.array([[0,i],[tw-1,i],[tw-1,i+1],[0,i+1]],np.float32)
        for idx in ((0,1,2),(0,2,3)):
            d=dest[list(idx)];s=src[list(idx)];mn=np.maximum(0,np.floor(d.min(0)).astype(int));mx=np.minimum([w,h],np.ceil(d.max(0)).astype(int)+1)
            if np.any(mx<=mn):continue
            x,y=mn;X,Y=mx;dd=d-mn;mat=cv2.getAffineTransform(s,dd.astype(np.float32));pix=cv2.warpAffine(texture,mat,(X-x,Y-y),flags=cv2.INTER_LINEAR);mask=np.zeros((Y-y,X-x),np.uint8);cv2.fillConvexPoly(mask,np.round(dd*256).astype(np.int32),255,shift=8);region=out[y:Y,x:X];region[mask>0]=pix[mask>0]
    return out,tuple(lo)
