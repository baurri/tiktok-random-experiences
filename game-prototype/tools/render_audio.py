r"""Render the game's audio with the studio's own sound engine (read-only imports).

    ..\.venv\Scripts\python tools\render_audio.py        (run from game-prototype/)

- sound effects: the procedural bank of the concept videos (game-design-lab/lab/sfx.py) as short WAVs;
- music: seamless 16-bar loops from the studio synthesizer (engine/audio.py through lab.sfx.music),
  one style per fase. Each fase has a calm and a hot version with the same harmony, so the game can
  crossfade them by how much fighting is going on. Loops are MP3; public/audio/music.json gives the
  exact loop length so the player can skip the encoder's lead-in and loop without gaps.
"""
from __future__ import annotations

import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "game-design-lab"))
import lab  # noqa: E402,F401  (puts the repo root on sys.path)
from lab import sfx  # noqa: E402
from engine import audio as eaudio  # noqa: E402

OUT = HERE.parent / "public" / "audio"
SR = sfx.SR

SFX = ["pop", "boom_small", "hit", "gate_good", "gate_bad", "chest", "levelup", "select", "launch", "boom",
       "roar", "hurt", "alarm", "win", "lose", "thud", "merge", "unlock", "gem", "tap", "whoosh", "coin", "crunch"]

# name: (style, seed, bpm, intensity)
MUSIC = {
    "f1_calm": ("arcade", 11, 124, 0.3), "f1_hot": ("arcade", 11, 124, 0.95),
    "f2_calm": ("synthwave", 23, 128, 0.3), "f2_hot": ("synthwave", 23, 128, 0.95),
    "f3_calm": ("floresta", 37, 128, 0.3), "f3_hot": ("floresta", 37, 128, 0.95),
    "boss": ("cyberpunk", 51, 136, 1.0),
    "panela": ("lofi", 67, 96, 0.45),
}
BARS = 16


def write_wav(path: Path, x: np.ndarray) -> None:
    x = np.clip(x, -1, 1)
    data = (x * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def loop(style: str, seed: int, bpm: float, intensity: float) -> np.ndarray:
    beat = 60 / bpm
    length = BARS * 4 * beat
    tail = 4 * beat
    fps = 30
    dur = length + tail
    inten = np.full(int(dur * fps) + fps, intensity)
    mus = sfx.music(dur, fps, inten, [(0.0, style)], seed, bpm)
    n = int(round(length * SR))
    out = mus[:n].copy()
    t = mus[n:n + int(tail * SR)]
    out[: len(t)] += t                                   # fold the tail into the head: seamless loop
    out = eaudio.master(out)
    return out / max(1e-6, np.abs(out).max()) * 0.89


def main() -> None:
    (OUT / "sfx").mkdir(parents=True, exist_ok=True)
    bank = sfx.build_bank()
    peak = max(float(np.abs(bank[n]).max()) for n in SFX)
    for n in SFX:
        write_wav(OUT / "sfx" / f"{n}.wav", bank[n] / peak * 0.9)
    ff = __import__("imageio_ffmpeg").get_ffmpeg_exe()
    meta = {}
    for name, (style, seed, bpm, inten) in MUSIC.items():
        x = loop(style, seed, bpm, inten)
        tmp = OUT / f"{name}.wav"
        write_wav(tmp, x)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(tmp), "-codec:a", "libmp3lame", "-b:a", "160k",
                        str(OUT / f"{name}.mp3")], check=True)
        tmp.unlink()
        meta[name] = {"file": f"{name}.mp3", "seconds": round(len(x) / SR, 6), "bpm": bpm}
        print(name, style, f"{len(x) / SR:.2f}s")
    (OUT / "music.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"{len(SFX)} sfx, {len(meta)} loops, {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
