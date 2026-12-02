"""Frame renderer: Timeline + Style -> raw BGRA frames piped into FFmpeg.

Dark styles: objects are drawn on a black "light" layer with fading trails,
blurred for glow, then added on top of the background (additive light).
Light styles: objects are painted directly on the paper background.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

import cairo
import cv2
import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

from .mechanics.base import ALPHA, COLOR, EXPR, FLASH, KIND, R, X, Y, Timeline
from . import characters, gametext, sprites
from .styles import Style, hex_rgb

TAU = 2 * math.pi


# ------------------------------------------------------------- background
def make_background(style: Style, w: int, h: int, rng: np.random.Generator) -> np.ndarray:
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    grad = cairo.LinearGradient(0, 0, 0, h)
    grad.add_color_stop_rgb(0, *style.rgb("bg_top"))
    grad.add_color_stop_rgb(1, *style.rgb("bg_bottom"))
    ctx.set_source(grad)
    ctx.paint()

    pal = style.palette_rgb()
    if style.decor == "grid":
        ctx.set_line_width(1.5)
        r, g, b = pal[2]
        ctx.set_source_rgba(r, g, b, 0.10)
        step = max(30, int(90 * w / 1080))
        for x in range(0, w + 1, step):
            ctx.move_to(x, 0)
            ctx.line_to(x, h)
        for y in range(0, h + 1, step):
            ctx.move_to(0, y)
            ctx.line_to(w, y)
        ctx.stroke()
        # horizon glow
        rg = cairo.RadialGradient(w / 2, h * 0.62, 0, w / 2, h * 0.62, w * 0.9)
        r, g, b = pal[0]
        rg.add_color_stop_rgba(0, r, g, b, 0.16)
        rg.add_color_stop_rgba(1, r, g, b, 0.0)
        ctx.set_source(rg)
        ctx.paint()
    elif style.decor == "enso":
        r, g, b = pal[1]
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        start = rng.uniform(0, TAU)
        for i in range(60):                       # brush-like enso circle
            ctx.set_line_width((28 - i * 0.35) * w / 1080)
            ctx.set_source_rgba(r, g, b, 0.012)
            ctx.arc(w / 2, h / 2, w * 0.36 + rng.normal(0, 3), start, start + TAU * 0.88)
            ctx.stroke()
    elif style.decor in ("sun", "sunset"):
        _draw_sun(ctx, style, w, h, pal, perspective=style.decor == "sunset")
    elif style.decor == "caustics":
        k = w / 1080
        for _ in range(7):                        # god rays from the surface
            x = rng.uniform(-0.1, 1.1) * w
            spread = rng.uniform(60, 160) * k
            tilt = rng.uniform(-0.25, 0.25) * w
            lg = cairo.LinearGradient(0, 0, 0, h * 0.9)
            lg.add_color_stop_rgba(0, 0.7, 0.95, 1.0, rng.uniform(0.05, 0.09))
            lg.add_color_stop_rgba(1, 0.7, 0.95, 1.0, 0.0)
            ctx.set_source(lg)
            ctx.move_to(x - spread * 0.3, 0)
            ctx.line_to(x + spread * 0.3, 0)
            ctx.line_to(x + tilt + spread, h * 0.9)
            ctx.line_to(x + tilt - spread, h * 0.9)
            ctx.close_path()
            ctx.fill()
        for _ in range(40):                       # drifting specks / far bubbles
            ctx.set_source_rgba(0.8, 0.95, 1.0, rng.uniform(0.03, 0.10))
            ctx.set_line_width(1.5 * k)
            ctx.arc(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(3, 12) * k, 0, TAU)
            ctx.stroke()
    elif style.decor == "stars":
        k = w / 1080
        for c in rng.choice(len(pal), 3, replace=False):          # nebula clouds
            x, y = rng.uniform(0.1, 0.9) * w, rng.uniform(0.15, 0.85) * h
            rg = cairo.RadialGradient(x, y, 0, x, y, rng.uniform(300, 600) * k)
            r, g, b = pal[int(c)]
            rg.add_color_stop_rgba(0, r, g, b, 0.13)
            rg.add_color_stop_rgba(1, r, g, b, 0.0)
            ctx.set_source(rg)
            ctx.paint()
        for _ in range(420):                                        # star field
            a = rng.uniform(0.15, 0.9) ** 2
            ctx.set_source_rgba(1, 1, 1, a)
            ctx.arc(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0.6, 2.2) * k, 0, TAU)
            ctx.fill()
        for _ in range(9):                                          # a few bright crosses
            x, y, s = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(8, 16) * k
            ctx.set_source_rgba(1, 1, 1, 0.5)
            ctx.set_line_width(1.2 * k)
            ctx.move_to(x - s, y)
            ctx.line_to(x + s, y)
            ctx.move_to(x, y - s)
            ctx.line_to(x, y + s)
            ctx.stroke()
    elif style.decor == "forest":
        k = w / 1080
        br, bgc, bb = style.rgb("bg_bottom")
        for layer, (alpha, base, height) in enumerate(((0.5, 0.80, 0.30), (0.8, 0.86, 0.24), (1.0, 0.92, 0.18))):
            shade = 0.55 - layer * 0.2
            ctx.set_source_rgba(br * shade, bgc * shade, bb * shade, alpha)
            x = -rng.uniform(0, 80) * k
            while x < w + 100 * k:                                  # pine silhouettes
                tw, th = rng.uniform(150, 280) * k, h * height * rng.uniform(0.9, 1.4)
                yb = h * base
                ctx.move_to(x, yb)
                for tier in range(4):
                    yy = yb - th * (tier + 1) / 4
                    ww = tw * (1 - tier * 0.22)
                    ctx.line_to(x + tw / 2 - ww / 2, yy + th * 0.12)
                    ctx.line_to(x + tw / 2, yy)
                    ctx.line_to(x + tw / 2 + ww / 2, yy + th * 0.12)
                ctx.line_to(x + tw, yb)
                ctx.close_path()
                ctx.fill()
                x += tw * rng.uniform(0.55, 0.9)
            ctx.rectangle(0, h * base, w, h * (1 - base))
            ctx.fill()
        for _ in range(60):                                         # far fireflies
            r, g, b = pal[int(rng.integers(len(pal)))]
            ctx.set_source_rgba(r, g, b, rng.uniform(0.08, 0.3))
            ctx.arc(rng.uniform(0, w), rng.uniform(0.2, 0.9) * h, rng.uniform(1, 3) * k, 0, TAU)
            ctx.fill()
    elif style.decor == "glitch":
        for _ in range(14):                                         # displaced RGB bars
            r, g, b = pal[int(rng.integers(2))]
            ctx.set_source_rgba(r, g, b, rng.uniform(0.03, 0.08))
            y = rng.uniform(0, h)
            ctx.rectangle(rng.uniform(-0.2, 0.3) * w, y, rng.uniform(0.3, 1.0) * w, rng.uniform(3, 40) * w / 1080)
            ctx.fill()
    elif style.decor == "grain":
        k = w / 1080
        for _ in range(3):                                          # soft window light
            x = rng.uniform(0.1, 0.9) * w
            lg = cairo.LinearGradient(x, 0, x + 300 * k, h)
            lg.add_color_stop_rgba(0, 1.0, 0.85, 0.6, 0.06)
            lg.add_color_stop_rgba(1, 1.0, 0.85, 0.6, 0.0)
            ctx.set_source(lg)
            ctx.move_to(x, 0)
            ctx.line_to(x + 160 * k, 0)
            ctx.line_to(x + 560 * k, h)
            ctx.line_to(x + 300 * k, h)
            ctx.close_path()
            ctx.fill()
    elif style.decor == "mist":
        rg = cairo.RadialGradient(w / 2, h * 1.05, 0, w / 2, h * 1.05, h * 0.7)
        r, g, b = style.rgb("accent")
        rg.add_color_stop_rgba(0, r, g, b, 0.35)
        rg.add_color_stop_rgba(1, r, g, b, 0.0)
        ctx.set_source(rg)
        ctx.paint()

    # vignette
    vg = cairo.RadialGradient(w / 2, h / 2, w * 0.3, w / 2, h / 2, h * 0.75)
    if style.look == "dark":
        vg.add_color_stop_rgba(0, 0, 0, 0, 0.0)
        vg.add_color_stop_rgba(1, 0, 0, 0, 0.55)
    else:
        vg.add_color_stop_rgba(0, 0, 0, 0, 0.0)
        vg.add_color_stop_rgba(1, 0, 0, 0, 0.08)
    ctx.set_source(vg)
    ctx.paint()

    arr = np.ndarray((h, w, 4), np.uint8, surf.get_data()).copy()
    if style.decor == "mist":                     # slow rolling fog bands
        fog = rng.random((h // 32, w // 32)).astype(np.float32)
        fog = cv2.resize(cv2.GaussianBlur(fog, (0, 0), 2.5), (w, h), interpolation=cv2.INTER_CUBIC)
        fog = np.clip((fog - fog.mean()) * 3 + 0.5, 0, 1)[..., None]
        tint = np.array([60, 55, 70], np.float32)               # BGR, cold grey-violet
        arr[..., :3] = np.clip(arr[..., :3] + fog * tint * 0.35, 0, 255).astype(np.uint8)
    if style.decor == "aurora":                   # flowing curtains of light
        sh, sw = h // 4, w // 4
        yy = np.arange(sh, dtype=np.float32)[:, None]
        xx = np.arange(sw, dtype=np.float32)[None, :]
        acc = np.zeros((sh, sw, 3), np.float32)
        for c in range(3):
            r, g, b = pal[(c * 2) % len(pal)]
            top = sh * rng.uniform(0.12, 0.35) + sh * 0.06 * np.sin(xx / sw * rng.uniform(3, 7) + rng.uniform(0, 6)) \
                + sh * 0.03 * np.sin(xx / sw * rng.uniform(11, 17))
            length = sh * rng.uniform(0.18, 0.32)
            d = yy - top
            m = np.where(d >= 0, np.exp(-d / length), np.exp(d / (length * 0.08)))
            m *= 0.6 + 0.4 * np.sin(xx / sw * rng.uniform(20, 40)) ** 2       # vertical rays
            acc += m[..., None] * np.array([b, g, r], np.float32) * 255 * 0.2
        acc = cv2.resize(cv2.GaussianBlur(acc, (0, 0), 1.5), (w, h), interpolation=cv2.INTER_LINEAR)
        arr[..., :3] = np.clip(arr[..., :3] + acc, 0, 255).astype(np.uint8)
    if style.decor in ("grain", "glitch"):        # film grain / digital noise
        noise = rng.normal(0, 5 if style.decor == "grain" else 3, (h, w, 1))
        arr[..., :3] = np.clip(arr[..., :3].astype(np.float32) + noise, 0, 255).astype(np.uint8)
    if style.decor == "glitch":
        arr[::3, :, :3] = (arr[::3, :, :3] * 0.75).astype(np.uint8)
    if style.decor == "pixels":                   # pixel grid + CRT scanlines
        k = max(1, w // 270)
        arr[::4 * k, :, :3] = (arr[::4 * k, :, :3] * 0.6).astype(np.uint8)
        cell = max(8, int(36 * w / 1080))
        arr[:, ::cell, :3] = np.clip(arr[:, ::cell, :3].astype(np.int16) + 10, 0, 255).astype(np.uint8)
        arr[::cell, :, :3] = np.clip(arr[::cell, :, :3].astype(np.int16) + 10, 0, 255).astype(np.uint8)
    if style.look == "light":                     # subtle paper grain
        grain = rng.normal(0, 2.2, (h, w, 1))
        arr[..., :3] = np.clip(arr[..., :3].astype(np.float32) + grain, 0, 255).astype(np.uint8)
    return arr


def _draw_sun(ctx: cairo.Context, style: Style, w: int, h: int, pal, perspective: bool) -> None:
    """Retro striped sun (vaporwave / synthwave), dimmed so the action stays on top."""
    k = w / 1080
    cx, cy, rad = w / 2, h * (0.46 if perspective else 0.40), 300 * k
    sun = cairo.LinearGradient(0, cy - rad, 0, cy + rad)
    top = hex_rgb(style.palette[3]) if len(style.palette) > 3 else pal[0]
    sun.add_color_stop_rgba(0, *top, 0.55)
    sun.add_color_stop_rgba(1, *pal[0], 0.45)
    ctx.save()
    ctx.arc(cx, cy, rad, 0, TAU)
    ctx.clip()
    ctx.set_source(sun)
    ctx.paint()
    ctx.restore()
    br, bgc, bb = style.rgb("bg_bottom")              # horizontal cut-outs, thicker downwards
    for i in range(7):
        y = cy + rad * (0.1 + i * 0.13)
        th = (4 + i * 3.2) * k
        ctx.set_source_rgb(br, bgc, bb)
        ctx.rectangle(cx - rad, y, 2 * rad, th)
        ctx.fill()
    if perspective:                                    # neon floor grid to the horizon
        horizon = cy + rad * 0.95
        r, g, b = pal[1]
        ctx.set_source_rgb(br, bgc, bb)
        ctx.rectangle(0, horizon, w, h - horizon)
        ctx.fill()
        ctx.set_line_width(2 * k)
        ctx.set_source_rgba(r, g, b, 0.35)
        for i in range(-12, 13):
            ctx.move_to(cx + i * 40 * k, horizon)
            ctx.line_to(cx + i * 260 * k, h)
        y, step = horizon, 10 * k
        while y < h:
            ctx.move_to(0, y)
            ctx.line_to(w, y)
            y += step
            step *= 1.28
        ctx.stroke()


def _tint(r: float, g: float, b: float, amount: float = 0.6) -> tuple[float, float, float]:
    """Highlight in the object's own hue (lighter), never a foreign pure white."""
    return r + (1 - r) * amount, g + (1 - g) * amount, b + (1 - b) * amount


# ----------------------------------------------------------------- shapes
def draw_streaks(ctx: cairo.Context, rows: np.ndarray, prev: np.ndarray | None,
                 pal: list[tuple[float, float, float]], max_jump: float, alpha: float = 0.8,
                 width: float = 1.8) -> None:
    """Motion streak from last frame's position: continuous light trails, no beads."""
    if prev is None or len(prev) == 0:
        return
    m = min(len(rows), len(prev))
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(m):
        x0, y0 = prev[i, X], prev[i, Y]
        x1, y1, r = rows[i, X], rows[i, Y], rows[i, R]
        if r <= 0.3 or abs(x1 - x0) + abs(y1 - y0) > max_jump:
            continue
        cr, cg, cb = pal[int(rows[i, COLOR]) % len(pal)]
        ctx.set_source_rgba(cr, cg, cb, alpha * rows[i, ALPHA])
        ctx.set_line_width(r * width)
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y1)
        ctx.stroke()


class Motion:
    """Per-object squash & stretch, tilt and facing, from frame-to-frame movement
    (row i is assumed to be the same object from one frame to the next)."""

    def __init__(self):
        self.vel = np.zeros((0, 2))
        self.sq = np.zeros(0)
        self.ax = np.zeros(0, int)
        self.face = np.ones(0)

    def update(self, rows: np.ndarray, prev: np.ndarray | None, max_jump: float) -> None:
        n = len(rows)
        if len(self.vel) < n:
            extra = n - len(self.vel)
            self.vel = np.vstack([self.vel, np.zeros((extra, 2))])
            self.sq = np.concatenate([self.sq, np.zeros(extra)])
            self.ax = np.concatenate([self.ax, np.zeros(extra, int)])
            self.face = np.concatenate([self.face, np.ones(extra)])
        self.sq *= 0.78
        if prev is None or not len(prev) or not n:
            return
        m = min(n, len(prev))
        v = rows[:m, [X, Y]] - prev[:m, [X, Y]]
        ok = np.abs(v).sum(1) < max_jump
        v[~ok] = 0
        acc = v - self.vel[:m]
        r = np.maximum(rows[:m, R], 4)
        imp = np.clip(np.hypot(acc[:, 0], acc[:, 1]) / (r * 0.5), 0, 1) * 0.32
        hit = ok & (imp > 0.08) & (imp > self.sq[:m])             # a bounce: squash along the impact
        self.sq[:m] = np.where(hit, imp, self.sq[:m])
        self.ax[:m] = np.where(hit, (np.abs(acc[:, 1]) > np.abs(acc[:, 0])).astype(int), self.ax[:m])
        self.vel[:m] = np.where(ok[:, None], self.vel[:m] * 0.4 + v * 0.6, 0)
        self.face[:m] = np.where(v[:, 0] < -0.8, -1, np.where(v[:, 0] > 0.8, 1, self.face[:m]))

    def scales(self, i: int, r: float, amount: float = 1.0) -> tuple[float, float]:
        if i >= len(self.vel):
            return 1.0, 1.0
        vx, vy = self.vel[i]
        st = min(0.18, math.hypot(vx, vy) / max(r, 4.0) * 0.12) * amount   # stretch along the motion
        sx = sy = 1.0
        if abs(vy) > abs(vx):
            sy, sx = sy + st, sx - st * 0.6
        else:
            sx, sy = sx + st, sy - st * 0.6
        q = self.sq[i] * amount
        if self.ax[i] == 1:
            sy, sx = sy - q, sx + q * 0.8
        else:
            sx, sy = sx - q, sy + q * 0.8
        return sx, sy


AUTO_FACES = (sprites.S_NEUTRAL, sprites.S_CONFIDENT, sprites.S_HAPPY, sprites.S_NEUTRAL, sprites.S_CONFIDENT,
              sprites.S_NEUTRAL, sprites.S_HAPPY)


def draw_characters(ctx: cairo.Context, rows: np.ndarray, style: Style,
                    pal: list[tuple[float, float, float]], part: str, motion: "Motion",
                    t: float, seed: int, alpha_scale: float = 1.0) -> None:
    """Every object is a sprite (engine/sprites.py): okra slices with faces by default,
    or the character / pose its row asks for. part "body" = soft colored blob for the glow layer."""
    if len(rows) == 0:
        return
    ext = rows.shape[1] > EXPR
    use = sprites.available()
    for i in range(len(rows)):
        x, y, r, c, a, fl = rows[i, X], rows[i, Y], rows[i, R], rows[i, COLOR], rows[i, ALPHA], rows[i, FLASH]
        a *= alpha_scale
        if r <= 0.3 or a <= 0.01:
            continue
        col = pal[int(c) % len(pal)]
        kind = int(rows[i, KIND]) if ext else sprites.SLICE
        if part == "body":                                     # glow: round things only, slices and
            if kind in (sprites.SLICE, sprites.TOKEN):         # tokens (a disc behind a character reads as a stain)
                ctx.set_source_rgba(*col, a)
                ctx.arc(x, y, r * (0.85 + 0.2 * fl), 0, TAU)
                ctx.fill()
            continue
        if not use:
            characters.draw(ctx, characters.variant_for(i, seed), x, y, r, t, col, a, fl, part, False,
                            style.look == "light")
            continue
        phase = (i * 0.618034 + seed * 0.1) % 1.0
        expr = int(rows[i, EXPR]) if ext else -1
        if kind == sprites.SLICE:
            h = 2.2 * r * (1 + 0.22 * fl)
            if h < 18:                                         # too small for a face: a clean dot
                ctx.arc(x, y, max(1.5, r * 1.05), 0, TAU)
                ctx.set_source_rgba(*col, a)
                ctx.fill_preserve()
                ctx.set_source_rgba(0, 0, 0, 0.55 * a)
                ctx.set_line_width(max(1.0, r * 0.25))
                ctx.stroke()
                continue
            if expr < 0:                                       # automatic face
                expr = AUTO_FACES[(i * 7 + seed) % len(AUTO_FACES)]
                if fl > 0.45:
                    expr = sprites.S_SCARED
                if a < 0.85:
                    expr = sprites.S_KO
            sx, sy = motion.scales(i, r)
            vx = motion.vel[i, 0] if i < len(motion.vel) else 0.0
            ang = max(-0.4, min(0.4, vx * 0.025)) + sprites.wobble(t, phase)
            sprites.draw(ctx, kind, expr, x, y, h, rgb=col, alpha=a, angle=ang, sx=sx, sy=sy, flash=fl * 0.8)
        else:
            sx, sy = motion.scales(i, r, 0.5)
            lock = expr >= sprites.LOCK
            expr = max(0, expr) % sprites.LOCK
            flip = kind == sprites.HERO and not lock and i < len(motion.face) and motion.face[i] < 0
            sprites.draw(ctx, kind, expr, x, y, 2 * r, rgb=col, alpha=a,
                         angle=sprites.wobble(t, phase, 0.05), sx=sx, sy=sy, flash=fl, t=t, phase=phase, flip=flip)


def draw_objects(ctx: cairo.Context, rows: np.ndarray, style: Style,
                 pal: list[tuple[float, float, float]], part: str = "all") -> None:
    """part: "body" (colored, goes in the trail/glow layer), "core" (highlight only) or "all"."""
    if len(rows) == 0:
        return
    order = np.argsort(rows[:, COLOR], kind="stable")      # batch by color
    for i in order:
        x, y, r, c, a, fl = rows[i, X], rows[i, Y], rows[i, R], rows[i, COLOR], rows[i, ALPHA], rows[i, FLASH]
        if r <= 0.3 or a <= 0:
            continue
        cr, cg, cb = pal[int(c) % len(pal)]
        rr = r * (1 + 0.35 * fl)
        body = part in ("body", "all")
        core = part in ("core", "all")
        if style.shape == "orb":
            if body:
                ctx.set_source_rgba(cr, cg, cb, a)
                ctx.arc(x, y, rr, 0, TAU)
                ctx.fill()
            if core:
                ctx.set_source_rgba(*_tint(cr, cg, cb), a * (0.55 + 0.45 * fl))
                ctx.arc(x, y, rr * 0.45, 0, TAU)
                ctx.fill()
        elif style.shape == "ring":
            if body:
                ctx.set_line_width(max(1.5, rr * 0.28))
                ctx.set_source_rgba(cr, cg, cb, a)
                ctx.arc(x, y, rr, 0, TAU)
                ctx.stroke()
            if core:
                ctx.set_source_rgba(cr, cg, cb, a * (0.35 + 0.6 * fl))
                ctx.arc(x, y, rr * 0.35, 0, TAU)
                ctx.fill()
        elif style.shape == "square":
            if body:
                ctx.set_source_rgba(cr, cg, cb, a)
                ctx.rectangle(round(x - rr), round(y - rr), round(2 * rr), round(2 * rr))
                ctx.fill()
            if core:
                ctx.set_source_rgba(*_tint(cr, cg, cb), a * (0.35 + 0.5 * fl))
                q = rr * 0.45
                ctx.rectangle(round(x - rr + q * 0.4), round(y - rr + q * 0.4), round(q), round(q))
                ctx.fill()
        elif style.shape == "bubble":
            if body:
                ctx.set_source_rgba(cr, cg, cb, a * 0.18)
                ctx.arc(x, y, rr, 0, TAU)
                ctx.fill()
                ctx.set_line_width(max(1.5, rr * 0.12))
                ctx.set_source_rgba(cr, cg, cb, a * 0.9)
                ctx.arc(x, y, rr, 0, TAU)
                ctx.stroke()
            if core:
                ctx.set_line_width(max(1.5, rr * 0.14))
                ctx.set_source_rgba(*_tint(cr, cg, cb), a * (0.55 + 0.4 * fl))
                ctx.arc(x, y, rr * 0.68, math.pi * 1.1, math.pi * 1.45)
                ctx.stroke()
        elif body:  # dot
            ctx.set_source_rgba(0, 0, 0, 0.10 * a)                 # soft shadow
            ctx.arc(x + rr * 0.12, y + rr * 0.22, rr, 0, TAU)
            ctx.fill()
            ctx.set_source_rgba(cr, cg, cb, a)
            ctx.arc(x, y, rr, 0, TAU)
            ctx.fill()


def draw_arena(ctx: cairo.Context, arena, color: tuple[float, float, float], k: float,
               light: bool) -> None:
    """Faint walls, so 'hitting the wall' is something the viewer can see."""
    x0, y0, x1, y1 = arena
    cr, cg, cb = color
    ctx.set_source_rgba(cr, cg, cb, 0.22 if light else 0.18)
    ctx.set_line_width(3 * k)
    rad = 18 * k
    ctx.new_sub_path()
    ctx.arc(x1 - rad, y0 + rad, rad, -math.pi / 2, 0)
    ctx.arc(x1 - rad, y1 - rad, rad, 0, math.pi / 2)
    ctx.arc(x0 + rad, y1 - rad, rad, math.pi / 2, math.pi)
    ctx.arc(x0 + rad, y0 + rad, rad, math.pi, 3 * math.pi / 2)
    ctx.close_path()
    ctx.stroke()


def draw_portals(ctx: cairo.Context, portals: list[tuple], color: tuple[float, float, float],
                 arena, k: float, t: float, light: bool) -> None:
    """Glowing segments on the walls: hitting one splits the object."""
    if not portals:
        return
    ax0, ay0, ax1, ay1 = arena
    cr, cg, cb = color
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for wall, c, half, fl in portals:
        if half <= 1:
            continue
        a = (0.55 if light else 0.7) + 0.15 * math.sin(t * 5 + wall) + 0.3 * fl
        if wall == 0:
            pts = (ax0, ay0 + c - half, ax0, ay0 + c + half)
        elif wall == 1:
            pts = (ax1, ay0 + c - half, ax1, ay0 + c + half)
        elif wall == 2:
            pts = (ax0 + c - half, ay0, ax0 + c + half, ay0)
        else:
            pts = (ax0 + c - half, ay1, ax0 + c + half, ay1)
        ctx.set_line_width((10 + 10 * fl) * k)
        ctx.set_source_rgba(cr, cg, cb, min(1.0, a))
        ctx.move_to(pts[0], pts[1])
        ctx.line_to(pts[2], pts[3])
        ctx.stroke()


def draw_ripples(ctx: cairo.Context, ripples: list[tuple[float, float, float, int]], t: float,
                 pal, light: bool, k: float = 1.0) -> None:
    life = 0.7
    for (t0, x, y, c) in ripples:
        u = (t - t0) / life
        if not 0 <= u <= 1:
            continue
        cr, cg, cb = pal[c % len(pal)]
        ctx.set_line_width((4 * (1 - u) + 1) * k)
        ctx.set_source_rgba(cr, cg, cb, (1 - u) ** 2 * (0.5 if light else 0.8))
        ctx.arc(x, y, (20 + 160 * (1 - (1 - u) ** 2)) * k, 0, TAU)
        ctx.stroke()


# ------------------------------------------------------------------- text
def _font_for(text: str, style: Style) -> str:
    """Style fonts have no Hangul: Korean hooks use Malgun Gothic (ships with Windows)."""
    return "Malgun Gothic" if any("가" <= c <= "힣" for c in text) else style.font


def _text_centered(ctx: cairo.Context, text: str, cx: float, y: float, size: float,
                   style: Style, alpha: float, bold: bool = True) -> None:
    """Outlined game-font label; `y` is the baseline (kept from the toy-font version)."""
    _, _, cap = gametext.metrics(size)
    gametext.draw(ctx, text, cx, y - cap / 2, size, style.rgb("text_color"), style.rgb("text_shadow"), alpha)


HOOK_END = 3.9          # rules with their own on-screen text: hook fades out here
HOOK_SHRINK = (2.4, 2.8)   # other rules: the big hook shrinks into a top banner that stays
BANNER_SCALE, BANNER_Y = 0.58, 0.135
CTA_SECONDS = 2.6          # comment call-to-action card over the last seconds
CTA_Y = 0.70               # above TikTok's caption/buttons area
COVER_END = 0.6         # the cover card (climax frame + hook) opens the video...
COVER_FADE = 0.25       # ...then dissolves into the real start
COVER_MS = 250          # frame TikTok uses as the thumbnail (inside the cover card)


def _wrap(hook: str, style: Style) -> list[str]:
    lines = []
    limit = 11 if _font_for(hook, style) == "Malgun Gothic" else 18   # Hangul glyphs are wider
    for raw in hook.split("\n"):
        cur = ""
        for word in raw.split():
            if cur and len(cur) + 1 + len(word) > limit:
                lines.append(cur)
                cur = word
            else:
                cur = f"{cur} {word}".strip()
        lines.append(cur)
    return lines


def _lum(c) -> float:
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def draw_hook_card(ctx: cairo.Context, hook: str, style: Style, w: int, h: int, alpha: float,
                   big: bool = False, scale: float = 1.0, y_frac: float = 0.33) -> None:
    """The hook as bold caption 'stickers' in the game font: one rounded box per line in
    the style's accent color, with a darker rim and a glossy top, high-contrast text."""
    if alpha <= 0:
        return
    k = w / 1080
    lines = _wrap(hook, style)
    size = (104 if big else 94) * k
    widest = max(gametext.width(ctx, line, size) for line in lines)
    size *= min(1.0, 0.80 * w / max(1.0, widest)) * scale
    box = style.rgb("accent")
    if _lum(box) > 0.55:
        ink = tuple(v * 0.18 for v in style.rgb("bg_top"))
    else:
        ink = (1.0, 1.0, 1.0)
    asc, desc, cap = gametext.metrics(size)
    pad_x, pad_y = size * 0.36, size * 0.24
    line_h = size * 1.30
    top = h * y_frac - len(lines) * line_h / 2
    for i, line in enumerate(lines):
        tw = gametext.width(ctx, line, size)
        bx = (w - tw) / 2 - pad_x
        by = top + i * line_h
        bw, bh = tw + 2 * pad_x, cap + 2 * pad_y + size * 0.12
        rad = bh * 0.32
        tilt = (-0.018 if i % 2 == 0 else 0.014) if big else 0.0
        ctx.save()
        ctx.translate(w / 2, by + bh / 2)
        ctx.rotate(tilt)
        ctx.translate(-w / 2, -(by + bh / 2))
        _rounded(ctx, bx + 5 * k, by + 10 * k, bw, bh, rad)          # drop shadow
        ctx.set_source_rgba(0, 0, 0, 0.32 * alpha)
        ctx.fill()
        _rounded(ctx, bx, by, bw, bh, rad)                             # the sticker, lit from the top
        g = cairo.LinearGradient(0, by, 0, by + bh)
        g.add_color_stop_rgba(0, *[v + (1 - v) * 0.22 for v in box], 0.98 * alpha)
        g.add_color_stop_rgba(1, *[v * 0.82 for v in box], 0.98 * alpha)
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgba(*[v * 0.55 for v in box], 0.9 * alpha)  # darker rim
        ctx.set_line_width(4 * k)
        ctx.stroke()
        _rounded(ctx, bx + bh * 0.18, by + bh * 0.1, bw - bh * 0.36, bh * 0.3, bh * 0.15)   # gloss
        ctx.set_source_rgba(1, 1, 1, 0.16 * alpha)
        ctx.fill()
        ctx.new_path()
        gametext.path(ctx, line, (w - tw) / 2, by + bh / 2 + cap / 2, size)
        ctx.set_source_rgba(*ink, alpha)
        ctx.fill()
        ctx.restore()


def _rounded(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def draw_overlay(ctx: cairo.Context, tl: Timeline, f: int, style: Style, hook: str,
                 pulse: float = 0.0, pops: list[tuple[float, float, float]] = (), cta: str = "") -> None:
    t = f / tl.fps
    left = tl.duration - t
    if cta and left < CTA_SECONDS:         # pops in, slightly bigger first, then settles
        u = min(1.0, (CTA_SECONDS - left) / 0.3)
        draw_hook_card(ctx, cta, style, tl.width, tl.height, u, big=True,
                       scale=0.72 * (1.0 + 0.15 * (1.0 - u)), y_frac=CTA_Y)
    # battles/illusions write their own text: get out of the way (a rule with "hook_banner", the
    # counting series, keeps its hook as the title at the top instead)
    if "_decor_state" in tl.meta and not tl.meta.get("hook_banner"):
        if t < HOOK_END:                   # fully visible from frame 0 (continues the cover card)
            a = 1.0 if t < HOOK_END - 0.5 else max(0.0, (HOOK_END - t) / 0.5)
            draw_hook_card(ctx, hook, style, tl.width, tl.height, a)
        return
    # the question stays on screen the whole time: whoever lands mid-video knows what to wait for
    u = min(1.0, max(0.0, (t - HOOK_SHRINK[0]) / (HOOK_SHRINK[1] - HOOK_SHRINK[0])))
    u = u * u * (3 - 2 * u)
    draw_hook_card(ctx, hook, style, tl.width, tl.height, 1.0,
                   scale=1.0 + (BANNER_SCALE - 1.0) * u, y_frac=0.33 + (BANNER_Y - 0.33) * u)
    # No numbers on screen (counters, %, "+1"): the animation alone carries the story.


def cover_frame_index(tl: Timeline) -> int:
    """The busiest moment before the finale (never the winner banner / final collapse)."""
    n = tl.n_frames
    if "cover_at" in tl.meta:              # the rule knows better (the counting series: mid-pour, no spoiler)
        return int(np.clip(tl.meta["cover_at"] * tl.fps, 0, n - 1))
    lo = int(n * 0.35)
    hi = max(lo + 1, min(int(n * 0.80), int((tl.duration - 7.0) * tl.fps)))
    if hi <= lo:
        return lo
    # most okra slices on screen (area-weighted), then the rule's own intensity
    busy = np.array([float((np.clip(fr[:, ALPHA], 0, 1) * np.minimum(fr[:, R], 60.0)).sum()) if len(fr) else 0.0
                     for fr in tl.frames[lo:hi]])
    busy /= max(1e-6, busy.max())
    seg = busy + 0.3 * np.asarray(tl.intensity[lo:hi], float)
    return lo + int(np.argmax(seg + np.linspace(0, 1e-3, seg.size)))   # ties -> later


# --------------------------------------------------------------- pipeline
class Juice:
    """Game feel driven by the sound events: confetti bursts and a "puf" where something
    pops, a comic impact star and screen shake on big moments."""

    def __init__(self, tl: Timeline, pal, rng: np.random.Generator, k: float):
        ax0, ay0, ax1, ay1 = tl.arena or (0, 0, tl.width, tl.height)
        strong = 0.6 if tl.meta.get("juice") else 1.15          # arcade formats shake on every big hit
        self.k = k
        self.pal = pal
        self.rng = rng
        self.events = []
        last = -1.0
        for e in tl.events:
            big = e.kind == "implode" or (e.kind in ("pop", "spawn") and e.strength >= strong)
            if e.kind == "pop" or big:
                if e.kind == "pop" and not big and e.t - last < 0.06:
                    continue
                self.events.append((e.t, ax0 + e.x * (ax1 - ax0), ay0 + e.y * (ay1 - ay0), e.kind, e.strength, big))
                last = e.t
        self.i = 0
        self.parts = np.zeros((0, 8))       # x, y, vx, vy, born, life, color index, spin
        self.puffs: list[tuple[float, float, float, float]] = []    # t, x, y, size
        self.impacts: list[tuple[float, float, float, float]] = []
        self.shake_t, self.shake_a = -10.0, 0.0
        self.phase = float(rng.uniform(0, 100))

    def advance(self, t: float) -> None:
        k = self.k
        while self.i < len(self.events) and self.events[self.i][0] <= t:
            et, x, y, kind, strength, big = self.events[self.i]
            self.i += 1
            if kind == "pop":
                n = int(8 + 6 * min(2.0, strength))
                ang = self.rng.uniform(0, TAU, n)
                sp = self.rng.uniform(260, 720, n) * k * (0.8 + 0.3 * min(2.0, strength))
                new = np.column_stack([np.full(n, x), np.full(n, y), np.cos(ang) * sp, np.sin(ang) * sp - 220 * k,
                                       np.full(n, et), self.rng.uniform(0.4, 0.75, n),
                                       self.rng.integers(0, len(self.pal), n), self.rng.uniform(-9, 9, n)])
                self.parts = np.vstack([self.parts, new])[-400:]
                self.puffs.append((et, x, y, (70 + 40 * min(2.0, strength)) * k))
            if big:
                a = (16 if kind == "implode" else 7 + 7 * min(1.5, strength)) * k
                if a >= self.shake_a * math.exp(-(t - self.shake_t) * 14):
                    self.shake_t, self.shake_a = et, a
                if kind != "implode":
                    self.impacts.append((et, x, y, (150 + 60 * min(1.5, strength)) * k))
        self.puffs = [p for p in self.puffs if t - p[0] < 0.4][-12:]
        self.impacts = [p for p in self.impacts if t - p[0] < 0.25][-4:]
        if len(self.parts):
            self.parts = self.parts[t - self.parts[:, 4] < self.parts[:, 5]]

    def draw(self, ctx: cairo.Context, t: float) -> None:
        k = self.k
        for (pt, x, y, size) in self.impacts:                    # comic impact star, quick
            u = (t - pt) / 0.25
            sprites.draw(ctx, sprites.PROP, sprites.P_IMPACT, x, y, size * (0.6 + 0.6 * u), alpha=1 - u,
                         angle=pt * 7)
        for (pt, x, y, size) in self.puffs:                      # "puf" cloud where it popped
            u = (t - pt) / 0.4
            sprites.draw(ctx, sprites.PROP, sprites.P_PUFF, x, y, size * (0.5 + 0.7 * u), alpha=0.85 * (1 - u) ** 1.5)
        if len(self.parts):
            dt = t - self.parts[:, 4]
            xs = self.parts[:, 0] + self.parts[:, 2] * dt
            ys = self.parts[:, 1] + self.parts[:, 3] * dt + 0.5 * 1500 * k * dt ** 2
            for j in range(len(self.parts)):
                life = 1 - dt[j] / self.parts[j, 5]
                cr, cg, cb = self.pal[int(self.parts[j, 6]) % len(self.pal)]
                ctx.save()
                ctx.translate(xs[j], ys[j])
                ctx.rotate(self.parts[j, 7] * dt[j])
                sz = 9 * k * (0.6 + 0.4 * life)
                ctx.rectangle(-sz, -sz * 0.55, 2 * sz, 1.1 * sz)    # confetti
                ctx.set_source_rgba(cr, cg, cb, min(1.0, life * 1.6))
                ctx.fill_preserve()
                ctx.set_source_rgba(0, 0, 0, 0.35 * life)
                ctx.set_line_width(1.5 * k)
                ctx.stroke()
                ctx.restore()

    def shake(self, t: float) -> tuple[float, float]:
        a = self.shake_a * math.exp(-(t - self.shake_t) * 14)
        if a < 0.6:
            return 0.0, 0.0
        q = (t + self.phase) * 70
        return a * math.sin(q), a * math.cos(q * 1.3)


class _Painter:
    """Renders frame f of a timeline (stateful: trails, glow, ripples, angles)."""

    def __init__(self, tl: Timeline, style: Style, rng: np.random.Generator, bg: np.ndarray, char_seed: int):
        self.tl, self.style, self.rng, self.bg = tl, style, rng, bg
        w, h = tl.width, tl.height
        self.w, self.h = w, h
        # a rule may add colours after the style's own (the series' golden slices)
        self.pal = style.palette_rgb() + [tuple(c) for c in tl.meta.get("extra_colors", [])]
        self.dark = style.look == "dark"
        self.light_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        self.light_ctx = cairo.Context(self.light_surf)
        self.light_ctx.set_source_rgb(0, 0, 0)
        self.light_ctx.paint()
        self.light_arr = np.ndarray((h, w, 4), np.uint8, self.light_surf.get_data())
        self.frame = np.empty((h, w, 4), np.uint8)
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_ARGB32, w)
        assert stride == w * 4
        self.frame_surf = cairo.ImageSurface.create_for_data(memoryview(self.frame), cairo.FORMAT_ARGB32,
                                                             w, h, stride)
        self.frame_ctx = cairo.Context(self.frame_surf)
        self.arena = tl.arena or (0, 0, w, h)
        ax0, ay0, ax1, ay1 = self.arena
        self.spawns = [(e.t, ax0 + e.x * (ax1 - ax0), ay0 + e.y * (ay1 - ay0))
                       for e in tl.events if e.kind in ("spawn", "pop")]
        self.text_rgb = style.rgb("accent") if self.dark else style.rgb("text_color")
        self.pops = [(e.t, ax0 + e.x * (ax1 - ax0), ay0 + e.y * (ay1 - ay0))
                     for e in tl.events if e.kind == "spawn"][:10] if tl.meta.get("pop_label", "+1") else []
        self.spawn_i = 0
        self.accent = style.rgb("accent")
        self.last_count, self.last_change = tl.counts[0], -10.0
        self.ripples: list[tuple[float, float, float, int]] = []
        self.small = (w // 4, h // 4)
        self.k = w / 1080
        self.max_jump = 0.15 * w
        self.motion = Motion()
        self.juice = Juice(tl, self.pal, np.random.default_rng(char_seed), self.k)
        self.char_seed = char_seed
        self.cta = ""                 # end-of-video comment ask (set by render_video)

    def paint(self, f: int, hook: str | None) -> np.ndarray:
        tl, style, pal, k = self.tl, self.style, self.pal, self.k
        frame, frame_ctx, frame_surf = self.frame, self.frame_ctx, self.frame_surf
        light_ctx = self.light_ctx
        arena = self.arena
        t = f / tl.fps
        while self.spawn_i < len(self.spawns) and self.spawns[self.spawn_i][0] <= t:
            st, sx, sy = self.spawns[self.spawn_i]
            self.ripples.append((st, sx, sy, int(self.rng.integers(len(pal)))))
            self.spawn_i += 1
        self.ripples = [r for r in self.ripples if t - r[0] <= 0.7]
        rows = tl.frames[f]
        prev = tl.frames[f - 1] if f > 0 else None
        self.juice.advance(t)
        inten = float(tl.intensity[f])
        self.motion.update(rows, prev, self.max_jump)
        angles = self.motion
        portals = tl.portals[f] if tl.portals else []
        if tl.counts[f] != self.last_count:
            self.last_count, self.last_change = tl.counts[f], t
        pulse = math.exp(-(t - self.last_change) * 9)

        if self.dark:
            light_ctx.set_operator(cairo.OPERATOR_OVER)
            # shorter trails when crowded, so the climax stays readable
            fade = style.trail_fade + (0.45 - style.trail_fade) * inten ** 1.5
            fade = max(fade, tl.meta.get("trail_fade_min", 0.0))   # big objects: short trails
            fade = max(fade, 0.30)        # characters: short ghost so their shapes stay readable
            light_ctx.set_source_rgba(0, 0, 0, fade)
            light_ctx.paint()
            if style.ripple:
                draw_ripples(light_ctx, self.ripples, t, pal, light=False, k=k)
            draw_portals(light_ctx, portals, self.accent, arena, k, t, light=False)
            if tl.trail_decor:
                tl.trail_decor(light_ctx, f, t, False, k)
            # faint copy in the light layer = soft glow + short ghost trail only;
            # the character itself is drawn crisp on top (below), so it stays readable
            draw_characters(light_ctx, rows, style, pal, "body", angles, t, self.char_seed, alpha_scale=0.25)
            self.light_surf.flush()
            np.copyto(frame, self.bg)
            cv2.add(frame, self.light_arr, dst=frame)
            if style.glow > 0:
                sm = cv2.resize(self.light_arr, self.small, interpolation=cv2.INTER_AREA)
                # sigma is in quarter-resolution pixels (x4 on screen)
                sm = cv2.GaussianBlur(sm, (0, 0), style.glow_sigma)
                big = cv2.resize(sm, (self.w, self.h), interpolation=cv2.INTER_LINEAR)
                boost = style.glow * (1.0 - 0.6 * inten) * tl.meta.get("glow_scale", 1.0)
                cv2.add(frame, cv2.convertScaleAbs(big, alpha=boost), dst=frame)
            frame_surf.mark_dirty()
            if tl.arena:
                draw_arena(frame_ctx, arena, self.text_rgb, k, light=False)
            if tl.decor:
                tl.decor(frame_ctx, f, t, False, k)
            draw_characters(frame_ctx, rows, style, pal, "all", angles, t, self.char_seed)
            self.juice.draw(frame_ctx, t)
            if tl.hud:
                tl.hud(frame_ctx, f, t, not self.dark, k)
        else:
            np.copyto(frame, self.bg)
            frame_surf.mark_dirty()
            if style.ripple:
                draw_ripples(frame_ctx, self.ripples, t, pal, light=True, k=k)
            if tl.arena:
                draw_arena(frame_ctx, arena, self.text_rgb, k, light=True)
            draw_portals(frame_ctx, portals, self.accent, arena, k, t, light=True)
            if tl.decor:
                tl.decor(frame_ctx, f, t, True, k)
            if tl.trail_decor:
                tl.trail_decor(frame_ctx, f, t, True, k)
            draw_characters(frame_ctx, rows, style, pal, "all", angles, t, self.char_seed)
            self.juice.draw(frame_ctx, t)
            if tl.hud:
                tl.hud(frame_ctx, f, t, not self.dark, k)

        dx, dy = self.juice.shake(t)
        if dx or dy:
            frame_surf.flush()
            m = np.float32([[1, 0, dx], [0, 1, dy]])
            np.copyto(frame, cv2.warpAffine(frame, m, (self.w, self.h), borderMode=cv2.BORDER_REPLICATE))
            frame_surf.mark_dirty()
        if hook is not None:
            draw_overlay(frame_ctx, tl, f, style, hook, pulse, self.pops, cta=self.cta)
        frame_surf.flush()
        frame[..., 3] = 255
        return frame


def make_cover(tl: Timeline, style: Style, rng: np.random.Generator, bg: np.ndarray, char_seed: int) -> np.ndarray:
    """Climax frame behind a soft scrim (the hook card is drawn on top while rendering, so the
    text never doubles during the dissolve). Trails/glow need history: ~2 s are painted first."""
    peak = cover_frame_index(tl)
    p = _Painter(tl, style, rng, bg, char_seed)
    img = None
    for f in range(max(0, peak - 2 * tl.fps), peak + 1):
        img = p.paint(f, None)
    out = img.copy()
    w, h = tl.width, tl.height
    surf = cairo.ImageSurface.create_for_data(memoryview(out), cairo.FORMAT_ARGB32, w, h, w * 4)
    ctx = cairo.Context(surf)
    grad = cairo.LinearGradient(0, 0, 0, h)                  # soft scrim: the text area pops
    grad.add_color_stop_rgba(0.0, 0, 0, 0, 0.30)
    grad.add_color_stop_rgba(0.45, 0, 0, 0, 0.12)
    grad.add_color_stop_rgba(1.0, 0, 0, 0, 0.0)
    ctx.set_source(grad)
    ctx.paint()
    surf.flush()
    out[..., 3] = 255
    return out


def render_video(tl: Timeline, style: Style, rng: np.random.Generator, audio_path: str,
                 out_path: str, hook: str, crf: int = 23, preset: str = "medium",
                 progress=None, cover: bool = True, cta: str = "") -> dict:
    w, h, fps = tl.width, tl.height, tl.fps
    bg = make_background(style, w, h, rng)
    brand = sprites.background(tl.meta["brand_bg"], w, h) if tl.meta.get("brand_bg") else None
    if brand is not None:                         # arcade formats: logo-style backdrop
        bg = brand
    char_seed = int(rng.integers(1 << 30))
    cover_img = None
    if cover:
        cover_img = make_cover(tl, style, np.random.default_rng(int(rng.integers(1 << 30))), bg, char_seed)

    cmd = [get_ffmpeg_exe(), "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
           "-i", audio_path,
           "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-shortest",
           "-movflags", "+faststart", out_path]
    err_path = out_path + ".ffmpeg.log"                     # pythonw has no console: keep ffmpeg's errors
    err = open(err_path, "w", encoding="utf-8", errors="replace")
    # pythonw has no console, so Windows would open a new console window per child: suppress it
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=err,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    painter = _Painter(tl, style, rng, bg, char_seed)
    painter.cta = cta
    try:
        for f in range(tl.n_frames):
            t = f / fps
            if cover_img is not None and t < COVER_END + COVER_FADE:
                frame = painter.paint(f, None)                 # scene only...
                u = 1.0 if t < COVER_END else 1.0 - (t - COVER_END) / COVER_FADE
                cv2.addWeighted(cover_img, u, frame, 1.0 - u, 0, dst=frame)
                painter.frame_surf.mark_dirty()
                draw_overlay(painter.frame_ctx, tl, f, style, hook, cta=cta)   # ...one crisp hook card on top
                painter.frame_surf.flush()
                frame[..., 3] = 255
            else:
                frame = painter.paint(f, hook)
            proc.stdin.write(frame.tobytes())
            if progress and f % fps == 0:
                progress(f, tl.n_frames)
    except BrokenPipeError:
        pass                                                  # ffmpeg died: report its own message below
    finally:
        try:
            proc.stdin.close()
        except OSError:
            pass
        ret = proc.wait()
        err.close()
    msg = Path(err_path).read_text(encoding="utf-8", errors="replace").strip()
    Path(err_path).unlink(missing_ok=True)
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with code {ret}: {msg[-300:] or 'no message'}")
    return {"cover_ms": COVER_MS if cover_img is not None else 1500}
