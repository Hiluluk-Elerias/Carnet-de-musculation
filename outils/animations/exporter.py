"""PNG -> animations de l'appli (fiches/anim) et champ « anim » de fiches.json.
Usage : python exporter.py <racine de l'appli> <dossier png> [autres dossiers prioritaires...]"""
import sys, glob, json, os
from PIL import Image
import numpy as np
APP, DOS = sys.argv[1], sys.argv[2:]
ANCIENS = {'face-pull': 'face', 'split-squat': 'split', 'ecarte-incline-halteres': 'ecarte'}
D = f'{APP}/fiches/anim'; os.makedirs(D, exist_ok=True); F = json.load(open(f'{APP}/fiches/fiches.json'))


def ouvre(f):
    """480 px, ombre estompée près des bords pour qu'elle ne soit pas coupée net."""
    im = Image.open(f).convert('RGBA'); im = im if im.width == 480 else im.resize((480, 480), Image.LANCZOS)
    a = np.asarray(im).copy(); x = np.arange(480); r = np.clip(np.minimum(x, 479 - x) / 77, 0, 1)
    a[..., 3] = np.where(a[..., 3] < 150, a[..., 3] * np.minimum(r[None], r[:, None] * 0 + 1), a[..., 3]).astype(np.uint8)
    return Image.fromarray(a)


tot = 0
for id_ in F:
    src = ANCIENS.get(id_, id_); f = []
    for d in DOS:
        g = sorted(glob.glob(f'{d}/{src}-b[0-9][0-9].png'))
        if len(g) == 12: f = g
    if not f: continue
    if not os.path.exists(f'{D}/{id_}.webp') or os.path.getmtime(f[-1]) > os.path.getmtime(f'{D}/{id_}.webp'):
        im = [ouvre(x) for x in f]; seq = im + im[-2:0:-1]
        seq[0].save(f'{D}/{id_}.webp', save_all=True, append_images=seq[1:], duration=[700] + [70] * 10 + [1100] + [150] * 10, loop=0, quality=62, alpha_quality=70, method=4)
        v = im[-1]; b = v.split()[3].point(lambda p: 255 if p > 200 else 0).getbbox()        # vignette carrée cadrée sur le mannequin
        c = max(b[2] - b[0], b[3] - b[1]) * 1.06; x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        v.crop([int(q) for q in (x - c / 2, y - c / 2, x + c / 2, y + c / 2)]).resize((200, 200), Image.LANCZOS).save(f'{D}/{id_}-v.webp', quality=78)
    F[id_]['anim'] = f'fiches/anim/{id_}.webp'; k = os.path.getsize(f'{D}/{id_}.webp') // 1024; tot += k; print(id_, k, 'Ko')
print('total', tot, 'Ko'); json.dump(F, open(f'{APP}/fiches/fiches.json', 'w'), ensure_ascii=False, indent=1); open(f'{APP}/fiches/fiches.json', 'a').write('\n')
