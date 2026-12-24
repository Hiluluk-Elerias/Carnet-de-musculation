"""Tête lisse de mannequin : ni visage, ni oreilles, ni cheveux. Toute la tête est remplacée par une surface dessinée."""
import numpy as np
CT=np.array([0,-.035,1.665])
sm=lambda t:np.clip(t,0,1)**2*(3-2*np.clip(t,0,1))
def poids(P): return sm((P[:,2]-np.interp(P[:,1],[-.12,-.05,.0,.05],[1.528,1.560,1.597,1.612]))/.030)
def efface(V,Q,wt):
    """Renvoie sommets, normales lisses, poids du lissage, faces."""
    m=np.where(wt>.35)[0]; P=V[m]-CT; r=np.linalg.norm(P,axis=1); d=P/r[:,None]
    # forme dessinée : un crâne et une mâchoire, deux ellipsoïdes fondus l'un dans l'autre
    def sdf(p):
        def el(c,q): k0=np.linalg.norm((p-c)/q,axis=1); k1=np.linalg.norm((p-c)/np.square(q),axis=1); return k0*(k0-1)/np.maximum(k1,1e-9)
        a,b=el(np.array([0,-.034,1.682]),np.array([.0775,.100,.088])),el(np.array([0,-.080,1.606]),np.array([.057,.066,.072])); h=np.clip(.5+.5*(b-a)/.055,0,1); return b*(1-h)+a*h-.055*h*(1-h)
    def f(d):
        lo,hi=np.full(len(d),.02),np.full(len(d),.20)
        for _ in range(34): mi=(lo+hi)/2; o=sdf(CT+d*mi[:,None])<0; lo=np.where(o,mi,lo); hi=np.where(o,hi,mi)
        return (lo+hi)/2
    k=poids(V[m]); V=V.copy(); V[m]=CT+d*(r*(1-k)+f(d)*k)[:,None]
    e=1e-3; S=lambda x:(lambda u:u*f(u)[:,None])(x/np.linalg.norm(x,axis=1,keepdims=True))
    def norm(d):
        a=np.cross(d,[.0123,.0051,1.]); a/=np.linalg.norm(a,axis=1,keepdims=True); b=np.cross(d,a); n=np.cross(S(d+e*a)-S(d-e*a),S(d+e*b)-S(d-e*b)); n*=np.sign((n*d).sum(1))[:,None]; return n/np.linalg.norm(n,axis=1,keepdims=True)
    KK=np.zeros(len(V)); KK[m]=k; NN=np.zeros_like(V); NN[m]=norm(d)
    Q=Q[~(KK[Q].min(1)>.997)]; libre=np.ones(len(V),bool); libre[Q]=False; libre=np.where(libre&(wt>.97))[0]
    na,nb=260,150; th=np.linspace(0,2*np.pi,na,endpoint=False); ph=np.linspace(.002,np.pi*.93,nb); a_,b_=np.meshgrid(th,ph); dd=np.stack([np.sin(b_)*np.sin(a_),-np.sin(b_)*np.cos(a_),np.cos(b_)],-1).reshape(-1,3)
    assert len(libre)>=na*nb,len(libre)
    X=CT+dd*(f(dd)-.0001)[:,None]; kx=poids(X); g=libre[:na*nb]; V[g]=X; KK[g]=1; NN[g]=norm(dd); G=np.arange(na*nb).reshape(nb,na); G1=np.roll(G,-1,1)
    q=np.stack([G[:-1],G1[:-1],G1[1:],G[1:]],-1).reshape(-1,4); q=q[kx[q].min(1)>.15]; X=X[q]
    if (np.cross(X[:,2]-X[:,0],X[:,3]-X[:,1])*(X.mean(1)-CT)).sum(1).mean()<0: q=q[:,::-1]
    return V,NN,KK,np.concatenate([Q,g[q]])
