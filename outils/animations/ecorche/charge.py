"""Charge l'atlas BodyParts3D (CC BY 4.0, (c) DBCLS) : muscles, os, peau, en mètres, Z en haut, face à -Y, gauche en +X."""
import json, gzip, numpy as np
R='anatomy-model/model/'
A=json.load(open(R+'atlas.json')); _c={}
def bloc(k):
    if k not in _c: _c[k]=gzip.open(R+A['chunks'][k]['gzip']).read()
    return _c[k]
def piece(p):
    b=bloc(p['chunk']); v=np.frombuffer(b,'<f4',p['vertexCount']*3,p['positions']).reshape(-1,3).astype(float)
    m=max(1,0); t='<u4' if p.get('indexType')!='u16' else '<u2'
    f=np.frombuffer(b,t,p['indexCount'],p['indices']).reshape(-1,3).astype(int)
    return np.stack([v[:,0],-v[:,2],v[:,1]],1), f
