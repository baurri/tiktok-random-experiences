"""Audit the promise: no ball may touch a visible portal without splitting.

Replays the simulation for many seeds and checks every plain bounce against
the portals drawn on that frame (with the same overlap rule the viewer sees).

    python scripts/verify_rule.py            # all styles, 10 seeds, 45s and 90s
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.mechanics.base import R  # noqa: E402
from engine.mechanics.multiply import simulate  # noqa: E402
from engine.styles import STYLES  # noqa: E402


def audit(style_key: str, seed: int, duration: float) -> tuple[int, int, int, dict]:
    tl = simulate(STYLES[style_key], np.random.default_rng(seed), width=1080, height=1920,
                  fps=30, duration=duration)
    x0, y0, x1, y1 = tl.arena
    aw, ah = x1 - x0, y1 - y0
    k = 1.0
    violations = 0
    spawns = sum(e.kind == "spawn" for e in tl.events)
    bounces = 0
    for e in tl.events:
        if e.kind != "bounce":
            continue
        bounces += 1
        f = min(int(e.t * tl.fps + 1e-6), len(tl.portals) - 1)   # float-safe frame index
        rows = tl.frames[f]
        r = float(rows[:, R].max()) if len(rows) else 0.0
        x, y = e.x * aw, e.y * ah
        walls = []
        if x <= r + 1:
            walls.append((0, y))
        if x >= aw - r - 1:
            walls.append((1, y))
        if y <= r + 1:
            walls.append((2, x))
        if y >= ah - r - 1:
            walls.append((3, x))
        for wall, along in walls:
            for pw, c, half, _ in tl.portals[f]:
                # strictly inside the visible segment = definitely a broken promise
                if pw == wall and half > 0 and abs(along - c) <= half:
                    violations += 1
    return violations, spawns, bounces, tl.meta


def main() -> None:
    total = 0
    for st in STYLES:
        for seed in range(10):
            for dur in (45, 90):
                v, sp, b, meta = audit(st, seed, dur)
                total += v
                ok = meta["reached"] == meta["target"]
                if v or not ok:
                    print(f"  {st} seed={seed} {dur}s: violations={v} reached={meta['reached']}/{meta['target']}")
        print(f"{st}: checked")
    print("TOTAL VIOLATIONS:", total)


if __name__ == "__main__":
    main()
