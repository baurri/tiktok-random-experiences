"""Sprite library (engine/assets/sprites, built by scripts/build_sprites.py from the
ChatGPT sheets): the Quiabo Mocassim, okra slices with faces, mini okras, Maxixe
minions, the Jiló Rei boss and props. Plus the okra tokens of the counting series
(engine/assets/okra_tokens, built by scripts/build_okra_tokens.py): a green okra pod on a
round colored token, six colors and a golden one; their colors are baked in (never tinted).

Frame rows (see mechanics/base.py) may carry two extra columns: KIND (which character)
and EXPR (pose / expression). Rows without them are okra slices with an automatic face.

- slices and minis are recolored per team by moving the okra greens to the team's hue
  (eyes, seeds and outlines keep their colors);
- each sprite keeps a few pre-shrunk copies, so small sprites stay crisp and cheap;
- a white silhouette per sprite gives the hit flash.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import cairo
import cv2
import numpy as np

DIR = Path(__file__).resolve().parent / "assets" / "sprites"
BG_DIR = Path(__file__).resolve().parent / "assets" / "bg"
TOKEN_DIR = Path(__file__).resolve().parent / "assets" / "okra_tokens"

SLICE, MINI, MAXIXE, BOSS, HERO, PROP, TOKEN = range(7)

# expressions / poses (EXPR column) per kind
S_NEUTRAL, S_HAPPY, S_SCARED, S_ANGRY, S_KO, S_CONFIDENT = range(6)
M_BACK, M_FRONT, M_CHEER, M_FALL = range(4)
X_WALK, X_RAGE, X_HIT, X_KO, X_LAUGH = range(5)
B_IDLE, B_ROAR, B_HURT, B_DEFEATED = range(4)
(H_PEACE, H_VICTORY, H_SHOCKED, H_HIT, H_SAD, H_RUN, H_SHOOT, H_THINK, H_POINT, H_SKATE,
 H_ANGRY, H_JUMP) = range(12)
P_CRATE, P_COIN, P_CROWN, P_IMPACT, P_PUFF, P_DIZZY, P_TROPHY, P_HEART = range(8)
T_GREEN, T_YELLOW, T_ORANGE, T_PINK, T_PURPLE, T_TURQUOISE, T_GOLD = range(7)
# disc color of each token (glow, confetti); a token drawn 2r tall shows a disc of radius 0.96 r
TOKEN_RGB = [(0.11, 0.34, 0.13), (0.93, 0.74, 0.03), (0.90, 0.39, 0.08), (0.88, 0.33, 0.57),
             (0.43, 0.17, 0.58), (0.11, 0.65, 0.65), (1.0, 0.80, 0.16)]
# the counting series' other pieces (Dec 2 2026, scripts/build_count_pieces.py, from the game's new
# art): the Maxixe on its red token, Rei Jiló on a royal-blue token, moccasins on the six colours,
# the okra life cycle (seed, sprout, seedling, flower, baby pod, pod) and the Quiabo in his bubble
T_MAXIXE, T_JILO = 7, 8
T_MOC = tuple(range(9, 15))          # moccasin on green, yellow, orange, pink, purple, turquoise
T_LIFE = tuple(range(15, 21))        # seed, sprout, seedling, FLOWER (T_LIFE[3]), baby pod, pod
T_MINI, T_MOCASSIM = 21, 22          # the Quiabo in his bubble: sunglasses / cap + sunglasses
TOKEN_RGB += ([(0.55, 0.08, 0.12), (0.16, 0.24, 0.62)] + TOKEN_RGB[:6] + TOKEN_RGB[:6]
              + [(0.78, 0.90, 0.96), (0.78, 0.90, 0.96)])

POSES = {
    SLICE: ["slice_neutral", "slice_happy", "slice_scared", "slice_angry", "slice_ko", "slice_confident"],
    MINI: ["mini_back", "mini_front", "mini_cheer", "mini_fall"],
    MAXIXE: ["maxixe_walk", "maxixe_rage", "maxixe_hit", "maxixe_ko", "maxixe_laugh"],
    BOSS: ["boss_idle", "boss_roar", "boss_hurt", "boss_defeated"],
    HERO: ["hero_peace", "hero_victory", "hero_shocked", "hero_hit", "hero_sad", "hero_run", "hero_shoot",
           "hero_think", "hero_point", "hero_skate", "hero_angry", "hero_jump"],
    PROP: ["prop_crate", "prop_coin", "prop_crown", "prop_impact", "prop_puff", "prop_dizzy", "prop_trophy",
           "prop_heart"],
    TOKEN: ["token_00", "token_01", "token_02", "token_03", "token_04", "token_05", "token_gold",
            "token_maxixe", "token_jilo"] + [f"token_moc_{i}" for i in range(6)]
           + [f"token_life_{i}" for i in range(6)] + ["token_mini", "token_mocassim"],
}
WALK = {"mini_back": ("mini_back_a", "mini_back_b"), "mini_front": ("mini_front_a", "mini_front_b"),
        "maxixe_walk": ("maxixe_walk_a", "maxixe_walk_b")}
TINTED = {SLICE, MINI}                     # recolored to the team color
LOCK = 100                                 # pose + LOCK: the hero keeps facing right (no auto-flip)
STEP_HZ = 7.0                              # walk-cycle frame rate
_KEEP: list = []


def available() -> bool:
    return (DIR / "slice_neutral.png").exists()


def _to_surface(bgra_premul: np.ndarray) -> cairo.ImageSurface:
    h, w = bgra_premul.shape[:2]
    arr = np.ascontiguousarray(bgra_premul)
    stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_ARGB32, w)
    if stride != w * 4:
        arr = np.ascontiguousarray(np.pad(arr, ((0, 0), (0, stride // 4 - w), (0, 0))))
    surf = cairo.ImageSurface.create_for_data(memoryview(arr), cairo.FORMAT_ARGB32, w, h, stride)
    _KEEP.append(arr)                       # the surface borrows this buffer: keep it alive
    return surf


def _premul(img: np.ndarray) -> np.ndarray:
    a = img[..., 3:4].astype(np.float32) / 255
    out = img.astype(np.float32)
    out[..., :3] *= a
    return out


@lru_cache(maxsize=None)
def _source(name: str) -> np.ndarray:
    token = name.startswith("token_")
    img = cv2.imread(str((TOKEN_DIR if token else DIR) / f"{name}.png"), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(f"sprite {name} missing: run scripts/"
                                f"{'build_okra_tokens' if token else 'build_sprites'}.py")
    return img


def _recolor(img: np.ndarray, rgb) -> np.ndarray:
    """Move the okra greens to the hue of `rgb`, scaling saturation/brightness to match it."""
    hsv = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2HSV).astype(np.float32)
    mask = (hsv[..., 0] > 22) & (hsv[..., 0] < 88) & (hsv[..., 1] > 60) & (img[..., 3] > 0)
    if not mask.any():
        return img
    target = cv2.cvtColor(np.uint8([[[int(rgb[2] * 255), int(rgb[1] * 255), int(rgb[0] * 255)]]]),
                          cv2.COLOR_BGR2HSV)[0, 0].astype(np.float32)
    ref_s, ref_v = np.median(hsv[..., 1][mask]), np.median(hsv[..., 2][mask])
    hsv[..., 0] = np.where(mask, target[0], hsv[..., 0])
    hsv[..., 1] = np.where(mask, np.clip(hsv[..., 1] * target[1] / max(ref_s, 1), 0, 255), hsv[..., 1])
    hsv[..., 2] = np.where(mask, np.clip(hsv[..., 2] * (0.35 + 0.65 * target[2] / max(ref_v, 1)), 0, 255),
                           hsv[..., 2])
    out = img.copy()
    out[..., :3] = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    return out


@lru_cache(maxsize=4096)
def _levels(name: str, rgb: tuple | None, white: bool = False) -> list[tuple[float, cairo.ImageSurface]]:
    """[(height, surface)], largest first: the sprite halved down to ~24 px."""
    img = _source(name)
    if rgb is not None:
        img = _recolor(img, rgb)
    pm = _premul(img)
    if white:
        pm[..., :3] = pm[..., 3:4]
    out = []
    while True:
        out.append((pm.shape[0], _to_surface(np.clip(pm, 0, 255).astype(np.uint8))))
        if pm.shape[0] < 48:
            break
        pm = cv2.resize(pm, (max(1, pm.shape[1] // 2), max(1, pm.shape[0] // 2)), interpolation=cv2.INTER_AREA)
    return out


def _key(rgb):
    return None if rgb is None else tuple(round(float(v), 2) for v in rgb)


def name_for(kind: int, pose: int, t: float = 0.0, phase: float = 0.0) -> str:
    names = POSES.get(kind, POSES[SLICE])
    base = names[int(pose) % len(names)]
    frames = WALK.get(base)
    if frames:
        return frames[int(t * STEP_HZ + phase * 2) % 2]
    return base


def aspect(name: str) -> float:
    img = _source(name)
    return img.shape[1] / img.shape[0]


def draw(ctx: cairo.Context, kind: int, pose: int, x: float, y: float, height: float, *,
         rgb=None, alpha: float = 1.0, angle: float = 0.0, sx: float = 1.0, sy: float = 1.0,
         flash: float = 0.0, t: float = 0.0, phase: float = 0.0, flip: bool = False,
         anchor: str = "center") -> None:
    """Draw a sprite `height` px tall centred on (x, y) (anchor "bottom": feet at y)."""
    if alpha <= 0.01 or height < 2:
        return
    name = name_for(kind, pose, t, phase)
    tint = _key(rgb) if kind in TINTED else None
    levels = _levels(name, tint)
    want = height * max(sx, sy)
    lh, surf = levels[0]
    for h_, s_ in levels:                    # smallest copy still at least as tall as needed
        if h_ >= want:
            lh, surf = h_, s_
    k = height / lh
    w, h = surf.get_width(), surf.get_height()
    ctx.save()
    ctx.translate(x, y)
    if angle:
        ctx.rotate(angle)
    ctx.scale(k * sx * (-1 if flip else 1), k * sy)
    oy = -h if anchor == "bottom" else -h / 2
    ctx.set_source_surface(surf, -w / 2, oy)
    ctx.get_source().set_filter(cairo.FILTER_GOOD)
    ctx.paint_with_alpha(alpha)
    if flash > 0.02:                          # hit flash: white silhouette on top
        wl = _levels(name, tint, True)
        ws = next(s_ for h_, s_ in wl if h_ == lh)
        ctx.set_source_surface(ws, -w / 2, oy)
        ctx.paint_with_alpha(min(1.0, flash) * 0.75 * alpha)
    ctx.restore()


@lru_cache(maxsize=8)
def background(name: str, w: int, h: int) -> np.ndarray | None:
    """A brand background (engine/assets/bg) as an RGBA frame-sized array, or None."""
    img = cv2.imread(str(BG_DIR / f"{name}.jpg"))
    if img is None:
        return None
    img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    img = cv2.convertScaleAbs(img, alpha=0.5)          # a step back, so the action pops
    return np.dstack([img, np.full((h, w), 255, np.uint8)])


BACKGROUNDS = ["bg_roxo", "bg_noite", "bg_verde", "bg_vinho", "bg_grafite"]


def wobble(t: float, phase: float, amp: float = 0.12) -> float:
    return amp * math.sin(t * 2.3 + phase * 6.28)
