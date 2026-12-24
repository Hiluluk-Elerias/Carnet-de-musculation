"""Amène les muscles de l'atlas (côté gauche) sur le mannequin au repos : articulations d'abord, puis peau sur peau."""
import numpy as np
from scipy.spatial import cKDTree
from charge import *
Z=np.load('corps2.npz'); V=Z['V'].astype(float); Q=Z['Q']; os_=[str(x) for x in Z['os']]; J=lambda n:Z['tete'][os_.index(n)]
P={p['name']:p for p in A['parts']}
def pc(n): return piece(P[n])
def normales(V,F):
    n=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); N=np.zeros_like(V)
    for k in range(F.shape[1]):
        for a in range(3): N[:,a]+=np.bincount(F[:,k],n[:,a],len(V))
    return N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12)
hu=pc('Left humerus')[0]; fe=pc('Left femur')[0]; ra=pc('Left radius')[0]; ti=pc('Left tibia')[0]
haut=lambda v,h:v[v[:,2]>v[:,2].max()-h].mean(0); bas=lambda v,h:v[v[:,2]<v[:,2].min()+h].mean(0)
S0=haut(hu,.035); E0=bas(hu,.025); W0=bas(ra,.015); H0=haut(fe,.045)+[-.0,0,0]; K0=bas(fe,.03); C0=bas(ti,.02)
sel=(fe[:,2]>fe[:,2].max()-.05)&(fe[:,0]<np.quantile(fe[fe[:,2]>fe[:,2].max()-.05][:,0],.5)); H0=fe[sel].mean(0)
S1,E1,W1=J('upperarm01.L'),J('lowerarm01.L'),J('wrist.L'); H1,K1,C1=J('upperleg01.L'),J('lowerleg01.L'),J('foot.L')
sk,skf=piece(next(p for p in A['parts'] if p['name']=='Skin'))
if __name__=='__main__':
    for n,a,b in zip('SEWHKC',(S0,E0,W0,H0,K0,C0),(S1,E1,W1,H1,K1,C1)): print(n,a.round(3),b.round(3))
    print([ (n,J(n).round(3)) for n in ('neck01','head','clavicle.L','root','spine01')],V.min(0),V.max(0))
    m=sk[:,0]>0
    for z in (.9,1.0,1.1,1.2,1.3,1.4,1.45,1.5): 
        a=sk[(abs(sk[:,2]-z)<.01)&(sk[:,0]<.17)]; b=V[(abs(V[:,2]-z)<.01)&(abs(V[:,0])<.17)]; print(z,a[:,0].max().round(3),a[:,1].min().round(3),a[:,1].max().round(3),'|',b[:,0].max().round(3),b[:,1].min().round(3),b[:,1].max().round(3))
