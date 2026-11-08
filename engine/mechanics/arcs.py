"""Mechanic: "polyrhythm arcs".

Concentric half-circles stand on a baseline. A dot travels each arc back and
forth; every time it touches the baseline it rings that arc's note and the
arc lights up. Each arc runs a different number of laps per video, so the
dots start together, scatter into polyrhythms, and land together again on
the last frame (seamless loop).

Rule shown to the viewer: touch the line -> ring. Always.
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
    n_arcs = int(rng.choice([9, 11, 13]))
    # laps per video: one lap = there and back = two baseline touches
    laps_min = float(np.clip(style.speed[0] / 1000 * 0.55 * rng.uniform(0.85, 1.1), 0.10, 0.32))
    base_laps = max(4, int(round(laps_min * duration)))
    laps = base_laps + np.arange(n_arcs)                 # inner arc slowest -> lowest note
    cx = (ax0 + ax1) / 2
    r_max_est = (ax1 - ax0) / 2 - 30 * k
    base_y = (ay0 + ay1) / 2 + r_max_est / 2          # composition centered vertically
    r_max = (ax1 - ax0) / 2 - 30 * k
    r_min = r_max * 0.18
    radii = np.linspace(r_min, r_max, n_arcs)
    dot_r = min((radii[1] - radii[0]) * 0.32, 22 * k)

    events: list[Event] = []
    touch_times = []
    for i in range(n_arcs):
        period = duration / laps[i]                       # time for one lap
        times = np.arange(int(laps[i]) * 2) * period / 2
        touch_times.append(times)
        for j, t in enumerate(times):
            side = 1.0 if j % 2 == 0 else -1.0            # right end, then left end
            x = (cx + side * radii[i] - ax0) / (ax1 - ax0)
            events.append(Event(float(t), "lane", x, (base_y - ay0) / (ay1 - ay0), i, 1.0))
    events.sort(key=lambda e: e.t)

    n_frames = int(round(duration * fps))
    pal = len(style.palette)
    frames, counts = [], []
    intensity = np.zeros(n_frames, np.float32)
    flashes = np.zeros((n_frames, n_arcs), np.float32)
    for f in range(n_frames):
        t = f / fps
        u = (t * laps / duration) % 1.0
        theta = math.pi * (1 - np.abs(1 - 2 * u))         # 0 -> pi -> 0, constant speed
        since = np.array([t - tt[np.searchsorted(tt, t, side="right") - 1] for tt in touch_times])
        flashes[f] = np.exp(-since * 7)
        out = np.zeros((n_arcs, N_COLS), np.float32)
        out[:, X] = cx + radii * np.cos(theta)
        out[:, Y] = base_y - radii * np.sin(theta)
        out[:, R] = dot_r
        out[:, COLOR] = (np.arange(n_arcs) * pal / n_arcs).astype(int) % pal
        out[:, ALPHA] = 1.0
        out[:, FLASH] = flashes[f]
        frames.append(out)
        counts.append(0)
        intensity[f] = 1.0 - abs(np.mean(np.exp(1j * TAU * u)))

    intensity = np.convolve(intensity, np.ones(15) / 15, mode="same").astype(np.float32)
    colors = style.palette_rgb()
    text = style.rgb("text_color")

    def decor(ctx: cairo.Context, f: int, t: float, light: bool, kk: float) -> None:
        tr, tg, tb = text
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for i, rad in enumerate(radii):
            fl = float(flashes[f, i])
            cr, cg, cb = colors[int(i * pal / n_arcs) % pal]
            ctx.set_source_rgba(cr, cg, cb, (0.16 if light else 0.14) + 0.6 * fl)
            ctx.set_line_width((2 + 4 * fl) * kk)
            ctx.arc(cx, base_y, rad, math.pi, TAU)
            ctx.stroke()
        ctx.set_source_rgba(tr, tg, tb, 0.45 if light else 0.35)       # the line they touch
        ctx.set_line_width(3 * kk)
        ctx.move_to(cx - r_max - 18 * kk, base_y)
        ctx.line_to(cx + r_max + 18 * kk, base_y)
        ctx.stroke()

    return Timeline(width, height, fps, duration, frames, counts, events, intensity,
                    meta={"mechanic": "arcs", "lanes": n_arcs, "harmony": "static",
                          "goal": "tudo bater junto de novo", "rule": "polyrhythm_arcs",
                          "laps": [int(x) for x in laps]},
                    arena=(ax0, ay0, ax1, ay1), decor=decor)
