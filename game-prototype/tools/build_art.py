r"""Build the prototype's art from the original QuiaboMocassim sprite sheets (read-only).

    ..\.venv\Scripts\python tools\build_art.py        (run from game-prototype/)

For every rigged pose it keeps the *body* from the original art and removes arms and legs:
a hand-placed polygon follows the body outline where the limbs attach, and a new black
outline is drawn only along those cuts. Limbs are then drawn as vector "rubber hose"
parts at runtime (src/rig.ts), so walk/run cycles can have any number of frames.

Also exports the untouched poses ("whole") used for the before/after page and for
one-off frames (falls, KO), plus public/art/rig.json with anchors and limb colors.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]                      # repo root
SRC = ROOT / "assets" / "sprites"           # original ChatGPT sheets, never written
OUT = HERE.parent / "public" / "art"

SHEETS = {
    "sheet_hero_1.png": (3, 2, ["hero_peace", "hero_victory", "hero_shocked", "hero_hit", "hero_sad", "hero_run"]),
    "sheet_hero_2.png": (3, 2, ["hero_shoot", "hero_think", "hero_point", "hero_skate", "hero_angry", "hero_jump"]),
    "sheet_mini_green.png": (3, 2, ["mini_back_a", "mini_back_b", "mini_cheer", "mini_front_a", "mini_front_b",
                                    "mini_fall"]),
    "sheet_maxixe.png": (3, 2, ["maxixe_walk_a", "maxixe_walk_b", "maxixe_rage", "maxixe_hit", "maxixe_ko",
                                "maxixe_laugh"]),
    "sheet_boss_jilo.png": (2, 2, ["boss_idle", "boss_roar", "boss_hurt", "boss_defeated"]),
}

# Rigged bodies, in the pose's cell pixels. `poly` keeps the body (generous where the art
# ends in transparency, tight where a limb crosses the outline). Anchors: where limbs attach.
RIGS = {
    "mini_front": dict(pose="mini_front_a", outline=7,
                       poly=[(0, 0), (240, 0), (240, 195), (196, 197), (191, 220), (187, 240), (183, 260), (179, 280),
                             (173, 300), (165, 315), (155, 327), (140, 333), (124, 333), (119, 322), (116, 311),
                             (100, 308), (88, 308), (81, 300), (76, 280), (71, 260), (67, 240), (62, 220), (56, 200),
                             (0, 195)],
                       shoulders=[(64, 232), (186, 232)], hips=[(106, 302), (146, 316)]),
    "mini_back": dict(pose="mini_back_a", outline=7,
                      poly=[(0, 0), (240, 0), (240, 185), (192, 188), (189, 200), (184, 220), (179, 240), (173, 260),
                            (165, 280), (157, 300), (145, 314), (125, 318), (112, 314), (110, 298), (95, 286),
                            (75, 286), (66, 278), (60, 260), (55, 240), (51, 220), (48, 200), (46, 188), (0, 185)],
                      shoulders=[(54, 230), (182, 232)], hips=[(95, 280), (140, 304)]),
    "maxixe": dict(pose="maxixe_walk_a", outline=7,
                   poly=[(0, 0), (284, 0), (284, 198), (232, 200), (226, 212), (222, 228), (222, 245),
                         (220, 262), (212, 280), (198, 296), (190, 290), (160, 292), (158, 312), (140, 318),
                         (118, 316), (115, 305), (90, 300), (84, 296), (72, 282), (62, 272), (58, 256), (66, 245),
                         (66, 228), (56, 212), (50, 200), (0, 198)],
                   shoulders=[(60, 232), (224, 228)], hips=[(102, 294), (175, 286)]),
    "hero_front": dict(pose="hero_peace", outline=7,
                       poly=[(0, 0), (227, 0), (227, 125), (186, 128), (186, 163), (166, 172), (160, 218), (162, 236),
                             (167, 262), (171, 300), (178, 330), (178, 376), (64, 376), (64, 366), (77, 362),
                             (77, 272), (46, 270), (38, 240), (30, 225), (0, 220)],
                       shoulders=[(60, 262), (161, 248)], hips=[(92, 368), (142, 368)]),
    "hero_side": dict(pose="hero_run", outline=7,
                      poly=[(0, 0), (319, 0), (319, 178), (262, 182), (252, 205), (244, 240), (246, 262), (238, 285),
                            (222, 320), (222, 340), (212, 348), (195, 352), (180, 360), (170, 372), (150, 372),
                            (130, 366), (115, 360), (104, 345), (100, 330), (106, 300), (108, 282), (112, 245),
                            (113, 197), (105, 185), (0, 168)],
                      shoulders=[(118, 208), (240, 262)], hips=[(118, 352), (186, 350)]),
    "boss_idle": dict(pose="boss_idle", outline=8,
                      poly=[(0, 0), (383, 0), (383, 440), (300, 440), (290, 425), (250, 420), (200, 422),
                            (150, 420), (110, 425), (100, 440), (0, 440)],
                      shoulders=[], hips=[(126, 414), (256, 414)]),
    "boss_roar": dict(pose="boss_roar", outline=8,
                      poly=[(0, 0), (407, 0), (407, 450), (300, 450), (285, 425), (250, 420), (200, 425),
                            (150, 420), (118, 428), (108, 450), (0, 450)],
                      shoulders=[], hips=[(128, 418), (258, 420)]),
}

# whole poses exported untouched (before/after page, one-off frames)
WHOLE = ["mini_front_a", "mini_front_b", "mini_back_a", "mini_back_b", "mini_cheer", "mini_fall",
         "maxixe_walk_a", "maxixe_walk_b", "maxixe_rage", "maxixe_hit", "maxixe_ko", "maxixe_laugh",
         "hero_peace", "hero_run", "hero_victory", "hero_hit", "hero_shocked", "hero_jump",
         "boss_idle", "boss_roar", "boss_hurt", "boss_defeated"]

# limb colors sampled from the art: (pose, box x0, y0, x1, y1)
SAMPLES = {
    "mini_skin": ("mini_front_a", 15, 222, 50, 262),
    "mini_shoe": ("mini_front_a", 148, 340, 172, 372),
    "maxixe_skin": ("maxixe_walk_a", 236, 222, 262, 262),
    "maxixe_shoe": ("maxixe_walk_a", 68, 335, 108, 362),
    "hero_skin": ("hero_peace", 168, 205, 190, 238),
    "hero_sock": ("hero_peace", 132, 420, 150, 440),
    "hero_stripe": ("hero_peace", 132, 404, 150, 412),
    "hero_shoe": ("hero_peace", 95, 452, 140, 472),
    "boss_skin": ("boss_idle", 112, 432, 140, 458),
}
OUTLINE_RGB = (22, 20, 18)


def cut_sheet(path: Path, cols: int, rows: int) -> list[np.ndarray]:
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    h, w = im.shape[:2]
    n, _, st, ce = cv2.connectedComponentsWithStats((im[..., 3] > 20).astype(np.uint8), 8)
    cells: dict[tuple[int, int], list[int]] = {}
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < 30:
            continue
        cells.setdefault((int(ce[i][1] // (h / rows)), int(ce[i][0] // (w / cols))), []).append(i)
    out = []
    for r in range(rows):
        for c in range(cols):
            ids = cells[(r, c)]
            x0 = min(st[i, 0] for i in ids)
            y0 = min(st[i, 1] for i in ids)
            x1 = max(st[i, 0] + st[i, 2] for i in ids)
            y1 = max(st[i, 1] + st[i, 3] for i in ids)
            p = 4
            crop = im[max(0, y0 - p):y1 + p, max(0, x0 - p):x1 + p].copy()
            crop[crop[..., 3] < 8] = 0
            out.append(crop)
    return out


def poly_mask(shape, poly, ss: int = 4) -> np.ndarray:
    """Antialiased polygon coverage in [0, 1]."""
    h, w = shape
    big = np.zeros((h * ss, w * ss), np.uint8)
    pts = (np.array(poly, np.float32) * ss).astype(np.int32)
    cv2.fillPoly(big, [pts], 255, lineType=cv2.LINE_8)
    return cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def body_cut(img: np.ndarray, poly, outline: int) -> np.ndarray:
    a = img[..., 3].astype(np.float32) / 255
    m = poly_mask(a.shape, poly)
    body_a = a * m
    hard = body_a > 0.5
    # the cut only needs a new outline where it crosses colored fill: where it runs along the
    # original black line, that line is already the outline
    edge = hard & ~cv2.erode(hard.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    lum = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2GRAY)
    needs = (edge & (lum > 70)).astype(np.uint8)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * outline + 1, 2 * outline + 1))
    ring = cv2.dilate(needs, k).astype(bool) & ~hard & (a > 0.5)
    ring_a = np.clip(cv2.GaussianBlur(ring.astype(np.float32), (0, 0), 0.6) * 1.4, 0, 1) * a
    ring_a = np.maximum(ring_a, 0) * (1 - body_a)
    out_a = body_a + ring_a
    rgb = img[..., :3].astype(np.float32)
    line = np.array(OUTLINE_RGB[::-1], np.float32)
    out_rgb = (rgb * body_a[..., None] + line * ring_a[..., None]) / np.maximum(out_a[..., None], 1e-6)
    out = np.dstack([np.clip(out_rgb, 0, 255), np.clip(out_a * 255, 0, 255)]).astype(np.uint8)
    out[out[..., 3] < 4] = 0
    return out


def trim(img: np.ndarray, pad: int = 2) -> tuple[np.ndarray, int, int]:
    ys, xs = np.nonzero(img[..., 3] > 3)
    x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
    x1, y1 = min(img.shape[1], xs.max() + pad + 1), min(img.shape[0], ys.max() + pad + 1)
    return img[y0:y1, x0:x1], int(x0), int(y0)


def sample(cells: dict, pose: str, x0: int, y0: int, x1: int, y1: int) -> str:
    px = cells[pose][y0:y1, x0:x1].reshape(-1, 4)
    px = px[(px[:, 3] > 200) & (px[:, :3].astype(int).sum(1) > 150)]     # skip outline pixels
    b, g, r = np.median(px[:, :3], axis=0)
    return "#%02x%02x%02x" % (int(r), int(g), int(b))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cells: dict[str, np.ndarray] = {}
    for sheet, (cols, rows, names) in SHEETS.items():
        for name, img in zip(names, cut_sheet(SRC / sheet, cols, rows)):
            cells[name] = img
    meta: dict = {"rigs": {}, "whole": {}, "colors": {}, "outline": "#%02x%02x%02x" % OUTLINE_RGB}
    for name, spec in RIGS.items():
        img = cells[spec["pose"]]
        body, ox, oy = trim(body_cut(img, spec["poly"], spec["outline"]))
        cv2.imwrite(str(OUT / f"{name}.png"), body)
        shift = lambda pts: [[round(x - ox, 1), round(y - oy, 1)] for x, y in pts]  # noqa: E731
        meta["rigs"][name] = {"img": f"{name}.png", "w": body.shape[1], "h": body.shape[0],
                              "cellH": img.shape[0], "outline": spec["outline"],
                              "shoulders": shift(spec["shoulders"]), "hips": shift(spec["hips"])}
    for name in WHOLE:
        img = cells[name]
        cv2.imwrite(str(OUT / f"whole_{name}.png"), img)
        meta["whole"][name] = {"img": f"whole_{name}.png", "w": img.shape[1], "h": img.shape[0]}
    for key, (pose, *box) in SAMPLES.items():
        meta["colors"][key] = sample(cells, pose, *box)
    (OUT / "rig.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(json.dumps(meta["colors"]))
    for n, r in meta["rigs"].items():
        print(n, r["w"], r["h"], r["shoulders"], r["hips"])


if __name__ == "__main__":
    main()
