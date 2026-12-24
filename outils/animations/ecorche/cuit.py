"""Projette les muscles sur le mannequin au repos : pour chaque point de peau, quel muscle, sens des fibres, tendon, relief."""
import sys; sys.path.insert(0,'..')
import bpy, re, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl
from scipy.spatial import cKDTree
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from muscles import dist_poly, arrondi, normales as nq, lisse
from pose import Corps
from groupes import groupe
C=Corps('corps2.npz'); V,Q=C.V.astype(float),C.Q; W=C.W
def divise(V,Q,W):
    E=np.sort(np.concatenate([Q[:,[0,1]],Q[:,[1,2]],Q[:,[2,3]],Q[:,[3,0]]]),1); k=E[:,0].astype(np.int64)*len(V)+E[:,1]
    u,inv=np.unique(k,return_inverse=True); a,b=u//len(V),u%len(V); n=len(V); m=len(Q)
    e=n+inv.reshape(4,m).T; c=n+len(u)+np.arange(m)
    return np.concatenate([V,(V[a]+V[b])/2,V[Q].mean(1)]), np.concatenate([np.stack([Q[:,i],e[:,i],c,e[:,i-1]],1) for i in range(4)]), np.concatenate([W,(W[a]+W[b])/2,W[Q].mean(1)])
V,Q,W=divise(V,Q,W.astype(np.float32)); N=nq(V,Q); print(V.shape,Q.shape)
idx=lambda *m:[k for k,o in enumerate(C.os) if any(o.startswith(x) for x in m)]
wt=W[:,idx('head')].sum(1); wm=W[:,idx('wrist','finger','metac')].sum(1); wp=W[:,idx('foot','toe')].sum(1); warm=W[:,idx('upperarm','lowerarm')].sum(1)+wm
D=np.load('muscles.npz'); noms=[k[2:] for k in D.files if k[0]=='v' and 'tract' not in k]
AXE={'external oblique':(-.55,-.2,-.8),'serratus anterior':(-.2,-.75,-.35)}   # sens imposé
def fibres(n,X,F):
    _,pr,inv=np.unique((X/2e-5).round(),axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); X0=X; X=X[pr]; F=inv[F]; F=F[(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])&(F[:,0]!=F[:,2])]
    c=X.mean(0); ev,U=np.linalg.eigh(np.cov((X-c).T)); a=U[:,2]; s=(X-c)@a
    e0,e1=np.quantile(s,.03),np.quantile(s,.97); fix=(s<e0)|(s>e1); nn=len(X)
    P=X[F]; L=sp.lil_matrix((1,1))
    I=[];Jj=[];Vv=[]
    for i in range(3):
        p,q,r=F[:,i],F[:,(i+1)%3],F[:,(i+2)%3]; u,v=X[q]-X[p],X[r]-X[p]
        cot=(u*v).sum(1)/np.maximum(np.linalg.norm(np.cross(u,v),axis=1),1e-10); cot=np.clip(cot,.02,20); I+=[q,r];Jj+=[r,q];Vv+=[cot,cot]
    M=sp.coo_matrix((np.concatenate(Vv),(np.concatenate(I),np.concatenate(Jj))),(nn,nn)).tocsr(); L=sp.diags(np.asarray(M.sum(1)).ravel()+1e-9)-M
    u=(s>0).astype(float); li=~fix
    if li.any(): u[li]=sl.spsolve(L[li][:,li].tocsc(),-L[li][:,fix]@u[fix])
    nr=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); A2=np.maximum(np.linalg.norm(nr,axis=1,keepdims=True),1e-10); nr/=A2
    g=sum(u[F[:,i]][:,None]*np.cross(nr,P[:,(i+2)%3]-P[:,(i+1)%3]) for i in range(3))/A2
    if n in AXE: d=np.array(AXE[n]); g0=np.linalg.norm(g,axis=1,keepdims=True); g=(d-nr*(nr@d)[:,None])*g0
    gm=np.linalg.norm(g,axis=1); G=np.zeros_like(X); 
    for i in range(3):
        for k in range(3): G[:,k]+=np.bincount(F[:,i],g[:,k]*A2[:,0],nn)
    G/=np.maximum(np.linalg.norm(G,axis=1,keepdims=True),1e-12)
    m=np.zeros(nn); w=np.zeros(nn)
    for i in range(3): m+=np.bincount(F[:,i],gm*A2[:,0],nn); w+=np.bincount(F[:,i],A2[:,0],nn)
    m/=np.maximum(w,1e-12); lon=e1-e0
    G,m,u=G[inv],m[inv],u[inv]; return G,m*lon,u          # m*lon ~1 dans le ventre du muscle, >>1 dans un tendon fin
VV=[];FF=[];II=[];GG=[];TT=[];o=0
for k,n in enumerate(noms):
    X,F=D['v:'+n],D['f:'+n]
    try: G,t,u=fibres(n.strip('~'),X,F)
    except Exception as e: print('!!',n,e); G=np.tile([0,0,1.],(len(X),1)); t=np.ones(len(X))
    VV.append(X);FF.append(F+o);II.append(np.full(len(F),k));GG.append(G);TT.append(t);o+=len(X)
VV,FF,II,GG,TT=map(np.concatenate,(VV,FF,II,GG,TT)); print(VV.shape,FF.shape)
B=BVHTree.FromPolygons(VV.tolist(),FF.tolist())
g=np.where((V[:,0]>-.001)&(wt<.6)&(wm<.75)&(wp<.75))[0]; n=len(V)
ID=np.full(n,-1); DIR=np.zeros((n,3)); TEN=np.zeros(n); OFF=np.full(n,np.nan)
for i in g:
    p=V[i]; m=N[i]; dos=N[i,1]>0 and V[i,2]>.95 and warm[i]<.6; av=.018 if warm[i]>.3 or V[i,2]<.95 else .03
    h=B.ray_cast(Vector(p+m*av),Vector(-m),av+(.065 if dos else .035))
    if h[0] is None: continue
    f=h[2]; ID[i]=II[f]; q=np.array(h[0]); w=1/np.maximum(np.linalg.norm(VV[FF[f]]-q,axis=1),1e-5); w/=w.sum()
    DIR[i]=w@GG[FF[f]]; TEN[i]=w@TT[FF[f]]; OFF[i]=(q-p)@m

# --- muscles absents de l'atlas : grand dorsal et grand droit, dessinés à la main par-dessus
noms+=['latissimus dorsi','rectus abdominis','tenseur']; kd,kr,kt=len(noms)-3,len(noms)-2,len(noms)-1
num=lambda r:[k for k,n in enumerate(noms) if re.search(r,n)]
X=V.copy(); 
def peint(poly,ax,ok,k,pole,sauf=()):
    P=X[:,ax]; d=np.full(n,-1.); d[ok]=dist_poly(P[ok],arrondi(poly,2)); m=(d>0)&~np.isin(ID,sauf); ID[m]=k; TEN[m]=1; OFF[m]=np.where(np.isnan(OFF[m])|(OFF[m]<-.012),-.010,OFF[m])
    t=np.zeros((m.sum(),3)); t[:,ax]=np.array(pole)-P[m] if len(pole)==2 else 0; return m,t,d
gg=np.zeros(n,bool); gg[g]=True
m,t,d=peint([(0.,1.20),(.03,1.235),(.10,1.262),(.15,1.262),(.185,1.30),(.215,1.335),(.225,1.31),(.19,1.24),(.168,1.18),(.150,1.11),(.142,1.06),(.10,1.035),(.05,1.0),(0.,.985)],[0,2],gg&(N[:,1]>-.35)&(V[:,1]>-.015)&(warm<.75),kd,(.23,1.37),num('trapez|teres|infrasp|glut'))
DIR[m]=t; TEN[m]=np.where((V[m,0]<.055+.25*np.clip(1.12-V[m,2],0,1)),4.,1.)          # aponévrose lombaire
m,t,d=peint([(-.01,1.262),(.062,1.262),(.077,1.24),(.080,1.15),(.077,1.06),(.058,.98),(.024,.925),(-.01,.92)],[0,2],gg&(N[:,1]<-.2)&(warm<.75),kr,(0,9),num('pector'))
DIR[m]=[0,0,1]; z=V[m,2]; 
inter=np.minimum.reduce([abs(z-(q+.10*(V[m,0]-.03)*s)) for q,s in ((1.205,1),(1.145,.6),(1.085,0))]+[np.maximum(V[m,0],0)*1.]); TEN[m]=np.where(inter<.0045,6.,1.); RI=np.full(n,1.); RI[m]=inter
# trous : muscle voisin le plus proche
vide=gg&(ID<0); T=cKDTree(V[gg&(ID>=0)]); src=np.where(gg&(ID>=0))[0]; dd,ii=T.query(V[vide]); j=src[ii]; ID[vide]=ID[j]; DIR[vide]=DIR[j]; TEN[vide]=TEN[j]; OFF[vide]=OFF[j]
# simplification : les petits muscles profonds ou voisins prennent le nom du grand muscle lisible
FUSION=[('sternohyoid|omohyoid|scalenus|levator scap','sternohyoid'),('splenius|semispinalis','Descending part of trapezius'),
 ('extensor carpi radialis','extensor carpi radialis longus'),('extensor digit(?!orum longus)|extensor indicis|extensor pollicis|abductor pollicis|supinator','extensor digitorum'),('extensor carpi ulnaris|anconeus','extensor carpi ulnaris'),('flexor carpi ulnaris','Humeral head of flexor carpi ulnaris'),
 ('flexor carpi radialis|flexor digitorum (superf|prof)|flexor pollicis|palmaris|pronator','flexor carpi radialis'),
 ('fibularis','fibularis longus'),('extensor digitorum longus|extensor hallucis','extensor digitorum longus'),('flexor digitorum longus|flexor hallucis|tibialis posterior|soleus','soleus'),
 ('iliocostalis|spinalis|longissimus','latissimus dorsi'),('rhomboid','Transverse part of trapezius'),('teres minor','infraspinatus muscle'),('coracobrach','Short head of biceps brachii'),
 ('Medial head of triceps','Long head of triceps brachii'),('gracilis|pectineus|adductor longus|adductor magnus','adductor longus'),('Short head of biceps fem','Long head of biceps femoris'),('vastus intermedius','vastus lateralis')]
for r_,n_ in FUSION: ID[np.isin(ID,[k for k,n in enumerate(noms) if re.search(r_,n)])]=[k for k,n in enumerate(noms) if n==n_][0]
# restes isolés : tendons sous la rotule, petites cases au-dessus de la clavicule
K=lambda n_: [k for k,n in enumerate(noms) if n==n_][0]
x_,y_,z_=np.abs(V[:,0]),V[:,1],V[:,2]; qd=np.isin(ID,num('vastus|rectus femoris|sartorius|semitendinosus|semimembranosus|adductor'))
ID[qd&(z_<.502)&(y_<.0)]=K('tibia'); ID[(ID==K('latissimus dorsi'))&(z_>1.38)&(y_<-.04)]=K('Descending part of trapezius')
ID[(ID==K('sternohyoid'))&(x_>.04)&(z_<1.50)]=K('Descending part of trapezius')
# érecteurs du rachis : visibles de part et d'autre de la colonne lombaire
ER=K('longissimus thoracis'); ID[(ID==K('latissimus dorsi'))&(y_>0)&(warm<.3)&(V[:,0]<np.interp(z_,[.97,1.02,1.10,1.19],[.030,.046,.042,.004]))&(z_<1.19)&(z_>.97)]=ER; TEN[ID==ER]=1
# dentelé antérieur : ses digitations s'engrènent avec l'oblique externe (absentes après projection)
SER=K('serratus anterior'); DOI=np.full(n,np.nan); NF=np.zeros(n,int); fl0=np.isin(ID,[K('external oblique'),K('latissimus dorsi'),SER])&(V[:,0]>.07)&(warm<.35)&(V[:,2]>1.08); ID[ID==SER]=K('latissimus dorsi')
for i_ in range(5):
    b_=np.array([.004,1.292-.036*i_]); p_=np.array([-.088+.013*i_,1.262-.040*i_]); L_=np.linalg.norm(p_-b_); d_=(p_-b_)/L_; q_=V[:,1:3]-b_; al=(q_@d_)/L_; tr=np.abs(q_@np.array([-d_[1],d_[0]])); la=.0185*np.sqrt(np.clip(1-np.clip((al-.45)/.55,0,1)**2,0,1)); m=fl0&(al>0)&(al<1)&(tr<la)
    e_=np.minimum(la-tr,(1-al)*L_)[m]; ID[m]=SER; DOI[m]=np.fmax(np.nan_to_num(DOI[m]),e_)
# couturier (sartorius) : bande continue de l'aile iliaque à la face interne du genou
SA=K('sartorius'); q_=V[:,2]; g_=(V[:,0]>.005)&gg&(q_>.47)&(q_<1.03)&(V[:,0]<.2)
zs=np.array([.495,.54,.58,.62,.66,.70,.74,.78,.82,.86,.90,.94,1.00]); ys=np.interp(zs,[.495,.54,.58,.62,.66,.70,.74],[.006,-.008,-.022,-.042,-.066,-.088,-.103]); xs=np.interp(zs,[.78,.82,.86,.90,.94,1.0],[.050,.062,.076,.091,.106,.128]); CH=[]
for z_,y0,x0 in zip(zs,ys,xs):                       # chemin sur la peau : face avant en haut, face interne en bas
    c_=np.where(g_&(abs(q_-z_)<.003)&((abs(y_-y0)<.004) if z_<.76 else (abs(V[:,0]-x0)<.003)&(N[:,1]<0)))[0]; CH.append(V[c_[V[c_,0].argmin()]] if z_<.76 else V[c_].mean(0))
CH=np.array(CH); zf=np.linspace(.495,1.0,160); CF=np.stack([np.interp(zf,CH[:,2],CH[:,c]) for c in range(3)],1); ds_,ks_=cKDTree(CF).query(V); xm=CF[ks_,0]; yp=np.interp(q_,zf,CF[:,1])
old=(ID==SA)&g_; ID[old&(q_>.93)&(V[:,0]>xm)]=noms.index('tenseur'); old=(ID==SA)&g_; ID[old&(q_>.76)&(V[:,0]<xm)]=K('adductor longus'); ID[old&(q_>.76)&(V[:,0]>=xm)]=K('rectus femoris')
ID[(ID==K('rectus femoris'))&(V[:,0]<xm)&(q_>.76)]=K('adductor longus')
dv_=g_&(q_<=.76)&np.isin(ID,num('rectus femoris|adductor|sartorius|vastus med')); lim=np.interp(q_,[.53,.60,.72,.76],[.10,.098,.080,.06])
ID[dv_&(y_>yp)&(V[:,0]<.12)&(ID!=K('semimembranosus'))]=K('adductor longus'); ID[dv_&(y_<=yp)&(V[:,0]<lim)]=K('vastus medialis'); ID[(ID==SA)&(q_<=.76)&(y_<=yp)]=K('vastus medialis')
ID[g_&(ds_<.0165)&np.isin(ID,num('rectus femoris|adductor|sartorius|tenseur|vastus med|external oblique|semimemb|semitend|gastroc'))&(q_<1.0)&((V[:,0]<.10)|(q_>.8))]=SA; TS_=np.gradient(CF,axis=0)[ks_]
# deltoïde antérieur : sillon delto-pectoral, du milieu de la clavicule à la tubérosité de l'humérus (la projection laissait le pectoral couvrir l'épaule)
AR=np.interp(V[:,0],[.108,.135,.165,.190,.210,.228,.262,.330],[1.452,1.425,1.390,1.360,1.335,1.318,1.312,1.300])
m=gg&(V[:,2]>AR)&(V[:,0]>.108)&(V[:,0]<.335)&(N[:,1]<.15)&(V[:,1]<.02)&np.isin(ID,num('pectoralis|biceps brachii|brachialis|coraco|Lateral head of tri'))
ID[m]=K('Clavicular part of deltoid muscle') if 'Clavicular part of deltoid muscle' in list(noms) else num('Clavicular part of delt')[0]; TEN[m]=1
# petits îlots : vote majoritaire du voisinage
G=np.where(gg)[0]; T=cKDTree(V[G])
for r,k in ((.004,20),(.006,60),(.008,130),(.008,130),(.008,130),(.006,60)):
    dd,ii=T.query(V[G],k=k); lab=ID[G][ii]; best=ID[G].copy(); sc=(lab==best[:,None]).sum(1)
    for c in range(k):
        s_=(lab==lab[:,c:c+1]).sum(1); u=s_>sc; best[u]=lab[u,c]; sc[u]=s_[u]
    ch=best!=ID[G]
    for q in np.where(ch)[0]: o=ii[q][lab[q]==best[q]][0]; DIR[G[q]]=DIR[G[o]]
    ID[G]=best
# bord flanc / grand dorsal : ligne franche
fl=np.where(np.isin(ID,[K('latissimus dorsi'),K('external oblique')]))[0]; e_=fl[::10]; ob=ID[e_]==K('external oblique')
fl=fl[ID[fl]!=SER]; ID[fl]=np.where(ob[cKDTree(V[e_]).query(V[fl],k=60)[1]].mean(1)>.5,K('external oblique'),K('latissimus dorsi'))
# sens des fibres : tangent à la peau, lissé dans chaque muscle ; relief : détail seulement
AX=[('extensor|flexor|fibularis|tibialis|tibia|palmaris|brachioradialis|calcaneal|abductor poll|anconeus',)]
lm=np.isin(ID,num(AX[0][0])); jam=V[:,2]<.62; J=C.J
axe=lambda r,d: DIR.__setitem__(np.isin(ID,num(r)),np.array(d,float))
def pole(r,p,sens=1.,biais=(0,0,0)):
    m=np.isin(ID,num(r)); d=(np.array(p)-V[m])*sens; DIR[m]=d/np.linalg.norm(d,axis=1,keepdims=True)+np.array(biais,float)
SS,EE,WW,CO=J('upperarm01.L'),J('lowerarm01.L'),J('wrist.L'),J('foot.L'); GE=J('lowerleg01.L')
DIR[lm&jam]=CO-GE; DIR[lm&~jam]=WW-EE                                   # muscles longs de l'avant-bras et de la jambe
# des origines vers l'insertion (repères anatomiques) : les fibres convergent en éventail
pole('pectoralis',SS+.27*(EE-SS)+[0,-.04,0]); pole('deltoid',SS+.55*(EE-SS)+[.03,0,.03])
pole('Descending part|Transverse part',(.178,.005,1.482)); pole('Ascending part',(.105,.07,1.445)); pole('latissimus',(.236,.0,1.345)); pole('infraspinatus',(.262,.02,1.43)); pole('teres major',(.268,-.01,1.345))
axe('external oblique',(-.55,-.2,-.8)); axe('serratus',(0,-.92,-.36)); axe('rectus abdominis|sternohyoid',(0,0,1)); pole('sternocleido',(.010,-.10,1.42),-1)
axe('longissimus',(.06,0,1)); axe('gluteus maximus',(.75,0,-.65)); pole('gluteus medius|gluteus minimus',(.165,-.005,.89))
ROT=(.137,-.085,.53); pole('rectus femoris',ROT); pole('vastus lateralis',ROT,1,(-.28,-.22,0)); pole('vastus medialis',ROT,1,(.30,-.15,0))
pole('adductor',(.012,-.05,.95),-1); pole('biceps femoris|semitend|semimemb',(.070,.05,.89),-1); pole('gastrocnemius',(.187,.035,.12)); axe('soleus|calcaneal',CO-GE)
m=ID==SA; DIR[m]=-TS_[m]/np.linalg.norm(TS_[m],axis=1,keepdims=True); axe('tenseur',(.12,.1,-1))
pole('biceps brachii|brachialis',EE+[.01,-.05,-.005]); pole('triceps',EE+[0,.05,.012])
DIR-=N*(DIR*N).sum(1)[:,None]; DIR/=np.maximum(np.linalg.norm(DIR,axis=1,keepdims=True),1e-9)
dd,ii=T.query(V[G],k=60); mm=(ID[G][ii]==ID[G][:,None]); GR=groupe(noms); gg_=(GR[ID[G]][ii]==GR[ID[G]][:,None])
for _ in range(3):
    v=DIR[G][ii]; s_=np.sign((v*DIR[G][:,None]).sum(-1,keepdims=True)); a=(v*s_*mm[...,None]).sum(1); a-=N[G]*(a*N[G]).sum(1)[:,None]; DIR[G]=a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-9)
TEN[G]=(TEN[G][ii]*mm).sum(1)/mm.sum(1); OFF[G]=(OFF[G][ii]*gg_).sum(1)/gg_.sum(1)
# distance au bord du muscle
bord=(~mm[:,:9]).any(1); B1=cKDTree(V[G][bord]); BD=np.zeros(n); BD[G]=B1.query(V[G])[0]
# abdominaux en tablettes, dentelures du flanc : sillons ajoutés comme des bords de muscle
ra=ID==K('rectus abdominis'); BD[ra]=np.minimum(BD[ra],np.maximum(RI[ra],0))
pe=np.isin(ID,num('pectoralis|trapezius|latissimus'))&(warm<.5); BD[pe]=np.minimum(BD[pe],np.maximum(np.abs(V[pe,0])-.0025,0))       # sillon du sternum et de la colonne
dg=np.nan_to_num(DOI,nan=1.); m=ID==SER; BD[m]=np.minimum(BD[m],dg[m])
o=np.nan_to_num(OFF[G],nan=-.013); o=np.clip(o,-.035,.004); far=T.query(V[G][::1],k=1)[0]
# passe-bas large (échantillon)
sub=G[::12]; Ts=cKDTree(V[sub]); dd,ii=Ts.query(V[G],k=90); w=np.exp(-.5*(dd/.028)**2)*(np.einsum('ijk,ik->ij',N[sub][ii],N[G])>.2); os_=np.nan_to_num(OFF[sub],nan=-.013).clip(-.035,.004); low=(w*os_[ii]).sum(1)/w.sum(1)
REL=np.zeros(n); cou=np.clip((V[G,2]-1.44)/.05,0,1)*(warm[G]<.3); av=np.clip((.13-V[G,2])/.05,0,1); REL[G]=np.clip(o-low,-.003,.003)*.5*(1-.75*cou)*(1-.3*av)+.0065*(1-np.exp(-BD[G]/.010))*(1-.5*cou)-.004
nu=np.where((V[:,0]>-.02)&(ID<0)&((wm>.5)|(wp>.5)))[0]; q=cKDTree(V[nu]).query(V[G])[0]; REL[G]*=np.clip(q/.04,0,1)      # raccord doux avec les mains et les pieds
# symétrie : copie sur le côté droit
R=np.where(V[:,0]<0)[0]; dd,ii=cKDTree(V).query(V[R]*[-1,1,1]); print('symetrie',dd.max())
for a in (ID,TEN,REL,BD,RI): a[R]=a[ii]
DIR[R]=DIR[ii]*[-1,1,1]
np.savez('cuit.npz',V=V.astype(np.float32),Q=Q,N=N.astype(np.float32),ID=ID.astype(np.int16),DIR=DIR.astype(np.float32),TEN=TEN.astype(np.float32),REL=REL.astype(np.float32),BD=BD.astype(np.float32),RI=RI.astype(np.float32),noms=noms,wt=wt,wm=wm,wp=wp,warm=warm); np.save('W3.npy',W)
