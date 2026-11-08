"""Mechanic: "chain reaction".

The arena is sprinkled with sleeping dots. One explodes; its blast ring
grows, and rule shown to the viewer: ANY dot the ring touches explodes too.
Always. The reaction spreads across the screen as branching waves; the
counter shows how many have gone off. When the last one blows, the screen
is empty for a beat, then the dots fade back in: frame 0 again.

A touched dot swells and brightens for a short fuse, then explodes.
Pacing never touches the rule: the blast reach is the smallest radius that
connects every dot (bottleneck of the minimum spanning tree), explosion
times are exact shortest-path times on that graph, and the fuse length is
tuned by binary search so the last blast lands right before the end.
"""
from __future__ import annotations

import heapq
import math

import cairo
import numpy as np

from ..styles import Style
from .base import ALPHA, COLOR, FLASH, N_COLS, R, X, Y, Event, Timeline, safe_arena

TAU = 2 * math.pi


def _scatter(n: int, w: float, h: float, margin: float, rng: np.random.Generator) -> np.ndarray:
    """Roughly even random points (best-candidate sampling)."""
    pts = [rng.uniform([margin, margin], [w - margin, h - margin])]
    for _ in range(n - 1):
        cand = rng.uniform([margin, margin], [w - margin, h - margin], (12, 2))
        d = np.min(np.linalg.norm(cand[:, None, :] - np.array(pts)[None, :, :], axis=2), axis=1)
        pts.append(cand[int(np.argmax(d))])
    return np.array(pts)


def simulate(style: Style, rng: np.random.Generator, *, width: int, height: int,
             fps: int, duration: float) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    aw, ah = ax1 - ax0, ay1 - ay0
    n = int(np.clip(round(duration * rng.uniform(1.9, 2.6) / 10) * 10, 80, 240))   # denser for longer videos
    pts = _scatter(n, aw, ah, 30 * k, rng)
    dist = np.linalg.norm(pts[:, None, :] - pts[None, :, :], axis=2)

    # start near one edge, so the reaction travels across the whole screen
    side = int(rng.integers(4))
    target = [(0.05 * aw, rng.uniform(0.2, 0.8) * ah), (0.95 * aw, rng.uniform(0.2, 0.8) * ah),
              (rng.uniform(0.2, 0.8) * aw, 0.05 * ah), (rng.uniform(0.2, 0.8) * aw, 0.95 * ah)][side]
    start = int(np.argmin(np.linalg.norm(pts - np.array(target), axis=1)))

    # bottleneck radius: largest edge of the MST (Prim)
    in_tree = np.zeros(n, bool)
    best = np.full(n, np.inf)
    best[start] = 0
    bottleneck = 0.0
    for _ in range(n):
        i = int(np.argmin(np.where(in_tree, np.inf, best)))
        in_tree[i] = True
        bottleneck = max(bottleneck, best[i])
        best = np.minimum(best, np.where(in_tree, np.inf, dist[i]))
    nn = np.sort(dist, axis=1)[:, 1]
    reach = max(bottleneck * 1.03, float(np.median(nn)) * 1.6)

    t_first = 2.2
    t_last = duration - rng.uniform(2.8, 3.4)
    grow_time = 1.2                                          # a blast reaches `reach` in 1.2 s

    def cascade(fuse: float) -> tuple[np.ndarray, np.ndarray]:
        """Exact times: touched by the first blast front, explodes `fuse` seconds later."""
        boom = np.full(n, np.inf)
        touched = np.full(n, np.inf)
        boom[start] = t_first
        touched[start] = max(0.0, t_first - fuse)
        heap = [(t_first, start)]
        while heap:
            b, i = heapq.heappop(heap)
            if b > boom[i]:
                continue
            for j in np.nonzero(dist[i] <= reach)[0]:
                tt = b + grow_time * dist[i, j] / reach
                if tt + fuse < boom[j]:
                    boom[j] = tt + fuse
                    touched[j] = tt
                    heapq.heappush(heap, (boom[j], int(j)))
        return boom, touched

    lo, hi = 0.0, 30.0                                       # the fuse sets the pace
    for _ in range(40):
        mid = (lo + hi) / 2
        if cascade(mid)[0].max() < t_last:
            lo = mid
        else:
            hi = mid
    fuse = lo
    boom, touched = cascade(fuse)
    ring_life = grow_time + 0.5

    order = np.argsort(boom)
    events = [Event(float(boom[i]), "spawn", pts[i, 0] / aw, pts[i, 1] / ah, 1 - pts[i, 1] / ah, 1.0)
              for i in order]
    refill = duration - 1.5
    events.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))

    n_frames = int(round(duration * fps))
    pal = len(style.palette)
    colors_idx = rng.integers(0, pal, n).astype(np.float32)
    dot_r = 10 * k
    frames, counts = [], []
    intensity = np.zeros(n_frames, np.float32)
    sorted_boom = boom[order]
    for f in range(n_frames):
        t = f / fps
        since = t - boom
        out = np.zeros((n, N_COLS), np.float32)
        out[:, X] = pts[:, 0] + ax0
        out[:, Y] = pts[:, 1] + ay0
        breathe = 1 + 0.12 * np.sin(t * 2.4 + np.arange(n))
        alive = since < 0
        back = np.clip((t - refill) / 1.2, 0, 1) if t >= refill else 0.0
        # charging: touched by a blast, swelling and brightening until it goes off
        charge = np.clip((t - touched) / max(fuse, 1e-3), 0, 1) * (t >= touched)
        out[:, R] = np.where(alive, dot_r * (breathe + 0.8 * charge),
                             dot_r * 2.2 * np.clip(1 - since / 0.25, 0, 1))
        out[:, ALPHA] = np.where(alive, 1.0, np.clip(1 - since / 0.25, 0, 1))
        if t >= refill:                                   # dots fade back for the loop
            out[:, R] = dot_r
            out[:, ALPHA] = np.maximum(out[:, ALPHA], back)
        out[:, COLOR] = colors_idx
        out[:, FLASH] = np.where((since >= 0) & (since < 0.3), 1 - since / 0.3, np.where(alive, charge, 0))
        frames.append(out)
        gone = int(np.searchsorted(sorted_boom, t, side="right"))
        counts.append(gone if (t >= 3.0 and gone > 0 and t < refill) else 0)
        intensity[f] = gone / n

    colors = style.palette_rgb()

    def decor(ctx: cairo.Context, f: int, t: float, light: bool, kk: float) -> None:
        since = t - boom
        live = np.nonzero((since >= 0) & (since < ring_life))[0]
        for i in live:
            s = since[i]
            rad = reach * min(1.0, s / grow_time)
            fade = 1.0 if s < grow_time else max(0.0, 1 - (s - grow_time) / 0.5)
            cr, cg, cb = colors[int(colors_idx[i]) % pal]
            ctx.set_source_rgba(cr, cg, cb, 0.10 * fade)     # blast disk
            ctx.arc(pts[i, 0] + ax0, pts[i, 1] + ay0, rad, 0, TAU)
            ctx.fill()
            ctx.set_line_width(2.5 * kk)
            ctx.set_source_rgba(cr, cg, cb, 0.75 * fade)     # blast front
            ctx.arc(pts[i, 0] + ax0, pts[i, 1] + ay0, rad, 0, TAU)
            ctx.stroke()

    return Timeline(width, height, fps, duration, frames, counts, events, intensity,
                    meta={"mechanic": "chain", "goal": "{a} {coisa} " + str(n) + " explodir",
                          "rule": "chain_reaction",
                          "reach": round(float(reach), 1), "fuse": round(float(fuse), 2),
                          "pop_label": ""},
                    arena=(ax0, ay0, ax1, ay1), decor=decor)
