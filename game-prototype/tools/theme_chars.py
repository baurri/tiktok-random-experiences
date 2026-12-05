r"""Cut the rim characters redrawn in a theme's outfit into strips that drop in for the default ones.

    ..\.venv\Scripts\python tools\theme_chars.py [--only strip,strip] [theme ...]   (all themes with sheets when none given)
    ..\.venv\Scripts\python tools\theme_chars.py default                            (the default strips, see below)

Sources (art-gen/theme-chars/sheets/): <theme>_hero.png (hero_actions, 4x2), <theme>_jilo_actions.png
(4x2) and <theme>_jilo_walk_roar.png (top row walk, bottom row roar), white background, generated
from the default sheets (art-gen/theme-chars/prompts.py). A single redrawn frame can replace one cell:
<theme>_<strip>_f<i>.png (one character on white, i 0-based in the strip), e.g. natal_jilo_roar_f2.png.
The strip's scale still comes from the sheet, so such a fix leaves the other frames untouched.

Each frame is cut like tools/cut_frames.py does (white background removed, stray motion marks
dropped), then fitted onto the matching frame of the default strip (public/frames/<strip>.png): one
scale per strip and a shift per frame that best overlap the two silhouettes. So the themed strip has
the default's standing height, ground anchor and per-frame body position, and cast.ts needs no
per-theme offsets. Writes public/themes/<theme>/<strip>.png + .json (the default .json format) and a
check sheet art-gen/theme-chars/check/<theme>.png (default frame outline over each themed frame).

`default` redraws the default strips themselves (Dec 4 2026: Rei Jilo's tamancos, the Maxixe's pantufas):
sheets default_jilo_actions.png, default_jilo_walk_roar.png and default_maxixe2_actions.png are fitted
the same way onto the strips as they were before (art-gen/theme-chars/orig-frames/, frozen copies, so
cast.ts's per-frame offsets still hold) and written over public/frames/<strip>.png + .json. The themes
are then fitted onto these new defaults as usual. Shoes change the height under the feet, so for every
strip the ground anchor follows the soles (median gap to the default's ground over the frames on the
ground, when it is 2 px or more): the body keeps its fitted place and the feet stand on the rim.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cut_frames import cells, clean_alpha, white_bg  # noqa: E402

PROTO = HERE.parent
SRC = PROTO / 'art-gen' / 'theme-chars' / 'sheets'
CHECK = PROTO / 'art-gen' / 'theme-chars' / 'check'
FRAMES = PROTO / 'public' / 'frames'
THEMES = PROTO / 'public' / 'themes'
ORIG = PROTO / 'art-gen' / 'theme-chars' / 'orig-frames'
IDS = ['restaurante', 'piquenique', 'praia', 'arraia', 'carnaval', 'roca', 'espaco', 'pirata', 'fliperama', 'natal']

# strip: (sheet suffix, 0-based cells of the 4x2 sheet in strip order)
STRIPS = {
    'hero_actions': ('hero', list(range(8))),
    'jilo_actions': ('jilo_actions', list(range(8))),
    'jilo_walk': ('jilo_walk_roar', [0, 1, 2, 3]),
    'jilo_roar': ('jilo_walk_roar', [4, 5, 6, 7]),
    'maxixe2_actions': ('maxixe2_actions', list(range(8))),
}
# frames not standing on the ground (left out when the anchor follows new soles)
AIR = {'jilo_actions': [1], 'maxixe2_actions': [2, 6, 7]}
PAD = 150          # search margin around the default cell, px
SCALES = np.arange(0.70, 1.42, 0.02)


def drop_strays(img: np.ndarray) -> np.ndarray:
    """Small loose marks (motion lines, specks) beside the characters: thin or tiny blobs."""
    a = (img[..., 3] > 40).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(a, 8)
    out = img.copy()
    dropped = 0
    for i in range(1, n):
        area = st[i, cv2.CC_STAT_AREA]
        fill = area / max(1, st[i, cv2.CC_STAT_WIDTH] * st[i, cv2.CC_STAT_HEIGHT])
        if area < 150 or (area < 1500 and fill < 0.4):
            out[lab == i] = 0
            dropped += 1
    if dropped:
        print(f'    dropped {dropped} stray marks')
    return out


def prepare(path: Path) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    img = white_bg(img)
    img = clean_alpha(img, 150, 225)
    return drop_strays(img)


def crop(img: np.ndarray) -> np.ndarray:
    ys, xs = np.nonzero(img[..., 3] > 0)
    return img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def single(path: Path) -> np.ndarray:
    """A one-character image: keep the biggest blob and whatever touches its box (a flying crown stays)."""
    img = prepare(path)
    a = (img[..., 3] > 40).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(a, 8)
    j = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    keep = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 0.03 * st[j, cv2.CC_STAT_AREA] or i == j]
    img[~np.isin(lab, keep)] = 0
    return crop(img)


def resize_rgba(img: np.ndarray, k: float) -> np.ndarray:
    """Premultiplied resize (no dark fringe)."""
    f = img.astype(np.float32)
    a = f[..., 3:4] / 255
    pm = np.concatenate([f[..., :3] * a, f[..., 3:4]], axis=2)
    w, h = max(1, round(img.shape[1] * k)), max(1, round(img.shape[0] * k))
    r = cv2.resize(pm, (w, h), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    r[..., 3] = np.clip(r[..., 3], 0, 255)
    al = np.maximum(r[..., 3:4], 1e-3) / 255
    rgb = np.clip(r[..., :3] / al, 0, 255)
    out = np.concatenate([rgb, r[..., 3:4]], axis=2).astype(np.uint8)
    out[out[..., 3] < 6] = 0
    return out


def best_shift(ref: np.ndarray, tm: np.ndarray) -> tuple[float, int, int]:
    """IoU of the best placement of mask tm over the padded default mask ref, and that top-left."""
    if tm.shape[0] >= ref.shape[0] or tm.shape[1] >= ref.shape[1]:
        return 0.0, 0, 0
    inter = cv2.matchTemplate(ref, tm, cv2.TM_CCORR)
    _, mx, _, loc = cv2.minMaxLoc(inter)
    iou = mx / (ref.sum() + tm.sum() - mx)
    return float(iou), loc[0], loc[1]


def fit(theme: str, strip: str, sheet_img: np.ndarray | None, ref_dir: Path = FRAMES, dst: Path | None = None,
        reground: bool = True) -> dict:
    meta = json.loads((ref_dir / f'{strip}.json').read_text(encoding='utf-8'))
    dimg = cv2.imread(str(ref_dir / meta['img']), cv2.IMREAD_UNCHANGED)
    w, h, n = meta['w'], meta['h'], meta['frames']
    dfr = [dimg[:, i * w:(i + 1) * w] for i in range(n)]
    suffix, cell_ids = STRIPS[strip]
    fr = cells(sheet_img, 4, 2, drop_text=strip.startswith('maxixe')) if sheet_img is not None else []
    themed = []
    fixed = set()
    for i in range(n):
        over = SRC / f'{theme}_{strip}_f{i}.png'
        if over.exists():
            print(f'    frame {i}: {over.name}')
            t = single(over)
            # drawn at another size: bring it to the height of the sheet cell it replaces
            if fr:
                t = resize_rgba(t, crop(fr[cell_ids[i]]['img']).shape[0] / t.shape[0])
            themed.append(t)
            fixed.add(i)
        else:
            themed.append(crop(fr[cell_ids[i]]['img']))
    refs = [cv2.copyMakeBorder((d[..., 3] > 128).astype(np.float32), PAD, PAD, PAD, PAD, cv2.BORDER_CONSTANT, value=0) for d in dfr]
    # one scale for the strip (coarse at half size, then fine), a shift per frame
    half = [cv2.resize(r, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA) for r in refs]
    # the strip scale comes from the sheet: a replaced frame is scored with the sheet cell it replaces,
    # so adding a single-frame fix does not move the other frames
    sheet_fr = [crop(fr[cell_ids[i]]['img']) if i in fixed else t for i, t in enumerate(themed)]
    def score(s, rs, k):
        tot = 0.0
        for i, (t, r) in enumerate(zip(sheet_fr, rs)):
            m = cv2.resize((t[..., 3] > 128).astype(np.float32), None, fx=s * k, fy=s * k, interpolation=cv2.INTER_AREA)
            tot += best_shift(r, m)[0]
        return tot
    # the themed frames come from a ~1K sheet: start from the ratio of heights
    base = np.median([dfr[i][..., 3].any(axis=1).sum() / sheet_fr[i].shape[0] for i in range(n)])
    coarse = max((base * s for s in SCALES), key=lambda s: score(s, half, 0.5))
    s = max(np.arange(coarse - 0.03, coarse + 0.031, 0.005), key=lambda s: score(s, refs, 1.0))
    placed = []
    ious = []
    for i, (t, r) in enumerate(zip(themed, refs)):
        si = s
        if i in fixed:
            # a replaced frame gets its own fine scale around the strip's
            mk = lambda q: (cv2.resize(t[..., 3], None, fx=q, fy=q, interpolation=cv2.INTER_AREA) > 128).astype(np.float32)
            si = max(np.arange(s * 0.94, s * 1.061, s * 0.01), key=lambda q: best_shift(r, mk(q))[0])
        ts = resize_rgba(t, si)
        iou, x, y = best_shift(r, (ts[..., 3] > 128).astype(np.float32))
        placed.append((ts, x - PAD, y - PAD))
        ious.append(iou)
    # the cell grows to hold whatever sticks out of the default one
    x0 = min(0, *(x for _, x, _ in placed)) - 2
    y0 = min(0, *(y for _, _, y in placed)) - 2
    x1 = max(w, *(x + t.shape[1] for t, x, _ in placed)) + 2
    y1 = max(h, *(y + t.shape[0] for t, _, y in placed)) + 2
    cw, ch = x1 - x0, y1 - y0
    out = np.zeros((ch, cw * n, 4), np.uint8)
    for i, (t, x, y) in enumerate(placed):
        ox, oy = i * cw + x - x0, y - y0
        out[oy:oy + t.shape[0], ox:ox + t.shape[1]] = t
    # feet: lowest point of each frame vs the default's (px of the default cell)
    feet = []
    for i, (t, x, y) in enumerate(placed):
        dy = np.nonzero(dfr[i][..., 3] > 128)[0].max()
        ty = y + np.nonzero(t[..., 3] > 128)[0].max()
        feet.append(int(ty - dy))
    # the ground anchor follows the soles (the body keeps its fitted place, the feet touch the rim)
    drop = 0.0
    if reground:
        drop = float(np.median([f for i, f in enumerate(feet) if i not in AIR.get(strip, [])]))
        drop = drop if abs(drop) >= 2 else 0.0
    dst = dst or THEMES / theme
    dst.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dst / f'{strip}.png'), out)
    m = {'img': f'{strip}.png', 'frames': n, 'w': cw, 'h': ch,
         'ax': (meta['ax'] * w - x0) / cw, 'ay': (meta['ay'] * h + drop - y0) / ch,
         'source': f'{theme}_{suffix}.png', 'groundPerFrame': meta['groundPerFrame'], 'stand': meta['stand'],
         'fit': {'scale': round(float(s), 3), 'iou': [round(v, 2) for v in ious]}}
    if drop:
        m['fit']['ground'] = drop
    (dst / f'{strip}.json').write_text(json.dumps(m, indent=1), encoding='utf-8')
    print(f'  {strip}: scale {s:.3f}, iou {[round(v, 2) for v in ious]}, feet vs default {feet}, ground {drop:+.0f}px, cell {cw}x{ch}')
    return {'strip': strip, 'placed': placed, 'x0': x0, 'y0': y0, 'cw': cw, 'ch': ch, 'dfr': dfr, 'w': w, 'h': h, 'out': out}


def check_sheet(theme: str, rows: list[dict]) -> None:
    """Each themed frame on grey with the default frame's outline in magenta."""
    lines = []
    for r in rows:
        cw, ch = r['cw'], r['ch']
        row = np.full((ch, cw * len(r['dfr']), 3), 150, np.uint8)
        for i, d in enumerate(r['dfr']):
            cell = r['out'][:, i * cw:(i + 1) * cw].astype(np.float32)
            a = cell[..., 3:4] / 255
            bg = row[:, i * cw:(i + 1) * cw].astype(np.float32)
            row[:, i * cw:(i + 1) * cw] = (cell[..., :3] * a + bg * (1 - a)).astype(np.uint8)
            m = np.zeros((ch, cw), np.uint8)
            m[-r['y0']:-r['y0'] + r['h'], -r['x0']:-r['x0'] + r['w']] = (d[..., 3] > 128).astype(np.uint8)
            cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            sub = row[:, i * cw:(i + 1) * cw].copy()
            cv2.drawContours(sub, cs, -1, (255, 0, 255), 1)
            row[:, i * cw:(i + 1) * cw] = sub
        lines.append(row)
    W = max(l.shape[1] for l in lines)
    sheet = np.vstack([cv2.copyMakeBorder(l, 0, 4, 0, W - l.shape[1], cv2.BORDER_CONSTANT, value=(60, 60, 60)) for l in lines])
    CHECK.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(CHECK / f'{theme}.png'), sheet)


def body_stats(theme: str, ref_dir: Path = FRAMES, dst: Path | None = None) -> None:
    """Jiló's light green skin vs the default's (the rage filter keys on it)."""
    def stats(p):
        im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
        hsv = cv2.cvtColor(np.ascontiguousarray(im[..., :3]), cv2.COLOR_BGR2HSV_FULL).astype(float)
        hh, s, v = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2] / 255
        m = (im[..., 3] > 200) & (hh > 55) & (hh < 115) & (s > 0.12) & (s < 0.62) & (v > 0.55)
        return round(hh[m].mean(), 1), round(s[m].mean(), 3), round(v[m].mean(), 3), int(m.sum())
    print('  jilo skin (hue, sat, val, px): default', stats(ref_dir / 'jilo_actions.png'), 'theme', stats((dst or THEMES / theme) / 'jilo_actions.png'))


def run(theme: str, only: list[str] | None = None) -> None:
    print(theme)
    default = theme == 'default'
    names = ['jilo_actions', 'jilo_walk', 'jilo_roar', 'maxixe2_actions'] if default else ['hero_actions', 'jilo_actions', 'jilo_walk', 'jilo_roar']
    ref_dir, dst = (ORIG, FRAMES) if default else (FRAMES, THEMES / theme)
    sheets = {}
    rows = []
    for strip in names:
        if only and strip not in only:
            continue
        suffix = STRIPS[strip][0]
        p = SRC / f'{theme}_{suffix}.png'
        if suffix not in sheets:
            sheets[suffix] = prepare(p) if p.exists() else None
        if sheets[suffix] is None:
            print(f'  {strip}: no sheet {p.name}')
            continue
        rows.append(fit(theme, strip, sheets[suffix], ref_dir, dst))
    if rows:
        check_sheet(theme, rows)
        if any(r['strip'] == 'jilo_actions' for r in rows):
            body_stats(theme, ref_dir, dst)


if __name__ == '__main__':
    args = sys.argv[1:]
    only = None
    if '--only' in args:
        k = args.index('--only')
        only = args[k + 1].split(',')
        del args[k:k + 2]
    for t in args or [t for t in IDS if (SRC / f'{t}_hero.png').exists()]:
        run(t, only)
