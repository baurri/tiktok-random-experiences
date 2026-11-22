"""Optical illusions built from okra slices. Honest illusions: the effect
happens in the viewer's eyes, the video just sets it up.

- spiral:     motion aftereffect. A spiral of slices turns and expands while the
              viewer stares at the center; then it freezes and the text says to
              look at your hand, which seems to move.
- chaser:     "lilac chaser". 12 blurred slices on a ring, one missing at a time,
              chasing around. Staring at the cross, they fade (Troxler) and a
              slice of the complementary color appears to run around.
- afterimage: negative afterimage. A huge slice in inverted colors; then the screen
              turns neutral and the slice shows up in its real colors.

A thin ring around the fixation mark fills up as a visual timer (no numbers).
Instructions are drawn in the video's language (set by generate()).
"""
from __future__ import annotations

import math

import cairo
import cv2
import numpy as np

from .. import characters
from ..styles import Style
from .base import N_COLS, Event, Timeline, safe_arena

TAU = 2 * math.pi

TEXT = {
    "spiral": {
        "stare": {"pt": "Olhe só para o centro", "en": "Keep looking at the center",
                  "es": "Mira solo el centro", "ko": "가운데만 보세요"},
        "switch": {"pt": "Agora olhe para a sua mão", "en": "Now look at your hand",
                   "es": "Ahora mira tu mano", "ko": "이제 손을 보세요"},
        "ask": {"pt": "Ela se mexeu?", "en": "Did it move?", "es": "¿Se movió?", "ko": "움직였나요?"},
    },
    "chaser": {
        "stare": {"pt": "Olhe só para a cruz", "en": "Stare at the cross",
                  "es": "Mira solo la cruz", "ko": "십자가만 보세요"},
        "switch": {"pt": "Viu uma cor nova girando?", "en": "See a new color spinning?",
                   "es": "¿Ves un color nuevo girando?", "ko": "새로운 색이 돌고 있나요?"},
        "ask": {"pt": "E os outros sumiram?", "en": "Did the others disappear?",
                "es": "¿Y los demás desaparecieron?", "ko": "나머지는 사라졌나요?"},
    },
    "afterimage": {
        "stare": {"pt": "Olhe só para o ponto", "en": "Stare at the dot",
                  "es": "Mira solo el punto", "ko": "가운데 점만 보세요"},
        "switch": {"pt": "Continue olhando o ponto", "en": "Keep looking at the dot",
                   "es": "Sigue mirando el punto", "ko": "계속 점을 보세요"},
        "ask": {"pt": "Viu as cores de verdade?", "en": "See the real colors?",
                "es": "¿Ves los colores reales?", "ko": "진짜 색이 보이나요?"},
    },
}


def _phases(duration: float, rng: np.random.Generator) -> float:
    """Length of the staring phase: long enough for the effect to build."""
    # 32+ s on long videos; on short ones leave >= 8 s for the reveal and the ending
    return float(np.clip(duration * rng.uniform(0.55, 0.62), min(32.0, duration - 8.0), 52.0))


def _font(lang: str, style: Style) -> str:
    return "Malgun Gothic" if lang == "ko" else style.font


def _fixation(ctx, x, y, kk, rgb, progress, cross=True):
    """Fixation mark + a ring that fills up as a timer."""
    ctx.set_source_rgba(*rgb, 0.95)
    ctx.set_line_width(4 * kk)
    if cross:
        s = 16 * kk
        ctx.move_to(x - s, y)
        ctx.line_to(x + s, y)
        ctx.move_to(x, y - s)
        ctx.line_to(x, y + s)
        ctx.stroke()
    else:
        ctx.arc(x, y, 7 * kk, 0, TAU)
        ctx.fill()
    if 0 < progress < 1:
        ctx.set_source_rgba(*rgb, 0.35)
        ctx.set_line_width(3 * kk)
        ctx.arc(x, y, 30 * kk, -math.pi / 2, -math.pi / 2 + TAU * progress)
        ctx.stroke()


def _fit(ctx, text, size, max_w, font):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    width = ctx.text_extents(text).width
    return size * min(1.0, max_w / max(1.0, width))


def _instructions(ctx, kind, lang, t, t_switch, duration, w, y_top, y_mid, kk, style):
    from ..render import _text_centered as _tc             # local import: avoids a cycle
    font = _font(lang, style)

    def _text_centered(c, text, x, y, size, st, a):
        _tc(c, text, x, y, _fit(c, text, size, 0.86 * w, font), st, a)
    tx = TEXT[kind]
    if 3.6 <= t < t_switch:
        a = min(1.0, (t - 3.6) / 0.6)
        _text_centered(ctx, tx["stare"][lang], w / 2, y_top, 50 * kk, style, a)
    elif t_switch <= t < duration - 5.0:
        a = min(1.0, (t - t_switch) / 0.3)
        _text_centered(ctx, tx["switch"][lang], w / 2, y_mid, 80 * kk, style, a)
    elif t >= duration - 5.0:
        a = min(1.0, (t - (duration - 5.0)) / 0.4)
        _text_centered(ctx, tx["ask"][lang], w / 2, y_mid, 80 * kk, style, a)


def _beats(t_end: float, step: float, lanes: int, x=0.5, y=0.5, start=0.0) -> list[Event]:
    events, i, t = [], 0, start
    while t < t_end:
        lane = [0, 2, 4, 3, 5, 4, 2, 1][i % 8] % lanes
        events.append(Event(t, "lane", x, y, lane, 0.7))
        t += step
        i += 1
    return events


def _timeline(width, height, fps, duration, events, intensity, meta, decor):
    n_frames = int(round(duration * fps))
    frames = [np.zeros((0, N_COLS), np.float32) for _ in range(n_frames)]
    tl = Timeline(width, height, fps, duration, frames, [0] * n_frames, events, intensity,
                  meta=meta, arena=None, decor=decor)
    return tl


# ---------------------------------------------------------------- spiral
def simulate_spiral(style: Style, rng: np.random.Generator, *, width: int, height: int,
                    fps: int, duration: float) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    cx, cy = width / 2, (ay0 + ay1) / 2
    t_switch = _phases(duration, rng)
    arms = int(rng.choice([4, 5, 6]))
    per_arm = 13
    twist = rng.uniform(1.6, 2.4) * rng.choice([-1, 1])
    omega = rng.uniform(0.9, 1.4) * rng.choice([-1, 1])     # rad/s rotation
    drift = rng.uniform(0.28, 0.4)                           # outward flow (fraction of arm per s)
    r_min, r_max = 40 * k, (ax1 - ax0) * 0.62
    pal = style.palette_rgb()
    seed = int(rng.integers(1 << 20))
    state = {"lang": "pt"}
    text_rgb = style.rgb("text_color")
    light = style.look == "light"
    outline = style.shape in ("ring", "bubble")

    def decor(ctx, f, t, is_light, kk):
        tt = min(t, t_switch)                                # freeze at the switch
        phase = (tt * drift) % 1.0
        for a in range(arms):
            col = pal[a % len(pal)]
            for j in range(per_arm):
                s = (j + phase) / per_arm
                rad = r_min * (r_max / r_min) ** s
                ang = a * TAU / arms + twist * math.log(rad / r_min) + omega * tt
                fade = min(1.0, s * 6, (1 - s) * 6)
                v = characters.variant_for(a * per_arm + j, seed)
                characters.draw(ctx, v, cx + rad * math.cos(ang), cy + rad * math.sin(ang),
                                rad * 0.17, tt, col, fade, 0.0, "all", outline, light)
        _fixation(ctx, cx, cy, kk, text_rgb, t / t_switch if t < t_switch else 0)
        _instructions(ctx, "spiral", state["lang"], t, t_switch, duration, width,
                      ay0 + 30 * kk, ay0 + (ay1 - ay0) * 0.18, kk, style)

    events = _beats(t_switch, 1.6, 6) + [Event(t_switch, "spawn", 0.5, 0.5, 0.8, 1.3)]
    events += _beats(duration - 1.0, 3.2, 6, start=t_switch + 3.2)
    n = int(round(duration * fps))
    tsec = np.arange(n) / fps
    intensity = np.where(tsec < t_switch, 0.25 + 0.5 * tsec / t_switch, 0.3).astype(np.float32)
    tl = _timeline(width, height, fps, duration, events, intensity,
                   {"mechanic": "spiral", "lanes": 6, "harmony": "static", "rule": "motion_aftereffect",
                    "switch_t": round(t_switch, 1), "pop_label": ""}, decor)
    tl.meta["_decor_state"] = state
    return tl


# ---------------------------------------------------------------- chaser
def simulate_chaser(style: Style, rng: np.random.Generator, *, width: int, height: int,
                    fps: int, duration: float) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    cx, cy = width / 2, (ay0 + ay1) / 2
    t_switch = _phases(duration, rng)
    ring_r = (ax1 - ax0) * 0.36
    step = 0.11                                              # seconds per missing slice
    pal = style.palette_rgb()
    color = max(pal, key=lambda c: max(c) - min(c))          # the most saturated palette color
    text_rgb = style.rgb("text_color")
    state = {"lang": "pt"}

    # a pre-blurred okra-slice sprite: soft edges are what make the slices fade (Troxler)
    size = int(150 * k)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size * 2, size * 2)
    c2 = cairo.Context(surf)
    characters.draw(c2, characters.Slice(6, 0.9, False, 0.22, 0.0, 0.0), size, size, size * 0.55, 0.0,
                    color, 1.0, 0.0, "all", False, False)
    surf.flush()
    arr = np.ndarray((size * 2, size * 2, 4), np.uint8, surf.get_data()).copy()
    arr = cv2.GaussianBlur(arr, (0, 0), size * 0.12)
    sprite = cairo.ImageSurface.create_for_data(memoryview(arr), cairo.FORMAT_ARGB32, size * 2, size * 2,
                                                size * 2 * 4)

    bg = style.rgb("bg_bottom")

    def decor(ctx, f, t, is_light, kk):
        ctx.set_source_rgb(*bg)                              # plain field: decorations would break the effect
        ctx.paint()
        missing = int(t / step) % 12
        for i in range(12):
            if i == missing:
                continue
            a = i * TAU / 12 - math.pi / 2
            ctx.set_source_surface(sprite, cx + ring_r * math.cos(a) - size, cy + ring_r * math.sin(a) - size)
            ctx.paint_with_alpha(0.9)
        _fixation(ctx, cx, cy, kk, text_rgb, t / t_switch if t < t_switch else 0)
        _instructions(ctx, "chaser", state["lang"], t, t_switch, duration, width,
                      ay0 + 30 * kk, ay0 + (ay1 - ay0) * 0.12, kk, style)

    decor.sprite = (sprite, arr)                             # keep the pixel buffer alive
    events = _beats(duration - 1.0, 12 * step, 6)
    n = int(round(duration * fps))
    intensity = np.full(n, 0.35, np.float32)
    tl = _timeline(width, height, fps, duration, events, intensity,
                   {"mechanic": "chaser", "lanes": 6, "harmony": "static", "rule": "lilac_chaser",
                    "switch_t": round(t_switch, 1), "pop_label": ""}, decor)
    tl.meta["_decor_state"] = state
    return tl


# ------------------------------------------------------------ afterimage
def simulate_afterimage(style: Style, rng: np.random.Generator, *, width: int, height: int,
                        fps: int, duration: float) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    cx, cy = width / 2, (ay0 + ay1) / 2
    t_switch = _phases(duration, rng)
    pal = style.palette_rgb()
    color = max(pal, key=lambda c: max(c) - min(c))
    inverted = tuple(1 - c for c in color)
    big = characters.Slice(int(rng.choice([5, 6, 7])), 0.88, False, 0.24, 0.0, 0.0)
    radius = (ax1 - ax0) * 0.36
    text_rgb = style.rgb("text_color")
    state = {"lang": "pt"}

    bg = style.rgb("bg_bottom")

    def decor(ctx, f, t, is_light, kk):
        if t < t_switch:
            ctx.set_source_rgb(*bg)                          # plain field while staring
            ctx.paint()
            characters.draw(ctx, big, cx, cy, radius, 0.0, inverted, 1.0, 0.0, "all", False, False)
            _fixation(ctx, cx, cy, kk, (0.05, 0.05, 0.05) if sum(inverted) > 1.5 else (1, 1, 1),
                      t / t_switch, cross=False)
        else:
            ctx.set_source_rgb(0.88, 0.88, 0.86)              # neutral field: the afterimage shows here
            ctx.paint()
            _fixation(ctx, cx, cy, kk, (0.1, 0.1, 0.1), 0, cross=False)
        tstyle = style if t < t_switch else _DarkText(style)
        _instructions(ctx, "afterimage", state["lang"], t, t_switch, duration, width,
                      ay0 + 30 * kk, ay0 + (ay1 - ay0) * 0.12, kk, tstyle)

    events = _beats(t_switch, 2.0, 6) + [Event(t_switch, "spawn", 0.5, 0.5, 0.8, 1.3)]
    events += _beats(duration - 1.0, 4.0, 6, start=t_switch + 4.0)
    n = int(round(duration * fps))
    tsec = np.arange(n) / fps
    intensity = np.where(tsec < t_switch, 0.3, 0.2).astype(np.float32)
    tl = _timeline(width, height, fps, duration, events, intensity,
                   {"mechanic": "afterimage", "lanes": 6, "harmony": "static", "rule": "negative_afterimage",
                    "switch_t": round(t_switch, 1), "pop_label": ""}, decor)
    tl.meta["_decor_state"] = state
    return tl


class _DarkText:
    """Style proxy with dark text, for the light neutral field of the afterimage."""

    def __init__(self, style: Style):
        self._s = style

    def __getattr__(self, name):
        return getattr(self._s, name)

    def rgb(self, name):
        if name == "text_color":
            return (0.12, 0.12, 0.14)
        if name == "text_shadow":
            return (1.0, 1.0, 1.0)
        return self._s.rgb(name)
