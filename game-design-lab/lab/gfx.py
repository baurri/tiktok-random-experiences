"""Canvas and drawing primitives shared by every prototype.

All coordinates are "design pixels" of a 1080x1920 portrait screen. The canvas
applies a global scale, so a preview at 540x960 runs the very same drawing code.

Sprites come from the studio's library (engine/sprites.py), text from its game
font renderer (engine/gametext.py): the prototypes look like the TikTok videos.
"""
from __future__ import annotations

import math
from functools import lru_cache

import cairo
import cv2
import numpy as np

from engine import gametext, sprites as sp

W, H = 1080, 1920
TAU = 2 * math.pi

# brand colors (logo + Memphis backgrounds)
INK = (0.13, 0.06, 0.17)
WHITE = (1.0, 1.0, 1.0)
GOLD = (1.0, 0.86, 0.22)
GOOD = (0.25, 0.80, 0.42)
BAD = (0.93, 0.28, 0.30)
PURPLE = (0.45, 0.22, 0.75)
PINK = (1.0, 0.33, 0.62)
TEAL = (0.16, 0.85, 0.80)
YELLOW = (1.0, 0.84, 0.18)
ORANGE = (1.0, 0.55, 0.15)
BLUE = (0.25, 0.55, 1.0)
OKRA = (0.55, 0.80, 0.18)
DARK = (0.10, 0.06, 0.16)


def hexrgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def lift(c, k):
    return tuple(v + (1 - v) * k for v in c)


def shade(c, k):
    return tuple(max(0.0, min(1.0, v * k)) for v in c)


def mix(a, b, u):
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def ease_out(u):
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 3


def ease_in_out(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def spring(u, freq=18.0, damp=7.0):
    """0 -> 1 with an overshoot: UI elements landing."""
    if u <= 0:
        return 0.0
    return 1 - math.exp(-damp * u) * math.cos(freq * u)


class Canvas:
    """A BGRA frame buffer with a cairo context in design pixels."""

    def __init__(self, scale: float = 1.0):
        self.k = scale
        self.w, self.h = int(round(W * scale)), int(round(H * scale))
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_ARGB32, self.w)
        assert stride == self.w * 4
        self.frame = np.zeros((self.h, self.w, 4), np.uint8)
        self.surf = cairo.ImageSurface.create_for_data(memoryview(self.frame), cairo.FORMAT_ARGB32,
                                                       self.w, self.h, stride)
        self.ctx = cairo.Context(self.surf)

    # frame lifecycle ------------------------------------------------------
    def begin(self, bg: np.ndarray | None = None, color=DARK, ox: int = 0, oy: int = 0):
        """bg: a BGRA array at least frame-sized; (ox, oy) its top-left in device px."""
        if bg is not None:
            np.copyto(self.frame, bg[oy:oy + self.h, ox:ox + self.w])
        else:
            self.frame[..., 0] = int(color[2] * 255)
            self.frame[..., 1] = int(color[1] * 255)
            self.frame[..., 2] = int(color[0] * 255)
            self.frame[..., 3] = 255
        self.surf.mark_dirty()
        self.reset()

    def reset(self):
        self.ctx.identity_matrix()
        self.ctx.scale(self.k, self.k)

    def end(self) -> np.ndarray:
        self.surf.flush()
        self.frame[..., 3] = 255
        return self.frame

    def pixels(self) -> np.ndarray:
        """Flush cairo and expose the raw BGRA array (for numpy effects)."""
        self.surf.flush()
        return self.frame

    def dirty(self):
        self.surf.mark_dirty()

    # primitives -----------------------------------------------------------
    def sprite(self, kind, pose, x, y, h, **kw):
        sp.draw(self.ctx, kind, pose, x, y, h, **kw)

    def text(self, s, x, y, size, fill=WHITE, outline=INK, alpha=1.0, scale=1.0, angle=0.0,
             align="center", shadow=True, outline_w=0.17, max_w=None):
        s = str(s)
        if max_w:
            size = gametext.fit(self.ctx, s, size, max_w)
        if align != "center":
            w = gametext.width(self.ctx, s, size) * scale
            x = x + w / 2 if align == "left" else x - w / 2
        gametext.draw(self.ctx, s, x, y, size, fill, outline, alpha, shadow=shadow, scale=scale, angle=angle,
                      outline_w=outline_w)

    def text_w(self, s, size):
        return gametext.width(self.ctx, str(s), size)

    def rounded(self, x, y, w, h, r):
        rounded(self.ctx, x, y, w, h, r)

    def panel(self, x, y, w, h, r, color, alpha=1.0, gloss=True, depth=8.0, rim=INK, rim_w=4.0):
        panel(self.ctx, x, y, w, h, r, color, alpha, gloss, depth, rim, rim_w)

    def bar(self, x, y, w, h, frac, color, alpha=1.0, back=(0.08, 0.04, 0.12), ghost=None, ghost_color=WHITE):
        bar(self.ctx, x, y, w, h, frac, color, alpha, back, ghost, ghost_color)

    def disc(self, x, y, r, color, alpha=1.0):
        c = self.ctx
        c.arc(x, y, r, 0, TAU)
        c.set_source_rgba(*color, alpha)
        c.fill()

    def ring(self, x, y, r, color, alpha=1.0, width=4.0):
        c = self.ctx
        c.new_path()
        c.arc(x, y, r, 0, TAU)
        c.set_source_rgba(*color, alpha)
        c.set_line_width(width)
        c.stroke()

    def shadow(self, x, y, rx, ry=None, alpha=0.35):
        """Soft ground shadow under a character (an ellipse)."""
        c = self.ctx
        ry = ry or rx * 0.32
        c.save()
        c.translate(x, y)
        c.scale(1, ry / rx)
        g = cairo.RadialGradient(0, 0, 0, 0, 0, rx)
        g.add_color_stop_rgba(0, 0, 0, 0, alpha)
        g.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.set_source(g)
        c.arc(0, 0, rx, 0, TAU)
        c.fill()
        c.restore()

    def fill_screen(self, color, alpha):
        if alpha <= 0.003:
            return
        c = self.ctx
        c.save()
        c.identity_matrix()
        c.set_source_rgba(*color, alpha)
        c.paint()
        c.restore()

    def vignette(self, color=(0, 0, 0), alpha=0.5, inner=0.35):
        c = self.ctx
        g = cairo.RadialGradient(W / 2, H / 2, W * inner, W / 2, H / 2, H * 0.72)
        g.add_color_stop_rgba(0, *color, 0)
        g.add_color_stop_rgba(1, *color, alpha)
        c.set_source(g)
        c.rectangle(0, 0, W, H)
        c.fill()


def rounded(ctx, x, y, w, h, r):
    r = max(0.0, min(r, w / 2, h / 2))
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def panel(ctx, x, y, w, h, r, color, alpha=1.0, gloss=True, depth=8.0, rim=INK, rim_w=4.0):
    """Mobile-game button/card (same look as the studio's arcade gates): drop shadow,
    darker base for depth, top-lit face, dark rim, glossy highlight."""
    if alpha <= 0.01 or w <= 1 or h <= 1:
        return
    rounded(ctx, x + 3, y + depth + 4, w, h, r)
    ctx.set_source_rgba(0, 0, 0, 0.30 * alpha)
    ctx.fill()
    if depth > 0:
        rounded(ctx, x, y + depth, w, h, r)
        ctx.set_source_rgba(*shade(color, 0.55), alpha)
        ctx.fill()
    rounded(ctx, x, y, w, h, r)
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgba(0, *lift(color, 0.25), alpha)
    g.add_color_stop_rgba(1, *shade(color, 0.85), alpha)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgba(*rim, 0.9 * alpha)
    ctx.set_line_width(rim_w)
    ctx.stroke()
    if gloss and h > 24:
        rounded(ctx, x + r * 0.5, y + h * 0.08, w - r, h * 0.26, h * 0.13)
        ctx.set_source_rgba(1, 1, 1, 0.26 * alpha)
        ctx.fill()


def bar(ctx, x, y, w, h, frac, color, alpha=1.0, back=(0.08, 0.04, 0.12), ghost=None, ghost_color=WHITE):
    """Rounded progress bar with an ink rim; `ghost` = recently lost part (drains slower)."""
    frac = max(0.0, min(1.0, frac))
    r = h / 2
    rounded(ctx, x - 3, y - 3, w + 6, h + 6, r + 3)
    ctx.set_source_rgba(*INK, 0.95 * alpha)
    ctx.fill()
    rounded(ctx, x, y, w, h, r)
    ctx.set_source_rgba(*back, alpha)
    ctx.fill()
    if ghost is not None and ghost > frac:
        rounded(ctx, x, y, max(h, w * min(1.0, ghost)), h, r)
        ctx.set_source_rgba(*ghost_color, 0.85 * alpha)
        ctx.fill()
    if frac > 0.002:
        fw = max(h, w * frac)
        rounded(ctx, x, y, fw, h, r)
        g = cairo.LinearGradient(0, y, 0, y + h)
        g.add_color_stop_rgba(0, *lift(color, 0.35), alpha)
        g.add_color_stop_rgba(0.5, *color, alpha)
        g.add_color_stop_rgba(1, *shade(color, 0.75), alpha)
        ctx.set_source(g)
        ctx.fill()
        rounded(ctx, x + r * 0.6, y + h * 0.14, max(1.0, fw - r * 1.2), h * 0.28, h * 0.14)
        ctx.set_source_rgba(1, 1, 1, 0.35 * alpha)
        ctx.fill()


# ---------------------------------------------------------------- backdrops
MEMPHIS = [YELLOW, PINK, TEAL, (0.62, 0.35, 0.95), ORANGE, (0.55, 0.85, 0.25)]


def _memphis_shape(ctx, rng, x, y, s, color, alpha):
    kind = rng.integers(6)
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rng.uniform(0, TAU))
    ctx.set_source_rgba(*color, alpha)
    if kind == 0:                                   # triangle
        ctx.move_to(0, -s)
        ctx.line_to(s * 0.9, s * 0.6)
        ctx.line_to(-s * 0.9, s * 0.6)
        ctx.close_path()
        ctx.fill()
    elif kind == 1:                                 # disc
        ctx.arc(0, 0, s * 0.7, 0, TAU)
        ctx.fill()
    elif kind == 2:                                 # zigzag
        ctx.set_line_width(s * 0.22)
        ctx.set_line_join(cairo.LINE_JOIN_MITER)
        ctx.move_to(-s * 1.2, 0)
        for i in range(5):
            ctx.line_to(-s * 1.2 + (i + 1) * s * 0.48, -s * 0.35 if i % 2 == 0 else s * 0.1)
        ctx.stroke()
    elif kind == 3:                                 # 5-point star
        for i in range(10):
            a = i * TAU / 10 - math.pi / 2
            rr = s * (0.55 if i % 2 == 0 else 0.23)
            (ctx.move_to if i == 0 else ctx.line_to)(rr * math.cos(a), rr * math.sin(a))
        ctx.close_path()
        ctx.fill()
    elif kind == 4:                                 # ring
        ctx.set_line_width(s * 0.18)
        ctx.arc(0, 0, s * 0.55, 0, TAU)
        ctx.stroke()
    else:                                           # squiggle
        ctx.set_line_width(s * 0.16)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(-s, 0)
        ctx.curve_to(-s * 0.5, -s * 0.6, 0, s * 0.6, s * 0.5, 0)
        ctx.curve_to(s * 0.7, -s * 0.3, s * 0.9, -s * 0.2, s, 0)
        ctx.stroke()
    ctx.restore()


def memphis_floor(w: float, h: float, scale: float, seed: int, base=(0.16, 0.08, 0.28),
                  base2=(0.10, 0.05, 0.20), density=1.0, alpha=0.22, tile=120.0) -> np.ndarray:
    """A big Memphis-pattern play field (the logo / background art language), dimmed so
    characters pop: dark purple, faint tile grid, scattered 90s shapes. BGRA, device px."""
    pw, ph = int(round(w * scale)), int(round(h * scale))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, pw, ph)
    ctx = cairo.Context(surf)
    ctx.scale(scale, scale)
    g = cairo.LinearGradient(0, 0, w * 0.3, h)
    g.add_color_stop_rgb(0, *base)
    g.add_color_stop_rgb(1, *base2)
    ctx.set_source(g)
    ctx.paint()
    rng = np.random.default_rng(seed)
    # checker tiles, very faint (gives a sense of motion when the camera scrolls)
    if tile:
        ctx.set_source_rgba(1, 1, 1, 0.025)
        nx, ny = int(w / tile) + 1, int(h / tile) + 1
        for i in range(nx):
            for j in range(ny):
                if (i + j) % 2 == 0:
                    ctx.rectangle(i * tile, j * tile, tile, tile)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.035)
        ctx.set_line_width(2)
        for i in range(nx + 1):
            ctx.move_to(i * tile, 0)
            ctx.line_to(i * tile, h)
        for j in range(ny + 1):
            ctx.move_to(0, j * tile)
            ctx.line_to(w, j * tile)
        ctx.stroke()
    n = int(w * h / 52000 * density)
    for _ in range(n):
        c = MEMPHIS[int(rng.integers(len(MEMPHIS)))]
        _memphis_shape(ctx, rng, rng.uniform(0, w), rng.uniform(0, h), rng.uniform(22, 70), c,
                       alpha * rng.uniform(0.55, 1.0))
    surf.flush()
    arr = np.ndarray((ph, pw, 4), np.uint8, surf.get_data()).copy()
    noise = rng.normal(0, 3.0, (ph, pw, 1))
    arr[..., :3] = np.clip(arr[..., :3].astype(np.float32) + noise, 0, 255).astype(np.uint8)
    arr[..., 3] = 255
    return arr


class TiledFloor:
    """Endless Memphis floor: a seamless tile repeated in every direction (infinite arenas)."""

    def __init__(self, tw: float, th: float, scale: float, seed: int, alpha=0.24, density=1.0,
                 base=(0.16, 0.08, 0.28)):
        self.k = scale
        self.tw, self.th = int(round(tw * scale)), int(round(th * scale))
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.tw, self.th)
        ctx = cairo.Context(surf)
        ctx.scale(scale, scale)
        ctx.set_source_rgb(*base)
        ctx.paint()
        tile = 120.0
        ctx.set_source_rgba(1, 1, 1, 0.025)
        for i in range(int(tw / tile)):
            for j in range(int(th / tile)):
                if (i + j) % 2 == 0:
                    ctx.rectangle(i * tile, j * tile, tile, tile)
        ctx.fill()
        rng = np.random.default_rng(seed)
        n = int(tw * th / 52000 * density)
        for _ in range(n):
            c = MEMPHIS[int(rng.integers(len(MEMPHIS)))]
            x, y, sz = rng.uniform(0, tw), rng.uniform(0, th), rng.uniform(22, 70)
            a = alpha * rng.uniform(0.55, 1.0)
            st = rng.bit_generator.state
            for ox in (-tw, 0, tw):                     # wrap copies: seamless edges
                for oy in (-th, 0, th):
                    if -100 < x + ox < tw + 100 and -100 < y + oy < th + 100:
                        rng.bit_generator.state = st
                        _memphis_shape(ctx, rng, x + ox, y + oy, sz, c, a)
        surf.flush()
        t = np.ndarray((self.th, self.tw, 4), np.uint8, surf.get_data()).copy()
        noise = rng.normal(0, 3.0, (self.th, self.tw, 1))
        t[..., :3] = np.clip(t[..., :3].astype(np.float32) + noise, 0, 255).astype(np.uint8)
        t[..., 3] = 255
        self.big = np.tile(t, (2, 2, 1))

    def offset(self, cam_x: float, cam_y: float):
        """(ox, oy, cam_ix, cam_iy): slice offsets into self.big and the integer camera (device px)."""
        ix, iy = int(round(cam_x * self.k)), int(round(cam_y * self.k))
        return ix % self.tw, iy % self.th, ix, iy


@lru_cache(maxsize=8)
def brand_backdrop(name: str, scale: float, dim: float = 0.55) -> np.ndarray:
    """One of the studio's 9:16 Memphis backgrounds (engine/assets/bg) at frame size."""
    pw, ph = int(round(W * scale)), int(round(H * scale))
    img = cv2.imread(str(sp.BG_DIR / f"{name}.jpg"))
    img = cv2.resize(img, (pw, ph), interpolation=cv2.INTER_AREA)
    img = cv2.convertScaleAbs(img, alpha=dim)
    return np.dstack([img, np.full((ph, pw), 255, np.uint8)])


def blur_region(canvas: Canvas, sigma: float = 12.0, darken: float = 0.55):
    """Blur + darken the whole frame (pause / level-up / result screens)."""
    arr = canvas.pixels()
    small = cv2.resize(arr, (canvas.w // 4, canvas.h // 4), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), sigma / 4 * canvas.k * 2)
    big = cv2.resize(small, (canvas.w, canvas.h), interpolation=cv2.INTER_LINEAR)
    cv2.convertScaleAbs(big, dst=arr, alpha=darken)
    canvas.dirty()
