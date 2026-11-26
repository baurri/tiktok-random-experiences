"""Cut the ChatGPT sprite sheets (assets/sprites/, see docs/sprites_chatgpt.md) into the
engine's sprite library (engine/assets/): one trimmed PNG per pose, transparent pixels
cleaned (no hidden colour bleeding into scaled edges), downscaled to what a 1080x1920
video can use; backgrounds cropped to 9:16.

Run again whenever a sheet is replaced:  .venv/Scripts/python scripts/build_sprites.py
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets" / "sprites"
OUT = ROOT / "engine" / "assets"

# sheet -> (columns, rows, max side in px, names in reading order)
SHEETS = {
    "sheet_hero_1.png": (3, 2, 520, ["hero_peace", "hero_victory", "hero_shocked", "hero_hit", "hero_sad", "hero_run"]),
    "sheet_hero_2.png": (3, 2, 520, ["hero_shoot", "hero_think", "hero_point", "hero_skate", "hero_angry", "hero_jump"]),
    "sheet_slice_green.png": (3, 2, 300, ["slice_neutral", "slice_happy", "slice_scared", "slice_angry", "slice_ko",
                                          "slice_confident"]),
    "sheet_mini_green.png": (3, 2, 260, ["mini_back_a", "mini_back_b", "mini_cheer", "mini_front_a", "mini_front_b",
                                         "mini_fall"]),
    "sheet_maxixe.png": (3, 2, 300, ["maxixe_walk_a", "maxixe_walk_b", "maxixe_rage", "maxixe_hit", "maxixe_ko",
                                     "maxixe_laugh"]),
    "sheet_boss_jilo.png": (2, 2, 560, ["boss_idle", "boss_roar", "boss_hurt", "boss_defeated"]),
    "sheet_props.png": (4, 2, 300, ["prop_crate", "prop_coin", "prop_crown", "prop_impact", "prop_puff", "prop_dizzy",
                                    "prop_trophy", "prop_heart"]),
}
BACKGROUNDS = {"fundo-1-roxo.png": "bg_roxo", "fundo-2-azul-noite.png": "bg_noite", "fundo-3-verde-escuro.png": "bg_verde",
               "fundo-4-vinho.png": "bg_vinho", "fundo-5-grafite.png": "bg_grafite"}


def cut(path: Path, cols: int, rows: int):
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    h, w = im.shape[:2]
    alpha = im[..., 3]
    n, _, stats, cent = cv2.connectedComponentsWithStats((alpha > 20).astype(np.uint8), 8)
    cells: dict[tuple[int, int], list[int]] = {}
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < 30:                 # specks
            continue
        cx, cy = cent[i]
        cells.setdefault((int(cy // (h / rows)), int(cx // (w / cols))), []).append(i)
    out = []
    for r in range(rows):
        for c in range(cols):
            ids = cells.get((r, c))
            if not ids:
                raise SystemExit(f"{path.name}: nothing in cell {r},{c}")
            x0 = min(stats[i, 0] for i in ids)
            y0 = min(stats[i, 1] for i in ids)
            x1 = max(stats[i, 0] + stats[i, 2] for i in ids)
            y1 = max(stats[i, 1] + stats[i, 3] for i in ids)
            pad = 4
            crop = im[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad].copy()
            crop[crop[..., 3] < 8] = 0                       # clean hidden colour under transparent pixels
            out.append(crop)
    return out


def main() -> None:
    (OUT / "sprites").mkdir(parents=True, exist_ok=True)
    (OUT / "bg").mkdir(parents=True, exist_ok=True)
    total = 0
    for sheet, (cols, rows, side, names) in SHEETS.items():
        for name, crop in zip(names, cut(SRC / sheet, cols, rows)):
            s = min(1.0, side / max(crop.shape[:2]))
            if s < 1:
                # resize premultiplied, so edges don't pick up dark fringes
                a = crop[..., 3:4].astype(np.float32) / 255
                pm = np.concatenate([crop[..., :3] * a, a * 255], -1)
                pm = cv2.resize(pm, (round(crop.shape[1] * s), round(crop.shape[0] * s)), interpolation=cv2.INTER_AREA)
                a2 = np.clip(pm[..., 3:4] / 255, 1e-6, 1)
                crop = np.concatenate([np.clip(pm[..., :3] / a2, 0, 255), pm[..., 3:4]], -1).astype(np.uint8)
                crop[crop[..., 3] < 8] = 0
            dst = OUT / "sprites" / f"{name}.png"
            cv2.imwrite(str(dst), crop, [cv2.IMWRITE_PNG_COMPRESSION, 9])
            total += dst.stat().st_size
    for src, name in BACKGROUNDS.items():
        im = cv2.imread(str(SRC / src))
        h, w = im.shape[:2]
        s = 1920 / h
        im = cv2.resize(im, (round(w * s), 1920), interpolation=cv2.INTER_CUBIC)
        x0 = (im.shape[1] - 1080) // 2
        dst = OUT / "bg" / f"{name}.jpg"
        cv2.imwrite(str(dst), im[:, x0:x0 + 1080], [cv2.IMWRITE_JPEG_QUALITY, 88])
        total += dst.stat().st_size
    print(f"sprite library: {total / 1e6:.1f} MB in {OUT}")


if __name__ == "__main__":
    main()
