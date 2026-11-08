"""One-call video generation: style + mechanic + seed -> mp4 + metadata json."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from .audio import synthesize
from .hooks import pick_hook
from .mechanics import MECHANICS
from .render import render_video
from .styles import STYLES


def generate_video(style_key: str, mechanic: str, seed: int, duration: float, out_dir: str | Path,
                   width: int = 1080, height: int = 1920, fps: int = 30,
                   preset: str = "medium", progress=None) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    style = STYLES[style_key]
    name = f"{style_key}_{mechanic}_{seed}"
    video_path = out_dir / f"{name}.mp4"
    audio_path = out_dir / f"{name}.wav"

    t0 = time.perf_counter()
    rng_sim = np.random.default_rng([seed, 1])
    tl = MECHANICS[mechanic](style, rng_sim, width=width, height=height, fps=fps, duration=duration)
    t1 = time.perf_counter()
    music = synthesize(tl, style, np.random.default_rng([seed, 2]), str(audio_path))
    t2 = time.perf_counter()
    hook = pick_hook(style, tl.meta.get("hook_number"), np.random.default_rng([seed, 3]),
                     goal=tl.meta.get("goal"))
    render_video(tl, style, np.random.default_rng([seed, 4]), str(audio_path), str(video_path),
                 hook=hook, preset=preset, progress=progress)
    t3 = time.perf_counter()
    audio_path.unlink(missing_ok=True)

    meta = {
        "name": name, "style": style_key, "mechanic": mechanic, "seed": seed,
        "duration": duration, "width": width, "height": height, "fps": fps,
        "hook": hook, "video": str(video_path),
        **{k: v for k, v in tl.meta.items() if isinstance(v, (int, float, str, list))}, **music,
        "timing": {"simulate": round(t1 - t0, 1), "audio": round(t2 - t1, 1),
                   "render": round(t3 - t2, 1)},
    }
    (out_dir / f"{name}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta
