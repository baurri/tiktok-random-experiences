r"""Cut a hand-drawn animation sheet (ChatGPT, 4x2 grid) into aligned frames.

    ..\.venv\Scripts\python tools\cut_frames.py SHEET NAME [--cols 4 --rows 2 --height 300]

- cleans the background: soft halos/glows (semi-transparent color around the character)
  are removed by re-mapping alpha, so only the inked character remains;
- every frame keeps its place relative to the ground: the ground line is the lowest foot
  of the frames that touch the floor (the median per row), so the up-and-down of the run
  survives;
- horizontally the frames are aligned on the head (cap + face), which is rigid, so the
  body doesn't drift while the legs move;
- writes public/frames/NAME.png (one row of equal cells) + NAME.json (cell size, anchor).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "public" / "frames"


def clean_alpha(img: np.ndarray, lo: int, hi: int) -> np.ndarray:
    a = img[..., 3].astype(np.float32)
    t = np.clip((a - lo) / max(1, hi - lo), 0, 1)
    t = t * t * (3 - 2 * t)
    out = img.copy()
    out[..., 3] = (t * 255).astype(np.uint8)
    out[out[..., 3] < 6] = 0
    return out


def ink_only(img: np.ndarray) -> np.ndarray:
    """Keep only what is inside the character's black outline (drops colored glows)."""
    a = img[..., 3]
    # the ink is near-black and neutral; glows are dark but colored (max channel well above it)
    dark = ((img[..., :3].max(axis=2) < 48) & (a > 180)).astype(np.uint8)
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8), iterations=2)
    h, w = dark.shape
    flood = (1 - dark).astype(np.uint8)
    mask = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(flood, mask, (0, 0), 2)
    inside = (flood != 2).astype(np.float32)
    inside = cv2.GaussianBlur(inside, (0, 0), 0.7)
    out = img.copy()
    out[..., 3] = (a.astype(np.float32) * inside).astype(np.uint8)
    out[out[..., 3] < 6] = 0
    return out


def white_bg(img: np.ndarray) -> np.ndarray:
    """Make a flat white/light background transparent (sheets generated without alpha).
    Only near-white pixels connected to the border go: white shirts and socks are enclosed
    by the black outline, so they stay."""
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGRA)
    elif img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    rgb = img[..., :3].astype(np.int16)
    light = ((rgb.min(axis=2) > 225) & ((rgb.max(axis=2) - rgb.min(axis=2)) < 28)).astype(np.uint8)
    h, w = light.shape
    flood = light.copy()
    mask = np.zeros((h + 2, w + 2), np.uint8)
    for x, y in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
        if flood[y, x] == 1:
            cv2.floodFill(flood, mask, (x, y), 2)
    bg = (flood == 2).astype(np.float32)
    bg = cv2.dilate(bg, np.ones((2, 2), np.uint8))          # eat the anti-aliased white fringe
    alpha = (1 - cv2.GaussianBlur(bg, (0, 0), 0.7)) * 255
    out = img.copy()
    out[..., 3] = np.minimum(out[..., 3], alpha).astype(np.uint8)
    out[out[..., 3] < 6] = 0
    return out


def cells(img: np.ndarray, cols: int, rows: int, drop_text: bool = False):
    h, w = img.shape[:2]
    a = img[..., 3] > 40
    n, lab, st, ce = cv2.connectedComponentsWithStats(a.astype(np.uint8), 8)
    groups: dict[tuple[int, int], list[int]] = {}
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < 60:
            continue
        groups.setdefault((int(ce[i][1] // (h / rows)), int(ce[i][0] // (w / cols))), []).append(i)
    out = []
    for r in range(rows):
        for c in range(cols):
            ids = groups.get((r, c), [])
            if drop_text and ids:
                # captions the model wrote under a pose: separate blobs entirely below the character
                main = max(ids, key=lambda i: st[i, cv2.CC_STAT_AREA])
                bottom = st[main, cv2.CC_STAT_TOP] + st[main, cv2.CC_STAT_HEIGHT]
                ids = [i for i in ids if i == main or st[i, cv2.CC_STAT_TOP] < bottom - 4]
            mask = np.isin(lab, ids)
            frame = img.copy()
            frame[~mask] = 0
            ys, xs = np.nonzero(mask)
            out.append(dict(r=r, c=c, img=frame, x0=xs.min(), x1=xs.max(), y0=ys.min(), y1=ys.max()))
    return out


def head_x(f: dict) -> float:
    """x centroid of the top 30% of the character (cap + face)."""
    a = f["img"][..., 3] > 128
    top = f["y0"] + (f["y1"] - f["y0"]) * 0.3
    ys, xs = np.nonzero(a[f["y0"]:int(top) + 1])
    return float(xs.mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet")
    ap.add_argument("name")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--rows", type=int, default=2)
    ap.add_argument("--height", type=int, default=320, help="output cell height in px")
    ap.add_argument("--alpha", default="150,225", help="alpha remap lo,hi (removes glows)")
    ap.add_argument("--air", default="", help="1-based frames where both feet are off the ground")
    ap.add_argument("--ink", action="store_true", help="cut along the black outline (for glowing sheets)")
    ap.add_argument("--white", action="store_true", help="remove a flat white background first")
    ap.add_argument("--drop-text", action="store_true", help="drop captions written under the poses")
    ap.add_argument("--frames", default="", help="keep only these 1-based frames, e.g. 1-4 or 5,6,7,8")
    ap.add_argument("--align", choices=["head", "cell"], default="head",
                    help="head: lock the head in place (cycles); cell: keep the drawing where it is in its cell (one-off poses)")
    ap.add_argument("--out", default="", help="output folder (default public/frames), e.g. public/themes/natal")
    a = ap.parse_args()
    out_dir = Path(a.out) if a.out else OUT
    lo, hi = map(int, a.alpha.split(","))
    img = cv2.imread(a.sheet, cv2.IMREAD_UNCHANGED)
    if a.white or img.ndim == 2 or img.shape[2] == 3:
        img = white_bg(img)
    img = ink_only(img) if a.ink else clean_alpha(img, lo, hi)
    fr = cells(img, a.cols, a.rows, a.drop_text)
    air = {int(x) - 1 for x in a.air.split(",") if x.strip()}
    # ground per row: median of the lowest point of frames touching the floor
    ground = {}
    for r in range(a.rows):
        ys = [f["y1"] for i, f in enumerate(fr) if f["r"] == r and i not in air]
        ground[r] = float(np.median(ys))
    if a.frames:
        keep = []
        for part in a.frames.split(","):
            lo_, _, hi_ = part.partition("-")
            keep += list(range(int(lo_) - 1, int(hi_ or lo_)))
        air = {keep.index(i) for i in air if i in keep}
        fr = [fr[i] for i in keep]
    cell_w = img.shape[1] / a.cols
    hx = [head_x(f) if a.align == "head" else (f["c"] + 0.5) * cell_w for f in fr]
    # common box around (head x, ground)
    left = max(hx[i] - f["x0"] for i, f in enumerate(fr))
    right = max(f["x1"] - hx[i] for i, f in enumerate(fr))
    up = max(ground[f["r"]] - f["y0"] for f in fr)
    down = max(max(0.0, f["y1"] - ground[f["r"]]) for f in fr)
    pad = 6
    cw = int(np.ceil(left + right)) + 2 * pad
    ch = int(np.ceil(up + down)) + 2 * pad
    k = a.height / ch
    ow, oh = int(round(cw * k)), a.height
    strip = np.zeros((oh, ow * len(fr), 4), np.uint8)
    for i, f in enumerate(fr):
        ox = hx[i] - left - pad
        oy = ground[f["r"]] - up - pad
        m = np.float32([[1, 0, -ox], [0, 1, -oy]])
        cell = cv2.warpAffine(f["img"], m, (cw, ch), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
        cell = cv2.resize(cell, (ow, oh), interpolation=cv2.INTER_AREA)
        strip[:, i * ow:(i + 1) * ow] = cell
    # ground speed: how far the planted foot slides back between consecutive ground frames
    foot = []
    for i in range(len(fr)):
        cell = strip[:, i * ow:(i + 1) * ow, 3] > 128
        ys, xs = np.nonzero(cell)
        foot.append(float(xs[ys >= ys.max() - 4].mean()) if len(ys) else 0.0)
    steps = [foot[i] - foot[i + 1] for i in range(len(fr) - 1)
             if i not in air and i + 1 not in air and fr[i]["r"] == fr[i + 1]["r"]]
    steps = [d for d in steps if d > 0]
    out_dir.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_dir / f"{a.name}.png"), strip)
    meta = {"img": f"{a.name}.png", "frames": len(fr), "w": ow, "h": oh,
            "ax": (left + pad) / cw, "ay": (up + pad) / ch, "source": Path(a.sheet).name,
            "groundPerFrame": round(float(np.median(steps)), 1) if steps else 0.0,
            # standing height of the character in output px: lets the game give every strip the
            # same on-screen size even when the sheets were drawn at different scales
            "stand": round(float(np.percentile([f["y1"] - f["y0"] for i, f in enumerate(fr) if i not in air], 75)) * k, 1)}
    (out_dir / f"{a.name}.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    sizes = [(f["x1"] - f["x0"], f["y1"] - f["y0"]) for f in fr]
    print(json.dumps(meta))
    print("frame sizes (w,h):", sizes)
    print("ground per row:", ground, "head x:", [round(v) for v in hx])


if __name__ == "__main__":
    main()
