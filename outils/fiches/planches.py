"""Poses, matériel et étiquettes de chaque exercice. Lancer : python3 planches.py [id ...]"""
import os
import sys
from moteur import *
from vues import ex_rotation_externe, ex_extensions_doigts, ex_extension_poignet, ex_rotation_externe_couche, ex_pronation_supination, torso_outline, mshape, arm_front, deltoid, head

SORTIE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'fiches', 'svg')


def grip_of(S, side):
    h = S['hand_' + side]
    return add(h['at'], mul(vdir(h['ang']), 4.2))


def shift_pose(p, delta):
    p['hip'] = add(p['hip'], delta)
    for side in ('near', 'far'):
        for part in ('arms', 'legs'):
            if 'target' in p[part][side]:
                p[part][side]['target'] = add(p[part][side]['target'], delta)
    return p


def put(p, getter, target):
    """Translate la pose pour que getter(S) tombe sur target (les cibles des bras et jambes ne bougent pas)."""
    S = build(p)
    d = sub(target, getter(S))
    p['hip'] = add(p['hip'], d)
    return p


def frame_of(p, hl, show_far_arm=True, show_far_leg=True, hl_loin=None):
    fr = Frame(hl, hl_loin)
    S = build(p)
    draw_figure(fr, S, show_far_arm, show_far_leg)
    return fr, S


def foot_low(S, side):
    f = S['foot_' + side]
    d = vdir(f['ang']); n = ccw(d)
    return min(add(f['at'], mul(d, x), mul(n, y))[1] for x, y in FOOT)


def solve_plank(arm_height, foot_back=100):
    """Corps gainé en ligne droite, pointes de pieds au sol : renvoie l'angle du tronc qui place
    les épaules à arm_height au-dessus du sol."""
    best = None
    for a10 in range(500, 900):
        a = a10 / 10
        p = standing()
        p['torso'] = a
        for side in ('near', 'far'):
            p['legs'][side] = dict(th=a + 180, sh=a + 180, ft=a + 180 - foot_back, off=(0, 0) if side == 'near' else (-1.2, 0.3))
        S = build(p)
        g = foot_low(S, 'near')
        hgt = S['shoulder'][1] - g
        if best is None or abs(hgt - arm_height) < best[0]:
            best = (abs(hgt - arm_height), a, g)
    return best[1], best[2]


# ======================================================================== Séance A
def ex_dev_militaire():
    hl = {'delt_ant': 'p', 'delt_mid': 'p', 'triceps': 'p', 'trap': 's', 'serratus': 's'}
    frames = []
    for ph in (0, 1):
        p = standing()
        p['legs']['near'].update(th=178, sh=182)
        p['legs']['far'].update(th=177, sh=182)
        for side, off in (('near', (0, 0)), ('far', (-1.8, 0.8))):
            if ph == 0:
                p['arms'][side] = dict(ua=166, sua=0.42, fa=6, sfa=0.98, hd=6, off=off)
            else:
                p['arms'][side] = dict(ua=5, fa=2, hd=2, off=off)
        fr, S = frame_of(p, hl)
        g = fr.low(['foot_near', 'foot_far'])
        floor(fr, g, -26, 34)
        dumbbell(fr, grip_of(S, 'far'), 90, Z['far_hand'] + 0.5)
        dumbbell(fr, grip_of(S, 'near'), 90, Z['near_hand'] + 0.5)
        if ph == 0:
            h = grip_of(S, 'near')
            arrow(fr, [add(h, (15, 2)), add(h, (15, 32))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('delt_ant', 'Deltoïde antérieur', 'p'), ('delt_mid', 'Deltoïde moyen', 'p'), ('triceps', 'Triceps brachial', 'p'),
        ('trap', 'Trapèze', 's'), ('serratus', 'Dentelé antérieur', 's')])


def ex_pompes():
    hl = {'pec': 'p', 'triceps': 'p', 'delt_ant': 's', 'serratus': 's', 'abs': 's'}
    frames = []
    for ph, (hgt, sua) in enumerate(((55.5, 1.0), (23.0, 0.82))):
        a, g = solve_plank(hgt)
        p = standing()
        p['torso'] = a
        p['head'] = -6
        for side in ('near', 'far'):
            p['legs'][side] = dict(th=a + 180, sh=a + 180, ft=a + 80, off=(0, 0) if side == 'near' else (-1.2, 0.3))
        S = build(p)
        sx = S['shoulder'][0]
        for side, dx in (('near', 1.5), ('far', 0.0)):
            p['arms'][side] = dict(target=(sx + dx, g + 2.4), sua=sua, bend='back', hd=90, grip='flat')
        fr, S = frame_of(p, hl)
        floor(fr, g, S['foot_near']['at'][0] - 12, sx + 30)
        t = S['torso']
        # élastique : en travers du haut du dos, chaque bout coincé sous une main
        gr = grip_of(S, 'near')
        dos = t.pt(0.80, -12.4)
        band(fr, [gr, lerp(gr, dos, 0.5), dos], Z['front'])
        if ph == 0:
            c = t.pt(0.72, 14)
            arrow(fr, [add(c, (10, 4)), add(c, (10, -16))])
        else:
            c = t.pt(0.72, 14)
            arrow(fr, [add(c, (14, -6)), add(c, (14, 14))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('pec', 'Grand pectoral', 'p'), ('triceps', 'Triceps brachial', 'p'), ('delt_ant', 'Deltoïde antérieur', 's'),
        ('serratus', 'Dentelé antérieur', 's'), ('abs', "Grand droit de l'abdomen", 's')], wide=True)


def ex_y_sol():
    hl = {'trap': 'p', 'delt_post': 's'}
    frames = []
    for ph, ua in enumerate((97, 70)):
        p = standing()
        p['torso'] = 90
        p['head'] = 4
        for side in ('near', 'far'):
            p['legs'][side] = dict(th=270, sh=270, ft=258, off=(0, 0) if side == 'near' else (-1, 0.4))
        for side, off in (('near', (0, 0)), ('far', (-1, 0.6))):
            p['arms'][side] = dict(ua=ua - (6 if side == 'far' else 0), sua=0.86, fa=ua - (6 if side == 'far' else 0), sfa=0.9,
                                   hd=ua, grip='flat', off=off)
        fr, S = frame_of(p, hl)
        g = fr.low(['torso'])
        floor(fr, g, S['foot_near']['at'][0] - 10, grip_of(S, 'near')[0] + 16)
        h = S['head']
        towel = ellipse_pts(add(h.pt(14, 9.5), (0, -1.2)), 4.5, 2.2, 90, 10)
        shape(fr, Z['head'] - 1, towel, '#f8f8f6', '#9aa0a8', 0.5)
        if ph == 0:
            w = grip_of(S, 'near')
            arrow(fr, [add(w, (-6, 6)), add(w, (-2, 13)), add(w, (5, 17))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('trap', 'Trapèze (faisceaux moyen et inférieur)', 'p'), ('delt_post', 'Deltoïde postérieur', 's')], wide=True)


def hang_frame(p, hl, bar, z_bar=Z['near_hand'] + 1):
    p = put(p, lambda S: grip_of(S, 'near'), bar)
    fr, S = frame_of(p, hl)
    bar_end(fr, bar, z_bar, 2.3)
    fr.add(Z['far_arm'] - 2, f'<path d="M{P(bar)} L{P(add(bar, (0, 14)))}" stroke="{EQUIP["line"]}" stroke-width="2.4"/>', [add(bar, (0, 14))])
    return fr, S


def ex_front_lever():
    hl = {'lats': 'p', 'abs': 'p', 'delt_post': 's', 'triceps': 's'}
    bar = (0.0, 210.0)
    frames = []
    p = standing()
    for side, off in (('near', (0, 0)), ('far', (-1.2, 0.5))):
        p['arms'][side] = dict(ua=0, fa=0, hd=0, off=off)
    p['legs']['near'] = dict(th=176, sh=186, ft=128)
    p['legs']['far'] = dict(th=178, sh=188, ft=130, off=(-1.2, 0))
    fr, S = hang_frame(p, hl, bar)
    k = S['sh_near'].b
    arrow(fr, [add(k, (12, -4)), add(k, (24, 14)), add(k, (24, 34))])
    frames.append(fr)
    p = standing()
    p['torso'] = 272
    p['head'] = -4
    for side, off in (('near', (0, 0)), ('far', (-1.2, 0.5))):
        p['arms'][side] = dict(ua=12, fa=12, hd=12, off=off)
    p['legs']['near'] = dict(th=320, sh=95, ft=130)
    p['legs']['far'] = dict(th=322, sh=97, ft=132, off=(-1.2, 0.4))
    fr, S = hang_frame(p, hl, bar)
    frames.append(fr)
    return dict(frames=frames, planche=1, align='top', labels=[
        ('lats', 'Grand dorsal', 'p'), ('abs', "Grand droit de l'abdomen", 'p'), ('delt_post', 'Deltoïde postérieur', 's'),
        ('triceps', 'Triceps (longue portion)', 's')])


def ex_developpe_couche():
    hl = {'pec': 'p', 'triceps': 'p', 'delt_ant': 's'}
    frames = []
    for ph in (0, 1):
        p = standing()
        p['hip'] = (0.0, 47.0)
        p['torso'] = -90
        p['head'] = 0
        p['legs']['near'] = dict(th=97, sh=176, ft=90)
        p['legs']['far'] = dict(th=99, sh=178, ft=92, off=(-1.4, 0))
        S = build(p)
        sh_ = S['shoulder']
        if ph == 0:
            tgt = add(sh_, (2.0, SEGLEN['ua'] + SEGLEN['fa'] - 0.8))
        else:
            tgt = add(sh_, (11.0, 13.0))
        for side, off in (('near', (0, 0)), ('far', (-1.4, 0.6))):
            p['arms'][side] = dict(target=add(tgt, off), bend='low', off=off, grip='fist')
        fr, S = frame_of(p, hl)
        g = fr.low(['foot_near', 'foot_far'])
        floor(fr, g, -86, 52)
        bench(fr, -80, 14, 39.5, g)
        gr = grip_of(S, 'near')
        plate(fr, gr, 15.0, Z['far_arm'] - 2)
        bar_end(fr, gr, Z['near_hand'] + 0.5)
        if ph == 0:
            arrow(fr, [add(gr, (12, -2)), add(gr, (12, -26))])
        else:
            arrow(fr, [add(gr, (14, 2)), add(gr, (14, 26))])
        frames.append(fr)
    return dict(frames=frames, planche=1, wide=True, labels=[
        ('pec', 'Grand pectoral', 'p'), ('triceps', 'Triceps brachial', 'p'), ('delt_ant', 'Deltoïde antérieur', 's')],
        captions=['1 · Bras tendus', '2 · Barre à la poitrine'])


# ======================================================================== Séance B
def ex_split_squat():
    hl = {'quads': 'p', 'vastus': 'p', 'glute': 'p', 'hams': 's', 'glute_med': 's'}
    front, back = (27.0, 7.0), (-58.0, 46.0)
    frames = []
    for ph, (hip, lean) in enumerate((((0.0, 88.5), 4), ((-4.0, 51.0), 12))):
        p = standing()
        p['hip'] = hip
        p['torso'] = lean
        p['legs']['near'] = dict(target=front, bend='front', ft=90)
        p['legs']['far'] = dict(target=back, bend='low', ft=283)
        for side, off in (('near', (0, 0)), ('far', (-1.6, 0.6))):
            p['arms'][side] = dict(ua=181 - lean * 0.2, fa=181, off=off)
        fr, S = frame_of(p, hl)
        g = foot_low(S, 'near')
        floor(fr, g, -78, 50)
        top = foot_low(S, 'far')
        bench(fr, back[0] - 16, back[0] + 10, top, g)
        dumbbell(fr, grip_of(S, 'far'), 90, Z['far_hand'] + 0.5)
        dumbbell(fr, grip_of(S, 'near'), 90, Z['near_hand'] + 0.5)
        if ph == 0:
            arrow(fr, [add(hip, (-18, 6)), add(hip, (-18, -26))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('quads', 'Quadriceps', 'p'), ('glute', 'Grand fessier', 'p'), ('hams', 'Ischio-jambiers', 's'),
        ('glute_med', 'Moyen fessier', 's')])


def ex_pallof():
    hl = {'obliques': 'p', 'abs': 'p', 'glute_med': 's', 'delt_ant': 's', 'serratus': 's'}
    frames = []
    for ph in (0, 1):
        p = standing()
        p['hip'] = (0.0, 89.0)
        p['torso'] = 3
        p['legs']['near'] = dict(target=(5.0, 7.0), bend='front', ft=90)
        p['legs']['far'] = dict(target=(3.5, 7.0), bend='front', ft=90, off=(-1.5, 0))
        S = build(p)
        if ph == 0:
            tgt = S['torso'].pt(0.76, 15.0)
        else:
            tgt = add(S['shoulder'], (50.0, -6.0))
        p['arms']['near'] = dict(target=tgt, bend='low', hd=90)
        p['arms']['far'] = dict(target=add(tgt, (-1.2, 0.8)), bend='low', hd=90, off=(-1.5, 0.6))
        fr, S = frame_of(p, hl)
        g = fr.low(['foot_near', 'foot_far'])
        floor(fr, g, -26, 64)
        gr = grip_of(S, 'near')
        pul = (-36.0, gr[1] - 4)
        cable(fr, gr, pul, Z['front'])
        pulley(fr, pul, Z['front'] + 1, 5.5)
        text(fr, Z['front'] + 2, (pul[0], pul[1] - 14), 'poulie', 6.4, 'middle', '#4b5563')
        text(fr, Z['front'] + 2, (pul[0], pul[1] - 21), 'sur le côté', 6.4, 'middle', '#4b5563')
        if ph == 0:
            arrow(fr, [add(gr, (6, 9)), add(gr, (34, 9))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('obliques', 'Obliques', 'p'), ('abs', "Grand droit de l'abdomen", 'p'), ('glute_med', 'Moyen fessier', 's'),
        ('delt_ant', 'Deltoïde antérieur', 's'), ('serratus', 'Dentelé antérieur', 's')])


def ex_rdl():
    hl = {'hams': 'p', 'glute': 'p', 'erectors': 's', 'trap': 's', 'flex_av': 's'}
    frames = []
    for ph, (hip, lean) in enumerate((((0.0, 91.0), 2), ((-40.0, 76.0), 80))):
        p = standing()
        p['hip'] = hip
        p['torso'] = lean
        p['head'] = -lean * 0.25
        p['legs']['near'] = dict(target=(3.0, 7.0), bend='front', ft=90)
        p['legs']['far'] = dict(target=(1.5, 7.0), bend='front', ft=90, off=(-1.5, 0))
        for side, off in (('near', (0, 0)), ('far', (-1.5, 0.6))):
            p['arms'][side] = dict(ua=181, fa=181, off=off)
        fr, S = frame_of(p, hl)
        g = fr.low(['foot_near', 'foot_far'])
        floor(fr, g, -50, 40)
        plate(fr, grip_of(S, 'near'), 16.5, Z['front'])
        if ph == 0:
            arrow(fr, [add(hip, (-14, 2)), add(hip, (-24, -4)), add(hip, (-30, -14))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('hams', 'Ischio-jambiers', 'p'), ('glute', 'Grand fessier', 'p'), ('erectors', 'Érecteurs du rachis', 's'),
        ('trap', 'Trapèze', 's'), ('flex_av', 'Fléchisseurs des doigts (prise)', 's')])


def ex_dips():
    hl = {'triceps': 'p', 'pec': 'p', 'delt_ant': 's'}
    bar = (0.0, 120.0)
    frames = []
    for ph, (lean, sho) in enumerate(((10, (-3.0, 120.0 + 56.0)), (30, (23.0, 120.0 + 22.0)))):
        p = standing()
        p['torso'] = lean
        p['legs']['near'] = dict(th=186, sh=240, ft=175)
        p['legs']['far'] = dict(th=190, sh=246, ft=182, off=(-1.4, 0.4))
        p = put(p, lambda S: S['shoulder'], sho)
        wrist = add(bar, (0, 4.2))
        p['arms']['near'] = dict(target=wrist, bend='back', hd=180)
        p['arms']['far'] = dict(target=add(wrist, (-1.4, 0.6)), bend='back', hd=180, off=(-1.4, 0.6))
        fr, S = frame_of(p, hl)
        fr.add(Z['far_arm'] - 3, f'<path d="M{P((-46, bar[1]))} L{P((44, bar[1]))}" stroke="{EQUIP["dark"]}" stroke-width="2.6" stroke-linecap="round"/>'
                                 f'<path d="M{P((-40, bar[1]))} L{P((-40, bar[1] - 38))}" stroke="{EQUIP["line"]}" stroke-width="2.2"/>',
               [(-46, bar[1]), (44, bar[1] - 38)])
        if ph == 0:
            s = S['shoulder']
            arrow(fr, [add(s, (-16, 4)), add(s, (-16, -24))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('triceps', 'Triceps brachial', 'p'), ('pec', 'Grand pectoral (partie basse)', 'p'), ('delt_ant', 'Deltoïde antérieur', 's')])


def ex_nordique():
    hl = {'hams': 'p', 'gastro': 's', 'glute': 's'}
    knee = (0.0, 8.6)
    frames = []
    for ph, lean in enumerate((0, 58)):
        p = standing()
        p['hip'] = add(knee, mul(vdir(lean), 44))
        p['torso'] = lean
        p['head'] = -lean * 0.15
        p['legs']['near'] = dict(th=lean + 180, sh=270, ft=258)
        p['legs']['far'] = dict(th=lean + 180, sh=270, ft=258, off=(-1.2, 0.3))
        for side, off in (('near', (0, 0)), ('far', (-1.2, 0.6))):
            if ph == 0:
                p['arms'][side] = dict(ua=172, sua=0.75, fa=40, sfa=0.8, off=off)
            else:
                p['arms'][side] = dict(ua=128, fa=118, hd=118, grip='flat', off=off)
        fr, S = frame_of(p, hl)
        pad = [(-52, 0), (14, 0), (14, 3.2), (-52, 3.2)]
        shape(fr, 2, pad, '#7fb3c9', '#3e6f85', 0.6, k=0.2)
        floor(fr, 0, -60, 70)
        ank = S['sh_near'].b
        plate(fr, (ank[0] - 2, 14.5), 14.5, Z['front'])
        if ph == 0:
            h = S['head'].pt(10, 0)
            arrow(fr, [add(h, (8, 2)), add(h, (24, -8)), add(h, (34, -26))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('hams', 'Ischio-jambiers', 'p'), ('gastro', 'Gastrocnémien', 's'), ('glute', 'Grand fessier', 's')], wide=True)


def ex_rowing_inverse():
    hl = {'lats': 'p', 'trap': 'p', 'biceps': 's', 'delt_post': 's', 'brachialis': 's'}
    ankle = (0.0, 6.0)

    def pose_for(e):
        p = standing()
        p['torso'] = 270 + e
        p['head'] = 6
        d = (-math.cos(rad(e)), math.sin(rad(e)))
        p['hip'] = add(ankle, mul(d, 86.0))
        for side, off in (('near', (0, 0)), ('far', (1.2, 0.3))):
            p['legs'][side] = dict(th=90 + e, sh=90 + e, ft=12 + e, off=off)
        return p

    p0 = pose_for(13)
    S0 = build(p0)
    wrist0 = add(S0['shoulder'], (0.0, 53.0))
    bar = add(wrist0, (0, 4.2))
    best = None
    for e10 in range(140, 520):
        e = e10 / 10
        S = build(pose_for(e))
        chest = S['torso'].pt(0.74, 13.0)
        dd = length(sub(chest, bar))
        if best is None or dd < best[0]:
            best = (dd, e)
    frames = []
    for ph, e in enumerate((13, best[1])):
        p = pose_for(e)
        wrist = sub(bar, (0, 4.2))
        p['arms']['near'] = dict(target=wrist, bend='low', hd=0, sua=0.9)
        p['arms']['far'] = dict(target=add(wrist, (1.2, 0.4)), bend='low', hd=0, sua=0.9, off=(1.2, 0.4))
        fr, S = frame_of(p, hl)
        g = foot_low(S, 'near')
        floor(fr, g, bar[0] - 30, 30)
        bar_end(fr, bar, Z['near_hand'] + 1, 2.3)
        fr.add(Z['far_arm'] - 3, f'<path d="M{P((bar[0] - 7, g))} L{P((bar[0] - 7, bar[1] + 22))}" stroke="{EQUIP["line"]}" stroke-width="2.6"/>',
               [(bar[0] - 7, bar[1] + 22)])
        if ph == 0:
            c = S['torso'].pt(0.74, 16)
            arrow(fr, [add(c, (6, 2)), add(c, (4, 22))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('lats', 'Grand dorsal', 'p'), ('trap', 'Trapèze (faisceau moyen)', 'p'), ('biceps', 'Biceps brachial', 's'),
        ('delt_post', 'Deltoïde postérieur', 's'), ('brachialis', 'Brachial', 's')], wide=True)


def ex_curl_inverse():
    hl = {'brachiorad': 'p', 'brachialis': 'p', 'biceps': 's', 'ext_av': 's'}
    frames = []
    for ph in (0, 1):
        p = standing()
        for side, off in (('near', (0, 0)), ('far', (-1.6, 0.6))):
            if ph == 0:
                p['arms'][side] = dict(ua=181, fa=184, hd=186, off=off)
            else:
                p['arms'][side] = dict(ua=176, fa=48, hd=58, off=off)
        fr, S = frame_of(p, hl)
        g = fr.low(['foot_near', 'foot_far'])
        floor(fr, g, -26, 40)
        gr = grip_of(S, 'near')
        circle(fr, Z['near_hand'] + 1, gr, 7.5, '#8d96a3', EQUIP['line'], 0.7, 0.55)
        bar_end(fr, gr, Z['near_hand'] + 1.2, 1.6)
        if ph == 0:
            e = S['fa_near'].a
            arrow(fr, [add(gr, (9, 0)), add(gr, (17, 13)), add(gr, (14, 28))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('brachiorad', 'Brachio-radial', 'p'), ('brachialis', 'Brachial', 'p'), ('biceps', 'Biceps brachial', 's'),
        ('ext_av', 'Extenseurs du poignet', 's')])


# ======================================================================== autres exercices
def ex_tractions():
    hl = {'lats': 'p', 'biceps': 'p', 'brachialis': 's', 'brachiorad': 's', 'trap': 's', 'delt_post': 's', 'flex_av': 's'}
    bar = (0.0, 210.0)
    frames = []
    p = standing()
    for side, off in (('near', (0, 0)), ('far', (-1.2, 0.5))):
        p['arms'][side] = dict(ua=0, fa=0, hd=0, off=off)
    p['legs']['near'] = dict(th=172, sh=206, ft=146)
    p['legs']['far'] = dict(th=170, sh=212, ft=152, off=(-1.2, 0))
    fr, S = hang_frame(p, hl, bar)
    s = S['shoulder']
    arrow(fr, [add(s, (-20, -6)), add(s, (-20, 22))])
    frames.append(fr)
    p = standing()
    p['torso'] = -6
    p['legs']['near'] = dict(th=170, sh=206, ft=146)
    p['legs']['far'] = dict(th=168, sh=212, ft=152, off=(-1.2, 0))
    p = put(p, lambda S: S['shoulder'], add(bar, (-10.0, -7.5)))
    wrist = sub(bar, (0, 4.2))
    p['arms']['near'] = dict(target=wrist, bend='front', sua=0.8, hd=0)
    p['arms']['far'] = dict(target=add(wrist, (-1.2, 0.5)), bend='front', sua=0.8, hd=0, off=(-1.2, 0.5))
    fr, S = frame_of(p, hl)
    bar_end(fr, bar, Z['near_hand'] + 1, 2.3)
    fr.add(Z['far_arm'] - 2, f'<path d="M{P(bar)} L{P(add(bar, (0, 14)))}" stroke="{EQUIP["line"]}" stroke-width="2.4"/>', [add(bar, (0, 14))])
    frames.append(fr)
    return dict(frames=frames, planche=1, align='top', labels=[
        ('lats', 'Grand dorsal', 'p'), ('biceps', 'Biceps brachial', 'p'), ('brachialis', 'Brachial', 's'),
        ('trap', 'Trapèze', 's'), ('delt_post', 'Deltoïde postérieur', 's'), ('flex_av', 'Fléchisseurs des doigts', 's')])


def ex_face_pull():
    hl = {'delt_post': 'p', 'trap': 'p', 'delt_mid': 's', 'brachiorad': 's'}
    pul = (66.0, 162.0)
    frames = []
    for ph in (0, 1):
        p = standing()
        p['torso'] = -3
        p['legs']['near'] = dict(th=168, sh=181, ft=90)
        p['legs']['far'] = dict(th=196, sh=192, ft=96, off=(-1.4, 0))
        S = build(p)
        s = S['shoulder']
        if ph == 0:
            tgt = add(s, mul(unit(sub(pul, s)), 50))
            for side, off in (('near', (0, 0)), ('far', (-1.4, 0.6))):
                p['arms'][side] = dict(target=add(tgt, off), bend='low', off=off)
        else:
            for side, off in (('near', (0, 0)), ('far', (-1.4, 0.6))):
                p['arms'][side] = dict(ua=262, sua=0.32, fa=8, hd=8, off=off)
        fr, S = frame_of(p, hl)
        g = fr.low(['foot_near', 'foot_far'])
        floor(fr, g, -36, pul[0] + 10)
        gr = grip_of(S, 'near')
        cable(fr, gr, pul, Z['far_arm'] - 1)
        pulley(fr, pul, Z['far_arm'] - 1, 4.5)
        fr.add(1, f'<path d="M{P((pul[0] + 6, g))} L{P((pul[0] + 6, pul[1] + 12))}" stroke="{EQUIP["line"]}" stroke-width="2.6"/>', [(pul[0] + 6, pul[1] + 12)])
        if ph == 0:
            arrow(fr, [add(gr, (-4, 10)), add(gr, (-26, 12))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('delt_post', 'Deltoïde postérieur', 'p'), ('trap', 'Trapèze (moyen et inférieur)', 'p'), ('delt_mid', 'Deltoïde moyen', 's')])


def ex_tirage_bras_tendus():
    hl = {'lats': 'p', 'triceps': 's', 'abs': 's', 'delt_post': 's'}
    pul = (82.0, 186.0)
    frames = []
    for ph in (0, 1):
        p = standing()
        p['torso'] = 10
        p['head'] = 8
        p['legs']['near'] = dict(th=196, sh=176, ft=90)
        p['legs']['far'] = dict(th=200, sh=180, ft=92, off=(-1.4, 0))
        S = build(p)
        s = S['shoulder']
        L = SEGLEN['ua'] + SEGLEN['fa'] - 0.6
        if ph == 0:
            dirv = unit(sub(pul, s))
        else:
            dirv = vdir(172)
        for side, off in (('near', (0, 0)), ('far', (-1.4, 0.6))):
            p['arms'][side] = dict(target=add(s, mul(dirv, L), off), bend='low', off=off, grip='fist')
        fr, S = frame_of(p, hl)
        g = fr.low(['foot_near', 'foot_far'])
        floor(fr, g, -36, pul[0] + 12)
        gr = grip_of(S, 'near')
        cable(fr, gr, pul, Z['far_arm'] - 1)
        pulley(fr, pul, Z['far_arm'] - 1, 4.5)
        fr.add(1, f'<path d="M{P((pul[0] + 6, g))} L{P((pul[0] + 6, pul[1] + 12))}" stroke="{EQUIP["line"]}" stroke-width="2.6"/>', [(pul[0] + 6, pul[1] + 12)])
        if ph == 0:
            arrow(fr, [add(gr, (6, -6)), add(gr, (8, -34)), add(gr, (-6, -58))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('lats', 'Grand dorsal', 'p'), ('triceps', 'Triceps (longue portion)', 's'), ('abs', 'Abdominaux', 's')],
        captions=['1 · Bras vers la poulie', '2 · Mains aux cuisses'])


def ex_releves():
    hl = {'abs': 'p', 'obliques': 's', 'quads': 's', 'flex_av': 's'}
    bar = (0.0, 210.0)
    frames = []
    for ph in (0, 1):
        p = standing()
        p['torso'] = 0 if ph == 0 else -8
        for side, off in (('near', (0, 0)), ('far', (-1.2, 0.5))):
            p['arms'][side] = dict(ua=0 if ph == 0 else 4, fa=0 if ph == 0 else 4, hd=0, off=off)
        if ph == 0:
            p['legs']['near'] = dict(th=180, sh=180, ft=128)
            p['legs']['far'] = dict(th=181, sh=181, ft=130, off=(-1.2, 0))
        else:
            p['legs']['near'] = dict(th=88, sh=88, ft=40)
            p['legs']['far'] = dict(th=89, sh=89, ft=42, off=(-1.2, 0.4))
        fr, S = hang_frame(p, hl, bar)
        if ph == 0:
            a = S['foot_near']['at']
            arrow(fr, [add(a, (12, 4)), add(a, (40, 22)), add(a, (54, 52))])
        frames.append(fr)
    return dict(frames=frames, planche=1, align='top', labels=[
        ('abs', "Grand droit de l'abdomen", 'p'), ('obliques', 'Obliques', 's'), ('quads', 'Droit fémoral (quadriceps)', 's'),
        ('flex_av', 'Fléchisseurs des doigts', 's')])


def ex_gainage():
    hl = {'abs': 'p', 'obliques': 's', 'glute': 's', 'quads': 's', 'delt_ant': 's'}
    a, g = solve_plank(32.5)
    p = standing()
    p['torso'] = a
    p['head'] = -4
    for side in ('near', 'far'):
        p['legs'][side] = dict(th=a + 180, sh=a + 180, ft=a + 80, off=(0, 0) if side == 'near' else (-1.2, 0.3))
    for side, off in (('near', (0, 0)), ('far', (-1.0, 0.4))):
        p['arms'][side] = dict(ua=181, sua=1.0, fa=90, hd=90, off=off)
    fr, S = frame_of(p, hl)
    floor(fr, g, S['foot_near']['at'][0] - 12, grip_of(S, 'near')[0] + 14)
    return dict(frames=[fr], planche=0, captions=['Position à tenir'], labels=[
        ('abs', "Grand droit de l'abdomen", 'p'), ('obliques', 'Obliques', 's'), ('glute', 'Grand fessier', 's'),
        ('quads', 'Quadriceps', 's'), ('delt_ant', 'Deltoïde antérieur', 's')], wide=True)


def ex_poutre():
    hl = {'flex_av': 'p', 'brachiorad': 's', 'lats': 's'}
    edge = (0.0, 214.0)
    frames = []
    for ph in (0, 1):
        p = standing()
        for side, off in (('near', (0, 0)), ('far', (-1.2, 0.5))):
            p['arms'][side] = dict(ua=356, fa=6, hd=8, grip='crimp' if ph == 0 else 'open', off=off)
        if ph == 0:
            p['legs']['near'] = dict(th=170, sh=208, ft=148)
            p['legs']['far'] = dict(th=168, sh=214, ft=154, off=(-1.2, 0))
            p = put(p, lambda S: S['hand_near']['at'], add(edge, (-1.0, -9.0)))
        else:
            p['arms']['near'].update(ua=358, fa=2)
            p['arms']['far'].update(ua=360, fa=4)
            p = put(p, lambda S: foot_low(S, 'near') and (S['foot_near']['at'][0], foot_low(S, 'near')), (0.0, 0.0))
        fr, S = frame_of(p, hl)
        board = [(edge[0] - 4, edge[1]), (edge[0] + 14, edge[1]), (edge[0] + 14, edge[1] + 12), (edge[0] - 4, edge[1] + 12)]
        shape(fr, Z['far_arm'] - 3, board, '#c8a982', '#6b5640', 0.7, k=0.2)
        fr.add(Z['far_arm'] - 3, f'<path d="M{P((edge[0] + 14, edge[1] - 6))} L{P((edge[0] + 14, edge[1] + 22))}" stroke="#8b8f97" stroke-width="2"/>',
               [(edge[0] + 14, edge[1] + 22)])
        if ph == 1:
            floor(fr, 0.0, -30, 40)
        frames.append(fr)
    return dict(frames=frames, planche=0, align='top', captions=['Suspension 7 s', 'Pause 3 s'], labels=[
        ('flex_av', 'Fléchisseurs des doigts', 'p'), ('brachiorad', 'Brachio-radial', 's'), ('lats', 'Grand dorsal', 's')])


def ex_ecarte_poulie():
    """Écarté unilatéral, dos à la poulie haute : le bras part en arrière et revient en arc devant le milieu du torse."""
    hl = {'pec': 'p', 'delt_ant': 's', 'biceps': 's'}
    pul = (-64.0, 176.0)
    frames = []
    for ph in (0, 1):
        p = standing()
        p['torso'] = 14
        p['head'] = 6
        p['legs']['near'] = dict(th=165, sh=178, ft=90)
        p['legs']['far'] = dict(th=200, sh=188, ft=96, off=(-1.4, 0))
        S = build(p)
        s = S['shoulder']
        L = SEGLEN['ua'] + SEGLEN['fa'] - 2.2
        dirv = vdir(244) if ph == 0 else vdir(124)
        p['arms']['near'] = dict(target=add(s, mul(dirv, L)), bend='low', grip='fist')
        p['arms']['far'] = dict(ua=170, fa=150, off=(-1.5, 0.6))
        fr, S = frame_of(p, hl, show_far_arm=False)
        g = fr.low(['foot_near', 'foot_far'])
        floor(fr, g, pul[0] - 12, 52)
        gr = grip_of(S, 'near')
        cable(fr, gr, pul, Z['far_arm'] - 1)
        pulley(fr, pul, Z['far_arm'] - 1, 4.5)
        fr.add(1, f'<path d="M{P((pul[0] - 6, g))} L{P((pul[0] - 6, pul[1] + 12))}" stroke="{EQUIP["line"]}" stroke-width="2.6"/>', [(pul[0] - 6, pul[1] + 12)])
        if ph == 0:
            arrow(fr, [add(gr, (2, -9)), add(gr, (20, -16)), add(gr, (36, -16))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('pec', 'Grand pectoral (partie sternale)', 'p'), ('delt_ant', 'Deltoïde antérieur', 's'), ('biceps', 'Biceps (stabilise le coude)', 's')],
        captions=['1 · Bras ouvert en arrière', '2 · Bras ramené devant soi'])


def ex_pompes_declinees():
    """Pompes pieds surélevés sur le banc : corps gainé, tête plus basse que les pieds."""
    hl = {'pec': 'p', 'triceps': 'p', 'delt_ant': 's', 'serratus': 's', 'abs': 's'}
    BH = 40.0  # hauteur du banc (cm)
    frames = []
    for ph, (hgt, sua) in enumerate(((55.5, 1.0), (21.0, 0.82))):
        best = None
        for a10 in range(600, 1300):
            a = a10 / 10
            p = standing()
            p['torso'] = a
            for side in ('near', 'far'):
                p['legs'][side] = dict(th=a + 180, sh=a + 180, ft=a + 80, off=(0, 0) if side == 'near' else (-1.2, 0.3))
            S = build(p)
            d = (S['shoulder'][1] - foot_low(S, 'near')) - (hgt - BH)
            if best is None or abs(d) < best[0]:
                best = (abs(d), a)
        a = best[1]
        p = standing()
        p['torso'] = a
        p['head'] = -6
        for side in ('near', 'far'):
            p['legs'][side] = dict(th=a + 180, sh=a + 180, ft=a + 80, off=(0, 0) if side == 'near' else (-1.2, 0.3))
        S = build(p)
        g = foot_low(S, 'near') - BH
        sx = S['shoulder'][0]
        for side, dx in (('near', 1.5), ('far', 0.0)):
            p['arms'][side] = dict(target=(sx + dx, g + 2.4), sua=sua, bend='back', hd=90, grip='flat')
        fr, S = frame_of(p, hl)
        fx = S['foot_near']['at'][0]
        floor(fr, g, fx - 30, sx + 30)
        bench(fr, fx - 24, fx + 12, g + BH, g)
        t = S['torso']
        c = t.pt(0.72, 14)
        if ph == 0:
            arrow(fr, [add(c, (10, 4)), add(c, (10, -16))])
        else:
            arrow(fr, [add(c, (14, -6)), add(c, (14, 14))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('pec', 'Grand pectoral', 'p'), ('triceps', 'Triceps brachial', 'p'), ('delt_ant', 'Deltoïde antérieur', 's'),
        ('serratus', 'Dentelé antérieur', 's'), ('abs', "Grand droit de l'abdomen", 's')], wide=True,
        captions=['1 · Bras tendus, pieds sur le banc', '2 · Poitrine près du sol'])


def ex_ecarte_poulie_basse():
    """Écarté unilatéral de bas en haut, dos à la poulie basse : la main monte de la hanche jusqu'à hauteur du menton."""
    hl = {'pec': 'p', 'delt_ant': 'p', 'biceps': 's'}
    pul = (-58.0, 14.0)
    frames = []
    for ph in (0, 1):
        p = standing()
        p['torso'] = 6
        p['head'] = 4
        p['legs']['near'] = dict(th=165, sh=178, ft=90)
        p['legs']['far'] = dict(th=200, sh=188, ft=96, off=(-1.4, 0))
        S = build(p)
        s = S['shoulder']
        L = SEGLEN['ua'] + SEGLEN['fa'] - 2.2
        dirv = vdir(196) if ph == 0 else vdir(80)
        p['arms']['near'] = dict(target=add(s, mul(dirv, L)), bend='low', grip='fist')
        p['arms']['far'] = dict(ua=170, fa=150, off=(-1.5, 0.6))
        fr, S = frame_of(p, hl, show_far_arm=False)
        g = fr.low(['foot_near', 'foot_far'])
        floor(fr, g, pul[0] - 12, 52)
        gr = grip_of(S, 'near')
        cable(fr, gr, pul, Z['far_arm'] - 1)
        pulley(fr, pul, Z['far_arm'] - 1, 4.5)
        fr.add(1, f'<path d="M{P((pul[0] - 6, g))} L{P((pul[0] - 6, pul[1] + 150))}" stroke="{EQUIP["line"]}" stroke-width="2.6"/>', [(pul[0] - 6, pul[1] + 150)])
        if ph == 0:
            arrow(fr, [add(gr, (10, 2)), add(gr, (26, 16)), add(gr, (32, 36))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('pec', 'Grand pectoral (partie haute)', 'p'), ('delt_ant', 'Deltoïde antérieur', 'p'), ('biceps', 'Biceps (maintient le coude)', 's')],
        captions=['1 · Main près de la hanche', '2 · Main à hauteur du menton'])


def ex_ecarte_incline_halteres():
    """Écarté aux haltères sur banc incliné à 30° : départ de profil, puis bras ouverts vus de dessus (l'ouverture ne se lit pas de profil)."""
    hl = {'pec': 'p', 'delt_ant': 's', 'biceps': 's'}
    INC = 30.0
    p = standing()
    p['hip'] = (0.0, 50.0)
    p['torso'] = INC - 90
    p['legs']['near'] = dict(th=97, sh=176, ft=90)
    p['legs']['far'] = dict(th=99, sh=178, ft=92, off=(-1.4, 0))
    for side, off in (('near', (0, 0)), ('far', (-1.4, 0.6))):
        p['arms'][side] = dict(ua=8, fa=-4, off=off, grip='fist')
    fr, S = frame_of(p, hl)
    g = fr.low(['foot_near', 'foot_far'])
    floor(fr, g, -78, 62)
    # banc : assise à plat, dossier incliné dans l'axe du dos
    t = S['torso']
    n = mul(t.n, -4.0)
    a, b = t.pt(-0.02, -13.0), t.pt(1.42, -13.0)
    pad = [a, b, add(b, n), add(a, n)]
    fr.add(2, f'<path d="{poly(pad)}" fill="#c8a982" stroke="#6b5640" stroke-width="0.7"/>', pad)
    m = add(t.pt(1.0, -13.0), n)
    fr.add(1.5, f'<path d="M{P(m)} L{P((m[0], g))}" stroke="#6b5640" stroke-width="1.6"/>', [(m[0], g)])
    bench(fr, -4, 24, 41.0, g)
    dumbbell(fr, grip_of(S, 'far'), INC - 90, Z['far_arm'] - 1)
    dumbbell(fr, grip_of(S, 'near'), INC - 90, Z['near_hand'] - 1)

    # bras ouverts, vus de dessus : perpendiculairement au dossier
    fr2 = Frame(hl)
    pad = [(-13, 184), (13, 184), (13, 60), (-13, 60)]
    fr2.add(2, f'<path d="{poly(pad)}" fill="#c8a982" stroke="#6b5640" stroke-width="0.7"/>', pad)
    shape(fr2, 30, torso_outline(), PAL['near']['skin'], PAL['near']['skin_line'], 0.8, tag='torso')
    for sx in (-1, 1):
        pec = [(1.2, 144.0), (9.0, 145.6), (16.4, 141.0), (17.0, 136.0), (13.0, 129.6), (6.0, 128.6), (1.2, 130.6)]
        mshape(fr2, 32, [(sx * x, y) for x, y in pec], 'p')
        c = arm_front(fr2, sx, (sx * 43.0, 134.0), (sx * 62.0, 141.0), 28, dict(biceps='s'))
        deltoid(fr2, sx, 33, 's', key='delt_ant' if sx > 0 else None)
        dumbbell(fr2, c, 0, 31.5)
        arrow(fr2, [(sx * 60, 160), (sx * 46, 168), (sx * 28, 168)])
    fr2.anchors['pec'] = (9.0, 137.0)
    fr2.anchors['biceps'] = (-31.0, 137.0)
    head(fr2, 50)
    return dict(frames=[fr, fr2], planche=1, wide=True, labels=[
        ('pec', 'Grand pectoral (partie haute)', 'p'), ('delt_ant', 'Deltoïde antérieur', 's'), ('biceps', 'Biceps (maintient le coude)', 's')],
        captions=['1 · Haltères au-dessus de la poitrine', '2 · Bras ouverts (vue de dessus)'])


def ex_mollets_debout():
    """Extension des mollets debout sur une jambe : avant-pied au bord d'une marche, talon dans le vide, main sur un montant."""
    hl = {'gastro': 'p', 'soleus': 'p'}
    H = 20.0  # hauteur de la marche (cm)
    ball = (0.0, H)
    post = 42.0
    frames = []
    for ph, ft in enumerate((68, 128)):
        p = standing()
        p['legs']['near'] = dict(th=180, sh=180, ft=ft, toe=90)
        p['legs']['far'] = dict(th=172, sh=236, ft=150, off=(-1.5, 0))
        d = vdir(ft)
        n = ccw(d)
        p = put(p, lambda S: add(S['foot_near']['at'], mul(d, BALL[0]), mul(n, BALL[1])), ball)
        p['arms']['near'] = dict(ua=183, fa=178)
        p['arms']['far'] = dict(target=(post - 5.0, 142.0), bend='low', off=(-1.5, 0.6))
        fr, S = frame_of(p, hl, hl_loin={})
        floor(fr, 0.0, -48, 62)
        step = [(-4.0, H), (34.0, H), (34.0, 0.0), (-4.0, 0.0)]
        fr.add(3, f'<path d="{poly(step)}" fill="#c8a982" stroke="#6b5640" stroke-width="0.7"/>', step)
        fr.add(2, f'<path d="M{P((post, 0.0))} L{P((post, 196.0))}" stroke="{EQUIP["line"]}" stroke-width="3.4"/>', [(post, 196.0)])
        heel = add(S['foot_near']['at'], mul(d, -5.0), mul(n, -5.0))
        if ph == 0:
            arrow(fr, [add(heel, (-8, 0)), add(heel, (-8, 22))])
        else:
            arrow(fr, [add(heel, (-10, 2)), add(heel, (-10, -20))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('gastro', 'Gastrocnémiens', 'p'), ('soleus', 'Soléaire', 'p')],
        captions=['1 · Talon sous la marche', '2 · Talon le plus haut possible'])


def ex_squat_barre():
    """Squat à la barre dans le rack : barre sur les trapèzes, barres de sécurité juste sous la position basse."""
    hl = {'quads': 'p', 'vastus': 'p', 'glute': 'p', 'hams': 's', 'erectors': 's'}
    post = 50.0
    frames = []
    for ph, (hip, lean) in enumerate((((-2.0, 91.0), 5), ((-23.0, 47.0), 43))):
        p = standing()
        p['hip'] = hip
        p['torso'] = lean
        p['head'] = -lean * 0.45
        p['legs']['near'] = dict(target=(3.0, 7.0), bend='front', ft=90)
        p['legs']['far'] = dict(target=(1.5, 7.0), bend='front', ft=90, off=(-1.5, 0))
        bar = build(p)['torso'].pt(0.99, -11.5)
        for side, off in (('near', (0, 0)), ('far', (-1.5, 0.6))):
            p['arms'][side] = dict(target=add(bar, (3.0, -3.0)), bend='low', hd=lean - 40, sua=0.72, sfa=0.86, off=off)
        fr, S = frame_of(p, hl)
        g = fr.low(['foot_near', 'foot_far'])
        floor(fr, g, -58, 66)
        fr.add(2, f'<path d="M{P((post, g))} L{P((post, 176.0))}" stroke="{EQUIP["line"]}" stroke-width="3.4"/>', [(post, 176.0)])
        fr.add(2.5, f'<path d="M{P((-40.0, 84.0))} L{P((post, 84.0))}" stroke="#c98a2b" stroke-width="3" stroke-linecap="round"/>', [(-40.0, 84.0)])
        plate(fr, bar, 14.5, Z['front'])
        if ph == 0:
            arrow(fr, [add(hip, (-26, 6)), add(hip, (-26, -24))])
        else:
            arrow(fr, [add(hip, (-20, 2)), add(hip, (-20, 32))])
        frames.append(fr)
    return dict(frames=frames, planche=1, labels=[
        ('quads', 'Quadriceps', 'p'), ('glute', 'Grand fessier', 'p'), ('hams', 'Ischio-jambiers', 's'),
        ('erectors', 'Érecteurs du rachis', 's')],
        captions=['1 · Debout, barre sur le dos', '2 · Cuisses à l\'horizontale'])


EXOS = {
    'dev-militaire': ex_dev_militaire, 'pompes-lestees': ex_pompes, 'y-sol': ex_y_sol, 'front-lever-groupe': ex_front_lever,
    'split-squat': ex_split_squat, 'pallof': ex_pallof, 'rdl': ex_rdl, 'dips': ex_dips, 'leg-curl-nordique': ex_nordique,
    'rowing-inverse': ex_rowing_inverse, 'curl-inverse': ex_curl_inverse, 'tractions': ex_tractions, 'face-pull': ex_face_pull,
    'releves-jambes': ex_releves, 'gainage-planche': ex_gainage, 'poutre-repeaters': ex_poutre,
    'rotation-externe': ex_rotation_externe, 'extensions-doigts': ex_extensions_doigts, 'extension-poignet': ex_extension_poignet, 'tirage-bras-tendus': ex_tirage_bras_tendus, 'developpe-couche': ex_developpe_couche,
    'rotation-externe-couche': ex_rotation_externe_couche, 'ecarte-poulie': ex_ecarte_poulie, 'pompes-declinees': ex_pompes_declinees, 'ecarte-poulie-basse': ex_ecarte_poulie_basse, 'ecarte-incline-halteres': ex_ecarte_incline_halteres, 'pronation-supination': ex_pronation_supination,
    'mollets-debout': ex_mollets_debout, 'squat-barre': ex_squat_barre,
}


def generate(eid):
    if os.environ.get('STYLE_FICHE') == 'plat':  # une seule image : les positions du mouvement, muscles colorés
        spec = EXOS[eid]()
        LEG = {"rdl": ["1 · Départ", "2 · Position basse"], "leg-curl-nordique": ["1 · Départ", "2 · Descente freinée"],
               "y-sol": ["1 · Bras au sol", "2 · Bras décollés"], "split-squat": ["1 · Haut", "2 · Bas"],
               "tractions": ["1 · Bras tendus", "2 · Menton haut"], "front-lever-groupe": ["1 · Suspension", "2 · Position groupée"],
               "pompes-lestees": ["1 · Haut", "2 · Bas"], "dips": ["1 · Haut", "2 · Bas"], "releves-jambes": ["1 · Suspension", "2 · Jambes levées"],
               "dev-militaire": ["1 · Haltères aux épaules", "2 · Bras tendus"], "curl-inverse": ["1 · Bras tendus", "2 · Barre aux épaules"],
               "rowing-inverse": ["1 · Bras tendus", "2 · Poitrine à la barre"], "face-pull": ["1 · Bras tendus", "2 · Mains au visage"],
               "pallof": ["1 · Poignée au sternum", "2 · Bras tendus"], "rotation-externe": ["1 · Départ", "2 · Rotation"]}
        caps = spec.get('captions') or LEG.get(eid) or ['1 · Départ', '2 · Arrivée']
        d = os.path.join(os.path.dirname(SORTIE), 'plat'); os.makedirs(d, exist_ok=True)
        frames = list(spec['frames']); caps = list(caps[:len(frames)])
        if spec.get('planche_frame') is not None and eid in ('rotation-externe', 'rotation-externe-couche'):
            frames.append(spec['planche_frame']); caps.append('Muscles (vue de dos)')
        open(os.path.join(d, f'{eid}.svg'), 'w').write(render_svg(frames, captions=caps,
             layout='col' if spec.get('wide') else 'row', align=spec.get('align', 'bottom')))
        return
    spec = EXOS[eid]()
    frames = spec['frames']
    caps = spec.get('captions') or ['1 · Départ', '2 · Arrivée']
    # planche : le cadre choisi, redessiné avec les étiquettes
    spec2 = EXOS[eid]()
    pl = spec2.get('planche_frame') or spec2['frames'][spec2['planche']]
    x0, y0, x1, y1 = pl.bbox()
    if spec2.get('wide') or (x1 - x0) / (y1 - y0) > 0.6:
        labels_legend(pl, spec2['labels'])
    else:
        labels_layout(pl, spec2['labels'])
    os.makedirs(SORTIE, exist_ok=True)
    open(os.path.join(SORTIE, f'{eid}-planche.svg'), 'w').write(render_svg([pl]))
    layout = 'col' if spec.get('wide') else 'row'
    open(os.path.join(SORTIE, f'{eid}-mouvement.svg'), 'w').write(render_svg(frames, captions=caps[:len(frames)], layout=layout, align=spec.get('align', 'bottom')))


if __name__ == '__main__':
    ids = sys.argv[1:] or list(EXOS)
    for eid in ids:
        generate(eid)
        print('ok', eid)
