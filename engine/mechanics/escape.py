"""Mechanic: "escape the rings".

A ball is trapped inside concentric rotating rings, each with one gap.
Rule shown to the viewer: hitting a ring bounces (and rings that ring's
note); slipping through the gap shatters the ring. Always, no exceptions.
The counter shows how many rings are left.

Pacing never touches the rule: the gap size is tuned by search on the
deterministic simulation so the last ring breaks a few seconds before the
end. Then the ball glides back to the center while the rings redraw
themselves, matching frame 0: a seamless loop.
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from ..styles import Style
from .base import ALPHA, COLOR, FLASH, N_COLS, R, X, Y, Event, Timeline, safe_arena

TAU = 2 * math.pi
REBUILD = 2.4                                            # seconds to redraw rings at the end


def _wrap(a: float) -> float:
    return (a + math.pi) % TAU - math.pi


def _run(seed_seq, gap: float, *, radii, omegas, phases, ball_r: float, v0: float,
         fps: int, duration: float, record: bool):
    rng = np.random.default_rng(seed_seq)
    ang = rng.uniform(0, TAU)
    p = np.zeros(2)
    v = np.array([math.cos(ang), math.sin(ang)]) * v0
    ring = 0
    n_rings = len(radii)
    substeps = 4
    dt = 1.0 / fps / substeps
    n_frames = int(round(duration * fps))
    broke = [None] * n_rings
    states, events = [], []
    for f in range(n_frames):
        t = f / fps
        for s in range(substeps):
            ts = t + s * dt
            p += v * dt
            if ring >= n_rings:
                v *= 0.97                                # free: glide to a gentle stop in view
                continue
            R = radii[ring]
            d = math.hypot(p[0], p[1])
            if d + ball_r < R:
                continue
            a = math.atan2(p[1], p[0])
            gap_c = phases[ring] + omegas[ring] * ts
            half_ball = math.asin(min(1.0, ball_r / R))
            if abs(_wrap(a - gap_c)) <= gap / 2 - half_ball:
                if d - ball_r > R:                       # fully through: the ring shatters
                    broke[ring] = ts
                    events.append(Event(ts, "pop", 0.5 + 0.4 * math.cos(a), 0.5 + 0.4 * math.sin(a),
                                        0.8, 1.4))
                    ring += 1
                continue                                  # inside the gap: no wall here
            nrm = p / (d or 1.0)
            vn = float(v @ nrm)
            if vn > 0:
                v -= 2 * vn * nrm
                # tiny random spin so the path never locks into a periodic orbit
                rot = rng.normal(0, 0.05)
                c, s_ = math.cos(rot), math.sin(rot)
                v[:] = (v[0] * c - v[1] * s_, v[0] * s_ + v[1] * c)
                events.append(Event(ts, "lane", 0.5 + 0.4 * nrm[0], 0.5 + 0.4 * nrm[1],
                                    ring, 0.75))
            p[:] = nrm * (R - ball_r - 0.5)
        if record:
            states.append((p[0], p[1]))
    last = broke[-1]
    return states, events, broke, last


def simulate(style: Style, rng: np.random.Generator, *, width: int, height: int,
             fps: int, duration: float) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    cx, cy = (ax0 + ax1) / 2, (ay0 + ay1) / 2
    n_rings = int(rng.choice([5, 6, 7, 8]))
    r_out = (ax1 - ax0) / 2 - 30 * k
    radii = list(np.linspace(r_out * 0.28, r_out, n_rings))
    omegas = [float(rng.uniform(0.5, 1.1) * (1 if i % 2 == 0 else -1)) for i in range(n_rings)]
    phases = [float(rng.uniform(0, TAU)) for _ in range(n_rings)]
    ball_r = 22 * k                                     # big enough to read as a quiabo/mocassim
    v0 = style.speed[0] * k * 1.1
    target = duration - REBUILD - rng.uniform(0.8, 1.5)

    best = None
    for attempt in range(6):                             # chaotic: search, keep the closest fit
        seed_seq = [int(rng.integers(2**31)), 5]
        lo, hi = 0.25, 2.2
        for _ in range(14):
            mid = (lo + hi) / 2
            _, _, _, last = _run(seed_seq, mid, radii=radii, omegas=omegas, phases=phases,
                                 ball_r=ball_r, v0=v0, fps=fps, duration=duration, record=False)
            ok = last is not None and last <= duration - REBUILD - 0.5
            score = abs(last - target) if last is not None else 1e9
            if ok and (best is None or score < best[0]):
                best = (score, seed_seq, mid)
            if last is None or last > target:
                lo = mid
            else:
                hi = mid
        if best and best[0] < 2.0:
            break
    if best is None:
        raise RuntimeError("escape: could not fit the rings into this duration")
    _, seed_seq, gap = best
    states, events, broke, last = _run(seed_seq, gap, radii=radii, omegas=omegas, phases=phases,
                                       ball_r=ball_r, v0=v0, fps=fps, duration=duration,
                                       record=True)

    # finale: after the last ring, glide back to the center while the rings redraw
    n_frames = len(states)
    rebuild_start = duration - REBUILD
    color_i = int(rng.integers(len(style.palette)))
    frames, counts = [], []
    intensity = np.zeros(n_frames, np.float32)
    snap = None
    for f, (x, y) in enumerate(states):
        t = f / fps
        if t >= rebuild_start:
            if snap is None:
                snap = (x, y)
            u = (t - rebuild_start) / REBUILD
            e = 1 - (1 - u) ** 3
            x, y = snap[0] * (1 - e), snap[1] * (1 - e)
        out = np.zeros((1, N_COLS), np.float32)
        out[0, X], out[0, Y] = cx + x, cy + y
        out[0, R] = ball_r
        out[0, COLOR] = color_i
        out[0, ALPHA] = 1.0
        frames.append(out)
        left = sum(1 for b in broke if b is None or b > t)
        counts.append(left if t >= 3.0 and t < rebuild_start else 0)
        intensity[f] = 1 - left / n_rings
    events.append(Event(rebuild_start, "implode", 0.5, 0.5, 0.5, 1.0))
    events.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))
    events.sort(key=lambda e: e.t)

    hits_by_frame = np.zeros(n_frames, np.float32)
    for e in events:
        if e.kind == "lane":
            hits_by_frame[min(n_frames - 1, int(e.t * fps + 1e-6))] = 1.0
    flash = np.zeros(n_frames, np.float32)
    for f in range(n_frames):
        flash[f] = max(hits_by_frame[f], flash[f - 1] * 0.8 if f else 0.0)
        frames[f][0, FLASH] = flash[f]

    colors = style.palette_rgb()
    pal = len(colors)

    def decor(ctx: cairo.Context, f: int, t: float, light: bool, kk: float) -> None:
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for i, rad in enumerate(radii):
            cr, cg, cb = colors[int(i * pal / n_rings) % pal]
            b = broke[i]
            gap_c = phases[i] + omegas[i] * t
            if t >= rebuild_start:                       # redraw, outer ring first
                u = (t - rebuild_start) / REBUILD
                share = np.clip(u * 1.4 - (n_rings - 1 - i) / n_rings * 0.4, 0, 1)
                if share <= 0:
                    continue
                ctx.set_line_width(6 * kk)
                ctx.set_source_rgba(cr, cg, cb, 0.9)
                start = gap_c + gap / 2
                ctx.arc(cx, cy, rad, start, start + (TAU - gap) * share)
                ctx.stroke()
                continue
            if b is not None and t >= b:
                u = (t - b) / 0.6                        # shatter: expand and fade
                if u < 1:
                    ctx.set_line_width(6 * (1 - u) * kk + 1)
                    ctx.set_source_rgba(cr, cg, cb, (1 - u) ** 2)
                    ctx.arc(cx, cy, rad * (1 + 0.25 * u), gap_c + gap / 2, gap_c - gap / 2 + TAU)
                    ctx.stroke()
                continue
            ctx.set_line_width(6 * kk)
            ctx.set_source_rgba(cr, cg, cb, 0.95)
            ctx.arc(cx, cy, rad, gap_c + gap / 2, gap_c - gap / 2 + TAU)
            ctx.stroke()

    return Timeline(width, height, fps, duration, frames, counts, events, intensity,
                    meta={"mechanic": "escape", "lanes": n_rings, "harmony": "static",
                          "goal": "{a} {coisa} escapar de todos os anéis", "rule": "escape_rings",
                          "gap": round(gap, 3), "last_break": round(last or -1, 2),
                          "pop_label": ""},
                    arena=(ax0, ay0, ax1, ay1), decor=decor)
