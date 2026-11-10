"""Frame renderer: Timeline + Style -> raw BGRA frames piped into FFmpeg.

Dark styles: objects are drawn on a black "light" layer with fading trails,
blurred for glow, then added on top of the background (additive light).
Light styles: objects are painted directly on the paper background.
"""
from __future__ import annotations

import math
import subprocess

import cairo
import cv2
import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

from .mechanics.base import ALPHA, COLOR, FLASH, R, X, Y, Timeline
from . import characters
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


def draw_characters(ctx: cairo.Context, rows: np.ndarray, style: Style,
                    pal: list[tuple[float, float, float]], part: str, angles: np.ndarray,
                    t: float, seed: int, alpha_scale: float = 1.0) -> None:
    """Quiabos and mocassins (see engine/characters.py), oriented along their motion."""
    if len(rows) == 0:
        return
    outline = style.shape in ("ring", "bubble")
    light = style.look == "light"
    for i in range(len(rows)):
        x, y, r, c, a, fl = rows[i, X], rows[i, Y], rows[i, R], rows[i, COLOR], rows[i, ALPHA], rows[i, FLASH]
        kind, variant = characters.kind_for(i, seed)
        characters.draw(ctx, kind, variant, x, y, r, float(angles[i]), pal[int(c) % len(pal)], a * alpha_scale, fl,
                        part, outline, light, spin=t * 1.4 + i * 0.7)


def update_angles(angles: np.ndarray, rows: np.ndarray, prev: np.ndarray | None,
                  max_jump: float) -> np.ndarray:
    """Heading of each object, smoothed, from last frame's displacement."""
    n = len(rows)
    if len(angles) < n:                                    # newborns start with a varied heading
        extra = np.array([(i * 2.399963) % (2 * math.pi) for i in range(len(angles), n)])
        angles = np.concatenate([angles, extra])
    if prev is not None and len(prev):
        m = min(n, len(prev))
        dx = rows[:m, X] - prev[:m, X]
        dy = rows[:m, Y] - prev[:m, Y]
        dist = np.hypot(dx, dy)
        moving = (dist > 0.6) & (dist < max_jump)
        target = np.arctan2(dy, dx)
        diff = (target - angles[:m] + math.pi) % (2 * math.pi) - math.pi
        angles[:m] = np.where(moving, angles[:m] + diff * 0.35, angles[:m])
    return angles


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
    ctx.select_font_face(_font_for(text, style), cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ext = ctx.text_extents(text)
    x = cx - ext.width / 2 - ext.x_bearing
    ctx.move_to(x, y)
    ctx.text_path(text)
    sr, sg, sb = style.rgb("text_shadow")
    ctx.set_source_rgba(sr, sg, sb, alpha * 0.9)
    ctx.set_line_width(size * 0.14)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke_preserve()
    tr, tg, tb = style.rgb("text_color")
    ctx.set_source_rgba(tr, tg, tb, alpha)
    ctx.fill()


def draw_overlay(ctx: cairo.Context, tl: Timeline, f: int, style: Style, hook: str,
                 pulse: float = 0.0, pops: list[tuple[float, float, float]] = ()) -> None:
    w, h = tl.width, tl.height
    k = w / 1080
    t = f / tl.fps
    # hook: first ~3.2 s, gentle pop-in and fade
    if t < 3.4:
        a = min(1.0, t / 0.25) * (1.0 if t < 2.9 else max(0.0, (3.4 - t) / 0.5))
        lines = []
        limit = 11 if _font_for(hook, style) == "Malgun Gothic" else 20   # Hangul glyphs are wider
        for raw in hook.split("\n"):                 # word-wrap long lines
            cur = ""
            for word in raw.split():
                if cur and len(cur) + 1 + len(word) > limit:
                    lines.append(cur)
                    cur = word
                else:
                    cur = f"{cur} {word}".strip()
            lines.append(cur)
        size = 88 * k
        ctx.select_font_face(_font_for(hook, style), cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(size)
        widest = max(ctx.text_extents(line).width for line in lines)
        size *= min(1.0, 0.84 * w / max(1.0, widest))          # auto-fit long lines
        for i, line in enumerate(lines):
            _text_centered(ctx, line, w / 2, h * 0.30 + i * size * 1.12, size, style, a)
    # No numbers on screen (counters, %, "+1"): the animation alone carries the story.


# --------------------------------------------------------------- pipeline
def render_video(tl: Timeline, style: Style, rng: np.random.Generator, audio_path: str,
                 out_path: str, hook: str, crf: int = 23, preset: str = "medium",
                 progress=None) -> None:
    w, h, fps = tl.width, tl.height, tl.fps
    pal = style.palette_rgb()
    bg = make_background(style, w, h, rng)
    dark = style.look == "dark"

    cmd = [get_ffmpeg_exe(), "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
           "-i", audio_path,
           "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-shortest",
           "-movflags", "+faststart", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    light_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    light_ctx = cairo.Context(light_surf)
    light_ctx.set_source_rgb(0, 0, 0)
    light_ctx.paint()
    light_arr = np.ndarray((h, w, 4), np.uint8, light_surf.get_data())

    frame = np.empty((h, w, 4), np.uint8)
    stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_ARGB32, w)
    assert stride == w * 4
    frame_surf = cairo.ImageSurface.create_for_data(memoryview(frame), cairo.FORMAT_ARGB32, w, h, stride)
    frame_ctx = cairo.Context(frame_surf)

    arena = tl.arena or (0, 0, w, h)
    ax0, ay0, ax1, ay1 = arena
    spawns = [(e.t, ax0 + e.x * (ax1 - ax0), ay0 + e.y * (ay1 - ay0))
              for e in tl.events if e.kind in ("spawn", "pop")]
    text_rgb = style.rgb("accent") if dark else style.rgb("text_color")
    pops = [(e.t, ax0 + e.x * (ax1 - ax0), ay0 + e.y * (ay1 - ay0))
            for e in tl.events if e.kind == "spawn"][:10] if tl.meta.get("pop_label", "+1") else []
    spawn_i = 0
    accent = style.rgb("accent")
    last_count, last_change = tl.counts[0], -10.0
    ripples: list[tuple[float, float, float, int]] = []
    small = (w // 4, h // 4)
    k = w / 1080
    max_jump = 0.15 * w
    angles = np.zeros(0)
    char_seed = int(rng.integers(1 << 30))

    try:
        for f in range(tl.n_frames):
            t = f / fps
            while spawn_i < len(spawns) and spawns[spawn_i][0] <= t:
                st, sx, sy = spawns[spawn_i]
                ripples.append((st, sx, sy, int(rng.integers(len(pal)))))
                spawn_i += 1
            ripples = [r for r in ripples if t - r[0] <= 0.7]
            rows = tl.frames[f]
            prev = tl.frames[f - 1] if f > 0 else None
            inten = float(tl.intensity[f])
            angles = update_angles(angles, rows, prev, max_jump)
            portals = tl.portals[f] if tl.portals else []
            if tl.counts[f] != last_count:
                last_count, last_change = tl.counts[f], t
            pulse = math.exp(-(t - last_change) * 9)

            if dark:
                light_ctx.set_operator(cairo.OPERATOR_OVER)
                # shorter trails when crowded, so the climax stays readable
                fade = style.trail_fade + (0.45 - style.trail_fade) * inten ** 1.5
                fade = max(fade, tl.meta.get("trail_fade_min", 0.0))   # big objects: short trails
                fade = max(fade, 0.30)        # characters: short ghost so their shapes stay readable
                light_ctx.set_source_rgba(0, 0, 0, fade)
                light_ctx.paint()
                if style.ripple:
                    draw_ripples(light_ctx, ripples, t, pal, light=False, k=k)
                draw_portals(light_ctx, portals, accent, arena, k, t, light=False)
                if tl.trail_decor:
                    tl.trail_decor(light_ctx, f, t, False, k)
                # (no ribbon streaks: with okra/moccasin shapes they read as sticks)
                # faint copy in the light layer = soft glow + short ghost trail only;
                # the character itself is drawn crisp on top (below), so it stays readable
                draw_characters(light_ctx, rows, style, pal, "body", angles, t, char_seed, alpha_scale=0.25)
                light_surf.flush()
                np.copyto(frame, bg)
                cv2.add(frame, light_arr, dst=frame)
                if style.glow > 0:
                    sm = cv2.resize(light_arr, small, interpolation=cv2.INTER_AREA)
                    # sigma is in quarter-resolution pixels (x4 on screen)
                    sm = cv2.GaussianBlur(sm, (0, 0), style.glow_sigma)
                    big = cv2.resize(sm, (w, h), interpolation=cv2.INTER_LINEAR)
                    boost = style.glow * (1.0 - 0.6 * inten) * tl.meta.get("glow_scale", 1.0)
                    cv2.add(frame, cv2.convertScaleAbs(big, alpha=boost), dst=frame)
                frame_surf.mark_dirty()
                if tl.arena:
                    draw_arena(frame_ctx, arena, text_rgb, k, light=False)
                if tl.decor:
                    tl.decor(frame_ctx, f, t, False, k)
                draw_characters(frame_ctx, rows, style, pal, "all", angles, t, char_seed)
            else:
                np.copyto(frame, bg)
                frame_surf.mark_dirty()
                if style.ripple:
                    draw_ripples(frame_ctx, ripples, t, pal, light=True, k=k)
                if tl.arena:
                    draw_arena(frame_ctx, arena, text_rgb, k, light=True)
                draw_portals(frame_ctx, portals, accent, arena, k, t, light=True)
                if tl.decor:
                    tl.decor(frame_ctx, f, t, True, k)
                if tl.trail_decor:
                    tl.trail_decor(frame_ctx, f, t, True, k)
                draw_characters(frame_ctx, rows, style, pal, "all", angles, t, char_seed)

            draw_overlay(frame_ctx, tl, f, style, hook, pulse, pops)
            frame_surf.flush()
            frame[..., 3] = 255
            proc.stdin.write(frame.tobytes())
            if progress and f % fps == 0:
                progress(f, tl.n_frames)
    finally:
        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with code {ret}")
