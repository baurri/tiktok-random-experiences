"""Build the okra tokens of the counting series (engine/assets/okra_tokens/) from the game's
round pieces: a green okra pod on a round colored token, the art the creator chose for the
game in Dec 2026 ("opção A", game-design-lab/art-review/1-pecas-redondas).

- token_00..05.png: the six pieces (green, yellow, orange, pink, purple, turquoise), copied
  from the 512 px cut-outs and downscaled for video (a token is at most ~130 px on screen);
- token_gold.png: the golden token of the "count only the GOLDEN ones" episodes. It must never
  pass for the yellow piece, so it is a different object: a metallic coin (deep amber to
  bright highlights, nothing flat) with a raised ring around the face and a baked sparkle,
  the starry-eyed pod of the turquoise piece on top.

The engine only reads engine/assets/okra_tokens/ (never the game folders).
Run again when the art changes:  .venv/Scripts/python scripts/build_okra_tokens.py [--src DIR]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "game-design-lab" / "art-review" / "1-pecas-redondas" / "recortes-opcao-A"
OUT = ROOT / "engine" / "assets" / "okra_tokens"
SIDE = 256                       # output size (px)
POD_FROM = 5                     # the gold token borrows the pod of the turquoise piece (starry eyes)
SS = 2                           # the gold disc is drawn at 2x the source size, then downscaled

# lightness 0..1 -> metallic gold (RGB): deep amber shadows up to near-white highlights
RAMP = np.array([[0.00, 0.36, 0.20, 0.03], [0.30, 0.66, 0.40, 0.05], [0.55, 0.93, 0.68, 0.12],
                 [0.78, 1.00, 0.86, 0.36], [0.92, 1.00, 0.95, 0.66], [1.00, 1.00, 1.00, 0.92]])


def _premul_resize(img: np.ndarray, side: int) -> np.ndarray:
    """RGBA resize with premultiplied alpha: edges never pick up the colour of hidden pixels."""
    a = img[..., 3:4].astype(np.float32) / 255
    pm = np.concatenate([img[..., :3].astype(np.float32) * a, a * 255], -1)
    pm = cv2.resize(pm, (side, side), interpolation=cv2.INTER_AREA)
    a2 = np.clip(pm[..., 3:4] / 255, 1e-6, 1)
    out = np.concatenate([np.clip(pm[..., :3] / a2, 0, 255), pm[..., 3:4]], -1).round().astype(np.uint8)
    out[out[..., 3] < 4] = 0
    return out


def _disc(img: np.ndarray) -> tuple[float, float, float]:
    """Centre and outer radius of the token disc (from its alpha)."""
    a = img[..., 3] > 128
    ys, xs = np.nonzero(a)
    return float(xs.mean()), float(ys.mean()), float(np.sqrt(a.sum() / np.pi))


def _gold(lightness: np.ndarray) -> np.ndarray:
    """Lightness map -> BGR float 0..1 through the metallic ramp."""
    L = np.clip(lightness, 0, 1)
    rgb = np.stack([np.interp(L, RAMP[:, 0], RAMP[:, c]) for c in (1, 2, 3)], -1)
    return rgb[..., ::-1]


def _pod_layer(img: np.ndarray, cx: float, cy: float, R: float) -> np.ndarray:
    """The pod (body, cap, face, outline) of a piece as its own RGBA layer: every pixel inside
    the disc that is not the disc colour, as one solid silhouette."""
    hsv = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2HSV)
    h, w = img.shape[:2]
    yy, xx = np.mgrid[:h, :w]
    inside = np.hypot(xx - cx, yy - cy) < R * 0.925
    disc_hue = np.median(hsv[..., 0][inside & (hsv[..., 1] > 120) & (np.hypot(xx - cx, yy - cy) > R * 0.8)])
    disc = (np.abs(hsv[..., 0].astype(int) - int(disc_hue)) < 12) & (hsv[..., 1] > 25) & (hsv[..., 2] > 40)
    pod = (inside & ~disc).astype(np.uint8)
    pod = cv2.morphologyEx(pod, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(pod, 8)
    keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))         # the pod is the big blob
    sil = (lab == keep).astype(np.uint8)
    flood = sil.copy()                                               # fill the holes (eyes, mouth)
    mask = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(flood, mask, (0, 0), 1)
    sil = sil | (1 - flood)
    alpha = cv2.GaussianBlur(sil.astype(np.float32), (0, 0), 0.7)
    out = img.copy()
    out[..., 3] = np.clip(alpha * 255, 0, 255).astype(np.uint8)
    # the anti-aliased rim of the pod outline still carries some disc colour: make it ink
    edge = (alpha > 0.02) & disc
    v = out[..., :3].max(-1)
    out[edge, :3] = (np.minimum(v[edge], 60)[:, None] * np.array([0.35, 0.45, 0.5])).astype(np.uint8)
    return out


def _sparkle(size: int, cx: float, cy: float, s: float) -> np.ndarray:
    """Alpha map of a four-point star (centre cx, cy; arm length s) with a soft glow."""
    yy, xx = np.mgrid[:size, :size].astype(np.float32)
    dx, dy = np.abs(xx - cx) / s, np.abs(yy - cy) / s
    star = (np.sqrt(dx) + np.sqrt(dy)) < 1.0                       # astroid: four thin points
    core = cv2.GaussianBlur(star.astype(np.float32), (0, 0), max(0.8, s * 0.03))
    glow = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * (s * 0.38) ** 2)) * 0.55
    return np.clip(np.maximum(core, glow), 0, 1)


def gold_token(src: Path) -> np.ndarray:
    """512 px RGBA golden token (same framing as the pieces)."""
    piece = cv2.imread(str(src / f"peca_{POD_FROM:02d}.png"), cv2.IMREAD_UNCHANGED)
    if piece is None:
        raise SystemExit(f"missing {src / f'peca_{POD_FROM:02d}.png'}")
    size = piece.shape[0]
    cx, cy, R = _disc(piece)
    pod = _pod_layer(piece, cx, cy, R)

    S = size * SS                                                    # supersampled canvas
    yy, xx = np.mgrid[:S, :S].astype(np.float32)
    X, Y = (xx + 0.5) / SS - cx, (yy + 0.5) / SS - cy
    rho = np.hypot(X, Y) / R                                          # 1.0 = outer edge
    theta = np.arctan2(Y, X)
    tl = -0.75 * np.pi                                                # light comes from the top left
    conic = np.cos(2 * (theta - tl))                                  # metal: light/dark quadrants

    RIM_IN, RIM_OUT, INK = 0.765, 0.905, 0.952                        # face | ring | outline
    # face: lit from the top left, darker to the bottom right, a soft sheen across
    hx, hy = X / R + 0.34, Y / R + 0.40
    face = 0.98 - 0.62 * np.clip(np.hypot(hx, hy) / 1.25, 0, 1) - 0.10 * conic
    band = np.exp(-(((X + Y) / R - 0.25) ** 2) / 0.02) * 0.16         # diagonal sheen
    face = face + band
    # ring: raised, so its light quadrants are where the face is darker (and vice versa)
    u = np.clip((rho - RIM_IN) / (RIM_OUT - RIM_IN), 0, 1)
    bevel = np.where(u < 0.5, 1.0 - 2 * u, 2 * u - 1)                 # both edges catch light
    ring = 0.56 + 0.36 * conic + 0.10 * bevel * np.sign(np.cos(theta - tl))
    L = np.where(rho < RIM_IN, face, ring)
    color = _gold(L)
    # thin dark grooves on both sides of the ring, the thick ink outline outside it
    groove = np.exp(-((rho - RIM_IN) / 0.012) ** 2) + np.exp(-((rho - RIM_OUT) / 0.010) ** 2)
    color = color * (1 - 0.55 * np.clip(groove, 0, 1))[..., None]
    ink = np.clip((rho - INK) / 0.006, 0, 1)
    color = color * (1 - ink[..., None]) + np.array([0.02, 0.04, 0.08]) * ink[..., None]
    alpha = np.clip((1.0 - rho) * R + 0.5, 0, 1)                     # ~1 px anti-aliased edge
    # gloss: the same top-left highlight streak as the other pieces
    gl = np.exp(-(((rho - 0.70) / 0.05) ** 2)) * np.exp(-(((theta - (-0.80 * np.pi)) / 0.32) ** 2))
    dot = np.exp(-((X / R + 0.30) ** 2 + (Y / R + 0.69) ** 2) / 0.0012)
    gloss = np.clip(gl * 0.75 + dot * 0.85, 0, 1) * (rho < RIM_IN + 0.03)
    color = color * (1 - gloss[..., None]) + gloss[..., None]
    # baked sparkle on the ring (lower left); the video adds a twinkling one on the upper right
    sx, sy = cx + R * 0.835 * np.cos(0.75 * np.pi), cy + R * 0.835 * np.sin(0.75 * np.pi)
    spark = _sparkle(S, sx * SS, sy * SS, R * 0.17 * SS)
    color = color * (1 - spark[..., None]) + spark[..., None]
    disc = np.dstack([np.clip(color * 255, 0, 255), alpha * 255]).astype(np.float32)
    disc = cv2.resize(disc, (size, size), interpolation=cv2.INTER_AREA)

    # the pod, a bit smaller so it sits on the face, inside the ring
    k = 0.90
    m = np.float32([[k, 0, cx * (1 - k)], [0, k, cy * (1 - k)]])
    pod = cv2.warpAffine(pod, m, (size, size), flags=cv2.INTER_AREA, borderValue=(0, 0, 0, 0))
    pa = pod[..., 3:4].astype(np.float32) / 255
    out = disc.copy()
    out[..., :3] = disc[..., :3] * (1 - pa) + pod[..., :3] * pa
    out[..., 3:4] = np.maximum(disc[..., 3:4], pod[..., 3:4] * 1.0)
    return np.clip(out, 0, 255).round().astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=SRC, help="folder with peca_00.png .. peca_05.png (512 px)")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    for i in range(6):
        img = cv2.imread(str(a.src / f"peca_{i:02d}.png"), cv2.IMREAD_UNCHANGED)
        if img is None or img.shape[2] != 4:
            raise SystemExit(f"missing or not RGBA: {a.src / f'peca_{i:02d}.png'}")
        dst = OUT / f"token_{i:02d}.png"
        cv2.imwrite(str(dst), _premul_resize(img, SIDE), [cv2.IMWRITE_PNG_COMPRESSION, 9])
        total += dst.stat().st_size
    dst = OUT / "token_gold.png"
    cv2.imwrite(str(dst), _premul_resize(gold_token(a.src), SIDE), [cv2.IMWRITE_PNG_COMPRESSION, 9])
    total += dst.stat().st_size
    print(f"okra tokens: 7 files, {total / 1e3:.0f} kB in {OUT}")


if __name__ == "__main__":
    main()
