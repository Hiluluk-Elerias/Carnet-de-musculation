"""Cheveux, sourcils, cils : mèches posées sur la tête au repos. Renvoie des courbes (n, points, 3) et leur rayon."""
import numpy as np
from muscles import normales as nq
def hauteur_ligne(x,y,z):
    """>0 : zone chevelue (mètres au-dessus de la ligne d'implantation)."""
    ax=abs(x)
    front=1.7300+.006*np.clip((ax-.018)/.02,0,1)-.010*np.clip((ax-.052)/.012,0,1)          # légers golfes
    cote=np.interp(y,[-.140,-.118,-.100,-.084,-.072,-.060,-.052,-.038,-.022,-.008,.015,.05],[1.728,1.727,1.712,1.690,1.660,1.640,1.652,1.672,1.655,1.625,1.602,1.592])
    w=np.clip((y+.135)/.025,0,1); return z-(front*(1-w)+cote*w)
def meches(V,Q,wt,rng,n=36000):
    N=nq(V,Q); P=V[Q].mean(1); NP=N[Q].mean(1); NP/=np.linalg.norm(NP,axis=1,keepdims=True); W=wt[Q].mean(1)
    A=np.linalg.norm(np.cross(V[Q[:,2]]-V[Q[:,0]],V[Q[:,3]]-V[Q[:,1]]),axis=1)/2
    h=hauteur_ligne(P[:,0],P[:,1],P[:,2]); oreille=(abs(P[:,0])>.0725)&(P[:,2]<1.682)&(P[:,1]>-.068)&(P[:,1]<.03)
    # pavillon de l'oreille exclu : normale qui s'écarte trop de la direction du centre du crâne
    c=np.array([0,-.035,1.675]); d=P-c; d/=np.linalg.norm(d,axis=1,keepdims=True)
    ok=(W>.5)&(h>.0005)&((NP*d).sum(1)>.55)&~oreille
    dens=np.clip(h/.006,.10,1); p=np.where(ok,A*dens,0); f=rng.choice(len(Q),n,p=p/p.sum())
    r=rng.dirichlet([1,1,1,1],n)[...,None]; X=(V[Q[f]]*r).sum(1); Nn=(N[Q[f]]*r).sum(1); Nn/=np.linalg.norm(Nn,axis=1,keepdims=True); hh=h[f]
    x,y,z=X.T
    haut=np.clip((z-1.715)/.035,0,1); haut=haut*haut*(3-2*haut)                                # 0 sur les côtés, 1 sur le dessus
    av=np.clip((-y-.02)/.07,0,1)
    L=.0036+.0044*np.clip((z-1.66)/.05,0,1)+haut*(.003+.005*av); L*=np.clip(.45+hh/.010,.45,1)*rng.uniform(.75,1.12,n)
    raie=.35                                                                                   # coiffé vers l'arrière et un peu de côté
    peigne=np.stack([raie+0*x+.55*x/.07*(1-haut),.75-.25*av+0*x,-.60+haut*(.80+.25*av)],1)
    # épis : la direction varie doucement d'une mèche à l'autre
    k=rng.normal(size=(7,3))*70; ph=rng.uniform(0,6.28,7); on=sum(np.sin(X@k[i]+ph[i])[:,None]*rng.normal(size=3) for i in range(7))*.13
    m=X[rng.choice(n,900)]; from scipy.spatial import cKDTree; cl=cKDTree(m).query(X)[1]; ep=rng.normal(size=(900,3))*.17; lc=rng.uniform(.82,1.12,900)
    dirc=peigne+on+ep[cl]*(.3+.7*haut)[:,None]+rng.normal(size=(n,3))*.07
    dirc-=Nn*((dirc*Nn).sum(1)+.06*haut)[:,None]; dirc/=np.linalg.norm(dirc,axis=1,keepdims=True); L=L*lc[cl]
    lev=(.22+haut*(.16+.20*av))[:,None]                                          # décollement à la racine
    t=np.linspace(0,1,7)[None,:,None]; C=X[:,None]+(Nn[:,None]*lev[:,None]*(t-.45*t*t)+dirc[:,None]*(t*.55+.45*t*t))*L[:,None,None]
    return C,np.where(haut>.3,.00042,.00034)*rng.uniform(.8,1.15,n)
def sourcils(V,Q,rng,ox,oz,n=620):
    """Sourcils : arc au-dessus de l'oeil, projeté sur la peau."""
    from scipy.spatial import cKDTree
    m=np.where((V[:,1]<-.09)&(V[:,2]>oz-.01)&(V[:,2]<oz+.05)&(abs(V[:,0])<.07))[0]; T=cKDTree(V[m][:,[0,2]]); N=nq(V,Q); out=[]
    for s in (1,-1):
        u=rng.uniform(0,1,n)**.9; v=rng.normal(size=n)*.42
        ep=np.interp(u,[0,.12,.6,1],[.0036,.0046,.0036,.0012]); x0=ox-.0165+.0395*u; z0=oz+np.interp(u,[0,.35,.68,1],[.0150,.0178,.0200,.0148])+v*ep
        d,i=T.query(np.stack([s*x0,z0],1),k=4); j=m[i]; w=1/(d+1e-5); w/=w.sum(1,keepdims=True); p=(V[j]*w[...,None]).sum(1); nn=N[j[:,0]]
        dz=np.interp(u,[0,.15,.5,1],[1.1,.55,.10,-.35])+rng.normal(size=n)*.10; dd=np.stack([s*np.ones(n),np.zeros(n),dz-v*.35],1); dd-=nn*(dd*nn).sum(1)[:,None]; dd/=np.linalg.norm(dd,axis=1,keepdims=True)
        L=.0062*rng.uniform(.7,1.1,n)*np.interp(u,[0,1],[1,.8]); t=np.linspace(0,1,5)[None,:,None]
        out.append(p[:,None]+(dd[:,None]*t+nn[:,None]*(.12+.22*t-.25*t*t))*L[:,None,None])
    return np.concatenate(out),np.full(2*n,.00030)
def rubans(C,r,oeil):
    """Mèches -> triangles face à la caméra (tampon de rendu)."""
    n,k,_=C.shape; T=np.gradient(C,axis=1); v=np.cross(T,oeil[None,None]-C); v/=np.maximum(np.linalg.norm(v,axis=2,keepdims=True),1e-12)
    w=(r[:,None]*np.linspace(1,.35,k)[None])[...,None]*v; P=np.stack([C-w,C+w],2).reshape(-1,3); b=(np.arange(n)[:,None]*k+np.arange(k-1)[None]).ravel()*2
    return P,np.concatenate([np.stack([b,b+1,b+2],1),np.stack([b+1,b+3,b+2],1)])
