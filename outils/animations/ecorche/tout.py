"""tout.py <part 0|1> : calcule toutes les animations, 12 images de 1280 px par exercice (reprend où il s'est arrêté)"""
import sys,os,json,numpy as np
E=list(json.load(open('cam.json')))
E=sorted(E); p=int(sys.argv[1]); L=E if p==0 else E[::-1]
T=[f'{e}@{.5-.5*np.cos(np.pi*i/11):.6f}@fr/{e}-{i:02d}.npz' for e in L for i in range(12) if not os.path.exists(f'fr/{e}-{i:02d}-h.png')]
os.environ.update(SANSVISAGE='1',ECH='10'); os.execv(sys.executable,[sys.executable,'rendb.py','1280']+T)
