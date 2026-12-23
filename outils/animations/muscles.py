"""Muscles dessinés sur la peau du mannequin au repos : contours dans des cartes (vue de face, de dos, ou enroulées autour
d'un membre : angle en degrés, position le long du segment). 0° = devant, 90° = dehors, 180° = derrière, -90° = dedans."""
import numpy as np
from rendu import lin

FACE, DOS, BRAS, HANCHE, CUISSE, TIBIA, AVB = 'face', 'dos', 'bras', 'hanche', 'cuisse', 'tibia', 'avb'
# nom : (carte, contour, point de convergence des fibres, nombre de fibres par radian)
M = {
    'pec_haut': (FACE, [(.007, 1.447), (.06, 1.452), (.12, 1.450), (.165, 1.437), (.20, 1.412), (.245, 1.362), (.232, 1.347), (.19, 1.350), (.12, 1.355), (.06, 1.360), (.007, 1.360)], (.262, 1.345), 26),
    'pec_bas': (FACE, [(.007, 1.357), (.06, 1.357), (.12, 1.352), (.19, 1.347), (.232, 1.344), (.205, 1.325), (.178, 1.288), (.14, 1.262), (.09, 1.25), (.035, 1.257), (.007, 1.285)], (.262, 1.35), 22),
    'delt_ant': (BRAS, [(2, .06), (14, -.10), (34, -.24), (58, -.27), (66, -.05), (72, .2), (84, .53), (66, .44), (36, .27)], (86, .62), 34),
    'delt_moy': (BRAS, [(61, -.26), (90, -.27), (113, -.25), (110, .05), (102, .3), (93, .56), (87, .56), (75, .2), (69, -.05)], (90, .7), 40),
    'delt_post': (BRAS, [(117, -.25), (150, -.24), (178, -.12), (192, .03), (176, .15), (146, .30), (112, .47), (96, .54), (105, .3), (113, .05)], (94, .62), 34),
    'biceps': (BRAS, [(-52, .42), (-20, .32), (20, .32), (42, .44), (44, .7), (22, .92), (0, .99), (-24, .92), (-54, .7)], (0, 2.2), 60),
    'triceps': (BRAS, [(118, .5), (150, .34), (185, .22), (222, .26), (240, .45), (238, .7), (205, .9), (180, .96), (150, .88), (120, .72)], (180, 2.0), 60),
    'infra': (DOS, [(.084, 1.388), (.13, 1.402), (.18, 1.404), (.212, 1.378), (.205, 1.354), (.165, 1.318), (.112, 1.274), (.094, 1.30)], (.25, 1.40), 30),
    'grand_rond': (DOS, [(.118, 1.262), (.170, 1.304), (.205, 1.336), (.212, 1.316), (.18, 1.27), (.138, 1.243)], (.30, 1.42), 40),
    'trap_sup': (DOS, [(.004, 1.60), (.03, 1.585), (.048, 1.53), (.085, 1.487), (.165, 1.463), (.175, 1.452), (.10, 1.468), (.004, 1.475)], (.25, 1.42), 26),
    'trap': (DOS, [(.004, 1.473), (.10, 1.466), (.172, 1.448), (.170, 1.418), (.125, 1.415), (.082, 1.392), (.06, 1.32), (.034, 1.22), (.010, 1.125), (.004, 1.125)], (.19, 1.43), 20),
    'rhombo': (DOS, [(.064, 1.355), (.074, 1.37), (.079, 1.30), (.088, 1.264), (.054, 1.272), (.058, 1.32)], (.4, 1.0), 60),
    'dorsal': (DOS, [(.032, 1.205), (.05, 1.266), (.105, 1.258), (.135, 1.242), (.18, 1.274), (.20, 1.30), (.175, 1.20), (.13, 1.10), (.05, 1.02), (.012, 1.02), (.012, 1.12)], (.235, 1.37), 22),
    'abdos': (FACE, [(.004, 1.24), (.045, 1.235), (.062, 1.17), (.060, 1.08), (.052, 1.035), (.02, 1.022), (.004, 1.022)], (.03, 4), 200),
    'fessier': (HANCHE, [(232, .995), (205, 1.02), (170, 1.018), (135, .985), (108, .935), (92, .885), (90, .83), (106, .80), (140, .797), (185, .797), (225, .825), (240, .90)], (95, .78), 16),
    'moyen_fessier': (HANCHE, [(166, 1.024), (140, 1.048), (110, 1.052), (78, 1.03), (66, .99), (80, .93), (90, .895), (104, .938), (132, .99)], (92, .86), 16),
    'droit_fem': (CUISSE, [(4, .14), (22, .16), (30, .35), (28, .6), (14, .82), (2, .90), (-8, .82), (-14, .6), (-10, .35)], (4, 3), 110),
    'vaste_lat': (CUISSE, [(32, .22), (60, .16), (92, .18), (108, .35), (108, .6), (92, .78), (55, .88), (26, .87), (18, .82), (32, .6), (34, .4)], (25, 1.25), 34),
    'vaste_med': (CUISSE, [(-18, .42), (-13, .6), (-6, .82), (-8, .92), (-30, .985), (-62, .96), (-74, .84), (-58, .65), (-34, .48)], (0, .2), 26),
    'ischio_lat': (CUISSE, [(176, .22), (150, .24), (124, .36), (114, .6), (112, .8), (108, .99), (128, .98), (148, .86), (168, .7), (176, .5)], (150, 3), 90),
    'ischio_med': (CUISSE, [(180, .22), (205, .22), (232, .36), (242, .6), (246, .8), (252, .99), (232, .98), (208, .86), (186, .7), (180, .5)], (210, 3), 90),
    'adduct': (CUISSE, [(-22, .14), (-50, .04), (-85, .06), (-112, .18), (-112, .42), (-92, .66), (-76, .72), (-62, .58), (-40, .4)], (-85, 1.4), 40),
    'mollet_lat': (TIBIA, [(176, .06), (140, .03), (112, .14), (104, .3), (118, .42), (150, .48), (176, .44)], (178, 1.6), 60),
    'mollet_med': (TIBIA, [(184, .06), (220, .03), (252, .14), (262, .32), (246, .46), (210, .52), (184, .46)], (182, 1.6), 60),
    'ext_av': (AVB, [(92, -.06), (125, -.04), (160, .08), (168, .32), (150, .58), (122, .72), (102, .58), (92, .25)], (125, 1.5), 60),
    'soleaire': (TIBIA, [(122, .46), (150, .53), (180, .52), (212, .56), (244, .50), (238, .64), (205, .80), (160, .80), (130, .64)], (181, 1.6), 60),
    'oblique': (FACE, [(.070, 1.19), (.10, 1.185), (.128, 1.13), (.128, 1.07), (.118, 1.036), (.095, 1.026), (.072, 1.036)], (.0, .6), 60),
    'lombaire': (DOS, [(.006, .99), (.030, .985), (.046, 1.03), (.048, 1.10), (.046, 1.19), (.036, 1.235), (.018, 1.17), (.006, 1.10)], (.03, 4), 260),
    'long_sup': (AVB, [(48, -.18), (72, -.2), (86, .05), (80, .3), (60, .55), (46, .5), (34, .2), (34, 0)], (60, 1.5), 60),
}


def dist_poly(P, poly):
    """Distance signée (>0 dedans) des points P au contour."""
    A = np.asarray(poly, float); B = np.roll(A, -1, 0); d = np.full(len(P), 1e9); ins = np.zeros(len(P), bool)
    for a, b in zip(A, B):
        e = b - a; t = np.clip(((P - a) @ e) / (e @ e), 0, 1)
        d = np.minimum(d, np.linalg.norm(P - a - t[:, None] * e, axis=1))
        c = (a[1] > P[:, 1]) != (b[1] > P[:, 1])
        with np.errstate(all='ignore'): c &= P[:, 0] < (b[0] - a[0]) * (P[:, 1] - a[1]) / (b[1] - a[1]) + a[0]
        ins ^= c
    return np.where(ins, d, -d)


def arrondi(poly, n=3):
    """Lisse le contour (Chaikin)."""
    p = np.asarray(poly, float)
    for _ in range(n):
        q = np.roll(p, -1, 0); p = np.stack([.75 * p + .25 * q, .25 * p + .75 * q], 1).reshape(-1, 2)
    return p


def normales(V, Q):
    n = np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]]); N = np.zeros_like(V)
    for k in range(4):
        for a in range(3): N[:, a] += np.bincount(Q[:, k], n[:, a], len(V))
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def lisse(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


class Peinture:
    def __init__(s, C):
        s.C = C; V = C.V; s.N = normales(V, C.Q)
        s.cote = np.where(V[:, 0] >= 0, 'L', 'R'); X = V.copy(); X[:, 0] = abs(X[:, 0]); N = s.N.copy(); N[:, 0] *= np.sign(V[:, 0] + 1e-9)
        W = C.W; idx = lambda *m: [k for k, o in enumerate(C.os) if any(o.startswith(x) for x in m)]
        wbras = W[:, idx('upperarm')].sum(1); wav = W[:, idx('lowerarm')].sum(1)
        wmain = W[:, idx('wrist', 'finger', 'metac')].sum(1); warm = wbras + wav + wmain
        wj = W[:, idx('upperleg', 'pelvis')].sum(1); wti = W[:, idx('lowerleg')].sum(1); wpied = W[:, idx('foot', 'toe')].sum(1)
        s.wtete = W[:, idx('head')].sum(1); s.wmain = wmain; s.X = X

        def autour(a, b, r):
            a, b = np.array(a), np.array(b); L = np.linalg.norm(b - a); ax = (b - a) / L
            f = np.array([0, -1., 0]); f -= ax * (f @ ax); f /= np.linalg.norm(f)
            o = np.cross(ax, f); o *= np.sign(o[0] + .3 * o[2])
            d = X - a; return np.degrees(np.arctan2(d @ o, d @ f)), d @ ax / L, r * np.pi / 180, L
        J = C.J
        s.carte = {}
        s.carte[FACE] = (X[:, 0], X[:, 2], 1, 1, (N[:, 1] < .25) & (warm < .75))
        s.carte[DOS] = (X[:, 0], X[:, 2], 1, 1, (N[:, 1] > -.35) & (X[:, 1] > -.045) & (warm < .75))
        t, u, r, L = autour(J('upperarm01.L'), J('lowerarm01.L'), .052); s.carte[BRAS] = (t, u, r, L, (warm > .02) & (wmain < .1) & (X[:, 0] > .15))
        t, u, r, L = autour(J('lowerarm01.L'), J('wrist.L'), .042); s.carte[AVB] = (t, u, r, L, wav + wbras > .5)
        t, u, r, L = autour((.10, 0, 1.), (.10, 0, 0), .10); s.carte[HANCHE] = (t, X[:, 2], r, 1, (X[:, 2] > .7) & (warm < .1))
        t, u, r, L = autour(J('upperleg01.L'), J('lowerleg01.L'), .075); s.carte[CUISSE] = (t, u, r, L, (X[:, 2] < .99) & (warm < .1) & (wpied < .1))
        t, u, r, L = autour(J('lowerleg01.L'), J('foot.L'), .055); s.carte[TIBIA] = (t, u, r, L, (X[:, 2] < .6) & (wpied < .3))
        s.d = {}; s.f = {}
        for nom, (c, poly, pole, nf) in M.items():
            a, b, sa, sb, ok = s.carte[c]; p = arrondi(poly)
            c0 = np.mean([q[0] for q in poly])
            if c not in (FACE, DOS): a = (a - c0 + 180) % 360 - 180 + c0
            P = np.stack([a * sa, b * sb], 1); d = np.full(len(V), -1.)
            m = ok & (P[:, 1] > p[:, 1].min() * sb - .03) & (P[:, 1] < p[:, 1].max() * sb + .03)
            d[m] = dist_poly(P[m], p * [sa, sb]); s.d[nom] = d
            q = P - np.array(pole) * [sa, sb]; ang = np.arctan2(q[:, 0], q[:, 1])
            s.f[nom] = .5 + .5 * np.cos(ang * nf * 2 * np.pi)
        s.t_cuisse = s.carte[CUISSE][1]; s.warm = warm

    def peindre(s, princ=(), second=(), short=True, cotes='LR'):
        """Renvoie (attributs par sommet pour la matière « peau », sommets au repos avec relief).
        Les attributs sont des distances signées : le trait reste net quelle que soit la finesse du maillage."""
        V = s.C.V; n = len(V); X = s.X; BAS = -.03
        rel = np.zeros(n); dp = np.full(n, BAS); ds = dp.copy(); dg = dp.copy(); fib = np.full(n, .5)
        act = np.isin(s.cote, list(cotes))
        for nom, d in s.d.items():
            d = np.maximum(d, BAS); fort = nom in princ or nom in second
            cible = dp if nom in princ else ds if nom in second else dg
            if fort:
                np.maximum(cible, np.where(act, d, BAS), out=cible); np.maximum(dg, np.where(act, BAS, d), out=dg)
                fib = np.where(act & (d > -.002), s.f[nom], fib)
            else: np.maximum(cible, d, out=cible)
            a = act if fort else np.zeros(n, bool)
            rel += lisse(d, 0, .018) * np.where(a, .0045, .0028) - .0008 * np.exp(-(d / .003) ** 2)
        sh = np.minimum(1.045 - X[:, 2] - .10 * np.clip(-X[:, 1], 0, .1), (.22 - s.t_cuisse) * .43)
        sh = np.where((s.warm < .1) & (X[:, 2] > .6) & short, np.clip(sh, BAS, .03), BAS)
        ch = X[:, 2] - (1.695 - .55 * np.clip(V[:, 1] + .115, 0, .075) - .9 * np.clip(V[:, 1] + .04, 0, .2))
        ch = np.where((s.wtete > .5) & (abs(X[:, 0]) < .0765 + 9 * (X[:, 2] > 1.69)), np.clip(ch, BAS, .03), BAS)
        rel += .0012 * lisse(sh, -.002, .002) + .0025 * lisse(ch, -.002, .003)
        po = s.C.W[:, [k for k, o in enumerate(s.C.os) if o.startswith('finger1')]].sum(1) - .5
        return dict(pouce=po, dp=dp, ds=ds, dg=dg, fib=fib, short=sh, chev=ch), V + s.N * rel[:, None]
