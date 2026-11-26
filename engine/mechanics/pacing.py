"""Pacing rule for EVERY video: it starts as the rule naturally starts and only ever
gets more dynamic - never slower, never calmer (viewers lose patience as a 60-90 s
video goes on, so the energy has to keep climbing).

How: the rule is simulated over a longer stretch of its own time, then played
back with a playback speed that ramps up monotonically from 1x at the start to
`PEAK_SPEED` at the end. Positions are interpolated between simulated frames so
the acceleration is smooth; sound events are moved to the moment they are seen,
so the notes get denser together with the motion. The rule's promise is kept
exactly: nothing is skipped or altered, only played faster and faster.
"""
from __future__ import annotations

import math

import numpy as np

from .base import ALPHA, COLOR, Event, Timeline

PEAK_SPEED = 1.75       # playback speed at the last frame
CURVE = 1.4             # >1: patient start, stronger push in the second half


def speed(u: float) -> float:
    """Playback speed at video fraction u in [0, 1]: 1 -> PEAK_SPEED, never decreasing."""
    return 1.0 + (PEAK_SPEED - 1.0) * max(0.0, min(1.0, u)) ** CURVE


def sim_duration(duration: float) -> float:
    """Rule time needed to fill `duration` seconds of video."""
    return duration * (1.0 + (PEAK_SPEED - 1.0) / (CURVE + 1.0))


def _sim_time(t: np.ndarray, duration: float, start: float = 0.0) -> np.ndarray:
    u = np.clip(t / duration, 0, 1)
    return start + duration * (u + (PEAK_SPEED - 1.0) * u ** (CURVE + 1.0) / (CURVE + 1.0))


def warmup(sim: Timeline, threshold: float = 0.2, cap: float = 0.35) -> float:
    """Fraction of a simulation spent warming up (almost nothing on screen) before its
    intensity reaches `threshold` of its peak; capped so the rule's story stays intact."""
    def reached(a: np.ndarray, th: float) -> float:
        return float(np.argmax(a >= th * a.max())) / a.size if a.size and a.max() > 0 else 0.0
    # intensity (how much is happening) and, where the rule has them, visible objects
    w = max(reached(np.asarray(sim.intensity, float), threshold),
            reached(np.asarray(sim.counts, float), 1.5 * threshold))
    return min(cap, w)


def accelerate(sim: Timeline, duration: float, start: float = 0.0) -> Timeline:
    """Resample a timeline simulated over start + sim_duration(duration) into `duration`
    seconds of video with ever-increasing playback speed. `start` (rule seconds) skips the
    warm-up, so the video opens with the action already going."""
    fps = sim.fps
    n_sim = sim.n_frames
    n = int(round(duration * fps))
    t_video = np.arange(n) / fps
    s = np.minimum(_sim_time(t_video, duration, start) * fps, n_sim - 1)    # fractional sim frame per video frame
    idx = np.rint(s).astype(int)

    frames = []
    for sf in s:
        a = int(math.floor(sf))
        b = min(a + 1, n_sim - 1)
        w = sf - a
        fa, fb = sim.frames[a], sim.frames[b]
        if w < 1e-6 or len(fa) != len(fb) or len(fa) == 0:
            frames.append(fa if w < 0.5 else fb)
            continue
        out = fa + (fb - fa) * np.float32(w)                       # smooth motion between sim frames
        out[:, COLOR] = fa[:, COLOR] if w < 0.5 else fb[:, COLOR]
        if out.shape[1] > COLOR + 3:                              # sprite kind / pose: never blended
            out[:, 6:] = (fa if w < 0.5 else fb)[:, 6:]
        jump = np.abs(fb[:, 0] - fa[:, 0]) + np.abs(fb[:, 1] - fa[:, 1]) > 0.2 * sim.width
        if jump.any():                                              # teleports (laps, respawns): no smear
            out[jump] = (fa if w < 0.5 else fb)[jump]
        out[:, ALPHA] = np.clip(out[:, ALPHA], 0, 1)
        frames.append(out.astype(np.float32, copy=False))

    # invert the time map for sound events (monotonic -> interpolation is exact enough)
    t_fine = np.linspace(0, duration, n * 4 + 1)
    s_fine = _sim_time(t_fine, duration, start)
    sim_end = s_fine[-1]
    events = []
    for e in sim.events:
        if e.kind == "end":
            continue
        if e.t > sim_end + 1e-6 or e.t < start:          # skipped warm-up: no pile of sounds at 0 s
            continue
        events.append(Event(float(np.interp(e.t, s_fine, t_fine)), e.kind, e.x, e.y, e.pitch, e.strength))
    events.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))
    events.sort(key=lambda e: e.t)

    def wrap(fn):
        if fn is None:
            return None
        return lambda ctx, f, t, light, k: fn(ctx, int(idx[min(f, n - 1)]), idx[min(f, n - 1)] / fps, light, k)

    meta = dict(sim.meta)
    meta["pace_peak"] = PEAK_SPEED              # primitives only: generate() keeps them in the json
    meta["sim_duration"] = round(sim.duration, 2)
    meta["skip_warmup"] = round(start, 2)
    return Timeline(
        width=sim.width, height=sim.height, fps=fps, duration=duration,
        frames=frames,
        counts=[sim.counts[i] for i in idx],
        events=events,
        intensity=np.asarray(sim.intensity, np.float32)[idx],
        meta=meta,
        portals=[sim.portals[i] for i in idx] if sim.portals else [],
        arena=sim.arena,
        decor=wrap(sim.decor),
        trail_decor=wrap(sim.trail_decor),
        hud=wrap(sim.hud),
        counter_suffix=sim.counter_suffix,
    )
