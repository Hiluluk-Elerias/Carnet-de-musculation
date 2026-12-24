from recale import *
n_=lambda v:v/np.linalg.norm(v)
def rep(a,b,s): # axe + direction secondaire
    x=n_(b-a); y=n_(s-x*(s@x)); return np.stack([x,y,np.cross(x,y)],1)
# direction secondaire : de l'intérieur vers l'extérieur du coude, puis côté pouce au poignet
d=hu[hu[:,2]<hu[:,2].min()+.03]; u,sv,vt=np.linalg.svd(d-d.mean(0),full_matrices=False); ep=vt[0]*np.sign(vt[0][0])
ul=pc('Left ulna')[0]; rad0=n_(bas(ra,.012)-bas(ul,.012))
hinge=n_(np.cross(E1-S1,W1-E1)); hinge*=np.sign(hinge@np.array([1,.0,.6]))
th1=n_(J('finger2-1.L')-J('finger5-1.L'))
print('epi',ep.round(2),'rad',rad0.round(2),'charniere',hinge.round(2),'pouce',th1.round(2))
def seg(a0,b0,s0,a1,b1,s1,r=1.):
    F0,F1=rep(a0,b0,s0),rep(a1,b1,s1); k=np.array([np.linalg.norm(b1-a1)/np.linalg.norm(b0-a0),r,r])
    return lambda X:((X-a0)@F0*k)@F1.T+a1
AV=np.array([0,-1.,0])
def tronc(X):
    z=[-1,.89,1.10,1.392,1.45,1.52,1.72]; Y=X.copy()
    Y[:,2]=np.interp(X[:,2],z,[-.938,.952,1.14,1.413,1.462,1.53,1.75]); Y[:,1]+=np.interp(X[:,2],[.89,1.1,1.3,1.4,1.5],[-.015,-.035,-.045,-.045,-.03]); return Y
bras=seg(S0,E0,ep,S1,E1,hinge); 
av_a=seg(E0,W0,ep,E1,W1,hinge); av_b=seg(E0,W0,rad0,E1,W1,th1)
def avant(X):
    t=np.clip((X-E0)@n_(W0-E0)/np.linalg.norm(W0-E0),0,1)[:,None]; return av_a(X)*(1-t)+av_b(X)*t
dehors=np.array([1.,0,0])
cuis=seg(H0,K0,AV,H1,K1,AV-dehors*.38); jamb=seg(K0,C0,AV,K1,C1,AV-dehors*.05)
def dseg(X,a,b): t=np.clip((X-a)@(b-a)/((b-a)@(b-a)),0,1)[:,None]; return np.linalg.norm(X-a-t*(b-a),axis=1)
def sm(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def warp(X,genre):
    """genre : 'tronc','epaule' (tronc vers bras),'bras','jambe'"""
    if genre=='tronc': return tronc(X)
    if genre in('epaule','bras'):
        ax=n_(E0-S0); t=(X-S0)@ax; w=sm(X[:,0]*.8-(X[:,2]-S0[2])*.6, S0[0]*.8-.035, S0[0]*.8+.035) if genre=='epaule' else sm(t,-.03,.05)
        w=w[:,None]; e=sm((X-E0)@n_(W0-E0),-.035,.035)[:,None]
        if genre=='epaule': e=e*0
        return tronc(X)*(1-w)+w*(bras(X)*(1-e)+e*avant(X))
    h=sm(-(X[:,2]-H0[2]),-.07,.09)[:,None]; k=sm(-(X[:,2]-K0[2]),-.04,.04)[:,None]
    return tronc(X)*(1-h)+h*(cuis(X)*(1-k)+k*jamb(X))
BRAS='biceps brachii|triceps brachii|brachialis|brachioradialis|coracobrachialis|anconeus|extensor carpi|flexor carpi|extensor digitorum#|digiti minimi#|pollicis longus|pollicis brevis#|extensor indicis|flexor digitorum superficialis|flexor digitorum profundus|palmaris|pronator|supinator'
EPAULE='deltoid|pectoralis major|teres major|teres minor|infraspinatus'
TRONC='trapezius|serratus anterior|external oblique|iliocostalis|longissimus thoracis|spinalis thoracis|sternocleido|splenius capitis|semispinalis capitis|scalenus|omohyoid|sternohyoid|levator scap|rhomboid'
JAMBE='gastrocnemius|soleus|vastus|rectus femoris|biceps femoris|semitend|semimemb|adductor longus|adductor magnus|gracilis|sartorius|pectineus|gluteus|tibialis anterior|extensor digitorum longus|extensor hallucis longus|fibularis|iliotibial|calcaneal tendon|peroneus|patella|flexor digitorum longus|Left tibia'
import re
def liste():
    L=[]
    for p in A['parts']:
        n=p['name']
        if p['system'] not in('muscular','connective','skeletal') and 'tract' not in n: continue
        gauche='left' in n.lower()
        if not gauche or 'foot' in n or 'ligament' in n: continue
        if 'digitorum longus' in n or 'hallucis longus' in n: g='jambe'
        elif re.search(JAMBE,n): g='jambe'
        elif re.search(EPAULE,n): g='epaule'
        elif re.search(TRONC,n) and 'cervicis' not in n: g='tronc'
        elif re.search(BRAS.replace('#',''),n) and 'foot' not in n and ('brevis' not in n or 'carpi' in n) and 'minimi of' not in n: g='bras'
        else: continue
        if 'digastric' in n: continue
        v,f=piece(p); L.append((n.replace('Left ','').replace('left ',''),g,v,f))
    return L
if __name__=='__main__':
    L=liste(); print(len(L),[(a,b) for a,b,_,_ in L])
    # peau de l'atlas : genre d'après l'os le plus proche
    osb=np.concatenate([hu,ra,ul]); arb=cKDTree(osb)
    corps=np.concatenate([fe,ti]+[piece(p)[0] for p in A['parts'] if p['system']=='skeletal' and re.search(r'rib\b|hip bone|vertebra|sternum|clavicle|scapula',p['name'])]); arc=cKDTree(corps)
    m=(sk[:,0]>-.02); S=sk[m]; NS=normales(sk,skf)[m]
    db,dc=arb.query(S)[0],arc.query(S)[0]; isb=(db<dc)&(S[:,2]>.85)
    # garde la vraie main de côté
    Sw=np.where(isb[:,None],warp(S,'bras'),np.where((S[:,2]<1.0)[:,None],warp(S,'jambe'),warp(S,'epaule')))
    ok=~(isb&((S-W0)@n_(W0-E0)>.0))&(S[:,2]<1.5)&(S[:,2]>.06)
    S,Sw,isb=S[ok],Sw[ok],isb[ok]
    # normales après déformation : recalculées par différences sur le maillage d'origine
    idx=-np.ones(len(sk),int); idx[np.where(m)[0][ok]]=np.arange(len(S)); F=idx[skf]; F=F[(F>=0).all(1)]
    N1=normales(V,np.concatenate([Q[:,[0,1,2]],Q[:,[0,2,3]]])); T=cKDTree(V)
    tot=Sw.copy(); champ=[]
    for it,sg in enumerate([.09,.09,.07,.06,.05,.04,.035,.03,.03,.025]):
        NN=normales(tot,F); d,i=T.query(tot,k=12); c=(N1[i]*NN[:,None]).sum(-1); c=np.where(c>.5,0,1e3)+d; b=c.argmin(1); r=np.arange(len(tot))
        good=c[r,b]<.09; D=V[i[r,b]]-tot; w=good.astype(float); K=cKDTree(tot); 
        k=min(400,len(tot)); sub=tot
        dd,ii=K.query(sub,k=k,distance_upper_bound=2.5*sg); mm=np.isfinite(dd); ii=np.where(mm,ii,0); g=np.where(mm,np.exp(-.5*(dd/sg)**2),0)*w[ii]
        dep=(g[...,None]*D[ii]).sum(1)/np.maximum(g.sum(1),1e-6)[:,None]; champ.append((tot.copy(),dep,sg)); tot=tot+dep
        print(it,'ecart moyen',np.linalg.norm(D[good],axis=1).mean().round(4),good.mean().round(3))
    out={}
    for n,g,v,f in L:
        X=warp(v,g)
        for P0,dep,sg in champ:
            sgm=max(sg,.03); dd,ii=cKDTree(P0).query(X,k=60); g_=np.exp(-.5*((dd-dd[:,:1])/sgm)**2); X=X+(g_[...,None]*dep[ii]).sum(1)/g_.sum(1)[:,None]
        
        while 'v:'+n in out: n+='~'
        out['v:'+n]=X; out['f:'+n]=f; out['o:'+n]=v
    np.savez('muscles.npz',**out)
