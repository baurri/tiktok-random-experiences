r"""Trim the stray light rim outside the bubble outline of the special pieces.

    ..\.venv\Scripts\python tools\fix_bubble_rim.py

The bubble template of the specials (public/merge/piece_06-07.png and every theme's p6/p7.png) has a thin
white line outside its black outline on the top-left quarter (r 121-123 px of 256, where the outline
itself ends at ~120.5 px everywhere). Over a dark background it reads as a second, offset border
(user report, Dec 3 2026). This keeps everything inside the outline untouched: light pixels in the last
1.5 px are painted the outline's dark color and the alpha is cut, anti-aliased, at R px. Running it twice
changes nothing.
"""
from __future__ import annotations

import glob
from pathlib import Path

import cv2
import numpy as np

PROTO = Path(__file__).resolve().parent.parent
R = 121.6          # outer edge of the disc after the trim (px, 256 px image)
DARK = (27, 13, 20)  # the outline's color (BGR), sampled from the ring


def fix(path: Path) -> int:
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    h, w = im.shape[:2]
    yy, xx = np.mgrid[:h, :w]
    r = np.hypot(xx - (w - 1) / 2, yy - (h - 1) / 2) * (256 / w)
    g = cv2.cvtColor(im[..., :3], cv2.COLOR_BGR2GRAY)
    light = (r > R - 1.6) & (g > 60) & (im[..., 3] > 0)
    im[light, :3] = DARK
    keep = np.clip(R - r, 0, 1)
    im[..., 3] = (im[..., 3] * keep).astype(np.uint8)
    cv2.imwrite(str(path), im)
    return int(light.sum())


def main() -> None:
    files = [PROTO / 'public' / 'merge' / f'piece_0{i}.png' for i in (6, 7)]
    files += [Path(p) for p in sorted(glob.glob(str(PROTO / 'public' / 'themes' / '*' / 'p[67].png')))]
    for f in files:
        print(f'{f.relative_to(PROTO)}: {fix(f)} rim px repainted')


if __name__ == '__main__':
    main()
