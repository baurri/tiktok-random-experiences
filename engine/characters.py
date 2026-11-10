"""Quiabo Mocassim characters: every moving object is an okra SLICE (the
star-shaped cross-section of a quiabo), drawn as vectors in the style's
palette. Round like a ball, so it fits every physics rule, but unmistakably ours.

Each object gets a stable variant: number of lobes (4-8), how star-shaped or
round it is, seed shape, rim thickness and spin speed.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import cairo

TAU = 2 * math.pi


@dataclass(frozen=True)
class Slice:
    lobes: int          # 4..8 sides
    depth: float        # inner/outer radius of the skin: 0.80 = starry, 0.97 = almost round
    seed_oval: bool     # round or teardrop-ish seeds
    rim: float          # skin thickness (fraction of radius)
    spin: float         # radians per second (sign = direction)
    phase: float


def variant_for(index: int, seed: int = 0) -> Slice:
    h = (index * 2654435761 + seed * 40503 + 12345) & 0xFFFFFFFF
    lobes = 4 + (h >> 3) % 5
    depth = (0.80, 0.86, 0.91, 0.96)[(h >> 9) % 4]
    seed_oval = bool((h >> 13) & 1)
    rim = (0.16, 0.22, 0.28)[(h >> 15) % 3]
    spin = (0.25 + ((h >> 18) % 7) * 0.12) * (1 if (h >> 22) & 1 else -1)
    phase = ((h >> 24) % 360) * math.pi / 180
    return Slice(lobes, depth, seed_oval, rim, spin, phase)


def _shade(c, k):
    return tuple(max(0.0, min(1.0, v * k)) for v in c)


def _tint(c, amount=0.6):
    return tuple(v + (1 - v) * amount for v in c)


def _star(ctx, ro, n, depth):
    """Okra outline: n rounded lobes (smooth polar curve, no straight sides).
    depth = valley radius / lobe radius (0.80 starry ... 0.96 almost round)."""
    steps = max(60, n * 16)
    for k in range(steps + 1):
        th = k * TAU / steps - math.pi / 2
        lobe = ((1 + math.cos(n * (th + math.pi / 2))) / 2) ** 0.55   # broad, rounded lobes
        rad = ro * (depth + (1 - depth) * lobe)
        x, y = rad * math.cos(th), rad * math.sin(th)
        if k == 0:
            ctx.move_to(x, y)
        else:
            ctx.line_to(x, y)
    ctx.close_path()


def draw(ctx: cairo.Context, v: Slice, x: float, y: float, r: float, t: float, color,
         alpha: float, flash: float, part: str, outline: bool, light: bool) -> None:
    """part: "body" (silhouette, for the glow layer), "core" (flesh, chambers, seeds) or "all"."""
    if r <= 0.3 or alpha <= 0:
        return
    rr = r * 1.05 * (1 + 0.22 * flash)
    body = part in ("body", "all")
    core = part in ("core", "all")
    detail = _shade(color, 0.55)
    lw = max(1.0, rr * 0.07)

    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(v.phase + v.spin * t)

    if body:
        if light:                                          # soft shadow on paper
            ctx.save()
            ctx.translate(rr * 0.08, rr * 0.16)
            _star(ctx, rr, v.lobes, v.depth)
            ctx.set_source_rgba(0, 0, 0, 0.10 * alpha)
            ctx.fill()
            ctx.restore()
        _star(ctx, rr, v.lobes, v.depth)                   # the green skin (in palette color)
        if outline:
            ctx.set_source_rgba(*color, 0.22 * alpha)
            ctx.fill_preserve()
            ctx.set_line_width(lw * 1.6)
            ctx.set_source_rgba(*color, alpha)
            ctx.stroke()
        else:
            ctx.set_source_rgba(*color, alpha)
            ctx.fill()

    if core and rr < 9:                                  # tiny: details would be invisible noise
        _star(ctx, rr * (1 - v.rim), v.lobes, min(0.99, v.depth + 0.04))
        ctx.set_source_rgba(*_tint(color, 0.5), alpha * 0.9)
        ctx.fill()
        core = False
    if core:
        a = alpha * (0.85 + 0.15 * flash)
        inner = 1 - v.rim
        _star(ctx, rr * inner, v.lobes, min(0.99, v.depth + 0.04))   # paler flesh
        ctx.set_source_rgba(*_tint(color, 0.50 if not outline else 0.62), a * (0.92 if not outline else 0.38))
        ctx.fill()
        ctx.set_line_width(lw * 0.8)                       # chamber walls
        ctx.set_source_rgba(*detail, a * 0.85)
        for i in range(v.lobes):
            va = i * TAU / v.lobes - math.pi / 2
            ctx.move_to(0, 0)
            ctx.line_to(rr * inner * 0.86 * math.cos(va), rr * inner * 0.86 * math.sin(va))
        ctx.stroke()
        seed_r = rr * min(0.13, 0.55 / v.lobes)
        for i in range(v.lobes):                           # one seed per chamber
            sa = i * TAU / v.lobes - math.pi / 2 + math.pi / v.lobes
            cx_, cy_ = rr * inner * 0.52 * math.cos(sa), rr * inner * 0.52 * math.sin(sa)
            ctx.save()
            ctx.translate(cx_, cy_)
            if v.seed_oval:
                ctx.rotate(sa)
                ctx.scale(1.35, 0.85)
            ctx.arc(0, 0, seed_r, 0, TAU)
            ctx.restore()
            ctx.set_source_rgba(*_tint(color, 0.88), a)
            ctx.fill_preserve()
            ctx.set_source_rgba(*detail, a * 0.7)
            ctx.set_line_width(lw * 0.5)
            ctx.stroke()
        ctx.arc(0, 0, rr * 0.07, 0, TAU)                  # core
        ctx.set_source_rgba(*detail, a * 0.6)
        ctx.fill()
    ctx.restore()
