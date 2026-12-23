"""Squelette du mannequin : poses exprimées en directions du monde (x = gauche du mannequin, -y = devant lui, z = haut)."""
import numpy as np

n_ = lambda v: np.asarray(v, float) / np.linalg.norm(v)


def rot(axis, deg):
    a = n_(axis); t = np.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K


def frame(a, h):
    """Repère orthonormé : 1er axe a, 2e axe h rendu perpendiculaire à a."""
    a = n_(a); h = np.asarray(h, float); h = n_(h - a * (h @ a))
    return np.stack([a, h, np.cross(a, h)], 1)


def twist(R, a):
    """Angle (degrés) de la torsion de R autour de l'axe a."""
    a = n_(a)
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    w = 1 + np.trace(R)
    return np.degrees(2 * np.arctan2(v @ a, w))


def ik(A, T, l1, l2, pole):
    """Position du coude/genou : chaîne A -> T, plié du côté de pole."""
    d = np.asarray(T) - A; L = np.linalg.norm(d); u = d / L
    L = min(L, (l1 + l2) * 0.9995)
    x = (l1 ** 2 - l2 ** 2 + L ** 2) / (2 * L)
    p = np.asarray(pole, float); p = n_(p - u * (p @ u))
    return A + u * x + p * np.sqrt(max(l1 ** 2 - x ** 2, 0)), A + u * L


class Corps:
    def __init__(s, npz):
        d = np.load(npz)
        s.V = d['V'].astype(float); s.Q = d['Q']; s.W = d['W'].astype(np.float32)
        s.os = [str(x) for x in d['os']]; s.par = d['parent']; s.h = d['tete']; s.q = d['queue']
        s.i = {n: k for k, n in enumerate(s.os)}
        s.ordre = []
        while len(s.ordre) < len(s.os):
            for k in range(len(s.os)):
                if k not in s.ordre and (s.par[k] < 0 or s.par[k] in s.ordre): s.ordre.append(k)
        s.reset()

    def reset(s):
        s.G = {}          # rotations globales imposées
        s.racine = np.eye(3); s.dep = np.zeros(3)

    def J(s, n): return s.h[s.i[n]]

    def fk(s):
        N = len(s.os); R = np.empty((N, 3, 3)); p = np.empty((N, 3))
        for k in s.ordre:
            g = s.par[k]
            if g < 0: R[k] = s.G.get(s.os[k], s.racine); p[k] = s.h[k] + s.dep
            else:
                p[k] = p[g] + R[g] @ (s.h[k] - s.h[g])
                e = s.G.get(s.os[k]); R[k] = R[g] if e is None else e
        s.R, s.p = R, p
        return R, p

    def pos(s, n): s.fk(); return s.p[s.i[n]]

    def rg(s, n): s.fk(); return s.R[s.i[n]]

    # ------------------------------------------------------------------ tronc
    def tronc(s, R, flex=0, cou=0, tete=0):
        """R : rotation du bassin. flex : enroulement (+) / extension (-) réparti sur la colonne, axe gauche-droite."""
        s.G['root'] = np.asarray(R, float); s.racine = s.G['root']
        G = s.G['root']
        for n, f in (('spine05', .1), ('spine04', .2), ('spine03', .2), ('spine02', .25), ('spine01', .25)):
            G = G @ rot([1, 0, 0], flex * f); s.G[n] = G
        for n in ('neck01', 'neck02', 'neck03'): G = G @ rot([1, 0, 0], cou / 3); s.G[n] = G
        s.G['head'] = G @ rot([1, 0, 0], tete)

    def epaule(s, c, eleve=0, avance=0, suite=0):
        """c : 'L' ou 'R'. eleve : hausse la clavicule ; avance : + vers l'avant, - omoplates serrées."""
        k = 1 if c == 'L' else -1
        B = s.rg('spine01')
        s.G['clavicle.' + c] = B @ rot([0, 0, 1], -k * avance) @ rot([0, 1, 0], -k * eleve)
        s.G['shoulder01.' + c] = s.G['clavicle.' + c] @ rot([0, 1, 0], -k * suite)

    # ------------------------------------------------------------------ membres
    def bras(s, c, main=None, coude=None, dir_bras=None, dir_av=None, charniere=None, doigts=None, paume=None):
        """main : position du poignet et coude : direction du coude, ou bien directions explicites bras / avant-bras.
        doigts : direction poignet -> phalanges ; paume : direction vers laquelle regarde la paume."""
        S, E, P = 'upperarm01.' + c, 'lowerarm01.' + c, 'wrist.' + c
        a0 = s.J(E) - s.J(S); f0 = s.J(P) - s.J(E); h0 = np.cross(a0, f0)
        A = s.pos(S)
        if main is not None:
            e, w = ik(A, main, np.linalg.norm(a0), np.linalg.norm(f0), coude)
            a1, f1 = e - A, w - e
        else: a1, f1 = n_(dir_bras), n_(dir_av)
        h1 = charniere if charniere is not None else np.cross(n_(a1), n_(f1))
        Gu = frame(a1, h1) @ frame(a0, h0).T
        Gf = frame(f1, h1) @ frame(f0, h0).T
        B = s.rg('shoulder01.' + c)
        rel = B.T @ Gu; tw = twist(rel, a0)
        s.G['upperarm01.' + c] = Gu @ rot(a0, -tw * .55)
        s.G['upperarm02.' + c] = Gu
        m0, n0 = s.repere_main(c)
        if doigts is None: doigts = f1
        Gm = frame(doigts, paume) @ frame(m0, n0).T if paume is not None else Gf
        t = twist(Gf.T @ Gm, f0)
        s.torsion = getattr(s, 'torsion', {}); s.torsion[c] = t
        s.G['lowerarm01.' + c] = Gf @ rot(f0, t * .25)
        s.G['lowerarm02.' + c] = Gf @ rot(f0, t * .7)
        s.G['wrist.' + c] = Gm
        for k in '1234': s.G.pop(f'metacarpal{k}.{c}', None)

    def repere_main(s, c):
        w = s.J('wrist.' + c)
        m = n_((s.J('finger3-1.' + c) + s.J('finger2-1.' + c)) / 2 - w)
        trav = s.J('finger2-1.' + c) - s.J('finger5-1.' + c)       # auriculaire -> index
        n = np.cross(trav, m) * (-1 if c == 'L' else 1)            # normale côté paume
        return m, n_(n - m * (n @ m))

    def poing(s, c, plis=(62, 82, 50), pouce=((.62, .62, .42), (.25, .72, -.05), (-.10, .55, -.55))):
        """Ferme les doigts autour d'une poignée. pouce : direction de ses 3 segments (doigts, paume, côté pouce)."""
        m0, n0 = s.repere_main(c); t0 = np.cross(m0, n0) * (-1 if c == 'L' else 1)
        W = s.rg('wrist.' + c)
        for f in '2345':
            G = W; k = {'2': .94, '3': 1, '4': 1.02, '5': 1.0}[f]
            for j, a in enumerate(plis):
                e = s.q[s.i[f'finger{f}-{j + 1}.{c}']] - s.J(f'finger{f}-{j + 1}.{c}')
                if j == 0: axf = n_(np.cross(e, n0))
                G = G @ rot(axf, a * k); s.G[f'finger{f}-{j + 1}.{c}'] = G
        R = np.eye(3)
        for j, d in enumerate(pouce):
            n = f'finger1-{j + 1}.{c}'
            e = n_(R @ (s.q[s.i[n]] - s.J(n))); v = n_(m0 * d[0] + n0 * d[1] + t0 * d[2])
            ax = np.cross(e, v)
            if np.linalg.norm(ax) > 1e-6: R = rot(ax, np.degrees(np.arctan2(np.linalg.norm(ax), e @ v))) @ R
            s.G[n] = W @ R

    def jambe(s, c, cheville=None, genou=None, dir_cuisse=None, dir_tibia=None, pied=(0, -1, 0), haut=(0, 0, 1), orteils=0):
        S, E, P = 'upperleg01.' + c, 'lowerleg01.' + c, 'foot.' + c
        a0 = s.J(E) - s.J(S); f0 = s.J(P) - s.J(E); x0 = np.array([1., 0, 0])
        A = s.pos(S)
        if cheville is not None:
            e, w = ik(A, cheville, np.linalg.norm(a0), np.linalg.norm(f0), genou)
            a1, f1 = e - A, w - e
            h1 = np.cross(genou, f1)       # axe du genou : vers la gauche du corps
        else: a1, f1 = n_(dir_cuisse), n_(dir_tibia); h1 = np.cross(genou, a1)
        h1 = h1 * np.sign(h1 @ s.rg('root')[:, 0])
        Gu = frame(a1, h1) @ frame(a0, x0).T; Gf = frame(f1, h1) @ frame(f0, x0).T
        tw = twist(s.rg('pelvis.' + c).T @ Gu, a0)
        s.G['upperleg01.' + c] = Gu @ rot(a0, -tw * .5); s.G['upperleg02.' + c] = Gu
        s.G['lowerleg01.' + c] = s.G['lowerleg02.' + c] = Gf
        G = frame(pied, haut) @ frame([0, -1, 0], [0, 0, 1]).T
        s.G['foot.' + c] = G
        if orteils:
            for k in '12345': s.G[f'toe{k}-1.{c}'] = G @ rot([1, 0, 0], orteils)

    # ------------------------------------------------------------------ peau
    def peau(s, V=None):
        """Déforme le maillage par quaternions duaux (garde le volume aux articulations)."""
        V = s.V if V is None else V
        R, p = s.fk(); N = len(R)
        q = np.empty((N, 4))
        for k in range(N):
            w, U = np.linalg.eigh(np.array([
                [R[k][0, 0] + R[k][1, 1] + R[k][2, 2], R[k][2, 1] - R[k][1, 2], R[k][0, 2] - R[k][2, 0], R[k][1, 0] - R[k][0, 1]],
                [0, R[k][0, 0] - R[k][1, 1] - R[k][2, 2], R[k][0, 1] + R[k][1, 0], R[k][0, 2] + R[k][2, 0]],
                [0, 0, R[k][1, 1] - R[k][0, 0] - R[k][2, 2], R[k][1, 2] + R[k][2, 1]],
                [0, 0, 0, R[k][2, 2] - R[k][0, 0] - R[k][1, 1]]]), UPLO='U')
            q[k] = U[:, 3]
        for k in s.ordre:                      # signes cohérents le long des chaînes
            g = s.par[k]
            if g >= 0 and q[k] @ q[g] < 0: q[k] = -q[k]
        t = p - np.einsum('kij,kj->ki', R, s.h)
        w0, v0 = q[:, 0], q[:, 1:]
        dq = np.concatenate([-.5 * (t * v0).sum(1, keepdims=True), .5 * (w0[:, None] * t + np.cross(t, v0))], 1)
        bq = s.W @ q; bd = s.W @ dq
        L = np.linalg.norm(bq, axis=1, keepdims=True); bq /= L; bd /= L
        w0, v = bq[:, :1], bq[:, 1:]; dw, dv = bd[:, :1], bd[:, 1:]
        X = V + 2 * np.cross(v, np.cross(v, V) + w0 * V)
        return X + 2 * (w0 * dv - dw * v + np.cross(v, dv))


YEUX = [np.array([k * .0315, -.128, 1.6575]) for k in (1, -1)]
