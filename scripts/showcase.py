"""Render one sample per rule into data/showcase/ and build a gallery page.

    .venv\\Scripts\\python scripts\\showcase.py
Then open http://studio.localhost/media/showcase/index.html
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.generate import generate_video  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "data" / "showcase"

# (rule, style, seed): one per rule, spread across styles; seeds give a mix of languages
SPECS = [
    ("multiply", "cyberpunk", 201), ("pendulum", "zen", 202), ("arcs", "vaporwave", 203),
    ("shatter", "clean", 204), ("orbits", "oceano", 205), ("grow", "synthwave", 206),
    ("escape", "gotico", 207), ("spiro", "cosmico", 208), ("chain", "glitch", 209),
    ("drops", "aurora", 210), ("battle", "arcade", 211), ("spiral", "lofi", 212),
    ("chaser", "floresta", 213), ("afterimage", "cyberpunk", 214),
    ("territory", "synthwave", 215), ("royale", "gotico", 216), ("race", "clean", 217),
    ("zone", "cyberpunk", 218), ("waves", "aurora", 219),
]
NAMES = {
    "multiply": "Portal split", "pendulum": "Pendulum wave", "arcs": "Polyrhythm arcs",
    "shatter": "Split until gone", "orbits": "Harmonic orbits", "grow": "Grows on every bounce",
    "escape": "Escape the rings", "spiro": "Spirograph", "chain": "Chain reaction", "drops": "Lake drops",
    "battle": "Color battle", "spiral": "Spiral illusion", "chaser": "Ghost okra illusion",
    "afterimage": "Afterimage illusion", "territory": "Paint war", "royale": "Battle royale",
    "race": "Okra race", "zone": "King of the hill", "waves": "Color waves",
}


def gallery() -> None:
    cards = []
    for rule, style, seed in SPECS:
        meta_path = OUT / f"{style}_{rule}_{seed}.json"
        if not meta_path.exists():
            continue
        m = json.loads(meta_path.read_text(encoding="utf-8"))
        cards.append(f"""<figure>
  <video src="{style}_{rule}_{seed}.mp4" controls preload="metadata" playsinline></video>
  <figcaption><b>{html.escape(NAMES[rule])}</b><span>{html.escape(style)} · {m['lang'].upper()} · {m['duration']:.0f}s</span>
  <em>{html.escape(m['hook'])}</em></figcaption>
</figure>""")
    (OUT / "index.html").write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Quiabo Mocassim · Showcase</title>
<style>
body{{margin:0;background:#0b0b12;color:#ececf4;font:15px/1.4 system-ui,"Segoe UI",sans-serif}}
main{{max-width:1400px;margin:0 auto;padding:20px 16px 60px}} h1{{font-size:20px;margin:0 0 4px}}
p{{color:#9a9ab0;margin:0 0 18px}} .grid{{display:grid;gap:16px;grid-template-columns:repeat(auto-fill,minmax(230px,1fr))}}
figure{{margin:0;background:#14141f;border:1px solid #262638;border-radius:14px;overflow:hidden}}
video{{width:100%;aspect-ratio:9/16;background:#000;display:block}}
figcaption{{padding:10px 12px 12px;display:grid;gap:3px}} figcaption span{{color:#9a9ab0;font-size:12px}}
figcaption em{{font-style:normal;font-size:13px;color:#cfcfe0}}
</style></head><body><main><h1>Quiabo Mocassim · one video per rule</h1>
<p>{len(cards)} of {len(SPECS)} rendered. Sound on 🔊</p><div class="grid">{''.join(cards)}</div></main>
<script>document.addEventListener('play',e=>{{document.querySelectorAll('video').forEach(v=>{{if(v!==e.target)v.pause()}})}},true)</script>
</body></html>""", encoding="utf-8")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    OUT.mkdir(parents=True, exist_ok=True)
    for rule, style, seed in SPECS:
        if (OUT / f"{style}_{rule}_{seed}.json").exists():
            continue
        m = generate_video(style, rule, seed, 64, OUT)
        print(f"{rule:10s} {style:10s} {m['lang']} render {m['timing']['render']:.0f}s | {m['hook']}", flush=True)
        gallery()                         # the page fills up as videos finish
    gallery()
    print("done")


if __name__ == "__main__":
    main()
