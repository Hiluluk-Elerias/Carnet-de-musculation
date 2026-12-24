"""monte.py <racine de l'appli> [exos...] : 12 images -> animation WebP transparente (aller-retour) + vignette + champ « anim » de fiches.json"""
import sys, os, json, numpy as np
from PIL import Image
S=640; APP=sys.argv[1]; D=f'{APP}/fiches/anim'; F=json.load(open(f'{APP}/fiches/fiches.json'))
def ouvre(f):
    # ombre estompée près des bords pour qu'elle ne soit pas coupée net
    a=np.asarray(Image.open(f).convert('RGBA')).copy(); x=np.arange(S); r=np.clip(np.minimum(x,S-1-x)/100,0,1); b=np.clip((S-1-x)/40,0,1)[:,None]
    a[...,3]=np.where(a[...,3]<150,a[...,3]*r[None]*b,a[...,3]).astype(np.uint8); a[a[...,3]<3]=0; return Image.fromarray(a)
def vignette(v,o):
    """carré cadré sur le personnage (tons clairs et rouges), le matériel peut dépasser"""
    p=np.asarray(v).astype(int); m=(p[...,3]>200)&(p[...,:3].max(2)>165); y_,x_=np.where(m); l=lambda q:(np.percentile(q,.2),np.percentile(q,99.8)); (x0,x1),(y0,y1)=l(x_),l(y_)
    c=max(x1-x0,y1-y0)*1.16; x,y=(x0+x1)/2,(y0+y1)/2
    v.crop([int(q) for q in (x-c/2,y-c/2,x+c/2,y+c/2)]).resize((200,200),Image.LANCZOS).save(o,quality=80)
for e in sys.argv[2:] or [k for k in F if os.path.exists(f'fr/{k}-11-h.png')]:
    im=[ouvre(f'fr/{e}-{i:02d}-h.png') for i in range(12)]; seq=im+im[-2:0:-1]; o=f'{D}/{e}-2.webp'
    if not os.path.exists(o) or os.path.getmtime(f'fr/{e}-11-h.png')>os.path.getmtime(o):
        seq[0].save(o,save_all=True,append_images=seq[1:],duration=[700]+[70]*10+[1100]+[150]*10,loop=0,quality=62,alpha_quality=100,method=4); vignette(im[-1],f'{D}/{e}-2-v.webp')
    F[e]['anim']=f'fiches/anim/{e}-2.webp'; print(e,os.path.getsize(o)//1024,'Ko',flush=True)
open(f'{APP}/fiches/fiches.json','w').write(json.dumps(F,ensure_ascii=False,indent=1)+'\n')
