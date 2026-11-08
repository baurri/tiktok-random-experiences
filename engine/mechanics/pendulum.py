"""Mechanic: "pendulum wave".

Rows of pendulums (seen from below) swing left-right, each one a little
faster than the row above. They start aligned, drift into waves, snakes and
apparent chaos, and come back into perfect alignment exactly at the last
frame, so the video loops by construction.

Rule shown to the viewer: every time a bob touches its bell on the right it
rings its own note (one note per row, low to high). Always, no exceptions.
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
    rows = int(rng.choice([10, 12, 14]))
    # tempo follows the style: zen sways slowly, cyberpunk faster
    f_min = float(np.clip(style.speed[0] / 1000 * rng.uniform(0.85, 1.05), 0.22, 0.5))
    base_cycles = max(6, int(round(f_min * duration)))
    cycles = base_cycles + np.arange(rows)                 # full swings per video, per row
    freqs = cycles / duration
    cx = (ax0 + ax1) / 2
    pad_y = 70 * k
    ys = np.linspace(ay0 + pad_y, ay1 - pad_y, rows)
    spacing = ys[1] - ys[0]
    radius = min(spacing * 0.32, 30 * k)
    amp = (ax1 - ax0) / 2 - radius - 46 * k               # leaves room for the bells
    bell_x = cx + amp + radius + 14 * k
    reverse = rng.random() < 0.5                           # fastest row at top or bottom
    order = np.arange(rows)[::-1] if reverse else np.arange(rows)

    n_frames = int(round(duration * fps))
    pal = len(style.palette)
    frames, counts = [], []
    intensity = np.zeros(n_frames, np.float32)
    events: list[Event] = []

    # bells ring at every right extreme: cos(2*pi*f*t) == 1  ->  t = m / f
    for i in range(rows):
        lane = int(order[i])                               # slow row = low note
        for m in range(int(cycles[i])):
            t = m / freqs[i]
            events.append(Event(t, "lane", 0.85, (ys[i] - ay0) / (ay1 - ay0), lane, 1.0))
    events.sort(key=lambda e: e.t)
    ring_times = [np.arange(int(cycles[i])) / freqs[i] for i in range(rows)]

    for f in range(n_frames):
        t = f / fps
        phase = TAU * freqs * t
        out = np.zeros((rows, N_COLS), np.float32)
        out[:, X] = cx + amp * np.cos(phase)
        out[:, Y] = ys
        out[:, R] = radius
        out[:, COLOR] = (np.arange(rows) * pal / rows).astype(int) % pal
        out[:, ALPHA] = 1.0
        # flash right after ringing
        since = np.array([t - rt[np.searchsorted(rt, t, side="right") - 1] for rt in ring_times])
        out[:, FLASH] = np.exp(-since * 9)
        frames.append(out)
        counts.append(0)
        # 0 when aligned, ~1 when scattered
        intensity[f] = 1.0 - abs(np.mean(np.exp(1j * phase)))

    intensity = np.convolve(intensity, np.ones(15) / 15, mode="same").astype(np.float32)
    flashes = [fr[:, FLASH].copy() for fr in frames]
    colors = style.palette_rgb()
    accent = style.rgb("accent")
    text = style.rgb("text_color")

    def decor(ctx: cairo.Context, f: int, t: float, light: bool, kk: float) -> None:
        tr, tg, tb = text
        ctx.set_line_width(2 * kk)
        for i, y in enumerate(ys):
            ctx.set_source_rgba(tr, tg, tb, 0.10 if light else 0.08)    # swing track
            ctx.move_to(cx - amp, y)
            ctx.line_to(cx + amp, y)
            ctx.stroke()
            fl = float(flashes[f][i])                                   # bell
            cr, cg, cb = colors[int(i * pal / rows) % pal] if fl > 0.05 else accent
            ctx.set_source_rgba(cr, cg, cb, 0.35 + 0.65 * fl)
            ctx.arc(bell_x, y, (5 + 7 * fl) * kk, 0, TAU)
            ctx.fill()

    return Timeline(width, height, fps, duration, frames, counts, events, intensity,
                    meta={"mechanic": "pendulum", "lanes": rows, "harmony": "static",
                          "goal": "{as} {coisas} se alinharem de novo", "rule": "pendulum_wave",
                          "cycles": [int(c) for c in cycles]},
                    arena=(ax0, ay0, ax1, ay1), decor=decor)
