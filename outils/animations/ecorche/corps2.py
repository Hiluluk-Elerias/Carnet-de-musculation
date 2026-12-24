"""Prépare le mannequin au repos : base MakeHuman (CC0), morphologie sportive, maillage subdivisé, poids des os.
Usage : python corps.py <dossier mpfb2> <sortie.npz>"""
import sys, json, gzip
import numpy as np
import bpy

D, OUT = sys.argv[1], sys.argv[2]
V, F, groups, cur = [], [], {}, None
for l in open(f'{D}/3dobjs/base.obj'):
    t = l.split()
    if not t: continue
    if t[0] == 'v': V.append([float(x) for x in t[1:4]])
    elif t[0] == 'g': cur = t[1]
    elif t[0] == 'f':
        f = [int(x.split('/')[0]) - 1 for x in t[1:]]
        F.append(f); groups.setdefault(cur, []).append(len(F) - 1)
V = np.array(V)


def target(name, k):
    for l in gzip.open(f'{D}/targets/{name}.target.gz', 'rt'):
        t = l.split()
        if len(t) == 4 and t[0][0] != '#':
            V[int(t[0])] += k * np.array([float(x) for x in t[1:]])


for r, k in (('caucasian', 1.0),): target(f'macrodetails/{r}-male-young', k)
MUSC, MINCE = 1.45, 0.30        # au-delà de 1 : carrure de culturiste
for m, a in (('maxmuscle', MUSC), ('averagemuscle', 1 - MUSC)):
    for w, b in (('minweight', MINCE), ('averageweight', 1 - MINCE)):
        if a * b == 0: continue
        target(f'macrodetails/universal-male-young-{m}-{w}', a * b)
        target(f'macrodetails/proportions/male-young-{m}-{w}-idealproportions', a * b * 0.9)
target('pelvis/bulge-decr', 1.0)
REGL = {'torso/torso-vshape-incr': .75, 'torso/torso-muscle-pectoral-incr': 1.0, 'torso/torso-muscle-dorsi-incr': 1.0, 'torso/torso-scale-horiz-incr': .25, 'torso/measure-waist-circ-decr': .25, 'stomach/stomach-tone-incr': .6,
        'head/head-square': .20, 'head/head-scale-vert-decr': .12, 'head/head-fat-decr': .5, 'head/head-scale-depth-decr': .10, 'head/head-angle-in': .0, 'neck/neck-scale-horiz-incr': .9, 'neck/neck-scale-depth-incr': .6,
        'chin/chin-prominent-incr': .35, 'chin/chin-width-incr': .12, 'chin/chin-bones-incr': .35, 'chin/chin-height-decr': .30, 'chin/chin-cleft-incr': .25,
        'eyebrows/eyebrows-trans-down': .30, 'eyebrows/eyebrows-trans-forward': .45, 'nose/nose-scale-horiz-decr': .20, 'nose/nose-width2-decr': .2, 'nose/nose-greek-incr': .35, 'nose/nose-flaring-decr': .2, 'nose/nose-scale-depth-incr': .2,
        'mouth/mouth-scale-horiz-incr': .25, 'mouth/mouth-lowerlip-volume-incr': .2, 'mouth/mouth-angles-up': .15, 'forehead/forehead-temple-decr': .2}
REGL.update({f'{d}/{c}-{n}': k for c in 'lr' for d, n, k in (('cheek', 'cheek-bones-incr', .5), ('cheek', 'cheek-volume-decr', .55), ('cheek', 'cheek-inner-decr', .25), ('eyes', 'eye-height2-incr', .18), ('eyes', 'eye-epicanthus-out', .5), ('eyes', 'eye-bag-decr', .3), ('ears', 'ear-wing-decr', .5), ('ears', 'ear-scale-decr', .15))})
REGL.update({f'{d}/{c}-{n}': k for c in 'lr' for d, n, k in (('legs', 'upperleg-muscle-incr', 1.5), ('legs', 'lowerleg-muscle-incr', 1.4), ('arms', 'upperarm-muscle-incr', 1.9), ('arms', 'lowerarm-muscle-incr', 2.2), ('arms', 'upperarm-shoulder-muscle-incr', 1.4))})
if len(sys.argv) > 3: REGL.update(json.loads(sys.argv[3]))
for n, k in REGL.items():
    if k: target(n, k)

rig = json.load(open(f'{D}/rigs/standard/rig.default.json')); rig = rig.get('bones', rig)
vg = json.load(open(f'{D}/mesh_metadata/basemesh_vertex_groups.json'))


def joint(e):
    if e['strategy'] == 'CUBE':
        idx = [i for a, b in vg[e['cube_name']] for i in range(a, b + 1)]
        return V[idx].mean(0)
    if e['strategy'] == 'VERTEX': return V[e['vertex_index']]
    return V[e['vertex_indices']].mean(0)


conv = lambda p: np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1) / 10
noms = list(rig)
GARDE = [n for n in noms if not any(n.startswith(x) for x in ('oris', 'oculi', 'orbic', 'levator', 'risorius', 'special', 'temporalis', 'tongue', 'jaw', 'eye', 'breast'))]
tete = {n: conv(joint(rig[n]['head'])) for n in GARDE}
queue = {n: conv(joint(rig[n]['tail'])) for n in GARDE}


def anc(n):
    while n not in tete: n = rig[n]['parent']
    return n


NB = 13380
W = np.zeros((NB, len(GARDE)), np.float32)
poids = json.load(open(f'{D}/rigs/standard/weights.default.json'))['weights']
for n, l in poids.items():
    if n not in rig: continue
    j = GARDE.index(anc(n))
    for i, w in l:
        if i < NB: W[i, j] += w
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
faces = [f for f in F if max(f) < NB]

bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new('b'); me.from_pydata(conv(V[:NB]).tolist(), [], faces)
o = bpy.data.objects.new('b', me); bpy.context.scene.collection.objects.link(o)
# le maillage subdivisé est une combinaison linéaire des sommets : on passe les poids par lots de 3 "positions"
mod = o.modifiers.new('s', 'SUBSURF'); mod.levels = 2; mod.subdivision_type = 'CATMULL_CLARK'


def subdiv(P):
    me.vertices.foreach_set('co', P.astype(np.float32).ravel()); me.update()
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    e = o.evaluated_get(dg).to_mesh()
    a = np.empty(len(e.vertices) * 3, np.float32); e.vertices.foreach_get('co', a)
    q = np.empty(len(e.polygons) * 4, np.int32); e.loops.foreach_get('vertex_index', q)
    return a.reshape(-1, 3), q.reshape(-1, 4)


VS, Q = subdiv(conv(V[:NB]))
WS = []
for k in range(0, len(GARDE), 3):
    b = np.zeros((NB, 3)); c = W[:, k:k + 3]; b[:, :c.shape[1]] = c
    WS.append(subdiv(b)[0][:, :c.shape[1]])
WS = np.clip(np.concatenate(WS, 1), 0, 1); WS /= WS.sum(1, keepdims=True)
sol = VS[:, 2].min(); ech = 1.77 / (VS[:, 2].max() - sol)
T = lambda p: (p - [0, 0, sol]) * ech
lv = np.zeros((NB, 3))
for n in ('mouth/mouth-lowerlip-volume-incr', 'mouth/mouth-upperlip-volume-incr'):
    for l in gzip.open(f'{D}/targets/{n}.target.gz', 'rt'):
        t = l.split()
        if len(t) == 4 and t[0][0] != '#' and int(t[0]) < NB: lv[int(t[0]), 0] = max(lv[int(t[0]), 0], np.linalg.norm([float(x) for x in t[1:]]))
levres = subdiv(lv / lv.max())[0][:, 0]
oeil = lambda g: T(conv(V[sorted({i for f in groups[g] for i in F[f]})]))
np.savez(OUT, levres=levres, oeilL=oeil('helper-l-eye'), oeilR=oeil('helper-r-eye'), cils=oeil('helper-l-eyelashes-1'), V=T(VS), Q=Q, W=WS.astype(np.float16), os=GARDE,
         parent=[GARDE.index(anc(rig[n]['parent'])) if rig[n]['parent'] else -1 for n in GARDE],
         tete=np.array([T(tete[n]) for n in GARDE]), queue=np.array([T(queue[n]) for n in GARDE]))
print(VS.shape, Q.shape, len(GARDE))
