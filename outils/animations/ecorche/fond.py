"""Pose des images transparentes sur le fond de tuile de l'appli. fond.py <sombre|clair> <taille> <sortie> <images...>"""
import sys, numpy as np, cv2
C={'sombre':('39424e','222831'),'clair':('f7f9fb','e3e8ee')}
def tuile(h,m):
    a,b=[np.array([int(x[i:i+2],16) for i in(4,2,0)],float) for x in C[m]]; y,x=np.mgrid[:h,:h]/h; t=np.clip(np.hypot(x-.5,y-.38)/np.hypot(.5,.62),0,1)[...,None]; return a*(1-t)+b*t
def pose(f,m,h):
    i=(cv2.imread(f,-1) if isinstance(f,str) else f).astype(float); i=cv2.resize(np.dstack([i[...,:3]*i[...,3:]/255,i[...,3]]),(h,h),interpolation=cv2.INTER_AREA if h<i.shape[0] else cv2.INTER_CUBIC); return np.clip(i[...,:3]+tuile(h,m)*(1-i[...,3:]/255),0,255).astype(np.uint8)
if __name__=='__main__': cv2.imwrite(sys.argv[3],np.hstack([pose(f,sys.argv[1],int(sys.argv[2])) for f in sys.argv[4:]]))
