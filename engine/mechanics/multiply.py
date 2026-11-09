"""Mechanic: "split at the portal".

Rule shown to the viewer: a glowing portal sits on each wall; a ball that
touches a visible portal ALWAYS splits in two (and always plays a note).
No exceptions: the rule is the promise. Pacing is controlled only through
the portals themselves (size, position, opening/closing, all visible), so the
crowd follows a smooth growth curve and lands exactly on the number promised
by the hook, at which point every portal snaps shut. At the end everything spirals into the center and vanishes, which
matches frame 0 (one ball being born at the center): a seamless loop.
"""
from __future__ import annotations

import math

import numpy as np

from ..styles import Style
from .base import ALPHA, COLOR, FLASH, N_COLS, R, X, Y, Event, Timeline, safe_arena

LEFT, RIGHT, TOP, BOTTOM = range(4)


def _inward(vx: float, vy: float, wall: int) -> tuple[float, float]:
    if wall == LEFT:
        vx = abs(vx)
    elif wall == RIGHT:
        vx = -abs(vx)
    elif wall == TOP:
        vy = abs(vy)
    else:
        vy = -abs(vy)
    return vx, vy


def _rot(vx: float, vy: float, a: float) -> tuple[float, float]:
    c, s = math.cos(a), math.sin(a)
    return vx * c - vy * s, vx * s + vy * c


def _incoming(P: np.ndarray, V: np.ndarray, wall: int, r: float, w: int, h: int,
              horizon: float) -> np.ndarray:
    """Along-wall coordinates of balls that will hit `wall` within `horizon` seconds."""
    with np.errstate(divide="ignore", invalid="ignore"):
        if wall in (LEFT, RIGHT):
            m = V[:, 0] < 0 if wall == LEFT else V[:, 0] > 0
            th = ((P[m, 0] - r) / -V[m, 0]) if wall == LEFT else ((w - r - P[m, 0]) / V[m, 0])
            along = P[m, 1] + V[m, 1] * th
            lim = h
        else:
            m = V[:, 1] < 0 if wall == TOP else V[:, 1] > 0
            th = ((P[m, 1] - r) / -V[m, 1]) if wall == TOP else ((h - r - P[m, 1]) / V[m, 1])
            along = P[m, 0] + V[m, 0] * th
            lim = w
    ok = (along > 0) & (along < lim) & (th >= 0) & (th < horizon)
    return along[ok]


def _quietest_spot(incoming: np.ndarray, half: float, length: float, r: float) -> float:
    """Spot on the wall farthest from every incoming ball (to stay out of the way)."""
    cands = np.linspace(half + r, length - half - r, 21)
    if len(incoming) == 0:
        return float(cands[len(cands) // 2])
    d = np.min(np.abs(cands[:, None] - incoming[None, :]), axis=1)
    return float(cands[int(np.argmax(d))])


def _next_hit(P: np.ndarray, V: np.ndarray, wall: int, r: float, w: int, h: int) -> float | None:
    """Coordinate along `wall` where the soonest ball heading to it will land."""
    if wall == LEFT:
        m = V[:, 0] < 0
        th = (P[m, 0] - r) / -V[m, 0]
        along = P[m, 1] + V[m, 1] * th
        lim = h
    elif wall == RIGHT:
        m = V[:, 0] > 0
        th = (w - r - P[m, 0]) / V[m, 0]
        along = P[m, 1] + V[m, 1] * th
        lim = h
    elif wall == TOP:
        m = V[:, 1] < 0
        th = (P[m, 1] - r) / -V[m, 1]
        along = P[m, 0] + V[m, 0] * th
        lim = w
    else:
        m = V[:, 1] > 0
        th = (h - r - P[m, 1]) / V[m, 1]
        along = P[m, 0] + V[m, 0] * th
        lim = w
    ok = (along > r) & (along < lim - r) & (th > 0.25)     # skip hits too soon to reach
    if not ok.any():
        return None
    j = np.argmin(np.where(ok, th, np.inf))
    return float(along[j])


def simulate(style: Style, rng: np.random.Generator, *, width: int, height: int,
             fps: int, duration: float, substeps: int = 3) -> Timeline:
    k = width / 1080
    full_w, full_h = width, height
    arena = safe_arena(width, height)
    ox, oy = arena[0], arena[1]
    # physics runs in arena-local coordinates
    width, height = int(arena[2] - arena[0]), int(arena[3] - arena[1])
    speed = (style.speed[0] * k, style.speed[1] * k)
    max_balls = int(rng.choice(style.crowd))
    implode_t = 3.5
    hold_t = rng.uniform(3.0, 5.0)
    first_split = 2.2
    grow_end = duration - implode_t - hold_t
    grow_power = rng.uniform(1.4, 1.8)
    vmax = 700 * k                                  # portal glide speed limit (px/s)
    portals_open_t = 1.4                             # portals appear while the hook is on screen
    birth_anim = 0.3

    cap = max_balls + 8                              # corner hits can split twice in one step
    pos = np.zeros((cap, 2))
    vel = np.zeros((cap, 2))
    color = np.zeros(cap, np.float32)
    birth = np.zeros(cap)
    flash = np.zeros(cap, np.float32)
    n = 1
    cx, cy = width / 2, height / 2
    pos[0] = (cx, cy)
    # avoid the center->corner diagonal (~60 deg on 9:16): it ping-pongs between corners
    elev = math.radians(rng.uniform(25, 40) if rng.random() < 0.5 else rng.uniform(67, 76))
    ang = elev * rng.choice([-1, 1]) + (math.pi if rng.random() < 0.5 else 0.0)
    sp = rng.uniform(*speed)
    vel[0] = (math.cos(ang) * sp, math.sin(ang) * sp)
    color[0] = rng.integers(len(style.palette))
    base_r = style.ball_radius * k
    scale = 1.0

    # one portal per wall
    portals = []
    for w in (LEFT, RIGHT, TOP, BOTTOM):
        length = height if w in (LEFT, RIGHT) else width
        portals.append({
            "wall": w, "len": length, "L": 0.12 * length,
            "base": rng.uniform(0.35, 0.65) * length, "amp": 0.22 * length,
            "omega": rng.uniform(0.12, 0.25) * rng.choice([-1, 1]),
            "phase": rng.uniform(0, 2 * math.pi), "flash": 0.0, "v": 0.0,
            "open": 0.0,
        })
        portals[-1]["c"] = portals[-1]["base"]

    n_frames = int(round(duration * fps))
    dt = 1.0 / fps / substeps
    frames: list[np.ndarray] = []
    counts: list[int] = []
    portal_frames: list[list[tuple]] = []
    events: list[Event] = []
    intensity = np.zeros(n_frames, np.float32)
    sealed = False                                    # target reached: portals shut for good

    implode_start = int(round((duration - implode_t) * fps))
    snap = None
    swirl = rng.choice([-1.0, 1.0]) * rng.uniform(1.0, 1.8) * 2 * math.pi

    for f in range(n_frames):
        t = f / fps
        if f < implode_start:
            target_scale = (20.0 / (20.0 + n)) ** 0.3
            scale += (target_scale - scale) * 0.05
            r = base_r * scale

            u = min(1.0, max(0.0, (t - first_split) / (grow_end - first_split)))
            n_des = 1 + (max_balls - 1) * u ** grow_power if t >= first_split else 1

            # Pacing controller. It never vetoes a split; it only moves, resizes,
            # opens and closes the portals (all visible to the viewer).
            #   behind schedule -> portals grow and glide to where the next ball lands
            #   on schedule     -> drift
            #   ahead           -> shrink and slide away from incoming balls
            #   far ahead       -> close (fade out) until the schedule catches up
            err = (n_des - n) / max(3.0, n_des)
            for p in portals:
                lmin, lmax = 40 * k, 0.40 * p["len"]
                p["L"] = float(np.clip(p["L"] * math.exp(0.06 * np.clip(err * 4, -1, 1)), lmin, lmax))
                target = p["base"] + p["amp"] * math.sin(p["omega"] * t + p["phase"])
                if err > -0.02:
                    hit = _next_hit(pos[:n], vel[:n], p["wall"], r, width, height)
                    if hit is not None:
                        target = hit
                elif err < -0.08:
                    inc = _incoming(pos[:n], vel[:n], p["wall"], r, width, height, 1.5)
                    target = _quietest_spot(inc, p["L"], p["len"], r)
                acc = 36.0 * (target - p["c"]) - 12.0 * p["v"]     # critically damped spring
                p["v"] = float(np.clip(p["v"] + acc / fps, -vmax, vmax))  # calm, readable motion
                # the whole portal stays on its own wall, clear of the corners: a ball
                # bouncing off the side wall in a corner must never graze a portal
                edge = min(p["L"] + 2.5 * r, p["len"] / 2)
                p["c"] = float(np.clip(p["c"] + p["v"] / fps, edge, p["len"] - edge))
                want_open = 0.0 if (sealed or t < portals_open_t or err < -0.3) else 1.0
                p["open"] += (want_open - p["open"]) * 0.18
                if p["open"] < 0.02:
                    p["open"] = 0.0
                p["flash"] *= 0.9

            for s in range(substeps):
                ts = t + s * dt
                P = pos[:n]
                V = vel[:n]
                P += V * dt
                hits = [P[:, 0] < r, P[:, 0] > width - r, P[:, 1] < r, P[:, 1] > height - r]
                P[hits[LEFT], 0] = r
                V[hits[LEFT], 0] = np.abs(V[hits[LEFT], 0])
                P[hits[RIGHT], 0] = width - r
                V[hits[RIGHT], 0] = -np.abs(V[hits[RIGHT], 0])
                P[hits[TOP], 1] = r
                V[hits[TOP], 1] = np.abs(V[hits[TOP], 1])
                P[hits[BOTTOM], 1] = height - r
                V[hits[BOTTOM], 1] = -np.abs(V[hits[BOTTOM], 1])

                n_now = n
                for wall in range(4):
                    for i in np.nonzero(hits[wall])[0]:
                        x, y = P[i]
                        along = y if wall in (LEFT, RIGHT) else x
                        # touch = any overlap between the ball and the drawn segment (+ round cap)
                        portal = next((p for p in portals if p["wall"] == wall and p["open"] > 0
                                       and abs(along - p["c"]) <= p["L"] * p["open"] + r + 6 * k), None)
                        if portal is None:
                            events.append(Event(ts, "bounce", x / width, y / height, 1 - y / height, 0.6))
                            continue
                        # split: parent and child fan out symmetrically from the reflection
                        a = rng.uniform(0.3, 0.55)
                        vx, vy = V[i]
                        spd = math.hypot(vx, vy)
                        pvx, pvy = _inward(*_rot(vx, vy, a), wall)
                        cvx, cvy = _inward(*_rot(vx, vy, -a), wall)
                        norm_p = math.hypot(pvx, pvy) or 1
                        norm_c = math.hypot(cvx, cvy) or 1
                        V[i] = (pvx / norm_p * spd, pvy / norm_p * spd)
                        csp = rng.uniform(*speed)
                        pos[n] = (x, y)
                        vel[n] = (cvx / norm_c * csp, cvy / norm_c * csp)
                        color[n] = rng.integers(len(style.palette))
                        birth[n] = ts
                        flash[n] = 1.0
                        flash[i] = 1.0
                        portal["flash"] = 1.0
                        events.append(Event(ts, "spawn", x / width, y / height, 1 - y / height, 1.0))
                        n += 1
                        if n >= max_balls and not sealed:     # promise kept: shut every portal now
                            sealed = True
                            for q in portals:
                                q["open"] = 0.0
                                q["flash"] = 1.0
                            events.append(Event(ts, "sealed", 0.5, 0.5, 0.5, 1.0))
                # newborns (rows n_now..n) start moving next substep
                del n_now

            age = np.clip((t - birth[:n]) / birth_anim, 0.0, 1.0)
            if f == 0:
                age[0] = 0.0
            out = np.zeros((n, N_COLS), np.float32)
            out[:, X] = pos[:n, 0] + ox
            out[:, Y] = pos[:n, 1] + oy
            out[:, R] = r * (1 - (1 - age) ** 3)
            out[:, COLOR] = color[:n]
            out[:, ALPHA] = 1.0
            out[:, FLASH] = flash[:n]
            flash[:n] *= 0.85
            intensity[f] = n / max_balls
            portal_frames.append([(p["wall"], p["c"], p["L"] * p["open"], p["flash"]) for p in portals])
            counts.append(n)
        else:
            if snap is None:
                snap = (pos[:n].copy(), base_r * scale)
                events.append(Event(t, "implode", 0.5, 0.5, 0.5, 1.0))
            p0, r0 = snap
            u = (f - implode_start) / max(1, n_frames - 1 - implode_start)
            e = u ** 2.4
            theta = swirl * e
            ct, st = math.cos(theta), math.sin(theta)
            dx, dy = p0[:, 0] - cx, p0[:, 1] - cy
            kk = 1.0 - e
            out = np.zeros((n, N_COLS), np.float32)
            out[:, X] = cx + (dx * ct - dy * st) * kk + ox
            out[:, Y] = cy + (dx * st + dy * ct) * kk + oy
            out[:, R] = r0 * (1.0 - e)
            out[:, COLOR] = color[:n]
            out[:, ALPHA] = 1.0
            out[:, FLASH] = e
            intensity[f] = 1.0 if u < 0.85 else (1.0 - u) / 0.15
            fade = max(0.0, 1 - u * 3)                 # portals dissolve at the start of the finale
            portal_frames.append([(p["wall"], p["c"], p["L"] * p["open"] * fade, 0.0) for p in portals])
            counts.append(n)                           # counter holds the final number

        frames.append(out)

    events.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))
    events.sort(key=lambda e: e.t)
    return Timeline(full_w, full_h, fps, duration, frames, counts, events, intensity,
                    meta={"mechanic": "multiply", "target": max_balls, "reached": n,
                          "hook_number": max_balls, "implode_t": implode_t,
                          "rule": "portal_split"},
                    portals=portal_frames, arena=arena)
