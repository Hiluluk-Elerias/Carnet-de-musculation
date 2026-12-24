from ras import *; import sys, cv2, zlib, colorsys
D=np.load(sys.argv[1]); V,N,ID=D['V'],D['N'],D['ID']; T=quads(D['Q']); noms=D['noms']
col=np.array([colorsys.hsv_to_rgb((zlib.crc32(n.encode())%997)/997,.65,.95) for n in noms]+[(.8,.8,.8)])
ims=[]
for az in (-5,45,90,135,180):
    c=Cam((.25,0,.9),az,0,1.85,560,1000); z,f,b=raster(c,V,T); m=f>=0; im=np.ones((1000,560,3)); k=T[f[m]][np.arange(m.sum()),np.stack([b[m][:,0],b[m][:,1],1-b[m].sum(1)],1).argmax(1)]
    im[m]=col[ID[k]]*(.35+.65*np.clip(N[k]@c.d,0,1))[:,None]; im=(im*255).astype(np.uint8)[:,:,::-1].copy()
    for j in range(len(noms)):
        w=np.zeros(m.shape,bool); w[m]=ID[k]==j
        if w.sum()>500: y,x=np.nonzero(w); q=np.argmin((x-np.median(x))**2+(y-np.median(y))**2); cv2.putText(im,noms[j].replace(' part of','').replace(' head of','')[:16],(x[q]-25,y[q]),0,.33,(0,0,0),1,16)
    ims.append(im)
cv2.imwrite(sys.argv[2],np.hstack(ims))
