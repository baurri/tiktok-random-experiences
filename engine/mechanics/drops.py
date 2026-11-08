"""Mechanic: "drops in the lake".

Seen from above, drops fall onto still water. Rule shown to the viewer:
every drop that touches the water rings a note and sends out ripples.
Always. Drops come slowly, then more often; ripples cross and interfere.
A last big drop lands in the center and its wave smooths the lake back to
calm: frame 0 again.
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from ..styles import Style
from .base import ALPHA, COLOR, FLASH, N_COLS, R, X, Y, Event, Timeline, safe_arena

TAU = 2 * math.pi
FALL = 0.45            # seconds of fall (drop shrinks toward the surface)
RIPPLE_LIFE = 3.2


def simulate(style: Style, rng: np.random.Generator, *, width: int, height: int,
             fps: int, duration: float) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    aw, ah = ax1 - ax0, ay1 - ay0
    m = int(rng.choice([30, 36, 42, 50]))
    t_first, t_last = 1.6, duration - 4.2
    u = np.linspace(0, 1, m)
    times = t_first + (t_last - t_first) * (u ** 0.75)        # sparse first, denser later
    times += rng.normal(0, 0.05, m) * (times[1] - times[0])
    times = np.sort(np.clip(times, t_first, t_last))
    pts = []
    for _ in range(m):                                        # spread out, avoid repeats nearby
        cand = rng.uniform([60 * k, 60 * k], [aw - 60 * k, ah - 60 * k], (8, 2))
        if pts:
            recent = np.array(pts[-6:])
            d = np.min(np.linalg.norm(cand[:, None] - recent[None], axis=2), axis=1)
            pts.append(cand[int(np.argmax(d))])
        else:
            pts.append(cand[0])
    pts = np.array(pts)
    big_t = duration - 3.0                                    # the last, big drop
    times = np.append(times, big_t)
    pts = np.vstack([pts, [aw / 2, ah / 2]])
    sizes = np.append(np.ones(m), 2.4)
    pal = len(style.palette)
    cols = rng.integers(0, pal, m + 1)

    events = [Event(float(t), "spawn", float(p[0] / aw), float(p[1] / ah), 1 - float(p[1] / ah),
                    1.3 if s > 1 else 1.0) for t, p, s in zip(times, pts, sizes)]
    events.append(Event(big_t, "implode", 0.5, 0.5, 0.5, 1.0))
    events.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))
    events.sort(key=lambda e: e.t)

    n_frames = int(round(duration * fps))
    drop_r = 12 * k
    frames, counts = [], []
    intensity = np.zeros(n_frames, np.float32)
    for f in range(n_frames):
        t = f / fps
        rows = []
        for i in np.nonzero((times - FALL <= t) & (t < times + 0.15))[0]:
            s = (times[i] - t) / FALL                         # 1 -> 0 while falling
            r = drop_r * sizes[i] * (1 + 1.6 * max(0.0, s))
            a = 1.0 if t < times[i] else max(0.0, 1 - (t - times[i]) / 0.15)
            rows.append((pts[i, 0] + ax0, pts[i, 1] + ay0, r, cols[i], a, 1.0 if t >= times[i] else 0.0))
        out = np.array(rows, np.float32).reshape(-1, N_COLS) if rows else np.zeros((0, N_COLS), np.float32)
        frames.append(out)
        landed = int(np.searchsorted(times[:-1], t, side="right"))
        counts.append(landed if (t >= 3.0 and landed > 0 and t < big_t) else 0)
        intensity[f] = min(1.0, np.sum((times <= t) & (times > t - 4)) / 6.0)
    intensity = np.convolve(intensity, np.ones(20) / 20, mode="same").astype(np.float32)

    colors = style.palette_rgb()
    text = style.rgb("text_color")
    speed = 230 * k

    def decor(ctx: cairo.Context, f: int, t: float, light: bool, kk: float) -> None:
        for i in np.nonzero((times <= t) & (t < times + RIPPLE_LIFE * sizes))[0]:
            age = t - times[i]
            life = RIPPLE_LIFE * sizes[i]
            fade = (1 - age / life) ** 1.6
            cr, cg, cb = colors[int(cols[i]) % pal]
            cr, cg, cb = (cr + 1) / 2, (cg + 1) / 2, (cb + 1) / 2   # lighter, reads on any water
            for ring in range(3):                             # three concentric ripples
                ra = (age - ring * 0.22) * speed * (1.3 if sizes[i] > 1 else 1.0)
                if ra <= 0:
                    continue
                ctx.set_line_width((5 - ring * 1.3) * kk * (1.6 if sizes[i] > 1 else 1.0))
                ctx.set_source_rgba(cr, cg, cb, fade * (0.95 - ring * 0.25))
                ctx.arc(pts[i, 0] + ax0, pts[i, 1] + ay0, ra, 0, TAU)
                ctx.stroke()

    return Timeline(width, height, fps, duration, frames, counts, events, intensity,
                    meta={"mechanic": "drops", "goal": f"a gota {m}", "rule": "lake_drops",
                          "drops": m, "pop_label": ""},
                    arena=(ax0, ay0, ax1, ay1), decor=decor)
