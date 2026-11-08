"""Mechanic: "spirograph".

A small gear rolls inside a big ring; a pen on the gear traces a rosette
that only reveals itself at the end (the counter shows % drawn). Rule shown
to the viewer: every time the pen reaches a petal tip it rings a note (and
the inner turns ring softer, lower ones). The figure closes exactly, glows,
fades, and the empty ring is frame 0 again: a seamless loop.
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from ..styles import Style
from .base import ALPHA, COLOR, FLASH, N_COLS, R, X, Y, Event, Timeline, safe_arena

TAU = 2 * math.pi


def simulate(style: Style, rng: np.random.Generator, *, width: int, height: int,
             fps: int, duration: float) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    cx, cy = (ax0 + ax1) / 2, (ay0 + ay1) / 2
    big = (ax1 - ax0) / 2 - 40 * k
    # more petals for longer videos: about one tip every 2 s, two notes per petal
    p = int(round(duration * rng.uniform(0.42, 0.55))) | 1
    # small gear/big ring ratios near 1/6..1/3 give flowers; arm far from the gear radius
    # avoids sharp cusps (straight "star" lines) and gives round petals or loops instead
    q = int(rng.choice([qq for qq in range(max(2, p // 6), max(3, p // 3) + 1) if math.gcd(p, qq) == 1]))
    small = big * q / p
    arm = small * (rng.uniform(0.45, 0.65) if rng.random() < 0.5 else rng.uniform(1.35, 1.7))
    scale = big / ((big - small) + arm) * 0.98             # keep the drawing inside the ring
    t0, t_draw_end = 1.2, duration - 4.0
    fade_start = duration - 2.6
    theta_total = TAU * q

    def pen(theta):
        a = (big - small) / small * theta
        x = (big - small) * np.cos(theta) + arm * np.cos(a)
        y = (big - small) * np.sin(theta) - arm * np.sin(a)
        return cx + x * scale, cy + y * scale

    n_frames = int(round(duration * fps))
    sub = 6
    ts = np.arange(n_frames * sub) / (fps * sub)
    prog = np.clip((ts - t0) / (t_draw_end - t0), 0, 1)
    prog = prog * prog * (3 - 2 * prog) * 0.25 + prog * 0.75     # gentle ease at both ends
    theta = prog * theta_total
    px, py = pen(theta)

    lanes = 10
    step = int(rng.choice([3, 4]))
    events: list[Event] = []
    tips = []
    for m in range(p):                                       # petal tips: radius maxima
        th = TAU * m * q / p
        frac = th / theta_total
        # invert the eased progress numerically
        j = int(np.searchsorted(prog, frac))
        t = float(ts[min(j, len(ts) - 1)])
        tips.append(t)
        x, y = pen(np.array(th))
        events.append(Event(t, "lane", (float(x) - ax0) / (ax1 - ax0), (float(y) - ay0) / (ay1 - ay0),
                            (m * step) % (lanes - 2) + 2, 1.0))
        th2 = th + TAU * q / p / 2                            # inner turn: radius minimum
        j2 = int(np.searchsorted(prog, th2 / theta_total))
        if j2 < len(ts) and ts[j2] < t_draw_end:
            x2, y2 = pen(np.array(th2))
            events.append(Event(float(ts[j2]), "lane", (float(x2) - ax0) / (ax1 - ax0),
                                (float(y2) - ay0) / (ay1 - ay0), (m * step) % 4, 0.5))
    events.append(Event(fade_start, "implode", 0.5, 0.5, 0.5, 1.0))
    events.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))
    events.sort(key=lambda e: e.t)
    tips = np.array(sorted(tips))

    frames, counts = [], []
    intensity = np.zeros(n_frames, np.float32)
    color_i = int(rng.integers(len(style.palette)))
    for f in range(n_frames):
        t = f / fps
        i = f * sub
        out = np.zeros((1, N_COLS), np.float32)
        out[0, X], out[0, Y] = px[i], py[i]
        out[0, R] = 11 * k
        out[0, COLOR] = color_i
        fade = 1.0 if t < fade_start else max(0.0, 1 - (t - fade_start) / 2.0)
        out[0, ALPHA] = fade
        last_tip = tips[np.searchsorted(tips, t, side="right") - 1] if t >= tips[0] else -9
        out[0, FLASH] = math.exp(-(t - last_tip) * 8)
        frames.append(out)
        pct = int(round(100 * prog[i]))
        counts.append(max(1, pct) if 3.0 <= t < fade_start else 0)
        intensity[f] = prog[i]

    colors = style.palette_rgb()
    pal = len(colors)
    text = style.rgb("text_color")
    chunk = 240

    def decor(ctx: cairo.Context, f: int, t: float, light: bool, kk: float) -> None:
        tr, tg, tb = text
        fade = 1.0 if t < fade_start else max(0.0, 1 - (t - fade_start) / 2.0)
        glow = 0.0 if t < t_draw_end else math.exp(-(t - t_draw_end) * 1.5)
        ctx.set_line_width(2 * kk)                            # the ring
        ctx.set_source_rgba(tr, tg, tb, 0.18 if light else 0.12)
        ctx.arc(cx, cy, big * scale + 14 * kk, 0, TAU)
        ctx.stroke()
        end = f * sub + 1
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_width((2.4 + 1.6 * glow) * kk)
        for c0 in range(0, end - 1, chunk):                   # the drawing, colour drifting
            c1 = min(end, c0 + chunk + 1)
            cr, cg, cb = colors[(c0 // chunk) % pal]
            ctx.set_source_rgba(cr, cg, cb, (0.85 + 0.15 * glow) * fade)
            ctx.move_to(px[c0], py[c0])
            for j in range(c0 + 1, c1, 2):
                ctx.line_to(px[j], py[j])
            ctx.stroke()
        if t < fade_start:                                    # gear and arm
            th = theta[f * sub]
            gx = cx + (big - small) * math.cos(th) * scale
            gy = cy + (big - small) * math.sin(th) * scale
            ctx.set_line_width(1.5 * kk)
            ctx.set_source_rgba(tr, tg, tb, 0.22 if light else 0.18)
            ctx.arc(gx, gy, small * scale, 0, TAU)
            ctx.stroke()
            ctx.move_to(gx, gy)
            ctx.line_to(px[f * sub], py[f * sub])
            ctx.stroke()

    return Timeline(width, height, fps, duration, frames, counts, events, intensity,
                    meta={"mechanic": "spiro", "lanes": lanes, "harmony": "static",
                          "goal": "a figura se completar", "rule": "spirograph",
                          "petals": p, "turns": q, "pop_label": ""},
                    arena=(ax0, ay0, ax1, ay1), decor=decor, counter_suffix="%")
