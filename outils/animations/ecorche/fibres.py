"""Stries attachées à la peau : bruit 3D filtré, moyenné le long des fibres. Elles suivent le corps d'une image à l'autre."""
import numpy as np, time
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter, map_coordinates
D=np.load('cuit.npz',allow_pickle=True); V=D['V'].astype(np.float32); ID=D['ID']; DI=D['DIR'].astype(np.float32); t0=time.time()
g=np.where((ID>=0)&(V[:,0]>-.004))[0]; P=V[g]; T=cKDTree(P); d=DI[g]; I=ID[g]; lo=P.min(0)-.03; pas=.0022
dim=tuple(np.ceil((P.max(0)+.03-lo)/pas).astype(int)); rng=np.random.default_rng(3); B=rng.standard_normal(dim).astype(np.float32); print(dim,len(g))
def champ(s1,s2): x=gaussian_filter(B,s1/pas)-gaussian_filter(B,s2/pas); return x/x.std()
N1,N2=champ(.0026,.0044),champ(.0015,.0025); lire=lambda N,p:map_coordinates(N,((p-lo)/pas).T,order=1,mode='nearest')
S1=lire(N1,P); S2=lire(N2,P); K1=np.ones(len(P)); K2=np.ones(len(P)); st=.0032; n1,n2=26,14
for sg in (1,-1):
    p=P.copy(); dd=d*sg; viv=np.ones(len(P),bool)
    for j in range(1,n1+1):
        p=p+dd*st; _,i=T.query(p,workers=3); p=p+(P[i]-p)*0; q=d[i]; q=q*np.sign((q*dd).sum(1)+1e-9)[:,None]; viv&=I[i]==I; dd=q
        w=(.5+.5*np.cos(np.pi*j/n1))*viv; S1+=w*lire(N1,p); K1+=w
        if j<=n2: w=(.5+.5*np.cos(np.pi*j/n2))*viv; S2+=w*lire(N2,p); K2+=w
S1/=np.sqrt(K1);S2/=np.sqrt(K2)
O=np.zeros((len(V),2),np.float32)
for c,S in enumerate((S1,S2)):
    for k in np.unique(I): m=I==k; S[m]=(S[m]-S[m].mean())/(S[m].std()+1e-6)
    O[g,c]=S
R=np.where(V[:,0]<0)[0]; O[R]=O[cKDTree(V).query(V[R]*[-1,1,1])[1]]; np.save('stries.npy',O); print('fini',time.time()-t0)
