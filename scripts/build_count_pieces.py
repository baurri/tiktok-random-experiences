"""Build the extra pieces of the counting series (engine/assets/okra_tokens/token_*.png) from the
game's new art (Dec 2 2026), so episodes can count maxixes, jilós, moccasins, flowers or the
Quiabo in sunglasses instead of only the okra tokens (the creator: "seria divertido contar
mocassins, contar jilós, contar maxixes").

- token_maxixe.png        the Maxixe (pale, soft bumps, long stalk) on its dark-red token
- token_jilo.png          Rei Jiló (the calyx is his crown) on a royal-blue token with a gold rim
- token_moc_0..5.png      a brown moccasin on the six token colours
- token_life_0..5.png     the okra life cycle: seed, sprout, seedling, flower, baby pod, pod
- token_mini.png, token_mocassim.png   the Quiabo inside his bubble (with and without the cap)

Same size and centring as the okra tokens (256 px, the disc centred). The engine only reads
engine/assets/okra_tokens/ (never the game folders). Run again when the art changes:
    .venv/Scripts/python scripts/build_count_pieces.py
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MERGE = ROOT / "game-prototype" / "public" / "merge"
CUTS = ROOT / "game-design-lab" / "art-review" / "6-personagens-v2" / "recortes"
OUT = ROOT / "engine" / "assets" / "okra_tokens"
SIDE = 256
R_DISC = 121                    # disc radius of every token (px at SIDE), like the game pieces


def _read(path: Path) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None or img.shape[2] != 4:
        raise SystemExit(f"missing or not RGBA: {path}")
    return img


def _premul_resize(img: np.ndarray, w: int, h: int) -> np.ndarray:
    """RGBA resize with premultiplied alpha: edges never pick up the colour of hidden pixels."""
    a = img[..., 3:4].astype(np.float32) / 255
    pm = np.concatenate([img[..., :3].astype(np.float32) * a, a * 255], -1)
    pm = cv2.resize(pm, (w, h), interpolation=cv2.INTER_AREA)
    a2 = np.clip(pm[..., 3:4] / 255, 1e-6, 1)
    out = np.concatenate([np.clip(pm[..., :3] / a2, 0, 255), pm[..., 3:4]], -1).round().astype(np.uint8)
    out[out[..., 3] < 4] = 0
    return out


def _over(dst: np.ndarray, src: np.ndarray, x: int, y: int) -> None:
    """Alpha-composite src onto dst (both BGRA uint8) with its top-left at (x, y)."""
    h, w = src.shape[:2]
    d = dst[y:y + h, x:x + w].astype(np.float32)
    s = src.astype(np.float32)
    sa = s[..., 3:4] / 255
    da = d[..., 3:4] / 255
    oa = sa + da * (1 - sa)
    rgb = (s[..., :3] * sa + d[..., :3] * da * (1 - sa)) / np.clip(oa, 1e-6, 1)
    dst[y:y + h, x:x + w] = np.concatenate([rgb, oa * 255], -1).round().astype(np.uint8)


def _centred_disc(img: np.ndarray) -> np.ndarray:
    """A round piece re-centred and scaled so its disc has radius R_DISC on a SIDE canvas."""
    a = img[..., 3] > 128
    ys, xs = np.nonzero(a)
    cx, cy = xs.mean(), ys.mean()
    r = np.sqrt(a.sum() / np.pi)
    s = R_DISC / r
    small = _premul_resize(img, max(1, round(img.shape[1] * s)), max(1, round(img.shape[0] * s)))
    out = np.zeros((SIDE, SIDE, 4), np.uint8)
    x0, y0 = round(SIDE / 2 - cx * s), round(SIDE / 2 - cy * s)
    # clip to the canvas (a stalk or a crown may stick out of the disc a little)
    sx0, sy0 = max(0, -x0), max(0, -y0)
    sx1, sy1 = min(small.shape[1], SIDE - x0), min(small.shape[0], SIDE - y0)
    _over(out, small[sy0:sy1, sx0:sx1], x0 + sx0, y0 + sy0)
    return out


def _jilo_token() -> np.ndarray:
    """Rei Jiló on a royal-blue disc with a gold rim and the game's dark outline."""
    ss = 2
    side, r = SIDE * ss, R_DISC * ss
    disc = np.zeros((side, side, 4), np.uint8)
    c = (side // 2, side // 2)
    cv2.circle(disc, c, r, (38, 22, 27, 255), -1, cv2.LINE_AA)                 # outline (BGR)
    cv2.circle(disc, c, r - 9 * ss, (40, 170, 230, 255), -1, cv2.LINE_AA)      # gold rim
    cv2.circle(disc, c, r - 17 * ss, (150, 60, 40, 255), -1, cv2.LINE_AA)      # royal blue
    yy, xx = np.mgrid[:side, :side]
    shade = np.clip(((yy - c[1]) / r) * 0.22, -0.2, 0.22)                      # light from the top
    inner = (xx - c[0]) ** 2 + (yy - c[1]) ** 2 < (r - 17 * ss) ** 2
    rgb = disc[..., :3].astype(np.float32)
    rgb[inner] *= (1 - shade[inner])[:, None]
    disc[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    king = _read(CUTS / "rei-jilo-B.png")
    ys, xs = np.nonzero(king[..., 3] > 16)
    king = king[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h_target = int(r * 1.62)                                                   # crown near the rim
    w_target = int(king.shape[1] * h_target / king.shape[0])
    king = _premul_resize(king, w_target, h_target)
    _over(disc, king, c[0] - w_target // 2, c[1] - int(h_target * 0.52))
    # keep everything inside the disc
    mask = np.zeros((side, side), np.uint8)
    cv2.circle(mask, c, r, 255, -1, cv2.LINE_AA)
    disc[..., 3] = (disc[..., 3].astype(np.float32) * mask / 255).astype(np.uint8)
    return _premul_resize(disc, SIDE, SIDE)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    made = {}
    made["token_maxixe"] = _centred_disc(_read(MERGE / "piece_09.png"))
    made["token_jilo"] = _jilo_token()
    for i in range(6):
        made[f"token_moc_{i}"] = _centred_disc(_read(CUTS / f"ficha-mocassim-{i}.png"))
        made[f"token_life_{i}"] = _centred_disc(_read(MERGE / f"piece_{i:02d}.png"))
    made["token_mini"] = _centred_disc(_read(MERGE / "piece_06.png"))
    made["token_mocassim"] = _centred_disc(_read(MERGE / "piece_07.png"))
    for name, img in made.items():
        cv2.imwrite(str(OUT / f"{name}.png"), img)
    print(f"{len(made)} pieces written to {OUT}")


if __name__ == "__main__":
    main()
