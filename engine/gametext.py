"""Game-style text with our own font file (Lilita One, OFL, engine/assets/fonts).

pycairo on Windows only reaches installed system fonts (DirectWrite toy API), and
installing a font would change the system. So the glyph outlines are read with
fontTools and drawn as cairo paths: works anywhere, nothing installed.

Text the font can't draw (Hangul) falls back to cairo's toy API with Malgun Gothic.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import cairo

FONT_PATH = Path(__file__).resolve().parent / "assets" / "fonts" / "LilitaOne-Regular.ttf"
FALLBACK = "Malgun Gothic"


class _Font:
    def __init__(self, path: Path):
        from fontTools.pens.basePen import BasePen
        from fontTools.ttLib import TTFont

        self.tt = TTFont(str(path))
        self.cmap = self.tt.getBestCmap()
        self.glyphs = self.tt.getGlyphSet()
        self.hmtx = self.tt["hmtx"]
        self.upem = self.tt["head"].unitsPerEm
        os2 = self.tt["OS/2"]
        self.asc = os2.sTypoAscender / self.upem
        self.desc = -os2.sTypoDescender / self.upem
        self.cap = (getattr(os2, "sCapHeight", 0) or os2.sTypoAscender * 0.7) / self.upem
        self._paths: dict[str, list] = {}

        class Pen(BasePen):                   # quadratic TrueType curves arrive as cubic segments
            def __init__(self, gs):
                super().__init__(gs)
                self.cmds = []

            def _moveTo(self, p):
                self.cmds.append((0, p))

            def _lineTo(self, p):
                self.cmds.append((1, p))

            def _curveToOne(self, p1, p2, p3):
                self.cmds.append((2, p1, p2, p3))

            def _closePath(self):
                self.cmds.append((3,))

            _endPath = _closePath

        self._Pen = Pen

    def supports(self, text: str) -> bool:
        return all(ch.isspace() or ord(ch) in self.cmap for ch in text)

    def glyph(self, ch: str):
        name = self.cmap.get(ord(ch), ".notdef")
        if name not in self._paths:
            pen = self._Pen(self.glyphs)
            self.glyphs[name].draw(pen)
            self._paths[name] = pen.cmds
        return name, self._paths[name]

    def advance(self, ch: str) -> float:
        return self.hmtx[self.cmap.get(ord(ch), ".notdef")][0] / self.upem

    def width(self, text: str, size: float) -> float:
        return sum(self.advance(ch) for ch in text) * size

    def path(self, ctx: cairo.Context, text: str, x: float, y: float, size: float) -> None:
        """Append the outline of `text` with its baseline starting at (x, y)."""
        s = size / self.upem
        pen_x = x
        for ch in text:
            _, cmds = self.glyph(ch)
            for c in cmds:
                if c[0] == 0:
                    ctx.move_to(pen_x + c[1][0] * s, y - c[1][1] * s)
                elif c[0] == 1:
                    ctx.line_to(pen_x + c[1][0] * s, y - c[1][1] * s)
                elif c[0] == 2:
                    (a, b), (cc, d), (e, f) = c[1], c[2], c[3]
                    ctx.curve_to(pen_x + a * s, y - b * s, pen_x + cc * s, y - d * s, pen_x + e * s, y - f * s)
                else:
                    ctx.close_path()
            pen_x += self.advance(ch) * size


@lru_cache(maxsize=1)
def font() -> _Font:
    return _Font(FONT_PATH)


def supports(text: str) -> bool:
    return font().supports(text)


def width(ctx: cairo.Context, text: str, size: float) -> float:
    if supports(text):
        return font().width(text, size)
    ctx.select_font_face(FALLBACK, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    return ctx.text_extents(text).x_advance


def metrics(size: float) -> tuple[float, float, float]:
    """(ascent, descent, cap height) in px for the game font."""
    f = font()
    return f.asc * size, f.desc * size, f.cap * size


def path(ctx: cairo.Context, text: str, x: float, y: float, size: float) -> None:
    """Outline of `text`, baseline at (x, y), into the current path."""
    if supports(text):
        font().path(ctx, text, x, y, size)
        return
    ctx.select_font_face(FALLBACK, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    ctx.move_to(x, y)
    ctx.text_path(text)


def _lighter(c, k=0.45):
    return tuple(v + (1 - v) * k for v in c)


_CACHE: dict = {}


def draw(ctx: cairo.Context, text: str, cx: float, cy: float, size: float, fill, outline,
         alpha: float = 1.0, shadow: bool = True, outline_w: float = 0.17, gradient: bool = True,
         scale: float = 1.0, angle: float = 0.0) -> None:
    """Mobile-game label centred on (cx, cy): drop shadow, thick round outline,
    top-lit gradient fill. `scale` pops it (number bounce) without moving its centre.
    Labels are rasterized once per (text, size, colors) and reused: frames repeat them a lot."""
    if alpha <= 0.01 or size * scale < 3:
        return
    text = str(text)
    px = max(3.0, round(size * scale * 2) / 2)               # half-pixel size steps
    key = (text, px, tuple(round(v, 3) for v in fill), tuple(round(v, 3) for v in outline), shadow,
           round(outline_w, 3), gradient)
    hit = _CACHE.get(key)
    if hit is None:
        if len(_CACHE) > 3000:
            _CACHE.clear()
        w = width(ctx, text, px)
        pad = px * 0.5
        sw, sh = int(w + 2 * pad) + 2, int(px * 1.9 + 2 * pad) + 2
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, sw, sh)
        c2 = cairo.Context(surf)
        _draw_now(c2, text, sw / 2, sh / 2, px, fill, outline, 1.0, shadow, outline_w, gradient)
        hit = _CACHE[key] = (surf, sw, sh)
    surf, sw, sh = hit
    ctx.save()
    ctx.translate(cx, cy)
    if angle:
        ctx.rotate(angle)
    ctx.set_source_surface(surf, -sw / 2, -sh / 2)
    ctx.paint_with_alpha(min(1.0, alpha))
    ctx.restore()


def _draw_now(ctx, text, cx, cy, size, fill, outline, alpha, shadow, outline_w, gradient, angle=0.0):
    w = width(ctx, text, size)
    _, _, cap = metrics(size)
    x, base = cx - w / 2, cy + cap / 2
    ctx.save()
    if angle:
        ctx.translate(cx, cy)
        ctx.rotate(angle)
        ctx.translate(-cx, -cy)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if shadow:
        ctx.new_path()
        path(ctx, text, x, base + size * 0.08, size)
        ctx.set_source_rgba(0, 0, 0, 0.45 * alpha)
        ctx.set_line_width(size * outline_w)
        ctx.stroke_preserve()
        ctx.fill()
    ctx.new_path()
    path(ctx, text, x, base, size)
    ctx.set_source_rgba(*outline, alpha)
    ctx.set_line_width(size * outline_w)
    ctx.stroke_preserve()
    if gradient:
        g = cairo.LinearGradient(0, base - cap * 1.05, 0, base)
        g.add_color_stop_rgba(0, *_lighter(fill), alpha)
        g.add_color_stop_rgba(0.55, *fill, alpha)
        g.add_color_stop_rgba(1, *[v * 0.82 for v in fill], alpha)
        ctx.set_source(g)
    else:
        ctx.set_source_rgba(*fill, alpha)
    ctx.fill()
    ctx.restore()
    ctx.new_path()


def fit(ctx: cairo.Context, text: str, size: float, max_w: float) -> float:
    """Largest size <= `size` that keeps `text` within `max_w`."""
    w = width(ctx, text, size)
    return size * min(1.0, max_w / max(1.0, w))


def deg(a: float) -> float:
    return a * math.pi / 180
