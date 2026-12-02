r"""Render a Game Design Lab prototype to video.

    .venv\Scripts\python game-design-lab\render.py survivors            # final 1080x1920 60 fps
    .venv\Scripts\python game-design-lab\render.py survivors --preview  # quick 540x960 30 fps draft
    .venv\Scripts\python game-design-lab\render.py all
    .venv\Scripts\python game-design-lab\render.py compare              # highlight reel (after the six)

Options: --seconds N (stop early), --stills 5,12,30 (save PNG frames at those seconds),
--seed N (override the concept's seed), --out DIR.
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lab  # noqa: E402,F401  (puts the repo root on sys.path)
from lab.director import Director  # noqa: E402

CONCEPTS = {
    "survivors": ("lab.concepts.survivors", "01_quiabo_survivors"),
    "tower": ("lab.concepts.tower", "02_quiabo_tower"),
    "army": ("lab.concepts.army", "03_quiabo_army"),
    "arena": ("lab.concepts.arena", "04_quiabo_arena"),
    "merge": ("lab.concepts.merge", "05_quiabo_merge"),
    "chaos": ("lab.concepts.chaos", "06_quiabo_chaos"),
}


def render(name: str, preview: bool, seconds: float | None, stills: list[float], seed: int | None,
           out_dir: Path) -> dict:
    mod_name, file_stem = CONCEPTS[name]
    mod = importlib.import_module(mod_name)
    params = dict(mod.PARAMS)
    if seed is not None:
        params["seed"] = seed
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = "_preview" if preview else ""
    out = out_dir / f"{file_stem}{suffix}.mp4"
    still_dir = out_dir / "stills"
    still_dir.mkdir(exist_ok=True)
    still_map = {s: str(still_dir / f"{file_stem}{suffix}_{s:05.1f}s.png") for s in stills}
    game = mod.Game(params)
    d = Director(game, str(out), scale=0.5 if preview else 1.0, fps=30 if preview else 60,
                 preview_frames=still_map, max_seconds=seconds)
    t0 = time.time()
    mod.script(d, game)
    info = d.finish(params["seed"], {"concept": name, "params": params, **getattr(game, "summary", lambda: {})()},
                    **getattr(mod, "AUDIO", {}))
    print(f"{name}: {info['seconds']} s of video in {time.time() - t0:.0f} s -> {out}")
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("concept", choices=list(CONCEPTS) + ["all", "compare"])
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--stills", default="")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out", default=str(HERE / "videos"))
    a = ap.parse_args()
    stills = [float(s) for s in a.stills.split(",") if s.strip()]
    if a.concept == "compare":
        from lab.compare import build
        info = build(Path(a.out), Path(a.out) / "00_comparativo_conceitos.mp4")
        print(json.dumps(info))
        return
    names = list(CONCEPTS) if a.concept == "all" else [a.concept]
    for n in names:
        info = render(n, a.preview, a.seconds, stills, a.seed, Path(a.out))
        print(json.dumps({k: info[k] for k in ("video", "seconds", "render_seconds")}))


if __name__ == "__main__":
    main()
