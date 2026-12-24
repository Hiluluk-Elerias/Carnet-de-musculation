import numpy as np, numba as nb
@nb.njit(cache=True)
def _ras(P,T,H,W_):
    z=np.full((H,W_),1e9); fid=np.full((H,W_),-1,np.int64); ba=np.zeros((H,W_,2))
    for t in range(len(T)):
        a,b,c=P[T[t,0]],P[T[t,1]],P[T[t,2]]
        ar=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if abs(ar)<1e-12: continue
        x0=max(int(np.ceil(min(a[0],b[0],c[0])-.5)),0); x1=min(int(np.floor(max(a[0],b[0],c[0])-.5)),W_-1)
        y0=max(int(np.ceil(min(a[1],b[1],c[1])-.5)),0); y1=min(int(np.floor(max(a[1],b[1],c[1])-.5)),H-1)
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                px,py=x+.5,y+.5
                u=((b[0]-px)*(c[1]-py)-(b[1]-py)*(c[0]-px))/ar; v=((c[0]-px)*(a[1]-py)-(c[1]-py)*(a[0]-px))/ar; w=1-u-v
                if u<-1e-9 or v<-1e-9 or w<-1e-9: continue
                d=u*a[2]+v*b[2]+w*c[2]
                if d<z[y,x]: z[y,x]=d; fid[y,x]=t; ba[y,x,0]=u; ba[y,x,1]=v
    return z,fid,ba
class Cam:
    """meme camera que rendu.camera (perspective, hauteur visible a la distance dist)"""
    def __init__(s,vers,az,el,haut,W,H,dist=7.):
        a,e=np.radians(az),np.radians(el); s.d=np.array([np.sin(a)*np.cos(e),-np.cos(a)*np.cos(e),np.sin(e)]); s.o=np.array(vers)+s.d*dist
        s.r=np.array([np.cos(a),np.sin(a),0]); s.u=np.cross(s.d,s.r); s.k=dist/haut*H; s.W,s.H=W,H
    def proj(s,X):
        q=X-s.o; z=-(q@s.d); return np.stack([s.W/2+q@s.r/z*s.k, s.H/2-q@s.u/z*s.k, z],1)
def quads(Q): return np.concatenate([Q[:,[0,1,2]],Q[:,[0,2,3]]])
def raster(cam,X,T): return _ras(cam.proj(X),T.astype(np.int64),cam.H,cam.W)
def interp(A,T,fid,ba):
    m=fid>=0; t=T[fid[m]]; w=np.stack([ba[m][:,0],ba[m][:,1],1-ba[m].sum(1)],1)
    r=np.zeros(fid.shape+A.shape[1:]); r[m]=(A[t]*w.reshape(w.shape+(1,)*(A.ndim-1))).sum(1); return r
