r"""Re-cut every animation sheet into public/frames/ (run after adding or replacing a sheet).

    ..\.venv\Scripts\python tools\cut_all.py

Sheets are read from art-src/ (API generations) or assets/sprites/ (never modified). Each entry: output name, sheet, options
for tools/cut_frames.py (frames where both feet leave the ground, row selection, alignment).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHEETS = HERE.parents[1] / "assets" / "sprites"

JOBS = [
    # Quiabo Mocassim
    ("hero_run_nano", "hero_run_nano.png", ["--air", "4,8"]),
    ("hero_run", "hero_run.png", ["--air", "4,8", "--ink"]),
    ("hero_walk", "hero_walk.png", []),
    ("hero_run_front", "hero_run_frontback.png", ["--frames", "1-4", "--air", "2,4"]),
    ("hero_run_back", "hero_run_frontback.png", ["--frames", "5-8", "--air", "6,8"]),
    ("hero_actions", "hero_actions.png", ["--align", "cell", "--air", "4,7"]),
    # Mini Quiabo (frame 5 of the 3/4 run came out facing the camera: skipped)
    ("mini_run", "mini_run.png", ["--frames", "1-4,6-8"]),
    ("mini_run_front", "mini_run_front.png", ["--cols", "2", "--rows", "2"]),   # built by tools/fix_mini_front.py
    ("mini_run_back", "mini_run_frontback.png", ["--frames", "5-8"]),
    ("mini_actions", "mini_actions.png", ["--align", "cell", "--air", "2,7"]),
    # Maxixe (front walk: only the top row is a clean cycle)
    ("maxixe_walk_side", "maxixe_walk_side.png", []),
    ("maxixe_walk_front", "maxixe_walk_front.png", ["--frames", "1-4"]),
    ("maxixe_actions", "maxixe_actions.png", ["--align", "cell", "--air", "3,7", "--drop-text"]),
    # Jiló Rei
    ("boss_walk", "boss_walk_roar.png", ["--frames", "1-4"]),
    ("boss_roar", "boss_walk_roar.png", ["--frames", "5-8", "--align", "cell"]),
    ("boss_actions", "boss_actions.png", ["--align", "cell", "--air", "2"]),
]

ART_SRC = HERE.parent / "art-src"   # sheets generated through the API (tools/gen_sheets.py)

for name, sheet, opts in JOBS:
    src = ART_SRC / sheet if (ART_SRC / sheet).exists() else SHEETS / sheet
    if not src.exists():
        print(f"skip {name}: {sheet} not found")
        continue
    subprocess.run([sys.executable, str(HERE / "cut_frames.py"), str(src), name, *opts], check=True)
