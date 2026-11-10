"""Quiabo Mocassim characters: every moving object is an okra (quiabo) or a
moccasin, drawn as vectors in the style's palette.

Coordinates are relative to the object's collision radius r, pointing +x
(direction of travel). Variants:
    okra:     0 straight pod · 1 curved pod · 2 slice (star cross-section)
    moccasin: 0 plain · 1 tassel · 2 bow · 3 penny loafer
"""
from __future__ import annotations

import math

import cairo

TAU = 2 * math.pi
OKRA, MOCCASIN = 0, 1
OKRA_VARIANTS, MOC_VARIANTS = 3, 4


def kind_for(index: int, seed: int = 0) -> tuple[int, int]:
    """Stable (kind, variant) per object: a mix of okras and moccasins."""
    h = (index * 2654435761 + seed * 40503) & 0xFFFFFFFF
    kind = OKRA if (h >> 3) % 2 == 0 else MOCCASIN
    variant = (h >> 7) % (OKRA_VARIANTS if kind == OKRA else MOC_VARIANTS)
    return kind, variant


def _shade(c, k):
    return tuple(max(0.0, min(1.0, v * k)) for v in c)


def _tint(c, amount=0.6):
    return tuple(v + (1 - v) * amount for v in c)


# ------------------------------------------------------------------ paths
def _okra_pod(ctx, r, bend):
    """Real okra silhouette: broad rounded shoulders at the crown (-x), long taper to a
    pointed tip (+x). `bend` curves it slightly."""
    b = bend * r
    ctx.move_to(1.55 * r, 0.18 * b)
    ctx.curve_to(1.05 * r, -0.10 * r + b * 0.5, 0.10 * r, -0.42 * r + b * 0.5, -0.78 * r, -0.50 * r)
    ctx.curve_to(-1.00 * r, -0.52 * r, -1.05 * r, -0.30 * r, -1.05 * r, 0)
    ctx.curve_to(-1.05 * r, 0.30 * r, -1.00 * r, 0.52 * r, -0.78 * r, 0.50 * r)
    ctx.curve_to(0.10 * r, 0.42 * r + b * 0.5, 1.05 * r, 0.10 * r + b * 0.5, 1.55 * r, 0.18 * b)
    ctx.close_path()


def _okra_details(ctx, r, bend, col, width):
    """Longitudinal ridges converging at the tip."""
    b = bend * r
    ctx.set_line_width(width)
    ctx.set_source_rgba(*col)
    for off in (-0.26, 0.0, 0.26):
        ctx.move_to(-0.95 * r, off * r)
        ctx.curve_to(-0.2 * r, off * 0.9 * r + b * 0.45, 0.8 * r, off * 0.35 * r + b * 0.45,
                     1.45 * r, 0.16 * b)
        ctx.stroke()


def _okra_crown(ctx, r):
    """Smooth calyx cap + short stem at the base."""
    ctx.move_to(-0.98 * r, -0.44 * r)
    ctx.curve_to(-1.22 * r, -0.40 * r, -1.30 * r, -0.16 * r, -1.30 * r, 0)
    ctx.curve_to(-1.30 * r, 0.16 * r, -1.22 * r, 0.40 * r, -0.98 * r, 0.44 * r)
    ctx.curve_to(-1.06 * r, 0.20 * r, -1.06 * r, -0.20 * r, -0.98 * r, -0.44 * r)
    ctx.close_path()
    ctx.move_to(-1.28 * r, -0.09 * r)
    ctx.curve_to(-1.45 * r, -0.12 * r, -1.58 * r, -0.20 * r, -1.66 * r, -0.30 * r)
    ctx.line_to(-1.74 * r, -0.22 * r)
    ctx.curve_to(-1.64 * r, -0.06 * r, -1.48 * r, 0.06 * r, -1.28 * r, 0.09 * r)
    ctx.close_path()


def _okra_slice(ctx, r):
    """Cross-section: a soft five-pointed star (shallow ridges)."""
    n, ro, ri = 5, 1.05 * r, 0.90 * r
    pts = []
    for i in range(n * 2):
        a = i * math.pi / n - math.pi / 2
        rad = ro if i % 2 == 0 else ri
        pts.append((rad * math.cos(a), rad * math.sin(a)))
    ctx.move_to(*pts[0])
    for i in range(1, len(pts) + 1):
        x1, y1 = pts[i - 1]
        x2, y2 = pts[i % len(pts)]
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ctx.curve_to(x1 + (mx - x1) * 0.6, y1 + (my - y1) * 0.6, mx + (x2 - mx) * 0.4,
                     my + (y2 - my) * 0.4, x2, y2)
    ctx.close_path()


def _moccasin(ctx, r):
    """Side view, toe at +x, sole down: low collar, rounded moc toe, small heel."""
    ctx.move_to(-1.18 * r, 0.46 * r)
    ctx.line_to(-1.22 * r, -0.02 * r)
    ctx.curve_to(-1.20 * r, -0.20 * r, -1.02 * r, -0.26 * r, -0.86 * r, -0.20 * r)
    ctx.curve_to(-0.60 * r, -0.12 * r, -0.36 * r, -0.12 * r, -0.16 * r, -0.24 * r)
    ctx.curve_to(0.20 * r, -0.44 * r, 0.86 * r, -0.40 * r, 1.18 * r, -0.06 * r)
    ctx.curve_to(1.42 * r, 0.18 * r, 1.40 * r, 0.46 * r, 1.12 * r, 0.48 * r)
    ctx.line_to(-1.18 * r, 0.48 * r)
    ctx.close_path()


def _moccasin_opening(ctx, r):
    """The foot opening seen from the side: what makes it read as a shoe."""
    ctx.move_to(-1.06 * r, -0.16 * r)
    ctx.curve_to(-0.90 * r, -0.30 * r, -0.40 * r, -0.30 * r, -0.22 * r, -0.20 * r)
    ctx.curve_to(-0.40 * r, -0.08 * r, -0.86 * r, -0.04 * r, -1.06 * r, -0.16 * r)
    ctx.close_path()


# ---------------------------------------------------------------- drawing
def draw(ctx: cairo.Context, kind: int, variant: int, x: float, y: float, r: float, angle: float,
         color, alpha: float, flash: float, part: str, outline: bool, light: bool, spin: float) -> None:
    """part: "body" (colored silhouette, goes in the glow/trail layer),
    "core" (details + highlight, crisp on top) or "all"."""
    if r <= 0.3 or alpha <= 0:
        return
    rr = r * (1 + 0.25 * flash)
    body = part in ("body", "all")
    core = part in ("core", "all")
    dark_detail = _shade(color, 0.55)
    light_detail = _tint(color, 0.55)
    detail = dark_detail if (light or not outline) else light_detail
    lw = max(1.2, rr * 0.10)

    ctx.save()
    ctx.translate(x, y)
    if kind == OKRA and variant == 2:
        ctx.rotate(spin)
    else:
        ctx.rotate(angle)
        if kind == MOCCASIN and math.cos(angle) < 0:      # keep the sole down when walking left
            ctx.scale(1, -1)

    def silhouette():
        if kind == OKRA:
            if variant == 2:
                _okra_slice(ctx, rr)
            else:
                _okra_pod(ctx, rr, 0.35 if variant == 1 else 0.0)
        else:
            _moccasin(ctx, rr)

    if body:
        if light:                                          # soft shadow on paper
            ctx.save()
            ctx.translate(rr * 0.10, rr * 0.22)
            silhouette()
            ctx.set_source_rgba(0, 0, 0, 0.10 * alpha)
            ctx.fill()
            ctx.restore()
        silhouette()
        if outline:                                        # ring / bubble styles: line art
            ctx.set_source_rgba(*color, 0.22 * alpha)
            ctx.fill_preserve()
            ctx.set_line_width(lw * 1.3)
            ctx.set_source_rgba(*color, alpha)
            ctx.stroke()
        else:
            ctx.set_source_rgba(*color, alpha)
            ctx.fill()
        if kind == OKRA and variant != 2:                  # green-ish crown keeps the okra readable
            _okra_crown(ctx, rr)
            ctx.set_source_rgba(*_shade(color, 0.7), alpha)
            ctx.fill()

    if core:
        a = alpha * (0.75 + 0.25 * flash)
        if kind == OKRA and variant != 2:
            _okra_details(ctx, rr, 0.35 if variant == 1 else 0.0, (*detail, a), lw)
            ctx.set_source_rgba(*_tint(color, 0.75), a * 0.55)   # highlight along the top
            ctx.set_line_width(lw * 0.9)
            ctx.move_to(-0.6 * rr, -0.32 * rr)
            ctx.curve_to(0.0, -0.40 * rr, 0.6 * rr, -0.28 * rr, 1.0 * rr, -0.12 * rr)
            ctx.stroke()
        elif kind == OKRA:                                 # slice: flesh, 5 chambers, seeds
            ctx.set_source_rgba(*_tint(color, 0.45), a * 0.9)
            _okra_slice(ctx, rr * 0.78)
            ctx.fill()
            ctx.set_line_width(lw * 0.8)
            ctx.set_source_rgba(*detail, a)
            for i in range(5):
                va = i * TAU / 5 - math.pi / 2
                ctx.move_to(0, 0)
                ctx.line_to(rr * 0.62 * math.cos(va), rr * 0.62 * math.sin(va))
            ctx.stroke()
            for i in range(5):
                sa = i * TAU / 5 - math.pi / 2 + math.pi / 5
                ctx.arc(rr * 0.40 * math.cos(sa), rr * 0.40 * math.sin(sa), rr * 0.11, 0, TAU)
                ctx.set_source_rgba(*_tint(color, 0.88), a)
                ctx.fill_preserve()
                ctx.set_source_rgba(*detail, a * 0.8)
                ctx.set_line_width(lw * 0.5)
                ctx.stroke()
        else:
            ctx.set_source_rgba(*_shade(color, 0.28), a)   # foot opening (dark inside)
            _moccasin_opening(ctx, rr)
            ctx.fill()
            ctx.set_source_rgba(*dark_detail if not outline else detail, a)   # sole + heel
            ctx.rectangle(-1.18 * rr, 0.38 * rr, 2.40 * rr, 0.10 * rr)
            ctx.rectangle(-1.18 * rr, 0.30 * rr, 0.42 * rr, 0.10 * rr)
            ctx.fill()
            ctx.set_line_width(lw * 0.8)                   # moc-toe stitching
            ctx.set_dash([lw * 1.6, lw * 1.2])
            ctx.set_source_rgba(*light_detail, a * 0.9)
            ctx.move_to(-0.15 * rr, -0.16 * rr)
            ctx.curve_to(0.25 * rr, -0.30 * rr, 0.75 * rr, -0.22 * rr, 1.02 * rr, 0.05 * rr)
            ctx.stroke()
            ctx.set_dash([])
            if variant == 1:                               # tassel
                ctx.set_source_rgba(*light_detail, a)
                ctx.set_line_width(lw * 0.8)
                ctx.move_to(-0.20 * rr, -0.14 * rr)
                ctx.line_to(-0.05 * rr, 0.16 * rr)
                ctx.stroke()
                ctx.arc(-0.05 * rr, 0.20 * rr, rr * 0.09, 0, TAU)
                ctx.fill()
            elif variant == 2:                             # bow
                ctx.set_source_rgba(*light_detail, a)
                for s in (-1, 1):
                    ctx.move_to(-0.05 * rr, -0.18 * rr)
                    ctx.curve_to(-0.05 * rr + s * 0.25 * rr, -0.40 * rr, -0.05 * rr + s * 0.30 * rr,
                                 -0.02 * rr, -0.05 * rr, -0.18 * rr)
                    ctx.fill()
                ctx.arc(-0.05 * rr, -0.18 * rr, rr * 0.06, 0, TAU)
                ctx.fill()
            elif variant == 3:                             # penny strap
                ctx.set_source_rgba(*dark_detail, a)
                ctx.rectangle(0.05 * rr, -0.22 * rr, 0.42 * rr, 0.13 * rr)
                ctx.fill()
                ctx.set_source_rgba(*light_detail, a)
                ctx.rectangle(0.20 * rr, -0.19 * rr, 0.13 * rr, 0.07 * rr)
                ctx.fill()
    ctx.restore()
