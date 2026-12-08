"""Premultiplied RGBA texture warp for an indexed garment row surface.
Requires OpenCV/NumPy; never fills holes in source artwork.
"""
import cv2
import numpy as np


def prepare_texture(rgba, alpha_threshold=.5):
    """Validate a single closed silhouette; reject split/open artwork."""
    a=np.asarray(rgba,dtype=np.float32)
    if a.ndim!=3 or a.shape[2]!=4 or not np.isfinite(a).all() or a.min()<0 or a.max()>1:
        raise ValueError('expected normalized premultiplied RGBA')
    if np.any(a[:,:,:3]>a[:,:,3:]+1e-5):
        raise ValueError('texture must be premultiplied')
    mask=a[:,:,3]>=alpha_threshold
    ys=np.flatnonzero(mask.any(axis=1))
    if len(ys)<2 or np.any(np.diff(ys)!=1):
        raise ValueError('source has empty interior rows')
    bounds=[]
    for y in ys:
        xs=np.flatnonzero(mask[y]);left,right=int(xs[0]),int(xs[-1])
        if not mask[y,left:right+1].all():
            raise ValueError('source has an open or divided interior silhouette')
        bounds.append((left-.5,right+.5))
    return a,ys.astype(np.float32),np.asarray(bounds,dtype=np.float32)


def warp_texture(prepared, rows, width, height):
    """Inverse row UV mapping into the canvas; RGB remains premultiplied."""
    a,sy,sb=prepared
    r=np.asarray(rows,dtype=np.float32)
    if r.ndim!=2 or r.shape[1]!=3 or len(r)<2 or not np.isfinite(r).all() or np.any(np.diff(r[:,0])<=0) or np.any(r[:,2]<=r[:,1]):
        raise ValueError('invalid row mesh')
    y0=max(0,int(np.floor(r[0,0])));y1=min(height,int(np.ceil(r[-1,0]))+1)
    x0=max(0,int(np.floor(r[:,1].min())));x1=min(width,int(np.ceil(r[:,2].max()))+1)
    out=np.zeros((height,width,4),np.float32)
    if y1<=y0 or x1<=x0:return out
    y,x=np.mgrid[y0:y1,x0:x1].astype(np.float32)
    left=np.interp(y[:,0],r[:,0],r[:,1])[:,None];right=np.interp(y[:,0],r[:,0],r[:,2])[:,None]
    u=(x-left)/(right-left);v=(y-r[0,0])/(r[-1,0]-r[0,0]);source_y=sy[0]+np.clip(v,0,1)*(sy[-1]-sy[0])
    sl=np.interp(source_y[:,0],sy,sb[:,0])[:,None];sr=np.interp(source_y[:,0],sy,sb[:,1])[:,None]
    source_x=sl+u*(sr-sl)
    pixels=cv2.remap(a,source_x.astype(np.float32),source_y.astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    # Clip only the texture's own projected domain, not the body underneath it.
    pixels[(u<0)|(u>1)|(v<0)|(v>1)]=0
    out[y0:y1,x0:x1]=pixels
    return out
