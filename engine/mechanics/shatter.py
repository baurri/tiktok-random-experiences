"""Mechanic: "split until it vanishes".

One big ball drifts in the arena. Rule shown to the viewer: EVERY time a
ball hits a wall it splits into two smaller ones; the smallest generation
vanishes on its next hit instead. Every hit, no exceptions, always with a
note. The cascade grows (1, 2, 4, ... 2^G) and then empties the screen.

Pacing never touches the rule: before rendering, the global speed is tuned
by binary search on the (deterministic) simulation so the last ball pops
right before the end. Then the empty arena hands over to frame 0, where the
big ball is born again: a seamless loop.
"""
from __future__ import annotations

import math

import numpy as np

from ..styles import Style
from .base import ALPHA, COLOR, FLASH, N_COLS, R, X, Y, Event, Timeline, safe_arena

LEFT, RIGHT, TOP, BOTTOM = range(4)


def _run(style: Style, seed_seq, speed_scale: float, *, aw: float, ah: float, k: float,
         fps: int, duration: float, generations: int, record: bool):
    rng = np.random.default_rng(seed_seq)
    r0 = 0.20 * aw
    cap = 2 ** (generations + 1)
    pos = np.zeros((cap, 2))
    vel = np.zeros((cap, 2))
    gen = np.zeros(cap, int)
    alive = np.zeros(cap, bool)
    color = np.zeros(cap, np.float32)
    birth = np.zeros(cap)
    flash = np.zeros(cap, np.float32)
    v0 = rng.uniform(*style.speed) * k * 0.35 * speed_scale
    ang = math.radians(rng.uniform(25, 40) if rng.random() < 0.5 else rng.uniform(55, 70))
    ang = ang * rng.choice([-1, 1]) + (math.pi if rng.random() < 0.5 else 0.0)
    vel[0] = (math.cos(ang) * v0, math.sin(ang) * v0)
    # place the ball so its first hit lands ~2 s in, whatever the tuned speed is
    vx, vy = vel[0]
    tx = ((aw - r0) - aw / 2) / vx if vx > 0 else (r0 - aw / 2) / vx
    ty = ((ah - r0) - ah / 2) / vy if vy > 0 else (r0 - ah / 2) / vy
    t_hit = min(tx, ty)
    back = max(0.0, t_hit - 2.0)
    pos[0] = (aw / 2 + vx * back, ah / 2 + vy * back)
    alive[0] = True
    color[0] = rng.integers(len(style.palette))
    used = 1

    n_frames = int(round(duration * fps))
    substeps = 3
    dt = 1.0 / fps / substeps
    frames, counts, events = [], [], []
    last_event = None
    for f in range(n_frames):
        t = f / fps
        for s in range(substeps):
            ts = t + s * dt
            idx = np.nonzero(alive[:used])[0]
            if len(idx) == 0:
                break
            rad = r0 / (math.sqrt(2) ** gen[idx])
            pos[idx] += vel[idx] * dt
            for j, i in enumerate(idx):
                r = rad[j]
                x, y = pos[i]
                wall = (LEFT if x < r else RIGHT if x > aw - r else
                        TOP if y < r else BOTTOM if y > ah - r else None)
                if wall is None:
                    continue
                if wall == LEFT:
                    pos[i, 0], vel[i, 0] = r, abs(vel[i, 0])
                elif wall == RIGHT:
                    pos[i, 0], vel[i, 0] = aw - r, -abs(vel[i, 0])
                elif wall == TOP:
                    pos[i, 1], vel[i, 1] = r, abs(vel[i, 1])
                else:
                    pos[i, 1], vel[i, 1] = ah - r, -abs(vel[i, 1])
                xn, yn = pos[i, 0] / aw, pos[i, 1] / ah
                if gen[i] >= generations:                     # smallest: vanish
                    alive[i] = False
                    events.append(Event(ts, "pop", xn, yn, 1 - yn, 0.8))
                    last_event = ts
                    continue
                # split: parent becomes child A (same index, keeps trails), child B appended
                a = rng.uniform(0.35, 0.6)
                vx, vy = vel[i]
                spd = math.hypot(vx, vy) * 1.18                   # each generation livelier: fewer but faster pieces
                ca, sa = math.cos(a), math.sin(a)
                dirs = [(vx * ca - vy * sa, vx * sa + vy * ca), (vx * ca + vy * sa, -vx * sa + vy * ca)]
                fixed = []
                for dx, dy in dirs:
                    if wall == LEFT:
                        dx = abs(dx)
                    elif wall == RIGHT:
                        dx = -abs(dx)
                    elif wall == TOP:
                        dy = abs(dy)
                    else:
                        dy = -abs(dy)
                    nrm = math.hypot(dx, dy) or 1.0
                    fixed.append((dx / nrm * spd, dy / nrm * spd))
                rc = r / math.sqrt(2)
                along = np.array([0.0, 1.0]) if wall in (LEFT, RIGHT) else np.array([1.0, 0.0])
                base = pos[i].copy()
                gen[i] += 1
                vel[i] = fixed[0]
                pos[i] = base - along * rc * 0.8
                b = used
                used += 1
                alive[b] = True
                gen[b] = gen[i]
                vel[b] = fixed[1]
                pos[b] = base + along * rc * 0.8
                color[b] = rng.integers(len(style.palette))
                birth[b] = ts
                flash[i] = flash[b] = 1.0
                for q in (i, b):                                  # keep inside the arena
                    pos[q, 0] = min(max(pos[q, 0], rc), aw - rc)
                    pos[q, 1] = min(max(pos[q, 1], rc), ah - rc)
                events.append(Event(ts, "spawn", xn, yn, 1 - yn, 1.0))
                last_event = ts
        if record:
            out = np.zeros((used, N_COLS), np.float32)
            rad = r0 / (np.sqrt(2) ** gen[:used])
            age = np.clip((t - birth[:used]) / 0.25, 0, 1)
            if f == 0:
                age[0] = 0.0
            grow = 1 - (1 - age) ** 3
            out[:, X] = pos[:used, 0]
            out[:, Y] = pos[:used, 1]
            out[:, R] = np.where(alive[:used], rad * np.maximum(grow, np.where(birth[:used] > 0, 0.6, grow)), 0)
            out[:, COLOR] = color[:used]
            out[:, ALPHA] = alive[:used].astype(np.float32)
            out[:, FLASH] = flash[:used]
            flash[:used] *= 0.85
            frames.append(out)
            counts.append(int(alive[:used].sum()))
    return frames, counts, events, last_event, bool(alive[:used].any())


def simulate(style: Style, rng: np.random.Generator, *, width: int, height: int,
             fps: int, duration: float) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    aw, ah = ax1 - ax0, ay1 - ay0
    generations = int(rng.choice([5, 6]))
    seed_seq = [int(rng.integers(2**31)), 7]
    target_end = duration - rng.uniform(1.2, 2.0)       # last pop, then a beat of silence

    # binary search on speed: faster -> the cascade ends sooner
    lo, hi = 0.15, 6.0
    for _ in range(18):
        mid = math.sqrt(lo * hi)
        _, _, _, last, still = _run(style, seed_seq, mid, aw=aw, ah=ah, k=k, fps=fps,
                                    duration=duration, generations=generations, record=False)
        if still or last is None or last > target_end:
            lo = mid
        else:
            hi = mid
    frames, counts, events, last, still = _run(style, seed_seq, hi, aw=aw, ah=ah, k=k, fps=fps,
                                               duration=duration, generations=generations,
                                               record=True)
    for fr in frames:
        fr[:, X] += ax0
        fr[:, Y] += ay0
    total = max(1, len(events))
    done = np.searchsorted(np.array([e.t for e in events]), np.arange(len(frames)) / fps)
    intensity = np.minimum(1.0, done / total * 1.3).astype(np.float32)
    events.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))
    return Timeline(width, height, fps, duration, frames, counts, events, intensity,
                    meta={"mechanic": "shatter", "goal": "sumir tudo", "rule": "split_vanish",
                          "generations": generations, "speed_scale": round(hi, 3),
                          "last_pop": round(last or 0, 2), "unfinished": still},
                    arena=(ax0, ay0, ax1, ay1))
