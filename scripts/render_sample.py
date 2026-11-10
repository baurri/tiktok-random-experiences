"""Render one sample video.

    python scripts/render_sample.py --style cyberpunk --seed 7 --duration 60
    python scripts/render_sample.py --style zen --preview      # fast 540x960 draft
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.generate import generate_video  # noqa: E402
from engine.styles import STYLES  # noqa: E402


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Korean hooks on Windows consoles
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", choices=sorted(STYLES), default="cyberpunk")
    ap.add_argument("--mechanic", default="multiply")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--duration", type=float, default=66, help="62-90 s (monetizable); any value with --preview")
    ap.add_argument("--preview", action="store_true", help="540x960, ultrafast")
    ap.add_argument("--out", default="output/samples")
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else random.randrange(1_000_000)
    kw = dict(width=540, height=960, preset="ultrafast", allow_short=True) if a.preview else {}

    def progress(f, n):
        print(f"\r  {a.style}: {f * 100 // n:3d}%", end="", flush=True)

    meta = generate_video(a.style, a.mechanic, seed, a.duration, a.out, progress=progress, **kw)
    print(f"\r  {a.style}: done -> {meta['video']}  timing={meta['timing']}  "
          f"hook={meta['hook']!r}")


if __name__ == "__main__":
    main()
