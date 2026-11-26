"""Shared types for mechanics (the "physics" of a video).

A mechanic simulates the whole video up front and returns a Timeline:
per-frame object states for the renderer + a list of sound events for the
synthesizer. Simulating first lets audio and video be produced independently
and keeps every video reproducible from its seed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

# Columns of a frame-state row.
X, Y, R, COLOR, ALPHA, FLASH = range(6)
N_COLS = 6
# optional extra columns (engine/sprites.py): which character, which pose/expression (-1 = automatic)
KIND, EXPR = 6, 7
N_EXT = 8


def safe_arena(width: int, height: int) -> tuple[float, float, float, float]:
    """Area clear of TikTok's UI: top tabs, caption at the bottom (no on-screen counter anymore)."""
    sx, sy = width / 1080, height / 1920
    return (60 * sx, 230 * sy, width - 60 * sx, height - 330 * sy)


@dataclass
class Event:
    t: float          # seconds
    kind: str         # "bounce" | "spawn" | "lane" | "implode" | "sealed" | "end"
    x: float          # 0..1 normalized position (pan)
    y: float
    pitch: float      # 0..1 suggested pitch; for "lane" events: the lane index
    strength: float = 1.0


@dataclass
class Timeline:
    width: int
    height: int
    fps: int
    duration: float
    frames: list[np.ndarray]          # each (n, N_COLS) float32
    counts: list[int]                 # visible object count per frame (for the counter)
    events: list[Event]
    intensity: np.ndarray             # per-frame 0..1 "how much is happening" (drives drone, glow)
    meta: dict = field(default_factory=dict)
    # per-frame mechanic-specific decorations, e.g. portals: [(wall, center, half_len, flash)]
    portals: list[list[tuple]] = field(default_factory=list)
    # play area inside TikTok's safe zone (x0, y0, x1, y1) in px; events are normalized to it
    arena: tuple[float, float, float, float] | None = None
    # optional mechanic-specific drawing: decor(ctx, frame, t, light, k), drawn under the objects
    decor: Callable | None = None
    # optional drawing into the persistent light/trail layer (webs, ink): same signature
    trail_decor: Callable | None = None
    # optional drawing ON TOP of the objects (numbers on slices, result banners): same signature
    hud: Callable | None = None
    counter_suffix: str = ""          # e.g. "%" for fill-percentage counters

    @property
    def n_frames(self) -> int:
        return len(self.frames)
