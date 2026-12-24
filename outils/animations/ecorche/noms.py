import numpy as np, cv2, re
from PIL import Image, ImageDraw, ImageFont
F=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',23); FB=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',34)
S=1150; M=290; L=S+2*M-230
def vue(n,titre,g,d):
    Z=np.load(f'{n}.npz',allow_pickle=True); idt=Z['ident']; no=[str(x) for x in Z['noms']]; h=idt.shape[0]; W=Image.new('RGB',(L,S+110),'white'); W.paste(Image.open(f'{n}-h.png').convert('RGB').resize((S,S),Image.LANCZOS),((L-S)//2,80)); dr=ImageDraw.Draw(W); dr.text((L/2,42),titre,font=FB,fill='#1c2126',anchor='mm')
    for cote,l in ((0,g),(1,d)):
        P=[]
        for nom,r in l:
            m=np.isin(idt,[i for i,x in enumerate(no) if re.search(r,x)]).astype(np.uint8); m[:,(h//2 if cote==0 else 0):(h if cote==0 else h//2)]=0
            D=cv2.distanceTransform(m,cv2.DIST_L2,5); y,x=np.unravel_index(D.argmax(),D.shape)
            if D.max()<4: print('absent',nom,D.max()); continue
            P.append([y/h*S+80,x/h*S+(L-S)//2,nom])
        P.sort(); ys=[]; 
        for p in P: ys.append(max(p[0],(ys[-1]+40) if ys else 100))
        for i in range(len(ys)-1,-1,-1): ys[i]=min(ys[i],S+60-40*(len(ys)-1-i))
        for (y,x,nom),yy in zip(P,ys):
            tx=16 if cote==0 else L-16; w=dr.textlength(nom,font=F); bx=tx+w+8 if cote==0 else tx-w-8
            dr.line([(bx,yy),(x,y)],fill='#1565c0',width=2); dr.ellipse((x-5,y-5,x+5,y+5),fill='#1565c0',outline='white'); dr.text((tx,yy),nom,font=F,fill='#1c2126',anchor='lm' if cote==0 else 'rm')
    return W
a=vue('fa','Face',[('Trapèze','Descending part'),('Deltoïde','deltoid'),('Biceps','biceps brachii'),('Fléchisseurs du poignet','flexor carpi rad'),('Dentelé antérieur','serratus'),('Oblique externe','external oblique'),('Tenseur du fascia lata','tenseur'),('Droit fémoral','rectus femoris'),('Vaste latéral','vastus lat'),('Tibial antérieur','tibialis ant'),('Tibia (os)','^tibia$')],
 [('Sterno-cléido-mastoïdien','sternocleido'),('Grand pectoral','pectoralis'),('Brachio-radial','brachioradialis'),('Droit de l\'abdomen','rectus abd'),('Adducteurs','adductor'),('Sartorius','sartorius'),('Vaste médial','vastus med'),('Rotule (os)','patella'),('Jumeaux','gastrocnemius')])
b=vue('do','Dos',[('Trapèze','trapezius'),('Deltoïde postérieur','Spinal part'),('Infra-épineux','infraspinatus'),('Triceps','triceps'),('Moyen fessier','gluteus med'),('Biceps fémoral','biceps femoris'),('Jumeaux','gastrocnemius')],
 [('Grand rond','teres major'),('Extenseurs du poignet','extensor'),('Grand dorsal','latissimus'),('Grand fessier','gluteus max'),('Semi-tendineux','semitend'),('Semi-membraneux','semimemb'),('Vaste latéral','vastus lat'),('Tendon d\'Achille','calcaneal')])
W=Image.new('RGB',(L,2*b.height),'white'); W.paste(a,(0,0)); W.paste(b,(0,b.height)); W.save('planche-muscles.png')
