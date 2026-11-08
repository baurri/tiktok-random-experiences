"""Mechanic: "harmonic orbits".

Planets circle a common center, each completing a whole number of laps per
video (inner ones faster). Faint threads connect neighbours and leave a
woven rosette in the trail layer. Every time a planet crosses the line
pointing up from the center it rings its own note. They start aligned on
that line and realign on the last frame: a seamless loop.

Rule shown to the viewer: cross the line -> ring. Always.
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
    n = int(rng.choice([6, 7, 8]))
    cx, cy = (ax0 + ax1) / 2, (ay0 + ay1) / 2
    r_max = (ax1 - ax0) / 2 - 40 * k
    radii = np.linspace(r_max * 0.22, r_max, n)
    slow = float(np.clip(style.speed[0] / 1000 * 0.25 * rng.uniform(0.8, 1.2), 0.04, 0.16))
    base = max(2, int(round(slow * duration)))
    step = int(rng.choice([1, 2]))
    laps = base + step * np.arange(n)[::-1]              # inner = most laps = highest note
    direction = rng.choice([-1.0, 1.0])
    planet_r = np.linspace(16, 26, n) * k

    events: list[Event] = []
    cross_times = []
    for i in range(n):
        times = np.arange(int(laps[i])) * duration / laps[i]
        cross_times.append(times)
        lane = n - 1 - i                                  # inner orbit -> top of the ladder
        for t in times:
            events.append(Event(float(t), "lane", 0.5, (cy - radii[i] - ay0) / (ay1 - ay0), lane, 1.0))
    events.sort(key=lambda e: e.t)

    n_frames = int(round(duration * fps))
    pal = len(style.palette)
    frames, counts = [], []
    intensity = np.zeros(n_frames, np.float32)
    positions = np.zeros((n_frames, n, 2), np.float32)
    flashes = np.zeros((n_frames, n), np.float32)
    for f in range(n_frames):
        t = f / fps
        ang = -math.pi / 2 + direction * TAU * laps * t / duration
        positions[f, :, 0] = cx + radii * np.cos(ang)
        positions[f, :, 1] = cy + radii * np.sin(ang)
        since = np.array([t - ct[np.searchsorted(ct, t, side="right") - 1] for ct in cross_times])
        flashes[f] = np.exp(-since * 8)
        out = np.zeros((n, N_COLS), np.float32)
        out[:, X] = positions[f, :, 0]
        out[:, Y] = positions[f, :, 1]
        out[:, R] = planet_r
        out[:, COLOR] = (np.arange(n) * pal / n).astype(int) % pal
        out[:, ALPHA] = 1.0
        out[:, FLASH] = flashes[f]
        frames.append(out)
        counts.append(0)
        intensity[f] = 1.0 - abs(np.mean(np.exp(1j * ang)))
    intensity = np.convolve(intensity, np.ones(15) / 15, mode="same").astype(np.float32)

    colors = style.palette_rgb()
    text = style.rgb("text_color")

    def decor(ctx: cairo.Context, f: int, t: float, light: bool, kk: float) -> None:
        tr, tg, tb = text
        ctx.set_line_width(1.5 * kk)
        for i, rad in enumerate(radii):                   # orbits
            ctx.set_source_rgba(tr, tg, tb, 0.10 if light else 0.07)
            ctx.arc(cx, cy, rad, 0, TAU)
            ctx.stroke()
        ctx.set_source_rgba(tr, tg, tb, 0.40 if light else 0.30)   # the line they cross
        ctx.set_line_width(2.5 * kk)
        ctx.move_to(cx, cy)
        ctx.line_to(cx, cy - r_max - 24 * kk)
        ctx.stroke()
        for i in range(n):                                # tick marks light up on crossing
            fl = float(flashes[f, i])
            if fl < 0.03:
                continue
            cr, cg, cb = colors[int(i * pal / n) % pal]
            ctx.set_source_rgba(cr, cg, cb, fl)
            ctx.arc(cx, cy - radii[i], (4 + 10 * fl) * kk, 0, TAU)
            ctx.fill()
        ctx.set_source_rgba(tr, tg, tb, 0.6)              # the sun
        ctx.arc(cx, cy, 7 * kk, 0, TAU)
        ctx.fill()

    def threads(ctx: cairo.Context, f: int, t: float, light: bool, kk: float) -> None:
        if light:
            return
        p = positions[f]
        ctx.set_line_width(1.2 * kk)
        for i in range(n - 1):
            cr, cg, cb = colors[int(i * pal / n) % pal]
            ctx.set_source_rgba(cr, cg, cb, 0.10)
            ctx.move_to(p[i, 0], p[i, 1])
            ctx.line_to(p[i + 1, 0], p[i + 1, 1])
            ctx.stroke()

    return Timeline(width, height, fps, duration, frames, counts, events, intensity,
                    meta={"mechanic": "orbits", "lanes": n, "harmony": "static",
                          "goal": "tudo se alinhar de novo", "rule": "harmonic_orbits",
                          "laps": [int(x) for x in laps]},
                    arena=(ax0, ay0, ax1, ay1), decor=decor, trail_decor=threads)
