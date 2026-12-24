"""Étape 1 : pose + rendu argile (ombres douces) + tampons (muscle, fibres, bord...). rendb.py <taille> <exo@t@sortie.npz>... : garde tout en mémoire entre les images"""
import sys; sys.path.insert(0,'..'); sys.path.insert(0,'.')
TACHES=[(a.split('@')[0],float(a.split('@')[1]),a.split('@')[2]) for a in sys.argv[2:]]; H=int(sys.argv[1]); gain=.8; exo=None
sys.argv=['x','corps2.npz','.','x']
import seances as se, copy
from seances import *
from ras import *
from muscles import normales as nq
from tete import *
from vtete import cheveux, oeil
from scipy.spatial import cKDTree
Z=np.load('corps2.npz'); RNG=np.random.default_rng(4)
D=np.load('cuit.npz'); W3=np.load('W3.npy'); V=D['V'].astype(float); N=D['N'].astype(float); Q=D['Q']
SANS=bool(int(__import__('os').environ.get('SANSVISAGE','0')))
if SANS:
    from sansvisage import efface; V,NL,KL,Q=efface(V,Q,D['wt']); N=nq(V,Q); N=N*(1-KL[:,None])+NL*KL[:,None]; N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-9)
if SANS: print('pieces',len(Q)-len(D['Q']),(KL>0).sum())
fin=copy.copy(C); fin.V=V; fin.W=W3
S={}; ST=np.load('stries.npy')
# muscles colorés là où les fiches de l'appli en disent plus que la pose d'origine
COUL={'dev-militaire':(['delt_ant','delt_moy','triceps'],['trap_sup','dentele','abdos','fessier']),'pompes-declinees':(['pec_haut','pec_bas','triceps'],['delt_ant','dentele','abdos']),
 'extension-poignet':(['ext_rad','ext_doigts'],['ext_uln']),'curl-inverse':(['long_sup','brachial'],['biceps_seul','ext_av']),'pallof':(['oblique','abdos'],['moyen_fessier','delt_ant','dentele']),
 'pronation-supination':(['long_sup','flech_av'],['ext_av'])}
def interp_lev(V):
    d,i=cKDTree(C.V).query(V,k=3); w=1/(d+1e-6); return (Z['levres'][i]*w).sum(1)/w.sum(1)
def _reg():
    """épaules : opérateur de lissage, pour détendre le pli du deltoïde et du pectoral quand le bras descend (delta mush)"""
    import scipy.sparse as sp
    J=C.J('upperarm01.L'); r=np.linalg.norm(V*0+np.stack([np.abs(V[:,0]),V[:,1],V[:,2]],1)-(J+(C.J('lowerarm01.L')-J)*.12),axis=1); idx=np.where(r<.19)[0]; loc=np.full(len(V),-1); loc[idx]=np.arange(len(idx))
    e=np.concatenate([np.stack([Q[:,a],Q[:,(a+1)%4]],1) for a in range(4)]); e=loc[e]; e=e[(e>=0).all(1)]; n=len(idx)
    A=sp.coo_matrix((np.ones(2*len(e)),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(n,n)).tocsr(); A.data[:]=1; d=np.maximum(np.asarray(A.sum(1)).ravel(),1); L=(sp.diags(.5/d)@A+sp.identity(n)*.5).tocsr().astype(np.float32)
    m=np.clip((.17-r[idx])/.06,0,1); return idx,L,(m*m*(3-2*m))[:,None]
RIDX,LISS,RM=_reg()
import scipy.sparse as _sp; from scipy.sparse.linalg import splu
_n=len(RIDX); LAM=float(os.environ.get('LISSE','4000')); print('epaules',_n,flush=True)
_LU=splu((_sp.identity(_n)+_sp.diags(LAM*RM.ravel())@(_sp.identity(_n)-LISS)).tocsc(),permc_spec='MMD_AT_PLUS_A')
def lisse(P): return _LU.solve(np.asarray(P,float))
VLIS=lisse(V[RIDX])
def detend(f,V0,X):
    g=copy.copy(f); g.W=f.W[RIDX]; X=X.copy(); X[RIDX]=lisse(g.peau(V[RIDX]))+(X[RIDX]-g.peau(VLIS)); return X
def corps_fin(princ,second,cotes='LR',pouce=False):
    S['cotes']=cotes
    f=copy.copy(C); f.W=W3
    V0=V+N*(D['REL']*gain)[:,None]; X=detend(f,V0,f.peau(V0)); d=f.peau(V0+D['DIR']*.004)-X; X[:,2]=np.maximum(X[:,2],.002); princ,second=COUL.get(exo,(princ,second)); S.update(X=X,DIR=d,princ=princ,second=second)
    o=maille('corps',X,Q); m=mat('argile','#f2f2f2',.75,spec=.15); o.data.materials.append(m); o['b']=1
    R=C.R[C.i['head']]
    if SANS:
        nn=nq(X,Q)*(1-KL[:,None])+(NL@R.T)*KL[:,None]; nn/=np.maximum(np.linalg.norm(nn,axis=1,keepdims=True),1e-9); o.data.normals_split_custom_set_from_vertices(nn.tolist())
    p=C.p[C.i['head']]; J0=C.J('head'); eL,eR=Z['oeilL'],Z['oeilR']; c0=[(e.min(0)+e.max(0))/2 for e in (eL,eR)]; ray=(eL[:,2].max()-eL[:,2].min())/2
    for c in ([] if SANS else c0): oeil(p+R@(c-J0),ray,R)
    Vb,Qb=C.V.astype(float),C.Q; wt=C.W[:,[i for i,o_ in enumerate(C.os) if o_.startswith('head')]].astype(float).sum(1); T=cKDTree(Vb); S['mx']=[]
    for nom,(K,r),coul,rug in (('cheveux',meches(Vb,Qb,wt,RNG),'#3b3b3d',.42),('sourcils',sourcils(Vb,Qb,RNG,c0[0][0],c0[0][2]),'#38383a',.6))[:0 if SANS else 2]:
        n_m,k_,_=K.shape; f=copy.copy(C); f.W=np.repeat(C.W[T.query(K[:,0])[1]],k_,0); K=f.peau(K.reshape(-1,3)).reshape(n_m,k_,3); cheveux(K,r,mat(nom,coul,rug)); S['mx'].append((nom,K,r))
import boucles as bo
se.dessine=corps_fin; bo.dessine=corps_fin
se.mats=lambda: dict(acier=mat('acier','#a4a8ae',.35,.3),noir=mat('noir','#4c5058',.5),bois=mat('assise','#7b8089',.6),corde=mat('corde','#b9b4a8',.8),cadre=mat('cadre','#80858e',.45,.3),cable=mat('cable','#6a6f77',.5))
def repos(t): C.reset(); C.tronc(np.eye(3)); C.R,C.p=C.fk(); se.dessine([],[]); se.sol()
se.BOUCLES['repos']=(repos,(0,0,.9),0,2,1.95)
bo.mats=se.mats
se.BOUCLES.update({'face-pull':bo.BOUCLES['face'],'split-squat':bo.BOUCLES['split'],'ecarte-incline-halteres':bo.BOUCLES['ecarte']}) if hasattr(bo,'BOUCLES') and 'face' in bo.BOUCLES else None
import os, json, subprocess
# faisceau claviculaire (tiers haut du grand pectoral) : séparé seulement quand il est coloré à part
_v=D['V']; IDH=D['ID'].copy(); IDH[np.isin(IDH,[29,33])&(_v[:,2]>1.378-.25*np.abs(_v[:,0]))]=30
CAM=json.load(open('cam.json'))
def une():
    exec(CORPS,globals())
CORPS=compile(r'''f,vise,az,el,h=se.BOUCLES[exo]
if exo in CAM: az,el,x_,y_,z_,h=CAM[exo]; vise=(x_,y_,z_)
import os
if os.environ.get('CADRE'): x_,y_,z_,h=map(float,os.environ['CADRE'].split(',')); vise=(x_,y_,z_)
if os.environ.get('AZ'): az=float(os.environ['AZ'])
import os
sc=scene(H,H,int(os.environ.get('ECH','24'))); sc.world.node_tree.nodes['Background'].inputs[1].default_value=.30; sc.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1)
f(t)
for k_,o_ in enumerate([o for o in bpy.context.scene.objects if o.type=='MESH' and o.name!='corps' and not o.is_shadow_catcher and len(o.data.vertices)<400]): o_.scale=[s*(1+.004*(k_%5)) for s in o_.scale]        # faces confondues : évite les carrés noirs
a=np.radians(az-48); lampe((4*np.sin(a),-4*np.cos(a),4.6),(0,0,1),120,1.3); a=np.radians(az+80); lampe((4*np.sin(a),-4*np.cos(a),2.2),(0,0,1),12,2.)
camera(vise,az,el,h); sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_depth='16'; rendre(out.replace('.npz','.png'))
# tampons
cam=Cam(vise,az,el,h,H,H); T=quads(Q); XS=[S['X']]; TS=[T]; n=len(V); nb0=len(T); obj=[np.zeros(nb0,int)]
dg=bpy.context.evaluated_depsgraph_get(); ko=1; nomsobj=['corps']
for o in bpy.context.scene.objects:
    if o.name=='corps' or o.type not in('MESH','CURVE') or o.is_shadow_catcher: continue
    e=o.evaluated_get(dg); me=e.to_mesh(); me.calc_loop_triangles()
    v=np.array([e.matrix_world@q.co for q in me.vertices]).reshape(-1,3); tr=np.array([q.vertices[:] for q in me.loop_triangles],int).reshape(-1,3)
    XS.append(v); TS.append(tr+n); n+=len(v); obj.append(np.full(len(tr),ko)); ko+=1; nomsobj.append(e.active_material.name if e.active_material else '')
for nom,K,r_ in S['mx']:
    v,tr=rubans(K,r_*1.15,cam.o); XS.append(v); TS.append(tr+n); n+=len(v); obj.append(np.full(len(tr),ko)); ko+=1; nomsobj.append(nom)
z,fid,ba=raster(cam,np.concatenate(XS),np.concatenate(TS)); ob=np.where(fid>=0,np.concatenate(obj)[fid],-1); fb=np.where(ob==0,fid,-1)
X=S['X']; Np=nq(X,Q)
def b(A): return interp(np.asarray(A,float),T,fb,ba)
LV=interp_lev(V)
dirp=cam.proj(X+S['DIR'])[:,:2]-cam.proj(X)[:,:2]
mm=fb>=0; k=T[fb[mm]][np.arange(mm.sum()),np.stack([ba[mm][:,0],ba[mm][:,1],1-ba[mm].sum(1)],1).argmax(1)]
ident=np.full(fb.shape,-2,np.int16); ident[mm]=(IDH if exo=='ecarte-incline-halteres' else D['ID'])[k]; cot=np.zeros(fb.shape,np.int8); cot[mm]=np.sign(V[k,0])
# sens des fibres : vecteur signé pris au sommet le plus proche (évite les annulations entre muscles)
dv=np.zeros(fb.shape+(2,)); dv[mm]=dirp[k]
XR=abs(V[:,0]); P=se.P if hasattr(se,'P') else None
ch=V[:,2]-(1.695-.55*np.clip(V[:,1]+.115,0,.075)-.9*np.clip(V[:,1]+.04,0,.2)); ch=np.where((D['wt']>.5)&(XR<.0765+9*(XR*0+V[:,2]>1.69)),np.clip(ch,-.03,.03),-.03)
from tete import hauteur_ligne
or_=(XR>.0725)&(V[:,2]<1.682)&(V[:,1]>-.068)&(V[:,1]<.03); ch=np.where((D['wt']>.5)&~or_,np.clip(hauteur_ligne(V[:,0],V[:,1],V[:,2]),-.03,.05),-.03)
a_,b_=C.J('upperleg01.L'),C.J('lowerleg01.L'); u_=(b_-a_)/np.linalg.norm(b_-a_)**2; tc=(np.stack([XR,V[:,1],V[:,2]],1)-a_)@u_
sh=np.minimum(1.06-V[:,2]-.10*np.clip(-V[:,1],0,.1),(.50-tc)*.43); sh=np.where((D['warm']<.1)&(V[:,2]>.55),np.clip(sh,-.03,.03),-.03)
ligne=np.where(V[:,1]<0,.875+1.05*np.clip(XR-.045,0,1),.86+.95*np.clip(XR-.03,0,1)); sl_=np.minimum(1.0-V[:,2]-.10*np.clip(-V[:,1],0,.1),(V[:,2]-ligne)*.7); sl_=np.where((D['warm']<.1)&(V[:,2]>.6),np.clip(sl_,-.03,.03),-.03)
np.savez(out,z=np.where(fid>=0,z,99).astype(np.float32),ob=ob.astype(np.int16),ident=ident,dv=dv.astype(np.float32),nr=(b(Np)@np.stack([cam.r,cam.u,cam.d],1)).astype(np.float32),s1=b(ST[:,0]).astype(np.float32),s2=b(ST[:,1]).astype(np.float32),bd=b(D['BD']).astype(np.float32),ten=b(D['TEN']).astype(np.float32),ri=b(D['RI']).astype(np.float32),ch=b(ch*0-.03 if SANS else ch).astype(np.float32),sh=b(sh).astype(np.float32),sl=b(sl_).astype(np.float32),levres=b(LV*0 if SANS else LV),tete=b(D['wt']).astype(np.float32),noms=D['noms'],nomsobj=nomsobj,princ=S['princ'],second=S['second'],cotes=S['cotes'],cote=np.where(mm,0,0).astype(np.int8) if S['cotes']=='LR' else cot)
''','image','exec')
for exo,t,out in TACHES:
    if os.path.exists(out.replace('.npz','-h.png')): continue
    une(); subprocess.run([sys.executable,'style.py',out,'hevy',out.replace('.npz','-h.png')],check=True); os.environ.get('GARDE') or (os.remove(out),os.remove(out.replace('.npz','.png'))); print('IMAGE',out,flush=True)
