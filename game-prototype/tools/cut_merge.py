r"""Cut the Panela art: the 10 merge pieces (round, one per blob) and the pot.

    ..\.venv\Scripts\python tools\cut_merge.py

Pieces are found as the 10 largest blobs (the generated sheet does not follow a strict grid)
and ordered by evolution: reading order of the sheet, with the duplicated first slice the
model drew in the middle row dropped. Output: public/merge/piece_NN.png + pot.png + merge.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cut_frames import white_bg  # noqa: E402

SRC = HERE.parent / "art-src"
OUT = HERE.parent / "public" / "merge"
NAMES = ["Fatia Verde", "Fatia Amarela", "Fatia Laranja", "Fatia Rosa", "Fatia Roxa", "Fatia Turquesa",
         "Mini Quiabo", "Quiabo Mocassim", "Quiabo Lendário", "Maxixe Invasor"]


def blobs(img: np.ndarray, n: int):
    a = (img[..., 3] > 40).astype(np.uint8)
    cnt, lab, st, ce = cv2.connectedComponentsWithStats(a, 8)
    ids = sorted(range(1, cnt), key=lambda i: -st[i, cv2.CC_STAT_AREA])[:n]
    return lab, st, ce, ids


def crop(img, lab, st, i, pad=6):
    x, y, w, h = st[i, 0], st[i, 1], st[i, 2], st[i, 3]
    c = img[max(0, y - pad):y + h + pad, max(0, x - pad):x + w + pad].copy()
    m = lab[max(0, y - pad):y + h + pad, max(0, x - pad):x + w + pad]
    # keep the main blob plus small attached bits (crown) inside its box
    c[(m != i) & (m != 0) & (cv2.dilate((m == i).astype(np.uint8), np.ones((25, 25), np.uint8)) == 0)] = 0
    return c


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    img = white_bg(cv2.imread(str(SRC / "merge_pieces.png"), cv2.IMREAD_UNCHANGED))
    lab, st, ce, ids = blobs(img, 11)
    h = img.shape[0]
    # reading order: rows by centroid band, then x
    ids.sort(key=lambda i: (int(ce[i][1] // (h / 3)), ce[i][0]))
    # the model drew 11 pieces: the extra green slice sits at the end of the middle row
    mid = [i for i in ids if int(ce[i][1] // (h / 3)) == 1]
    if len(ids) == 11 and len(mid) == 2:
        ids.remove(max(mid, key=lambda i: ce[i][0]))
    ids = ids[:10]
    meta = {"pieces": []}
    for k, i in enumerate(ids):
        c = crop(img, lab, st, i)
        side = max(c.shape[:2])
        sq = np.zeros((side, side, 4), np.uint8)
        y0, x0 = (side - c.shape[0]) // 2, (side - c.shape[1]) // 2
        sq[y0:y0 + c.shape[0], x0:x0 + c.shape[1]] = c
        sq = cv2.resize(sq, (256, 256), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(OUT / f"piece_{k:02d}.png"), sq)
        meta["pieces"].append({"img": f"piece_{k:02d}.png", "name": NAMES[k]})
    pot = white_bg(cv2.imread(str(SRC / "merge_pot.png"), cv2.IMREAD_UNCHANGED))
    ys, xs = np.nonzero(pot[..., 3] > 10)
    pot = pot[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    cv2.imwrite(str(OUT / "pot.png"), pot)
    meta["pot"] = {"img": "pot.png", "w": int(pot.shape[1]), "h": int(pot.shape[0])}
    (OUT / "merge.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
