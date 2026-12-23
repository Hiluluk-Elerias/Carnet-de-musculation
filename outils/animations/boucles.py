"""Boucles animées des trois exercices. Usage : python boucles.py <corps.npz> <dossier sortie> <exercice> <images i,j,...> [n]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from pose import *
from rendu import *
from muscles import *

Z = np.array([0, 0, 1.]); DEV = np.array([0, -1., 0]); GAU = np.array([1., 0, 0])
C = Corps(sys.argv[1]); P = Peinture(C); SORTIE = sys.argv[2]
BROUILLON = os.environ.get('BROUILLON')


CACHE = {}
REP = {}      # repères 3D utiles à la mise en page (flèches, légendes)
POUCE_CORDE = ((.55, .55, .60), (-.12, .42, .90), (-.05, .15, 1.))   # pouce posé le long de la corde


def dessine(princ, second, cotes='LR', pouce=False):
    cle = str((princ, second, cotes))
    if cle not in CACHE: CACHE[cle] = P.peindre(princ, second, cotes=cotes)
    attr, V0 = CACHE[cle]
    corps(C.peau(V0), C.Q, attr, pouce)
    for c in 'LR': REP['main' + c] = paume_centre(c)[0]; REP['coude' + c] = C.p[C.i['lowerarm01.' + c]]; REP['pouce' + c] = C.p[C.i['finger1-3.' + c]]
    REP['bassin'] = C.p[C.i['root']]
    m = mat('oeil', '#eef1f5', .3); R = C.R[C.i['head']]; p = C.p[C.i['head']]
    for y in YEUX:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.0125, location=p + R @ (y - C.J('head'))); o = bpy.context.object
        for f in o.data.polygons: f.use_smooth = True
        o.data.materials.append(m)


def mats():
    return dict(acier=mat('acier', '#7c8694', .35, .6), noir=mat('noir', '#39414d', .55), bois=mat('assise', '#4a5463', .6),
                corde=mat('corde', '#c9a36a', .8), cadre=mat('cadre', '#56606e', .45, .3), cable=mat('cable', '#3a424e', .5))


def paume_centre(c, enfonce=.022, avance=.080):
    """Centre d'une poignée tenue dans la main."""
    C.fk(); m, n = C.repere_main(c); k = C.i['wrist.' + c]
    return C.p[k] + C.R[k] @ (m * avance + n * enfonce), C.R[k] @ np.cross(m, n), C.R[k] @ m, C.R[k] @ n


def haltere(c, m, d=.16, r=.062):
    o, ax, _, _ = paume_centre(c)
    cylindre(o - ax * d * .5, o + ax * d * .5, .0145, m['acier'], 0)
    for s in (-1, 1):
        cylindre(o + ax * s * .062, o + ax * s * (.062 + .055), r, m['noir'], .008)
        cylindre(o + ax * s * .117, o + ax * s * .127, .02, m['acier'], .002)


def sol(z=0):
    """Attrape-ombre : seul le contact au sol est visible."""
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, z)); bpy.context.object.is_shadow_catcher = True


def eclaire(az, vers=(0, 0, 1)):
    a = np.radians(az - 40); lampe((4 * np.sin(a), -4 * np.cos(a), 4.2), vers, 185, 1.6)
    a = np.radians(az + 75); lampe((4 * np.sin(a), -4 * np.cos(a), 2.), vers, 45, 2.5, (.85, .92, 1))


def melange(pose, t):
    """Pose intermédiaire : chaque articulation tourne régulièrement entre le départ et l'arrivée."""
    pose(0); R0, _ = C.fk(); R0 = R0.copy(); pose(1); R1, _ = C.fk(); G = {}
    for k in C.ordre:
        g = C.par[k]; A = R0[k] if g < 0 else R0[g].T @ R0[k]; B = R1[k] if g < 0 else R1[g].T @ R1[k]
        D = A.T @ B; a = np.arccos(np.clip((np.trace(D) - 1) / 2, -1, 1))
        L = A if a < 1e-5 else A @ rot([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]], np.degrees(a) * t)
        G[C.os[k]] = L if g < 0 else G[C.os[g]] @ L
    C.G = G


def cote(c): return 1 if c == 'L' else -1


def axe_pouce(c):
    """(centre de la poignée, direction du pouce)"""
    o, ax, _, _ = paume_centre(c); return o, -ax * cote(c)


# ---------------------------------------------------------------------------- face pull
def pose_face(ph):
    C.reset()
    C.tronc(rot([1, 0, 0], -3 if ph == 0 else -5)); C.dep = np.array([0, .0, -.035])
    for c in 'LR':
        k = cote(c)
        C.jambe(c, cheville=(k * .12, -.20 if c == 'L' else .22, .073), genou=DEV + GAU * k * .12, pied=DEV + GAU * k * .18)
        if ph == 0:                            # bras tendus vers la poulie, paumes face à face, pouces vers soi
            C.epaule(c, eleve=4, avance=14, suite=6)
            C.bras(c, main=(k * .075, -.60, 1.50), coude=GAU * k * .8 - Z * .6, doigts=DEV - GAU * k * .02 + Z * .62, paume=-GAU * k)
        else:                                  # double biceps : avant-bras verticaux, pouces vers l'arrière
            C.epaule(c, eleve=5, avance=-14, suite=10)
            C.bras(c, dir_bras=GAU * k + DEV * .10 + Z * .14, dir_av=Z - GAU * k * .28 + DEV * .10,
                   doigts=Z - GAU * k * .20 + DEV * .06, paume=-GAU * k * .95 + DEV * .30)
        C.poing(c, pouce=POUCE_CORDE)


def face_pull(t):
    melange(pose_face, t)
    dessine(['delt_post', 'trap'], ['infra', 'grand_rond', 'rhombo', 'delt_moy'], pouce=True)
    m = mats(); PO = np.array([0, -1.27, 1.70])
    noeud = np.array([0, -.93, 1.60]) * (1 - t) + np.array([0, -.50, 1.63]) * t
    for c in 'LR':
        o, d = axe_pouce(c)                    # la corde entre côté auriculaire, le bout ressort côté pouce
        a, b = o - d * .06, o + d * .075
        tube([noeud, noeud + (a - noeud) * .5, a, o, b], .0125, m['corde'])
        cylindre(b - d * .012, b + d * .03, .018, m['noir'], .005)
    cylindre(noeud + [0, .02, 0], noeud - [0, .035, -.004], .018, m['acier'], .004)
    tube([noeud, PO + [0, .02, -.045]], .0045, m['cable'])
    cylindre(PO - [.014, 0, 0], PO + [.014, 0, 0], .05, m['noir'], .006)
    boite(PO + [0, -.05, .0], (.07, .10, .05), m['cadre']); boite((0, -1.37, 1.0), (.07, .07, 2.0), m['cadre'])
    boite((0, -1.37, .03), (.6, .07, .06), m['cadre'])
    sol()


# ---------------------------------------------------------------------------- split squat bulgare
def split_squat(t):
    C.reset()
    hz, hy, pen = np.array((.875, -.02, 8)) * (1 - t) + np.array((.545, .0, 16)) * t
    C.tronc(rot([1, 0, 0], pen), flex=0, cou=-pen * .5)
    C.dep = np.array([0, hy - .007, hz - .952])
    C.jambe('L', cheville=(.10, -.40, .073), genou=DEV + GAU * .06, pied=DEV + GAU * .06)
    C.jambe('R', cheville=(-.12, .62, .472), genou=DEV - Z * .35 - GAU * .05, pied=(0, 1, -.12), haut=(0, -.12, -1))
    for c in 'LR':
        k = cote(c)
        C.epaule(c, eleve=-3, avance=-3)
        C.bras(c, dir_bras=-Z + GAU * k * .17 + DEV * .02, dir_av=-Z + GAU * k * .05 + DEV * .16, doigts=-Z + DEV * .05, paume=-GAU * k)
        C.poing(c)
    dessine(['droit_fem', 'vaste_lat', 'vaste_med', 'fessier'], ['ischio_lat', 'ischio_med', 'moyen_fessier', 'adduct', 'mollet_lat', 'mollet_med'], cotes='L')
    m = mats()
    for c in 'LR': haltere(c, m)
    banc(m, (-.05, .74, .42), 0)
    sol()


def banc(m, c, inc):
    x, y, z = c
    boite((x, y, z - .035), (.9 if inc == 0 else .30, .30, .07), m['bois'], biseau=.02)
    for s in (-1, 1):
        boite((x + s * .33, y, z / 2 - .035), (.045, .045, z - .07), m['cadre']); boite((x + s * .33, y, .02), (.045, .40, .04), m['cadre'])


# ---------------------------------------------------------------------------- écarté incliné
INC = 30; tr = np.array([0, np.cos(np.radians(INC)), np.sin(np.radians(INC))]); nor = np.array([0, -tr[2], tr[1]])


def pose_ecarte(ph):
    C.reset()
    R = rot([1, 0, 0], -(90 - INC)); C.tronc(R, flex=-4, cou=8)
    hanche = np.array([0, 0, .56]); C.dep = hanche - C.J('root')
    for c in 'LR':
        k = cote(c)
        C.jambe(c, cheville=(k * .27, -.50, .073), genou=Z + DEV * .5 + GAU * k * .35, pied=DEV + GAU * k * .35)
        if ph == 0:
            C.epaule(c, eleve=-3, avance=-6)
            C.bras(c, dir_bras=Z + GAU * k * .10 + DEV * .03, dir_av=Z - GAU * k * .22 + DEV * .02, doigts=Z - GAU * k * .10, paume=-GAU * k)
        else:
            C.epaule(c, eleve=-3, avance=-12)
            C.bras(c, dir_bras=GAU * k - tr * .22 - Z * .06, dir_av=GAU * k - tr * .05 + Z * .42, doigts=GAU * k + Z * .40, paume=Z - GAU * k * .4)
        C.poing(c)


def ecarte(t):
    melange(pose_ecarte, t)
    dessine(['pec_haut'], ['pec_bas', 'delt_ant', 'biceps'])
    m = mats()
    for c in 'LR': haltere(c, m, d=.15, r=.05)
    e = .035; c0 = C.p[C.i['root']] - nor * (.125 + e)
    A = c0 + tr * .44; boite(A, (.29, .84, 2 * e), m['bois'], R=rot([1, 0, 0], INC), biseau=.02)
    S = c0 - tr * .03 + DEV * .16 - Z * .0; boite(S, (.29, .30, 2 * e), m['bois'], R=rot([1, 0, 0], -6), biseau=.02)
    tube([A + tr * .15 - nor * e, (0, .52, .06)], .025, m['cadre']); tube([S - Z * e, (0, S[1], .06)], .025, m['cadre'])
    boite((0, .15, .06), (.06, 1.05, .06), m['cadre'])
    for y in (-.36, .66): boite((0, y, .03), (.5, .06, .06), m['cadre'])
    sol()


BOUCLES = {'face': (face_pull, (0, -.50, .96), 128, 8, 2.02), 'split': (split_squat, (0, .15, .86), 72, 6, 1.92), 'ecarte': (ecarte, (-.02, .02, .70), 36, 28, 1.95)}

if __name__ == '__main__':
    nom = sys.argv[3]; n = int(sys.argv[5]) if len(sys.argv) > 5 else 12
    f, vise, az, el, h = BOUCLES[nom]
    for i in map(int, sys.argv[4].split(',')):
        if os.path.exists(f'{SORTIE}/{nom}-b{i:02d}.png'): continue
        t = .5 - .5 * np.cos(np.pi * i / (n - 1))           # départ et arrivée en douceur
        scene(600, 600, 14); f(t); eclaire(az); camera(vise, az, el, h); rendre(f'{SORTIE}/{nom}-b{i:02d}.png'); print('OK', nom, i)
