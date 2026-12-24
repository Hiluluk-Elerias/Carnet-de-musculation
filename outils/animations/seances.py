"""Boucles animées des autres exercices des séances A et B.
Usage : python seances.py <corps.npz> <dossier sortie> <exercice> <images i,j,...> [n]   (BROUILLON=1 : petites images d'essai)"""
from boucles import *

AR = -DEV                                  # vers l'arrière du mannequin debout
YZ = lambda a: np.array([0, -np.cos(np.radians(a)), np.sin(np.radians(a))])        # direction dans le plan de profil : 0 = devant, 90 = haut
mix = lambda a, b, t: np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


def saisie(c, point, doigts, paume, coude):
    """Place la main pour que le centre de la poignée tombe sur point."""
    m = n_(doigts); p = np.asarray(paume, float); p = n_(p - m * (p @ m))
    C.bras(c, main=np.asarray(point, float) - m * .080 - p * .022, coude=coude, doigts=doigts, paume=paume)


def barre(c, demi, m, disques=(), r=.014):
    """Barre horizontale dans l'axe gauche-droite. disques : (position, rayon, épaisseur)."""
    c = np.asarray(c, float); cylindre(c - GAU * demi, c + GAU * demi, r, m['acier'], .002)
    for x, R, e in disques:
        for s in (-1, 1):
            cylindre(c + GAU * s * x, c + GAU * s * (x + e), R, m['noir'], .008)
            cylindre(c + GAU * s * (x + e), c + GAU * s * (x + e + .02), .03, m['acier'], .003)


def loc(p, os_='spine01'):
    """Point du corps au repos, suivi rigidement par un os."""
    C.fk(); k = C.i[os_]; return C.p[k] + C.R[k] @ (np.asarray(p, float) - C.h[k])


def cale_epaules(cible):
    """Déplace le corps pour amener le milieu des épaules sur cible (y, z)."""
    C.dep = np.zeros(3); s = (C.pos('upperarm01.L') + C.pos('upperarm01.R')) / 2
    C.dep = np.array([0, cible[0] - s[1], cible[1] - s[2]])


def debout(y=0, plie=.012, ecart=.12, ouvert=.15, dy=0):
    for c in 'LR':
        k = cote(c); C.jambe(c, cheville=(k * ecart, y + (dy if c == 'L' else -dy), .073), genou=DEV + GAU * k * .12, pied=DEV + GAU * k * ouvert)


def poteau(x, y, h, m, e=.06): boite((x, y, h / 2), (e, e, h), m['cadre'])


def poulie(p, m, vers=DEV):
    """Colonne de poulie : p = réa, vers = côté où se trouve la colonne."""
    p = np.asarray(p, float); v = n_(vers); q = p + v * .10
    cylindre(p - np.cross(v, Z) * .014, p + np.cross(v, Z) * .014, .05, m['noir'], .006)
    boite(p + v * .05, np.abs(v) * .10 + np.array([.05, .05, .05]) * (1 - np.abs(v)) , m['cadre'])
    boite((q[0], q[1], (p[2] + .15) / 2), (.07, .07, p[2] + .15), m['cadre'])
    boite((q[0], q[1], .03), tuple(np.abs(np.cross(v, Z)) * .6 + np.abs(v) * .07 + Z * .06), m['cadre'])


def banc_long(m, y0, y1, h, larg=.29):
    boite((0, (y0 + y1) / 2, h - .035), (larg, y1 - y0, .07), m['bois'], biseau=.02)
    for y in (y0 + .14, y1 - .14):
        boite((0, y, (h - .07) / 2), (.05, .05, h - .07), m['cadre']); boite((0, y, .02), (.42, .05, .04), m['cadre'])


def deux_poings(): [C.poing(c) for c in 'LR']


# ---------------------------------------------------------------------------- développé couché
def dev_couche(t):
    C.reset(); C.tronc(rot([1, 0, 0], -90), flex=-6, cou=6); C.dep = np.array([0, 0, .565]) - C.J('root')
    b = mix((0, .45, 1.185), (0, .335, .775), t)
    for c in 'LR':
        k = cote(c)
        C.jambe(c, cheville=(k * .27, -.40, .073), genou=Z + DEV * .5 + GAU * k * .35, pied=DEV + GAU * k * .35)
        C.epaule(c, eleve=-4, avance=-10); saisie(c, b + GAU * k * .38, Z + AR * .15, DEV, GAU * k * .75 + DEV * .45 - Z * .6)
    deux_poings()
    dessine(['pec_haut', 'pec_bas', 'triceps'], ['delt_ant']); m = mats()
    barre(b, .92, m, [(.62, .17, .035)]); banc_long(m, -.14, .92, .44); sol()


# ---------------------------------------------------------------------------- rotation externe couché
def rot_externe(t):
    C.reset(); X = GAU; Y = AR
    R = np.stack([-Z, -X, Y], 1); C.tronc(R, cou=4); C.dep = np.array([0, 0, .205]) - C.J('root')
    for c in 'LR':
        s = -.05 if c == 'R' else 0
        cu = n_(-Y * .80 + X * .60 + Z * s * 2); ti = n_(-Y * .75 - X * .66 + Z * s)
        C.jambe(c, dir_cuisse=cu, dir_tibia=ti, genou=X, pied=X * .75 + ti * .6, haut=-ti)
    C.epaule('L', eleve=42, avance=10, suite=6)          # épaule du dessous dégagée, bras posé au sol sous la tête
    C.bras('L', dir_bras=Y * .85 + X * .52 + Z * .06, dir_av=Y * .80 - X * .60 + Z * .01, doigts=Y * .80 - X * .60 - Z * .02, paume=Z)
    a = np.radians(-28 + 100 * t); f = X * np.cos(a) + Z * np.sin(a)
    C.epaule('R', eleve=-3, avance=-6 * t)
    C.bras('R', dir_bras=-Y + Z * .03 + X * .03, dir_av=f, doigts=f, paume=X * np.sin(a) - Z * np.cos(a)); C.poing('R')
    dessine(['infra'], ['delt_post', 'trap'], cotes='R'); m = mats(); haltere('R', m, d=.13, r=.042)
    boite((0, 0, .008), (.75, 1.9, .016), mat('tapis', '#6d7c91', .9), biseau=.006); sol()


# ---------------------------------------------------------------------------- développé militaire
def dev_militaire(t):
    C.reset(); C.tronc(rot([1, 0, 0], -2)); C.dep = np.array([0, 0, -.012]); debout()
    for c in 'LR':
        k = cote(c); C.epaule(c, eleve=2 + 20 * t, avance=0, suite=8 * t)
        p = mix((k * .27, -.13, 1.50), (k * .20, -.05, 2.03), t) + GAU * k * .05 * np.sin(np.pi * t)
        saisie(c, p, Z, -GAU * k + DEV * .35, mix(-Z + DEV * .45 + GAU * k * .35, GAU * k + DEV * .4, t))
    deux_poings(); dessine(['delt_ant', 'delt_moy', 'triceps'], ['trap_sup']); m = mats()
    for c in 'LR': haltere(c, m)
    sol()


# ---------------------------------------------------------------------------- Y au sol
def pose_y(ph):
    C.reset(); C.tronc(rot([1, 0, 0], 90), flex=-3, cou=-6); C.dep = np.array([0, .1, .185]) - C.J('root')
    for c in 'LR':
        k = cote(c); d = n_((k * .06, 1, -.07))
        C.jambe(c, dir_cuisse=d, dir_tibia=d, genou=-Z, pied=(0, 1, -.12), haut=(0, -.12, -1))
        C.epaule(c, eleve=14 - 10 * ph, avance=2 - 16 * ph, suite=10)
        d = n_(DEV + GAU * k * .55 + Z * (-.09 + .42 * ph))
        C.bras(c, dir_bras=d, dir_av=d - Z * .03, charniere=GAU * -.3 + Z * k, doigts=d, paume=-GAU * k)


def y_sol(t):
    melange(pose_y, t); dessine(['trap'], ['delt_post', 'infra', 'rhombo'])
    boite((0, .1, .006), (.75, 2.2, .012), mat('tapis', '#6d7c91', .9), biseau=.005)
    h = loc((0, -.13, 1.70), 'head'); boite((0, h[1], h[2] / 2), (.24, .11, max(.02, h[2] - .005)), mat('serviette', '#e9edf2', .95), biseau=.015); sol()


# ---------------------------------------------------------------------------- relevés de jambes
def releves(t):
    C.reset(); C.tronc(rot([1, 0, 0], -14 * t), flex=16 * t, cou=6)
    for c in 'LR': C.epaule(c, eleve=20, suite=8)
    cale_epaules((.02 + .05 * t, 1.585)); m = mats(); a = np.radians(88 * t + 3)
    for c in 'LR':
        k = cote(c); d = np.array([k * .02, -np.sin(a), -np.cos(a)]); g = np.array([0, -np.cos(a), np.sin(a)])
        C.jambe(c, dir_cuisse=d, dir_tibia=d - g * .10, genou=g, pied=d * .7 + g * .75, haut=-d)
        saisie(c, (k * .27, 0, 2.17), Z, DEV, GAU * k + AR * .3)
    deux_poings(); dessine(['abdos'], ['oblique', 'droit_fem'])
    barre((0, 0, 2.17), .62, m, r=.016)
    for s in (-1, 1): poteau(s * .62, 0, 2.22, m); boite((s * .62, 0, .03), (.07, .8, .06), m['cadre'])
    sol()


# ---------------------------------------------------------------------------- tirage bras tendus
def tirage(t):
    C.reset(); C.tronc(rot([1, 0, 0], 24 - 4 * t), cou=-10); C.dep = np.array([0, .12, -.025]); debout(y=.02)
    a = 38 - 122 * t
    for c in 'LR':
        k = cote(c); C.epaule(c, eleve=8 - 12 * t, avance=6 - 8 * t); d = YZ(a); f = YZ(a + 14)
        C.bras(c, dir_bras=d + GAU * k * .04, dir_av=f + GAU * k * .02, charniere=GAU, doigts=f, paume=YZ(a + 14 - 90))
    deux_poings(); dessine(['dorsal'], ['grand_rond', 'triceps', 'abdos']); m = mats()
    b = (paume_centre('L')[0] + paume_centre('R')[0]) / 2; barre(b, .34, m, r=.0135)
    for s in (-1, 1): cylindre(b + GAU * s * .33, b + GAU * s * .36, .018, m['noir'], .004)
    P0 = np.array([0, -1.05, 2.05]); tube([b, P0 + [0, .03, -.04]], .0045, m['cable']); poulie(P0, m); sol()


# ---------------------------------------------------------------------------- écarté unilatéral poulie haute
def pose_ecpoulie(ph):
    C.reset(); C.tronc(rot([0, 0, 1], -6 * ph) @ rot([1, 0, 0], 12), cou=-8); C.dep = np.array([0, .0, -.05])
    C.jambe('L', cheville=(.13, .30, .085), genou=DEV + GAU * .1, pied=DEV + GAU * .2 - Z * .08)
    C.jambe('R', cheville=(-.12, -.24, .073), genou=DEV - GAU * .1, pied=DEV - GAU * .1)
    if ph == 0:
        C.epaule('L', eleve=2, avance=-14)
        C.bras('L', dir_bras=GAU + AR * .22 + Z * .02, dir_av=GAU * .92 + DEV * .28 + Z * .16, doigts=GAU * .92 + DEV * .25 + Z * .2, paume=DEV - Z * .25)
    else:
        C.epaule('L', eleve=-4, avance=16)
        C.bras('L', dir_bras=DEV * .85 - Z * .42 - GAU * .10, dir_av=DEV * .72 - GAU * .68 - Z * .22, doigts=DEV * .72 - GAU * .68 - Z * .2, paume=-GAU * .7 - DEV * .7)
    C.poing('L'); q = loc((-.115, -.145, 1.265)); B = C.R[C.i['spine01']]
    C.bras('R', main=q, coude=-GAU - Z * .8, doigts=B @ (GAU + Z * .35), paume=B @ (AR + GAU * .1))


def ecarte_poulie(t):
    melange(pose_ecpoulie, t); dessine(['pec_haut', 'pec_bas'], ['delt_ant', 'biceps'], cotes='L'); m = mats()
    P0 = np.array([.62, .85, 1.98]); o, d = axe_pouce('L'); u = n_(P0 - o); nd = o + u * .17
    cylindre(o - d * .062, o + d * .062, .015, m['noir'], .003)
    for s in (-1, 1): tube([o + d * s * .06, o + d * s * .062 + u * .06, nd], .006, m['corde'])
    tube([nd, P0], .0045, m['cable']); poulie(P0, m, AR); sol()


# ---------------------------------------------------------------------------- assis, avant-bras sur la cuisse
def assis(doigts, paume):
    C.reset(); C.tronc(rot([1, 0, 0], 34), flex=14, cou=-4); C.dep = np.array([0, .06, .555]) - C.J('root')
    for c in 'LR':
        k = cote(c); C.jambe(c, cheville=(k * .19, -.43, .073), genou=DEV + Z * .4, pied=DEV + GAU * k * .15); C.epaule(c, eleve=0, avance=6)
    C.fk(); g = C.p[C.i['lowerleg01.L']]; w = np.array([g[0] + .01, g[1] - .075, g[2] + .112])
    C.bras('L', main=w, coude=AR + GAU * .1 - Z * .15, doigts=doigts, paume=paume); C.poing('L')
    g = C.p[C.i['lowerleg01.R']]
    C.bras('R', main=g + [.0, .11, .112], coude=-GAU + AR * .6, doigts=DEV * 1. - Z * .22 + GAU * .1, paume=-Z)
    m = mats(); boite((0, .10, .405), (1.0, .34, .07), m['bois'], biseau=.02)
    for s in (-1, 1): boite((s * .38, .10, .19), (.05, .05, .37), m['cadre']); boite((s * .38, .10, .02), (.05, .36, .04), m['cadre'])
    return m


def ext_poignet(t):
    a = -52 + 100 * t; m = assis(YZ(a), YZ(a - 90)); dessine(['ext_av'], ['long_sup'], cotes='L'); haltere('L', m, d=.13, r=.042); sol()


def prono(t):
    a = np.radians(-80 + 160 * t); m = assis(DEV, -GAU * np.cos(a) + Z * np.sin(a)); dessine(['long_sup'], ['ext_av'], cotes='L')
    o, d = axe_pouce('L'); cylindre(o - d * .055, o + d * .16, .0145, m['acier'], 0)
    cylindre(o + d * .10, o + d * .155, .055, m['noir'], .008); cylindre(o + d * .155, o + d * .167, .02, m['acier'], .002); cylindre(o - d * .062, o - d * .05, .02, m['acier'], .002); sol()


# ---------------------------------------------------------------------------- squat à la barre
def squat(t):
    C.reset(); pen = 5 + 33 * t; R = rot([1, 0, 0], pen); C.tronc(R, flex=-3, cou=-pen * .55)
    C.dep = np.array([0, -.03 + .30 * t, .935 - .445 * t]) - [0, .06, .951]
    for c in 'LR':
        k = cote(c); C.jambe(c, cheville=(k * .19, 0, .073), genou=DEV + GAU * k * .42, pied=DEV + GAU * k * .38); C.epaule(c, eleve=5, avance=-14)
    b = loc((0, .078, 1.478)); b[0] = 0
    for c in 'LR': k = cote(c); saisie(c, b + GAU * k * .40, R @ (Z + AR * .10), R @ DEV, R @ (-Z + AR * .25 + GAU * k * .15))
    deux_poings(); dessine(['droit_fem', 'vaste_lat', 'vaste_med', 'fessier'], ['ischio_lat', 'ischio_med', 'adduct', 'lombaire', 'abdos']); m = mats()
    barre(b, .95, m, [(.66, .20, .04)]); sol()


# ---------------------------------------------------------------------------- pallof press
def pallof(t):
    C.reset(); C.tronc(rot([1, 0, 0], 2)); C.dep = np.array([0, 0, -.04]); debout(ecart=.17)
    y = -.225 - .375 * t; z = 1.27
    for c in 'LR':
        k = cote(c); C.epaule(c, eleve=0, avance=2 + 10 * t)
        saisie(c, (0, y, z + k * .044), DEV + GAU * -k * .12, -GAU * k, GAU * k - Z * (.75 + .3 * t))
    deux_poings(); dessine(['oblique', 'abdos'], ['moyen_fessier', 'delt_ant']); m = mats()
    a, b = np.array([0, y, z - .10]), np.array([0, y, z + .10]); cylindre(a, b, .015, m['noir'], .003)
    P0 = np.array([-1.05, -.40, 1.27]); u = n_(P0 - [0, y, z]); nd = np.array([0, y, z]) + u * .20
    for q in (a, b): tube([q, q + u * .05, nd], .006, m['corde'])
    tube([nd, P0 + [.03, 0, 0]], .0045, m['cable']); poulie(P0, m, -GAU); sol()


# ---------------------------------------------------------------------------- soulevé de terre roumain
def rdl(t):
    C.reset(); pen = 3 + 67 * t; C.tronc(rot([1, 0, 0], pen), flex=-4, cou=-pen * .4)
    C.dep = np.array([0, .03 + .25 * t, .937 - .075 * t]) - [0, .06, .951]
    for c in 'LR': k = cote(c); C.jambe(c, cheville=(k * .12, 0, .073), genou=DEV, pied=DEV + GAU * k * .1); C.epaule(c, eleve=-3, avance=2)
    S = C.pos('upperarm01.L'); yb = -.125 + .015 * t; xg = .255
    w = np.array([xg, yb - .022, 0]); dz = np.sqrt(.528 ** 2 - (w[0] - S[0]) ** 2 - (w[1] - S[1]) ** 2); zb = S[2] - dz - .080
    for c in 'LR': k = cote(c); saisie(c, (k * xg, yb, zb), -Z, AR, GAU * k * .8 + AR * .6)
    deux_poings(); dessine(['ischio_lat', 'ischio_med', 'fessier'], ['lombaire', 'trap']); m = mats()
    barre((0, yb, zb), .92, m, [(.62, .20, .04)]); sol()


# ---------------------------------------------------------------------------- dips
def dips(t):
    C.reset(); C.tronc(rot([1, 0, 0], 12 + 16 * t), cou=-8)
    for c in 'LR': C.epaule(c, eleve=-8 + 12 * t, avance=4 - 8 * t)
    cale_epaules((-.03 - .11 * t, 1.20 + .085 + .515 - .285 * t))
    for c in 'LR':
        k = cote(c); d = n_(-Z + DEV * .12); ti = n_(AR * .93 - Z * .37 - GAU * k * .10)
        C.jambe(c, dir_cuisse=d, dir_tibia=ti + Z * (.10 if c == 'L' else -.02), genou=DEV, pied=ti * .75 - Z * .7, haut=-ti)
        saisie(c, (k * .285, 0, 1.20), GAU * k * .45 - Z * .9, -GAU * k * .9 - Z * .45, AR + GAU * k * .35)
    deux_poings(); dessine(['triceps', 'pec_bas'], ['delt_ant', 'pec_haut']); m = mats()
    for s in (-1, 1):
        cylindre((s * .285, -.34, 1.20), (s * .285, .68, 1.20), .017, m['acier'], .003); poteau(s * .285, .66, 1.20, m, .05)
        boite((s * .285, .18, .025), (.05, 1.1, .05), m['cadre'])
    boite((0, .66, .025), (.57, .05, .05), m['cadre']); sol()


# ---------------------------------------------------------------------------- leg curl nordique
def pose_nord(ph):
    C.reset(); th = 4 + 48 * ph; R = rot([1, 0, 0], th); C.tronc(R, flex=2, cou=-8 * ph)
    kn = (C.J('lowerleg01.L') + C.J('lowerleg01.R')) / 2
    C.dep = np.array([0, .10, .075]) + R @ (C.J('root') - kn) - C.J('root')
    for c in 'LR':
        k = cote(c); C.jambe(c, dir_cuisse=R @ (C.J('lowerleg01.' + c) - C.J('upperleg01.' + c)), dir_tibia=AR - Z * .01, genou=DEV, pied=(0, 1, -.10), haut=(0, -.10, -1))
        C.epaule(c, eleve=2, avance=4 + 8 * ph)
        if ph == 0: C.bras(c, dir_bras=-Z + DEV * .35 + GAU * k * .30, dir_av=Z * .85 + DEV * .55 - GAU * k * .10, doigts=Z + DEV * .12, paume=DEV)
        else: C.bras(c, dir_bras=DEV * .55 - Z * .80 + GAU * k * .15, dir_av=DEV * .75 - Z * .62, doigts=DEV * .9 - Z * .1, paume=-Z)


def nordique(t):
    melange(pose_nord, t); dessine(['ischio_lat', 'ischio_med'], ['mollet_lat', 'mollet_med', 'fessier']); m = mats()
    C.fk(); ch = C.p[C.i['foot.L']]; barre((0, ch[1] - .02, .145), .62, m, [(.36, .145, .04)], r=.022)
    boite((0, .10, .012), (.55, .34, .024), mat('tapis', '#6d7c91', .9), biseau=.008); sol()


# ---------------------------------------------------------------------------- rowing inversé
def rowing(t):
    C.reset(); al = 13 + 18.5 * t; R = rot([1, 0, 0], -(90 - al)); C.tronc(R, flex=-3, cou=4)
    ta = (C.J('foot.L') + C.J('foot.R')) / 2; ank = np.array([0, -1.16, .062]); C.dep = ank + R @ (C.J('root') - ta) - C.J('root')
    b = np.array([0, .03, .955]); d = R @ -Z
    for c in 'LR':
        k = cote(c); C.jambe(c, dir_cuisse=d, dir_tibia=d, genou=R @ DEV, pied=R @ DEV + d * .25, haut=-d)
        C.epaule(c, eleve=2, avance=12 - 26 * t); saisie(c, b + GAU * k * .34, Z, DEV, mix(GAU * k + DEV * .3 - Z * .3, GAU * k * .75 - Z * .8 + DEV * .1, t))
    deux_poings(); dessine(['dorsal', 'trap', 'rhombo'], ['delt_post', 'biceps', 'grand_rond']); m = mats()
    barre(b, 1.06, m)
    for s in (-1, 1): poteau(s * .92, b[1] + .05, 1.25, m); boite((s * .92, b[1] + .05, .03), (.07, .9, .06), m['cadre']); boite((s * .92, b[1] - .01, .925), (.05, .10, .03), m['noir'])
    sol()


# ---------------------------------------------------------------------------- pompes déclinées
def pompes(t):
    C.reset(); be = -1 + 14.2 * t; R = rot([1, 0, 0], 90 + be); C.tronc(R, flex=0, cou=-10)
    ta = (C.J('foot.L') + C.J('foot.R')) / 2; ank = np.array([0, .86, .583]); C.dep = ank + R @ (C.J('root') - ta) - C.J('root')
    d = R @ -Z; f = n_(-Z + AR * .10)
    for c in 'LR':
        k = cote(c); C.jambe(c, dir_cuisse=d, dir_tibia=d, genou=R @ DEV, pied=f, haut=DEV, orteils=-80); C.epaule(c, eleve=0, avance=6 - 16 * t)
        C.bras(c, main=(k * .30, -.435, .036), coude=GAU * k * .75 + AR * .8 + Z * .25, doigts=DEV - GAU * k * .05, paume=-Z)
    dessine(['pec_haut', 'pec_bas', 'triceps'], ['delt_ant', 'abdos']); m = mats(); banc(m, (0, .93, .42), 0); sol()


# ---------------------------------------------------------------------------- curl inversé
def curl(t):
    C.reset(); C.tronc(rot([1, 0, 0], 1)); C.dep = np.array([0, 0, -.012]); debout()
    a = -80 + 128 * t
    for c in 'LR':
        k = cote(c); C.epaule(c, eleve=-4, avance=0)
        C.bras(c, dir_bras=-Z + GAU * k * .13 + DEV * (.02 + .10 * t), dir_av=YZ(a), charniere=GAU, doigts=YZ(a + 4), paume=YZ(a - 86))
    deux_poings(); dessine(['long_sup'], ['biceps', 'ext_av']); m = mats()
    b = (paume_centre('L')[0] + paume_centre('R')[0]) / 2; barre(b, .60, m, [(.42, .11, .03)], r=.0135); sol()


# ---------------------------------------------------------------------------- mollets debout
def mollets(t):
    C.reset(); fi = -20 + 58 * t; F = rot([1, 0, 0], fi); C.tronc(np.eye(3)); h = .15
    av = C.J('foot.L') - C.J('toe3-1.L'); ank = np.array([.06, -.14, h + .027]) + F @ (av * [0, 1, 1])
    C.dep = np.array([-.03, ank[1] + .01, ank[2] + .882]) - [0, .007, .952]
    C.jambe('L', cheville=ank, genou=DEV, pied=F @ DEV, haut=F @ Z, orteils=-fi)
    ti = n_(AR * .80 - Z * .60); C.jambe('R', dir_cuisse=-Z + DEV * .16, dir_tibia=ti, genou=DEV, pied=ti * .7 - Z * .3 + DEV * .45, haut=-ti)
    C.epaule('L', eleve=-3); C.bras('L', dir_bras=-Z + GAU * .16 + AR * .03, dir_av=-Z + GAU * .04 + DEV * .16, doigts=-Z, paume=-GAU)
    saisie('R', (-.33, -.46, 1.28), DEV + Z * .05, GAU, -Z - GAU * .5); C.poing('R')
    dessine(['mollet_lat', 'mollet_med', 'soleaire'], [], cotes='L'); m = mats()
    boite((.0, -.30, h / 2), (.62, .36, h), m['bois'], biseau=.012); poteau(-.33 - .0, -.46, 1.75, m, .045); sol()


# nom : (fonction, point visé, azimut, élévation, hauteur visible)
BOUCLES.update({
    'developpe-couche': (dev_couche, (0, .16, .66), 40, 20, 2.2), 'rotation-externe-couche': (rot_externe, (0, .08, .26), 232, 32, 2.2),
    'dev-militaire': (dev_militaire, (0, -.02, 1.06), 128, 8, 2.40), 'y-sol': (y_sol, (0, .03, .15), 70, 42, 2.6),
    'releves-jambes': (releves, (0, -.20, 1.11), 62, 4, 2.6), 'tirage-bras-tendus': (tirage, (0, -.42, 1.07), 128, 8, 2.35),
    'ecarte-poulie': (ecarte_poulie, (.16, .10, 1.02), 22, 8, 2.30), 'extension-poignet': (ext_poignet, (.05, -.17, .66), 62, 22, 1.45),
    'squat-barre': (squat, (0, .04, .86), 52, 8, 2.0), 'pallof': (pallof, (-.40, -.15, .92), 28, 8, 2.05),
    'rdl': (rdl, (0, .02, .86), 118, 8, 2.0), 'dips': (dips, (0, .12, 1.08), 52, 4, 2.4),
    'leg-curl-nordique': (nordique, (0, -.20, .70), 118, 8, 2.0), 'rowing-inverse': (rowing, (0, -.36, .60), 140, 6, 2.05),
    'pompes-declinees': (pompes, (0, .22, .42), 52, 7, 1.90), 'curl-inverse': (curl, (0, -.05, .90), 38, 8, 2.0),
    'mollets-debout': (mollets, (-.02, -.10, 1.0), 142, 6, 2.15), 'pronation-supination': (prono, (.05, -.17, .66), 48, 22, 1.45)})

if __name__ == '__main__':
    n = int(sys.argv[5]) if len(sys.argv) > 5 else 12
    for nom in sys.argv[3].split(','):
        f, vise, az, el, h = BOUCLES[nom]
        for i in map(int, sys.argv[4].split(',')):
            if BROUILLON:
                scene(300, 300, 4); f(i / (n - 1)); eclaire(az); camera(vise, az, el, h); rendre(f'{SORTIE}/e-{nom}-{i:02d}.png'); continue
            if os.path.exists(f'{SORTIE}/{nom}-b{i:02d}.png'): continue
            scene(480, 480, 14); f(.5 - .5 * np.cos(np.pi * i / (n - 1))); eclaire(az); camera(vise, az, el, h); rendre(f'{SORTIE}/{nom}-b{i:02d}.png'); print('OK', nom, i, flush=True)
