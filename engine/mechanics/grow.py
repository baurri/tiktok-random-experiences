"""Mechanic: "grows on every bounce".

A small ball falls inside a big circle under gravity. Rule shown to the
viewer: EVERY bounce on the circle makes it grow (and plays a note). As it
grows there is less room, so bounces come faster and faster: a natural
crescendo. The counter shows how full the circle is (%). At 100% it bursts,
the circle stays empty for a beat, and frame 0 (a tiny ball appearing)
closes the loop.

Pacing never touches the rule: the growth per bounce is tuned by binary
search on the deterministic simulation so the burst lands near the end.
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from ..styles import Style
from .base import ALPHA, COLOR, FLASH, N_COLS, R, X, Y, Event, Timeline, safe_arena

TAU = 2 * math.pi


def _run(seed_seq, growth: float, *, rc: float, r0: float, v0: float, g: float,
         fps: int, duration: float, record: bool):
    rng = np.random.default_rng(seed_seq)
    ang = rng.uniform(-0.5, 0.5) + (0 if rng.random() < 0.5 else math.pi)
    p = np.array([rng.uniform(-0.3, 0.3) * rc, -0.45 * rc])
    v = np.array([math.cos(ang) * v0, rng.uniform(-0.2, 0.2) * v0])
    r = r0
    full = rc * 0.94
    substeps = 4
    dt = 1.0 / fps / substeps
    n_frames = int(round(duration * fps))
    states, events = [], []
    burst_t = None
    flash = 0.0
    contact = 0.0
    for f in range(n_frames):
        t = f / fps
        if burst_t is None:
            for s in range(substeps):
                ts = t + s * dt
                v[1] += g * dt
                p += v * dt
                d = math.hypot(p[0], p[1])
                if d + r >= rc:
                    nrm = p / (d or 1.0)
                    vn = float(v @ nrm)
                    if vn > 0:
                        v -= 2 * vn * nrm
                    # keep the energy alive: never let it settle at the bottom
                    spd = math.hypot(v[0], v[1])
                    if spd < v0 * 0.85:
                        v *= v0 * 0.85 / (spd or 1.0)
                    r = min(full, r + growth)
                    p[:] = nrm * (rc - r - 0.5)
                    flash = 1.0
                    contact = math.atan2(nrm[1], nrm[0])
                    events.append(Event(ts, "spawn", 0.5 + 0.4 * nrm[0], 0.5 + 0.4 * nrm[1],
                                        r / rc, 1.0))
                    if r >= full:
                        burst_t = ts
                        events.append(Event(ts, "implode", 0.5, 0.5, 0.5, 1.0))
                        break
        if record:
            states.append((p[0], p[1], r, flash, contact, burst_t))
        flash *= 0.85
    return states, events, burst_t


def simulate(style: Style, rng: np.random.Generator, *, width: int, height: int,
             fps: int, duration: float) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    cx, cy = (ax0 + ax1) / 2, (ay0 + ay1) / 2
    rc = (ax1 - ax0) / 2 - 30 * k
    r0 = 14 * k
    v0 = style.speed[0] * k * 1.2
    g = 900 * k
    target = duration - rng.uniform(2.2, 3.0)
    best = None                                          # (miss, seed, growth)
    for attempt in range(6):                             # chaotic: try a few paths, keep the best
        seed_seq = [int(rng.integers(2**31)), 3]
        lo, hi = 0.05 * k, 40.0 * k                      # px of growth per bounce
        for _ in range(20):
            mid = math.sqrt(lo * hi)
            _, _, bt = _run(seed_seq, mid, rc=rc, r0=r0, v0=v0, g=g, fps=fps, duration=duration,
                            record=False)
            if bt is not None and bt <= duration - 1.5:
                miss = abs(bt - target)
                if best is None or miss < best[0]:
                    best = (miss, seed_seq, mid)
            if bt is None or bt > target:
                lo = mid
            else:
                hi = mid
        if best and best[0] < 1.0:
            break
    _, seed_seq, growth = best
    states, events, burst_t = _run(seed_seq, growth, rc=rc, r0=r0, v0=v0, g=g, fps=fps,
                                   duration=duration, record=True)
    n_frames = len(states)
    color_i = int(rng.integers(len(style.palette)))
    frames, counts = [], []
    intensity = np.zeros(n_frames, np.float32)
    for f, (x, y, r, fl, _, bt) in enumerate(states):
        t = f / fps
        out = np.zeros((1, N_COLS), np.float32)
        grow_in = min(1.0, t / 0.3)
        if bt is not None and t >= bt:
            u = (t - bt) / 0.35                            # burst: swell and vanish
            out[0, R] = r * (1 + 0.25 * u) if u < 1 else 0.0
            out[0, ALPHA] = max(0.0, 1 - u)
        else:
            out[0, R] = r * (1 - (1 - grow_in) ** 3)
            out[0, ALPHA] = 1.0
        out[0, X] = cx + x
        out[0, Y] = cy + y
        out[0, COLOR] = color_i
        out[0, FLASH] = fl
        frames.append(out)
        pct = int(round(100 * (r - r0) / (rc * 0.94 - r0)))
        counts.append(0 if (bt is not None and t >= bt + 0.6) else max(1, min(100, pct)) if t >= 3 else 0)
        intensity[f] = r / rc
    flash_ring = np.array([s[3] for s in states])
    contact = np.array([s[4] for s in states])
    burst = burst_t
    colors = style.palette_rgb()
    accent = style.rgb("accent")
    text = style.rgb("text_color")

    def decor(ctx: cairo.Context, f: int, t: float, light: bool, kk: float) -> None:
        tr, tg, tb = text
        ctx.set_line_width(4 * kk)
        ctx.set_source_rgba(tr, tg, tb, 0.35 if light else 0.25)
        ctx.arc(cx, cy, rc, 0, TAU)
        ctx.stroke()
        fl = float(flash_ring[f])
        if fl > 0.03:                                      # the bounce point lights up
            cr, cg, cb = accent
            ctx.set_line_width((6 + 8 * fl) * kk)
            ctx.set_source_rgba(cr, cg, cb, fl)
            ctx.arc(cx, cy, rc, contact[f] - 0.25, contact[f] + 0.25)
            ctx.stroke()
        if burst is not None and 0 <= t - burst < 0.9:     # burst shockwave
            u = (t - burst) / 0.9
            cr, cg, cb = colors[color_i]
            ctx.set_line_width(10 * (1 - u) * kk + 1)
            ctx.set_source_rgba(cr, cg, cb, (1 - u) ** 2)
            ctx.arc(cx, cy, rc * (0.6 + 0.7 * u), 0, TAU)
            ctx.stroke()

    events.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))
    return Timeline(width, height, fps, duration, frames, counts, events, intensity,
                    meta={"mechanic": "grow", "goal": "{a} {coisa} encher o círculo",
                          "rule": "grow_on_bounce", "bounces": sum(e.kind == "spawn" for e in events),
                          "burst_t": round(burst or -1, 2), "pop_label": "",
                          "glow_scale": 0.35, "trail_fade_min": 0.35},
                    arena=(ax0, ay0, ax1, ay1), decor=decor, counter_suffix="%")
