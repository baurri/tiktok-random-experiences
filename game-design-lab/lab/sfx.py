"""Sound: a log of game sound events (video time) rendered to a WAV after the frames.

- SFX are synthesized here (short, punchy, mobile-game style).
- Music reuses the studio's synthesizer (engine/audio.py): the "arcade" style's
  chiptune harmony, synthwave groove and pad, driven by the game's intensity curve.
  A section can switch style (e.g. a minor key when the boss arrives), and menu
  pauses can muffle the music (low-pass), like a real game.
"""
from __future__ import annotations

import dataclasses
import math

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

from engine import audio as eaudio
from engine.styles import STYLES

SR = 44100


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def _env(n, a=0.002, d=0.1):
    t = np.arange(n) / SR
    e = np.exp(-t / max(1e-4, d))
    na = max(1, int(a * SR))
    e[:na] *= np.linspace(0, 1, na)
    return e


def _sweep(f0, f1, sec, shape="sine", curve=1.0):
    t = _t(sec)
    u = (t / sec) ** curve
    f = f0 * (f1 / f0) ** u
    ph = 2 * math.pi * np.cumsum(f) / SR
    if shape == "square":
        return np.sign(np.sin(ph)) * 0.6 + 0.4 * np.sin(ph)
    if shape == "saw":
        return 2 * ((ph / (2 * math.pi)) % 1) - 1
    if shape == "tri":
        return 2 * np.abs(2 * ((ph / (2 * math.pi)) % 1) - 1) - 1
    return np.sin(ph)


def _noise(sec, seed=0, lo=None, hi=None):
    n = np.random.default_rng(seed).standard_normal(int(sec * SR))
    if lo and hi:
        n = sosfilt(butter(2, [lo, hi], "bandpass", fs=SR, output="sos"), n)
    elif hi:
        n = sosfilt(butter(2, hi, "lowpass", fs=SR, output="sos"), n)
    elif lo:
        n = sosfilt(butter(2, lo, "highpass", fs=SR, output="sos"), n)
    return n


def _tone(f, sec, shape="sine", decay=0.15):
    t = _t(sec)
    ph = 2 * math.pi * f * t
    if shape == "square":
        s = np.sign(np.sin(ph)) * 0.55 + 0.45 * np.sin(ph)
    elif shape == "bell":
        s = np.sin(ph) + 0.35 * np.sin(2.76 * ph) * np.exp(-t * 20) + 0.2 * np.sin(5.4 * ph) * np.exp(-t * 35)
    else:
        s = np.sin(ph)
    return s * _env(len(t), 0.002, decay)


def _cat(*parts):
    return np.concatenate(parts)


def _mx(*parts):
    """Sum signals of different lengths (zero-padded)."""
    n = max(len(p) for p in parts)
    out = np.zeros(n)
    for p in parts:
        out[: len(p)] += p
    return out


def _place(dst, sig, i0):
    i1 = min(len(dst), i0 + len(sig))
    if i1 > i0:
        dst[i0:i1] += sig[: i1 - i0]


def _seq(notes, step, shape="square", decay=0.12, tail=0.3):
    """Little melody: list of frequencies (None = rest)."""
    out = np.zeros(int((len(notes) * step + tail) * SR))
    for i, f in enumerate(notes):
        if f:
            _place(out, _tone(f, step + tail, shape, decay), int(i * step * SR))
    return out


def _st(f, semis):
    return None if semis is None else f * 2 ** (semis / 12)


C5 = 523.25


def build_bank() -> dict[str, np.ndarray]:
    b: dict[str, np.ndarray] = {}

    def env(sec, a, d):
        return _env(int(sec * SR), a, d)

    b["shoot"] = _sweep(1400, 520, 0.07, "square") * env(0.07, 0.001, 0.03) * 0.30
    b["laser"] = _sweep(2200, 300, 0.12, "saw") * env(0.12, 0.001, 0.05) * 0.22
    b["hit"] = _mx(_noise(0.05, 1, 1500, 7000) * env(0.05, 0.0005, 0.012) * 0.7,
                   _sweep(420, 160, 0.05) * env(0.05, 0.001, 0.02) * 0.6)
    b["pop"] = _mx(_sweep(950, 240, 0.10) * env(0.10, 0.001, 0.035) * 0.9,
                   _noise(0.06, 2, 800, 5000) * env(0.06, 0.0005, 0.015) * 0.35)
    b["crunch"] = _noise(0.14, 3, 300, 3500) * env(0.14, 0.001, 0.04) * 0.9
    b["gem"] = _tone(1568, 0.16, "bell", 0.06) * 0.35
    b["coin"] = _cat(_tone(988, 0.06, "square", 0.05), _tone(1319, 0.22, "square", 0.09)) * 0.22
    b["levelup"] = _seq([_st(C5, s) for s in (0, 4, 7, 12, 16, 19, 24)], 0.055, "square", 0.08, 0.45) * 0.26
    b["select"] = _mx(_tone(1760, 0.35, "bell", 0.12) * 0.35, _seq([C5 * 2, C5 * 3], 0.06, "square", 0.05) * 0.12)
    b["tap"] = _mx(_tone(2400, 0.04, "sine", 0.01) * 0.25, _noise(0.02, 4, 2000, 8000) * env(0.02, 0.0002, 0.004) * 0.2)
    wl = _noise(0.45, 5)
    sweep = np.zeros_like(wl)
    for i in range(0, len(wl), 512):                      # band-pass sweeping up = whoosh
        u = i / len(wl)
        f = 400 + 3500 * u
        sweep[i:i + 512] = sosfilt(butter(2, [f, f * 1.8], "bandpass", fs=SR, output="sos"), wl[i:i + 512])
    b["whoosh"] = sweep * np.sin(np.linspace(0, math.pi, len(sweep))) ** 2 * 0.9
    b["alarm"] = _cat(*[_tone(f, 0.22, "square", 0.25) * 0.8 for f in (660, 880, 660, 880)]) * 0.2
    t = _t(1.0)
    growl = _sweep(130, 52, 1.0, "saw", 0.6) * (1 + 0.5 * np.sin(2 * math.pi * 28 * t))
    growl = _mx(growl, _noise(1.0, 6, 100, 900) * 1.2)[: len(t)]
    b["roar"] = np.tanh(growl * 1.6) * np.clip(t / 0.08, 0, 1) * np.exp(-t * 2.2) * 0.55
    t = _t(0.7)
    b["boom"] = _mx(_noise(0.7, 7, None, 1200)[: len(t)] * np.exp(-t * 6) * 0.9,
                    _sweep(110, 35, 0.7)[: len(t)] * np.exp(-t * 5) * 1.1)
    b["boom_small"] = _mx(_noise(0.3, 8, None, 2500) * env(0.3, 0.001, 0.07) * 0.7,
                          _sweep(160, 50, 0.3) * env(0.3, 0.001, 0.08) * 0.8)
    b["hurt"] = _sweep(300, 110, 0.2, "square") * env(0.2, 0.001, 0.09) * 0.3
    b["win"] = _seq([_st(C5, s) for s in (0, 4, 7, 12, None, 7, 12, 16, 19, 24)], 0.11, "square", 0.16, 0.8) * 0.24
    b["lose"] = _seq([_st(C5, s) for s in (7, 6, 5, 4, None, 0)], 0.16, "square", 0.2, 0.6) * 0.22
    b["gate_good"] = _mx(_sweep(500, 1600, 0.22, "tri") * env(0.22, 0.002, 0.12) * 0.35,
                         _cat(np.zeros(int(0.08 * SR)), _tone(2093, 0.3, "bell", 0.1) * 0.2))
    b["gate_bad"] = _sweep(420, 140, 0.3, "square") * env(0.3, 0.002, 0.14) * 0.25
    t = _t(0.4)
    b["slime"] = _mx(np.sin(2 * math.pi * np.cumsum(180 + 120 * np.sin(2 * math.pi * 9 * t)) / SR) * np.exp(-t * 6) * 0.5,
                     _noise(0.4, 9, 150, 900)[: len(t)] * np.exp(-t * 8) * 0.6)
    b["dash"] = b["whoosh"][::2] * 0.7
    b["clash"] = _noise(0.07, 10, 600, 5000) * env(0.07, 0.0005, 0.02) * 0.6
    t = _t(0.25)
    b["boing"] = np.sin(2 * math.pi * np.cumsum(220 + 380 * np.exp(-t * 18) + 60 * np.sin(2 * math.pi * 14 * t)) / SR) \
        * np.exp(-t * 11) * 0.45
    b["charge"] = _sweep(200, 900, 0.5, "tri", 1.3) * np.linspace(0.2, 1, int(0.5 * SR)) * 0.18
    b["launch"] = _mx(b["whoosh"][: int(0.3 * SR)] * 0.8, _sweep(900, 200, 0.12, "square") * env(0.12, 0.001, 0.05) * 0.2)
    b["crate"] = _mx(_noise(0.18, 11, 400, 2500) * env(0.18, 0.0005, 0.04) * 0.9,
                     _sweep(300, 120, 0.1) * env(0.1, 0.001, 0.03) * 0.4)
    b["beep"] = _tone(1046, 0.12, "square", 0.06) * 0.2
    b["go"] = _tone(1568, 0.35, "square", 0.15) * 0.25
    b["merge"] = b["pop"] * 0.8
    b["thud"] = _sweep(150, 55, 0.18) * env(0.18, 0.001, 0.05) * 0.9
    b["chest"] = _seq([_st(C5, s) for s in (12, 16, 19, 24, 28)], 0.05, "bell", 0.15, 0.6) * 0.3
    b["unlock"] = _seq([_st(C5, s) for s in (0, 7, 12, 16, 19, 24, 31)], 0.07, "bell", 0.25, 1.0) * 0.32
    b["tick"] = _tone(3000, 0.02, "sine", 0.006) * 0.15
    return b


# minimum seconds between two plays of the same sound (keeps busy scenes clean)
GAP = {"shoot": 0.06, "laser": 0.08, "hit": 0.035, "pop": 0.04, "crunch": 0.06, "gem": 0.025, "coin": 0.05,
       "clash": 0.03, "boing": 0.05, "tick": 0.03, "merge": 0.05, "thud": 0.05, "hurt": 0.15}

PITCHED = {"gem", "merge", "pop", "boing", "coin", "select", "beep", "hit", "thud"}


class SoundLog:
    def __init__(self):
        self.events: list[tuple] = []           # (t, name, gain, pan, semis)
        self.muffle: list[tuple[float, float]] = []
        self.sections: list[tuple[float, str]] = [(0.0, "arcade")]
        self.intensity: list[float] = []       # one per video frame

    def add(self, t, name, gain=1.0, pan=0.5, semis=0.0):
        self.events.append((float(t), name, float(gain), min(1.0, max(0.0, float(pan))), float(semis)))


def _pitch(sig, semis):
    if not semis:
        return sig
    r = 2 ** (semis / 12)
    idx = np.arange(0, len(sig) - 1, r)
    return np.interp(idx, np.arange(len(sig)), sig)


def music(duration: float, fps: int, intensity: np.ndarray, sections, seed: int, bpm: float = 128.0,
          root=None, level: float = 1.0) -> np.ndarray:
    """Music bed from the studio's synthesizer: per section a harmony (style), the
    synthwave groove that builds with intensity, and the pad (side-chained)."""
    n = int(math.ceil(duration * SR)) + SR // 10
    out = np.zeros((n, 2))
    bounds = [s[0] for s in sections] + [duration]
    for i, (t0, key) in enumerate(sections):
        t1 = bounds[i + 1]
        base = STYLES[key]
        style = dataclasses.replace(base, bpm=bpm, groove="synthwave")
        rng = np.random.default_rng(seed + i * 101)
        h = eaudio.Harmony(style, rng)
        if root is not None:
            h.root = int(root[i] if isinstance(root, (list, tuple)) else root)
        seg_n = int((t1 - t0 + 1.0) * SR)
        seg_int = intensity[int(t0 * fps): int(t1 * fps) + fps]
        if len(seg_int) == 0:
            continue
        bed, pump = eaudio.groove(h, seg_n, seg_int, fps, t1 - t0 + 0.5, rng)
        env = np.interp(np.linspace(0, len(seg_int) - 1, seg_n), np.arange(len(seg_int)), seg_int)
        pd = eaudio.pad(h, seg_n, env, rng) * pump[:, None] * 1.6
        seg = bed + pd
        fade_in = int(0.03 * SR) if i == 0 else int(0.25 * SR)
        seg[:fade_in] *= np.linspace(0, 1, fade_in)[:, None]
        tail = int(0.35 * SR)
        cut = int((t1 - t0) * SR)
        if cut + tail < len(seg):
            seg[cut:cut + tail] *= np.linspace(1, 0, tail)[:, None]
            seg[cut + tail:] = 0
        i0 = int(t0 * SR)
        i1 = min(n, i0 + len(seg))
        out[i0:i1] += seg[: i1 - i0]
    return out * level


def render(log: SoundLog, duration: float, fps: int, out_path: str, seed: int = 1, music_level: float = 1.0,
           bpm: float = 128.0, root=None, sfx_level: float = 1.0) -> None:
    n = int(math.ceil(duration * SR)) + SR // 10
    bank = build_bank()
    inten = np.asarray(log.intensity or [0.5], float)
    mus = music(duration, fps, inten, log.sections, seed, bpm, root, music_level) if music_level > 0 else \
        np.zeros((n, 2))
    if log.muffle:                                   # menus: the music goes "behind the glass"
        lp = sosfilt(butter(2, 700, "lowpass", fs=SR, output="sos"), mus, axis=0) * 0.7
        w = np.zeros(n)
        for a, b in log.muffle:
            i0, i1 = int(a * SR), int(b * SR)
            w[i0:i1] = 1.0
        k = int(0.08 * SR)
        w = np.convolve(w, np.ones(k) / k, mode="same")[:n]
        mus = mus * (1 - w[:, None]) + lp * w[:, None]
    sfx = np.zeros((n, 2))
    last: dict[str, float] = {}
    cache: dict[tuple, np.ndarray] = {}
    for t, name, gain, pan, semis in sorted(log.events, key=lambda e: e[0]):
        if name not in bank:
            continue
        if t - last.get(name, -9.0) < GAP.get(name, 0.0):
            continue
        last[name] = t
        key = (name, round(semis, 2))
        if key not in cache:
            cache[key] = _pitch(bank[name], semis) if name in PITCHED else bank[name]
        sig = cache[key] * gain
        a = (0.2 + 0.6 * pan) * math.pi / 2
        i0 = int(t * SR)
        i1 = min(n, i0 + len(sig))
        if i1 <= i0:
            continue
        sfx[i0:i1, 0] += sig[: i1 - i0] * math.cos(a)
        sfx[i0:i1, 1] += sig[: i1 - i0] * math.sin(a)
    mix = mus + sfx * 1.15 * sfx_level
    mix = eaudio.master(mix)
    mix = mix[: int(duration * SR)]
    fade = int(0.03 * SR)
    mix[:fade] *= np.linspace(0, 1, fade)[:, None]
    mix[-int(0.4 * SR):] *= np.linspace(1, 0, int(0.4 * SR))[:, None]
    wavfile.write(out_path, SR, (mix * 32767).astype(np.int16))
