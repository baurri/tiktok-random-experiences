"""One-call video generation: style + mechanic + seed -> mp4 + metadata json."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from .audio import synthesize, synthesize_sfx
from .hooks import ILLUSION_HOOKS, end_cta, pick_hook, pick_lang, series_hook
from .mechanics import ATTENTION, MECHANICS, SERIES
from .mechanics import attention
from .mechanics.pacing import accelerate, sim_duration, warmup
from .render import render_video
from .styles import STYLES


# Mechanics are tuned for 20-90 s. (TikTok Creator Rewards only pays for videos LONGER
# than one minute: use 62+ s once the account has reach.)
MIN_DURATION = 20.0
MAX_DURATION = 90.0


def generate_video(style_key: str, mechanic: str, seed: int, duration: float, out_dir: str | Path,
                   width: int = 1080, height: int = 1920, fps: int = 30,
                   preset: str = "medium", progress=None, allow_short: bool = False,
                   langs: list[str] | None = None, sfx: bool = False, episode: int | None = None,
                   day: int | None = None) -> dict:
    """`episode`: the counting series' episode number (mechanic SERIES only). `day`: the lunch
    attention game's day number (ATTENTION only: picks the end card's invitation)."""
    if not allow_short and not MIN_DURATION <= duration <= MAX_DURATION:
        raise ValueError(f"duration {duration}s outside the supported range "
                         f"{MIN_DURATION:.0f}-{MAX_DURATION:.0f}s (pass allow_short for drafts)")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    style = STYLES[style_key]
    name = f"{style_key}_{mechanic}_{seed}"
    video_path = out_dir / f"{name}.mp4"
    audio_path = out_dir / f"{name}.wav"

    t0 = time.perf_counter()
    if mechanic == SERIES:
        # the counting series plays at its exact tempo: the episode decides how fast the slices
        # pour (the speed ramp below would rush the end of the pour and blur the count)
        episode = max(1, int(episode or 1))
        tl = MECHANICS[mechanic](style, np.random.default_rng([seed, 1]), width=width, height=height,
                                 fps=fps, duration=duration, episode=episode)
    elif mechanic in ATTENTION:
        # the lunch attention games also play at their exact tempo: the timer and the shuffle
        # must be the real seconds
        tl = MECHANICS[mechanic](style, np.random.default_rng([seed, 1]), width=width, height=height,
                                 fps=fps, duration=duration, day=max(1, int(day or 1)))
    else:
        # every video only gets more dynamic: simulate a longer stretch, play it back ever faster
        need = sim_duration(duration)
        tl = MECHANICS[mechanic](style, np.random.default_rng([seed, 1]), width=width, height=height,
                                 fps=fps, duration=need)
        start = 0.0
        w = 0.0 if mechanic in ILLUSION_HOOKS else warmup(tl)     # illusions time their own phases
        if w > 0.06:
            # viewers swipe away from an empty screen: simulate the warm-up too, and skip it,
            # so the first second already shows the rule in full swing
            total = need / (1.0 - w)
            tl = MECHANICS[mechanic](style, np.random.default_rng([seed, 1]), width=width, height=height,
                                     fps=fps, duration=total)
            start = tl.duration - need
        tl = accelerate(tl, duration, start)
    t1 = time.perf_counter()
    # sfx: impacts only, no music, so a trending TikTok sound can go on top
    music = (synthesize_sfx(tl, np.random.default_rng([seed, 2]), str(audio_path)) if sfx
             else synthesize(tl, style, np.random.default_rng([seed, 2]), str(audio_path)))
    t2 = time.perf_counter()
    hook_rng = np.random.default_rng([seed, 3])
    lang = pick_lang(hook_rng, langs)             # one language per video (settings "langs")
    if mechanic == SERIES:                        # the title with the number, and tomorrow's teaser
        # the series draws its own end text, right where the presenter points (series.py), so no
        # generic end card at the bottom
        hook, cta = series_hook(lang, episode), ""
    elif mechanic in ATTENTION:                   # the game's title; it draws its own end text too
        hook, cta = attention.hook(mechanic, lang), ""
    else:
        hook = pick_hook(mechanic, lang, hook_rng)
        cta = end_cta(mechanic, lang, hook)
    if "_decor_state" in tl.meta:                 # mechanics with on-screen text (battle) speak the same language
        tl.meta["_decor_state"]["lang"] = lang
    cover = render_video(tl, style, np.random.default_rng([seed, 4]), str(audio_path), str(video_path),
                         hook=hook, preset=preset, progress=progress, cta=cta)
    t3 = time.perf_counter()
    audio_path.unlink(missing_ok=True)

    meta = {
        "name": name, "style": style_key, "mechanic": mechanic, "seed": seed,
        "duration": duration, "width": width, "height": height, "fps": fps,
        "hook": hook, "lang": lang, "video": str(video_path), **cover,
        **{k: v for k, v in tl.meta.items() if isinstance(v, (int, float, str, list))}, **music,
        "timing": {"simulate": round(t1 - t0, 1), "audio": round(t2 - t1, 1),
                   "render": round(t3 - t2, 1)},
    }
    (out_dir / f"{name}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta
