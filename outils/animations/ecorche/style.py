"""Étape 2 : dessin. style.py <tampons.npz> <hevy|ecorche> <sortie.png>"""
import sys, numpy as np, cv2, numba as nb, re
f,st,out=sys.argv[1:4]; D={k:v for k,v in np.load(f,allow_pickle=True).items()}
im=cv2.imread(f.replace('.npz','.png'),-1).astype(np.float32)/65535; A=im[...,3]; L=im[...,:3].mean(2); H=A.shape[0]; e=H/2000
G=lambda x,s:cv2.GaussianBlur(x.astype(np.float32),(0,0),max(s*e,.3)); sm=lambda x,a,b:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
c=lambda h:np.array([int(h[i:i+2],16)/255 for i in(1,3,5)],np.float32); mix=lambda a,b,t:a*(1-t[...,None])+b*t[...,None]
poil=np.isin(D['ob'],[i for i,n in enumerate(D['nomsobj']) if n in('cheveux','sourcils')]); corps=D['ob']==0; fond=D['ob']<0; objs=~corps&~fond; oeil=np.isin(D['ob'],[i for i,n in enumerate(D['nomsobj']) if n.startswith('oeil')])
noms=[str(n).strip('~') for n in D['noms']]; idt=D['ident'].astype(int)
# frontières lissées : chaque pixel prend le muscle majoritaire autour de lui
_b=np.zeros(idt.shape,np.float32); _l=idt.copy()
for _k in np.unique(idt[(D['ob']==0)&(idt>=0)]):
    _g=G(idt==_k,6.5); _m=(_g>_b)&(D['ob']==0)&(idt>=0); _l[_m]=_k; _b[_m]=_g[_m]
idt=_l
MAP={'pec_haut':'Clavicular part of pec','pec_bas':'(Sternocostal|Abdominal) part of pec','delt_ant':'Clavicular part of delt','delt_moy':'Acromial part','delt_post':'Spinal part','triceps':'triceps','biceps':'biceps brachii|brachialis','infra':'infraspinatus','grand_rond':'teres major','trap_sup':'Descending part','trap':'trapezius','rhombo':'Transverse part','dorsal':'latissimus','oblique':'external oblique','dentele':'serratus','ext_rad':'extensor carpi rad','ext_doigts':'extensor digitorum$','ext_uln':'extensor carpi uln','brachial':'brachialis','biceps_seul':'biceps brachii','flech_av':'flexor carpi rad','ext_av':'extensor digitorum$|extensor carpi','long_sup':'brachioradialis','droit_fem':'rectus femoris','vaste_lat':'vastus lateralis|vastus intermedius','vaste_med':'vastus medialis','fessier':'gluteus maximus','moyen_fessier':'gluteus medius','ischio_lat':'biceps femoris','ischio_med':'semitend|semimemb','adduct':'adductor|gracilis|pectineus','lombaire':'iliocostalis|longissimus','abdos':'rectus abdominis','mollet_lat':'Lateral head of gastro','mollet_med':'Medial head of gastro','soleaire':'soleus'}
def masque(l):
    r='|'.join(MAP.get(str(x),str(x)) for x in l); return np.isin(idt,[i for i,n in enumerate(noms) if r and re.search(r,n)])
P1,P2=masque(D['princ']),masque(D['second'])
if 'cotes' in D and str(D['cotes'])!='LR': _c=D['cote']==(1 if str(D['cotes'])=='L' else -1); P1&=_c; P2&=_c
mus=corps&(idt>=0); peau_pres=G((corps&(idt<0)).astype(np.float32),22)>.02; peau=corps&(idt<0)
rng=np.random.default_rng(3)
@nb.njit(cache=True,parallel=True)
def lic(noise,dx,dy,idn,n):
    H,W=noise.shape; o=np.zeros((H,W),np.float32)
    for y in nb.prange(H):
        for x in range(W):
            if idn[y,x]<-1: continue
            s=noise[y,x]; k=1.; i0=idn[y,x]
            for sg in (-1.,1.):
                px,py=x+.5,y+.5; vx,vy=dx[y,x]*sg,dy[y,x]*sg
                for j in range(n):
                    px+=vx;py+=vy; a,b=int(py),int(px)
                    if a<0 or b<0 or a>=H or b>=W or idn[a,b]!=i0: break
                    w=.5+.5*np.cos(np.pi*j/n); s+=noise[a,b]*w;k+=w; qx,qy=dx[a,b],dy[a,b]
                    if qx*vx+qy*vy<0: qx,qy=-qx,-qy
                    vx,vy=qx,qy
            o[y,x]=s/k
    return o
dv=D['dv']; 
nr=D['nr']
# peau (tête, mains, pieds), objets : hachures qui suivent la forme (perpendiculaires à la pente) ou en biais
dh=np.stack([nr[...,1],nr[...,0]],-1); dh=np.stack([G(dh[...,0]*corps,9),G(dh[...,1]*corps,9)],-1); diag=np.array([.62,-.78]); 
d=np.where(mus[...,None],dv,dh*.35+diag*np.sign((dh@diag)+1e-6)[...,None]*.5); d=np.where((objs|fond)[...,None],diag,d); d/=np.maximum(np.linalg.norm(d,axis=-1,keepdims=True),1e-9)
raccourci=np.linalg.norm(dv,axis=-1); idn=np.where(mus,idt,np.where(corps,500,np.where(objs,600+D['ob'],-1))).astype(np.int32)
def fibre(g,long,seed=1):
    n=np.random.default_rng(seed).standard_normal((H,H)).astype(np.float32); n=G(n,g) if np.isscalar(g) else G(n,g[0])-G(n,g[1]); n/=n.std(); r=lic(n,d[...,0].astype(np.float32),d[...,1].astype(np.float32),idn,max(2,int(long*e))); m=idn>-1; r=(r-r[m].mean())/r[m].std(); return r
# contours
z=D['z']; zz=np.where(z>50,z[z<50].max()+.6,z)
def bords(lab):
    b=np.zeros((H,H),np.float32); b[:,1:]+=lab[:,1:]!=lab[:,:-1]; b[1:]+=lab[1:]!=lab[:-1]; return np.clip(b,0,1)
gz=np.zeros((H,H),np.float32); gz[:,1:]=np.abs(np.diff(zz,axis=1)); gz[1:]=np.maximum(gz[1:],np.abs(np.diff(zz,axis=0)))
sil=(gz>.016).astype(np.float32)*(corps|np.roll(corps,1,0)|np.roll(corps,1,1)); dur=np.where(poil|oeil,0,D['ob']); vp=cv2.dilate((poil|oeil).astype(np.uint8),np.ones((3,3),np.uint8))>0; silo=((gz>.02)|(bords(dur)>0)).astype(np.float32)*~vp; sil=sil*~vp
from groupes import groupe
_gr=groupe(D['noms']); _p=np.where(P1,1,np.where(P2,2,0)); im_=np.maximum(bords(np.where(mus,_gr[np.maximum(idt,0)]+5000*_p,-5)),0)*mus*(1-(gz>.01))*(1-peau_pres)
trait=lambda b,s,k:np.clip(G(b,s)*s*e*2.5*k,0,1)
occ=lambda s:np.clip(G(L*corps,s)/np.maximum(G(corps.astype(np.float32),s),1e-3),0,1)
ombre=np.where(fond,A,0); 
bd=np.where(mus,D['bd'],.05); fl=sm(L,.25,.95)
lum=np.where(corps,L,0); a_,b_=.565,.850; lum=np.clip((L-a_)/(b_-a_),0,1); print('tons',a_,b_)
detail=np.where(corps,L-occ(26),0)
print(st)
if st=='hevy':
    f1=D['s1']; f2=D['s2']; os_=np.isin(idt,[i for i,n in enumerate(noms) if re.search('^tibia$|patella|calcaneal',n)]); strie=(.68*np.clip(-f1,0,2)+.32*np.clip(-f2,0,2))*~os_; clair_=np.clip(f1-.3,0,1.6)*~os_; fin=np.where(corps,L-occ(9),0); vol=sm(bd,.0,.010)          # chaque muscle : centre clair, bords sombres
    t=.40+.60*lum+detail*1.4+fin*.9; t=np.where(mus,t*(.66+.36*vol),t); t=np.clip(t,0,1.0); t=t-(.37*strie-.10*clair_-.10*os_)*mus; t=np.clip(t,0,1)
    R=mix(mix(c('#232427'),c('#8b8d90'),np.clip(t*2,0,1)),c('#fbfbfb'),np.clip(t*2-1,0,1)); ten=sm(D['ten'],2.4,4.4)*mus; R=mix(R,np.clip(R*1.12+.05,0,1),ten*.7)
    def rouge(R,m,clair,moyen,fonce,k):
        v=np.clip((.08+.92*lum+detail*2.4+fin*1.6)*(.52+.52*vol)-.36*strie+.16*clair_,0,1); X=np.where((v<.5)[...,None],mix(fonce,moyen,np.clip(v*2,0,1)),mix(moyen,clair,np.clip(v*2-1,0,1)))
        X=mix(X,R,ten*.85); return mix(R,X,G(m.astype(np.float32),2.5)*mus*k)
    R=rouge(R,P1,c('#f79a7c'),c('#de4527'),c('#5f120c'),1.); R=rouge(R,P2,c('#f3cfc6'),c('#d0887c'),c('#6e3a36'),.80)
    chv=sm(D['ch']+.002*f2,-.002,.022)*corps*~mus; R=mix(R,c('#4a4a4d')*(.55+.6*lum[...,None]),chv*.80)
    R*=(1-.50*trait(im_,1.0,.75)*(1-.55*lum))[...,None];
    # visage : lèvres un peu plus foncées, modelé plus doux que sur le corps
    lv=sm(G(D['levres']*corps,1.5),.12,.55)*peau; R=mix(R,R*c('#c9b9b6'),lv*.8)
    ob=np.clip(im[...,:3][...,::-1],0,1); lp=ob.mean(2); q=np.quantile(lp[poil],[.05,.97]) if poil.any() else (0,1); ob=np.where(poil[...,None],mix(c('#161618'),c('#8a8a8e'),np.clip((lp-q[0])/(q[1]-q[0]),0,1)**1.25),ob); mel=np.where(poil,np.clip(A,0,1),1); R=np.where(objs[...,None],ob,R)
    al=np.where(fond,.34*G(ombre,14),1.); R=np.where(fond[...,None],0.,R); tl=trait(np.maximum(sil,silo*.8),1.3,.95)*.85; pm=R*al[...,None]*(1-tl[...,None])+c('#2a2a2c')*tl[...,None]; al=al*(1-tl)+tl
else:
    pap=c('#fbfaf4'); enc=c('#26332f'); f1=fibre(1.25,90); f2=fibre(.8,40,2); gr=G(rng.standard_normal((H,H)),1.0); gr/=gr.std()
    vol=sm(bd,.0005,.011)                                     # chaque muscle s'assombrit vers son bord
    ton=np.clip(.30+.80*lum+detail*1.8,0,1)*(.60+.40*vol); ton=np.where(mus,ton,np.clip(.24+.86*lum+detail*2.4,0,1))
    # traits : l'encre couvre d'autant plus que la zone est sombre, modulée par les fibres
    tr=.62*f1+.38*f2; tr/=tr[corps].std(); cr=np.where(mus,1.,.62)
    enc1=sm(tr*.30*cr+(1-ton)*1.0-.30+.05*gr,-.12,.62)
    lav=np.clip((1-ton)*.55,0,1); base=mix(c('#eef0e6'),c('#8fa39b'),lav)
    R=mix(base,enc,enc1*.80); ten=sm(D['ten'],2.4,4.2)*mus
    def rouge(R,m,k,cl,mo,fo,br):
        v=np.clip(ton*1.05,0,1); X=np.where((v<.55)[...,None],mix(fo,mo,np.clip(v/.55,0,1)),mix(mo,cl,np.clip((v-.55)/.45,0,1)))
        X=mix(X,br,sm(tr*.30+(1-ton)*.85-.36,-.08,.40)*.80); hl=sm(-tr,.7,1.9)*sm(ton,.45,.9); X=mix(X,c('#fbe3b4'),hl*.55)
        Tn=mix(mix(c('#dfe9f0'),c('#7e9bb4'),1-ton),c('#2f465c'),sm(tr*.26+(1-ton)*.8-.42,-.08,.42)*.7); X=mix(X,Tn,ten*.92)
        return mix(R,X,G(m.astype(np.float32),1.)*mus*k)
    R=rouge(R,P1,1.,c('#f08a5a'),c('#d43a26'),c('#96201a'),c('#560e0e')); R=rouge(R,P2,.9,c('#f4c9b0'),c('#e08d74'),c('#a9503f'),c('#5e231c'))
    R=mix(R,mix(c('#e9ecec'),c('#5b6b70'),np.clip((1-ton)*.7+enc1*.35,0,1)),ten*(~P1&~P2)*.55)
    # slip dessiné, cheveux
    sl=sm(D['sl'],-.0006,.0006)*corps; tis=np.clip(.25+.8*lum+.0*tr,0,1); S_=mix(c('#3f4c50'),c('#b9c4c2'),tis); S_=mix(S_,enc,sm(fibre(1.3,60,5)*.22+(1-lum)*.9-.5,0,.4)*.6); R=mix(R,S_,sl)
    ch=sm(D['ch']+.0035*f2,-.004,.016)*corps; R=mix(R,mix(c('#1f2826'),c('#7f8a83'),np.clip(.25+.5*lum-.28*f2,0,1)),ch*.95)
    ob=im[...,:3].mean(2); to=np.clip(ob*1.35,0,1); hb=fibre(1.2,70,7); X=mix(mix(c('#cfd6d0'),c('#5d6b66'),1-to),enc,sm(hb*.20+(1-to)*1.0-.42,-.05,.4)*.9); R=np.where(objs[...,None],X,R)
    so=G(ombre,10); n=G(rng.standard_normal((H,H)),1.1); n/=n.std(); hs=lic(n.astype(np.float32),np.full((H,H),.95,np.float32),np.full((H,H),-.31,np.float32),np.zeros((H,H),np.int32),int(60*e)); hs/=hs.std()
    F=mix(np.broadcast_to(pap,(H,H,3)),c('#6d7a74'),sm(so*1.15+hs*.13-.12,0,.7)*sm(so,.03,.2)*.8); R=np.where(fond[...,None],F,R)
    R=mix(R,enc,trait(im_,1.4,1.0)*.85); R=mix(R,c('#141b19'),trait(np.maximum(sil,silo),1.9,1.0)*.95); R*=(1+.012*gr)[...,None]
pm=cv2.resize(np.clip(pm,0,1).astype(np.float32),(H//2,H//2),interpolation=cv2.INTER_AREA); al=cv2.resize(al.astype(np.float32),(H//2,H//2),interpolation=cv2.INTER_AREA)
R=pm/np.maximum(al,1e-4)[...,None]; cv2.imwrite(out,(np.clip(np.dstack([R[...,::-1],al]),0,1)*255+.5).astype(np.uint8))
