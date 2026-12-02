"""Comparison reel: the best moments of the six prototypes, each labeled with its concept.

Clips are located through the named moments ("marks") every render writes to its .json,
so re-rendering a concept with other parameters still cuts the right moments.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cairo
from imageio_ffmpeg import get_ffmpeg_exe

from engine import sprites as sp

from .gfx import GOLD, H, INK, W, WHITE, Canvas, brand_backdrop, panel

CONCEPTS = [
    ("01_quiabo_survivors", "A", "SURVIVORS", "Hordas, evolução, chefão", (0.35, 0.75, 1.0),
     [("evolution", -2.6, 5.4), ("boss_defeated", -4.2, 6.0)]),
    ("02_quiabo_tower", "B", "TOWER", "Trace a rota, use a Baba", (0.95, 0.75, 0.2),
     [("floor_1", 0.3, 5.2), ("skill", -1.0, 3.6), ("boss_defeated", -2.4, 3.4)]),
    ("03_quiabo_army", "C", "ARMY", "De 4 a 400 quiabos", (0.35, 0.85, 0.4),
     [("unit_type", -3.6, 4.4), ("final_battle", -3.2, 5.0), ("boss_defeated", -3.2, 3.8)]),
    ("04_quiabo_arena", "D", "ARENA", "Física + estilingue", (1.0, 0.45, 0.25),
     [("launch_bomb", -1.4, 4.6), ("boss_defeated", -4.2, 5.6)]),
    ("05_quiabo_merge", "E", "MERGE", "Fusões em cadeia", (1.0, 0.35, 0.62),
     [("discover_7", -4.6, 6.6), ("game_over", -3.4, 4.4)]),
    ("06_quiabo_chaos", "F", "CHAOS", "A galera é a sua arma", (0.70, 0.40, 1.0),
     [("evolution", -1.6, 5.2), ("boss_shake", -2.2, 4.4), ("boss_defeated", -0.4, 3.6)]),
]


def _png(cv: Canvas, path: Path):
    frame = cv.end()
    import cv2
    cv2.imwrite(str(path), frame)


def label_png(letter, name, sub, color, path: Path):
    """Transparent overlay: a concept badge at the bottom of the frame."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    cv = Canvas.__new__(Canvas)
    cv.ctx, cv.k = ctx, 1.0
    y = H - 230
    panel(ctx, 70, y, W - 140, 150, 44, (0.10, 0.05, 0.18), 0.92, gloss=False, depth=8, rim_w=5)
    ctx.arc(170, y + 75, 56, 0, 6.2832)
    ctx.set_source_rgb(*color)
    ctx.fill_preserve()
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(5)
    ctx.stroke()
    Canvas.text(cv, letter, 170, y + 78, 70)
    Canvas.text(cv, f"QUIABO {name}", 250, y + 52, 58, fill=GOLD, align="left")
    Canvas.text(cv, sub, 250, y + 108, 38, align="left", fill=(0.9, 0.9, 1.0))
    surf.write_to_png(str(path))


def card_png(kind, path: Path):
    cv = Canvas(1.0)
    cv.begin(brand_backdrop("bg_roxo", 1.0, 0.6))
    if kind == "intro":
        cv.sprite(sp.HERO, sp.H_SKATE, W / 2, 640, 520)
        cv.text("QUIABO MOCASSIM", W / 2, 1000, 104, fill=GOLD)
        cv.text("GAME DESIGN LAB", W / 2, 1110, 78)
        cv.text("6 protótipos de jogo", W / 2, 1220, 50, fill=(0.9, 0.9, 1.0))
        for i, c in enumerate(CONCEPTS):
            x = 200 + (i % 3) * 340
            y = 1400 + (i // 3) * 170
            panel(cv.ctx, x - 150, y - 60, 300, 120, 36, c[4], 1.0, depth=6)
            cv.text(f"{c[1]} · {c[2]}", x, y + 2, 44, max_w=270)
    else:
        cv.text("QUAL VOCÊ", W / 2, 430, 110, fill=GOLD)
        cv.text("JOGARIA?", W / 2, 560, 110, fill=GOLD)
        for i, c in enumerate(CONCEPTS):
            x = 290 + (i % 2) * 500
            y = 820 + (i // 2) * 300
            panel(cv.ctx, x - 220, y - 110, 440, 220, 44, c[4], 1.0, depth=10)
            cv.text(c[1], x, y - 30, 100)
            cv.text(c[2], x, y + 60, 54)
        cv.text("Comenta a letra!", W / 2, 1760, 64)
    _png(cv, path)


def build(videos: Path, out: Path):
    work = videos / "_compare"
    work.mkdir(exist_ok=True)
    card_png("intro", work / "intro.png")
    card_png("outro", work / "outro.png")
    inputs: list[list[str]] = []
    segs = []           # (video input index, label input index, start, dur)
    v_index = {}
    for stem, letter, name, sub, color, picks in CONCEPTS:
        info = json.loads((videos / f"{stem}.json").read_text(encoding="utf-8"))
        marks = {}
        for t, label in info["marks"]:
            marks.setdefault(label, t)                       # first occurrence
        total = info["seconds"]
        v_index[stem] = len(inputs)
        inputs.append(["-i", str(videos / f"{stem}.mp4")])
        label_png(letter, name, sub, color, work / f"label_{letter}.png")
        for mark, off, dur in picks:
            if mark not in marks:
                continue
            start = max(0.0, min(total - dur, marks[mark] + off))
            li = len(inputs)
            inputs.append(["-loop", "1", "-t", f"{dur:.3f}", "-framerate", "60", "-i",
                           str(work / f"label_{letter}.png")])
            segs.append((v_index[stem], li, start, dur))
    intro_i = len(inputs)
    inputs.append(["-loop", "1", "-t", "2.2", "-framerate", "60", "-i", str(work / "intro.png")])
    outro_i = len(inputs)
    inputs.append(["-loop", "1", "-t", "3.2", "-framerate", "60", "-i", str(work / "outro.png")])
    sil_i = len(inputs)
    inputs.append(["-f", "lavfi", "-t", "6", "-i", "anullsrc=r=44100:cl=stereo"])

    f = []
    f.append(f"[{intro_i}:v]fps=60,scale={W}:{H},setsar=1,format=yuv420p,fade=t=out:st=1.9:d=0.3[vi]")
    f.append(f"[{sil_i}:a]atrim=0:2.2,asetpts=PTS-STARTPTS[ai]")
    chain_v, chain_a = ["[vi]"], ["[ai]"]
    for k, (vi, li, start, dur) in enumerate(segs):
        f.append(f"[{vi}:v]trim=start={start:.3f}:duration={dur:.3f},setpts=PTS-STARTPTS,fps=60,setsar=1[b{k}]")
        f.append(f"[{li}:v]format=rgba,setpts=PTS-STARTPTS[l{k}]")
        f.append(f"[b{k}][l{k}]overlay=0:0:shortest=1,format=yuv420p,fade=t=in:st=0:d=0.12[v{k}]")
        f.append(f"[{vi}:a]atrim=start={start:.3f}:duration={dur:.3f},asetpts=PTS-STARTPTS,"
                 f"afade=t=in:st=0:d=0.05,afade=t=out:st={dur - 0.08:.3f}:d=0.08[a{k}]")
        chain_v.append(f"[v{k}]")
        chain_a.append(f"[a{k}]")
    f.append(f"[{outro_i}:v]fps=60,scale={W}:{H},setsar=1,format=yuv420p,fade=t=in:st=0:d=0.3[vo]")
    f.append(f"[{sil_i}:a]atrim=0:3.2,asetpts=PTS-STARTPTS[ao]")
    chain_v.append("[vo]")
    chain_a.append("[ao]")
    n = len(chain_v)
    f.append("".join(v + a for v, a in zip(chain_v, chain_a)) + f"concat=n={n}:v=1:a=1[vout][aout]")
    cmd = [get_ffmpeg_exe(), "-y", "-loglevel", "error"]
    for i in inputs:
        cmd += i
    cmd += ["-filter_complex", ";".join(f), "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset",
            "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high", "-r", "60", "-c:a", "aac",
            "-b:a", "192k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    total = 2.2 + 3.2 + sum(s[3] for s in segs)
    return {"video": out.name, "seconds": round(total, 2), "clips": len(segs)}
