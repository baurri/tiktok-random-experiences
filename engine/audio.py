"""Procedural music driven by the simulation.

- Each style has a fixed musical mode; the video picks a root + progression.
- A chord pad follows the progression (2 bars per chord).
- Only *births* play melody notes: a random walk through the scale that
  prefers chord tones and climbs as the scene intensifies. This makes the
  growth audible as an accelerating melody instead of noise.
- Ordinary bounces are silent or a very soft, throttled tick.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import minimum_filter1d
from scipy.signal import butter, fftconvolve, lfilter, resample_poly, sosfilt

from .mechanics.base import Timeline
from .styles import MODES, Style

SR = 44100


def mtof(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def _t(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * SR)) / SR


def _attack(sig: np.ndarray, ms: float, release_ms: float = 8.0) -> np.ndarray:
    """Fade in over `ms` and out over the last `release_ms` (raised cosine): every sound starts
    and stops smoothly. A buffer cut off mid-decay, or a sound that jumps in, is a click, and on a
    phone speaker a stream of clicks is the crackle the owner heard."""
    n = len(sig)
    a = min(n, max(1, int(SR * ms / 1000)))
    sig[:a] *= 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, a))
    r = min(n - a, int(SR * release_ms / 1000))
    if r > 1:
        sig[-r:] *= 0.5 + 0.5 * np.cos(np.linspace(0, math.pi, r))
    return sig


def _partials(f: float, t: np.ndarray, parts) -> np.ndarray:
    """Sum of decaying sine partials (ratio, amplitude, decay/s). Partials above 10 kHz are
    skipped: a phone can't play them and on headphones they only add fizz."""
    sig = np.zeros_like(t)
    for ratio, amp, dec in parts:
        if f * ratio < 10000:
            sig += amp * np.sin(2 * math.pi * f * ratio * t) * np.exp(-t * dec)
    return sig


# ------------------------------------------------------------ instruments
# Phone speakers play almost nothing below ~300 Hz and are most efficient at 1-4 kHz. The
# voices used to be near-pure sines (99% of a low note's energy under 300 Hz, 20-40 dB less
# at 1-4 kHz than ordinary music), so the mix had to be pushed until those fundamentals
# overdrove the speaker before the notes were even audible. Each voice now keeps its
# character but carries upper partials (the "plink" of a kalimba tine, the knock of a
# marimba bar, the bark of a Rhodes) that the phone can actually play.
def neon_pluck(f: float) -> np.ndarray:
    """Saw-like pluck; high harmonics decay faster = closing filter feel."""
    t = _t(1.2)
    sig = np.zeros_like(t)
    kmax = int(min(16, 10000 // f))
    for k in range(1, kmax + 1):
        # the detuned twin starts a quarter turn apart: in phase, the two voices doubled the
        # onset peak (+6 dB) right where the note is loudest; the beating is the same
        for det, ph in ((1.0, 0.0), (1.005, math.pi / 2)):
            sig += (1 / k) * np.sin(2 * math.pi * k * f * det * t + ph) * np.exp(-t * (3 + k * 2.2))
    sig += 0.3 * np.sin(2 * math.pi * f / 2 * t) * np.exp(-t * 4)
    return _attack(sig / 3.2, 3)


def kalimba(f: float) -> np.ndarray:
    t = _t(2.8)
    sig = _partials(f, t, ((1.0, 1.0, 1.8), (2.0, 0.20, 5.0), (5.9, 0.30, 9.0), (12.4, 0.10, 20.0)))
    return _attack(sig * 0.6, 4)


def marimba(f: float) -> np.ndarray:
    t = _t(1.6)
    sig = _partials(f, t, ((1.0, 1.0, 3.5), (4.0, 0.40, 9.0), (9.9, 0.14, 24.0)))
    return _attack(sig * 0.6, 2)


def organ_bell(f: float) -> np.ndarray:
    """Dark church bell: slow, slightly inharmonic partials."""
    t = _t(3.2)
    sig = _partials(f, t, ((1.0, 1.0, 1.1), (2.0, 0.50, 1.8), (2.4, 0.35, 2.4), (3.0, 0.30, 2.4),
                           (4.2, 0.25, 3.5), (5.4, 0.18, 4.5), (6.8, 0.12, 6.0), (8.2, 0.07, 8.0)))
    return _attack(sig * 0.45, 4)


def epiano(f: float) -> np.ndarray:
    """Rhodes-like electric piano with a soft tine and slow tremolo."""
    t = _t(2.2)
    trem = 1 + 0.08 * np.sin(2 * math.pi * 4.5 * t)
    sig = _partials(f, t, ((1.0, 1.0, 1.6), (2.0, 0.25, 3.0), (3.0, 0.10, 5.0), (7.0, 0.05, 14.0),
                           (14.0, 0.07, 40.0))) * trem
    return _attack(sig * 0.6, 4)


def glass(f: float) -> np.ndarray:
    """Glassy, watery chime."""
    t = _t(2.6)
    sig = _partials(f, t, ((1.0, 1.0, 1.8), (2.32, 0.50, 3.0), (4.25, 0.32, 4.5), (6.63, 0.18, 7.0),
                           (9.4, 0.08, 11.0)))
    return _attack(sig * 0.5, 5)


def chip(f: float) -> np.ndarray:
    """8-bit square lead with a tiny pitch blip at the start."""
    t = _t(0.45)
    fr = f * (1 + 0.03 * np.exp(-t * 60))
    phase = 2 * math.pi * np.cumsum(fr) / SR
    sig = np.zeros_like(t)
    for k in range(1, 16, 2):
        if f * k < 10000:
            sig += np.sin(k * phase) / k
    return _attack(sig * 0.45 * np.exp(-t * 5), 1)


def ping(f: float) -> np.ndarray:
    """Long shimmering sine ping (two detuned voices beating slowly)."""
    t = _t(3.6)
    sig = (np.sin(2 * math.pi * f * t) + np.sin(2 * math.pi * f * 1.0035 * t + math.pi / 2)) * 0.5 * np.exp(-t * 1.1)
    sig += _partials(f, t, ((2.0, 0.14, 3.5), (3.0, 0.15, 3.0), (5.0, 0.06, 8.0)))
    return _attack(sig * 0.6, 8)


def flute(f: float) -> np.ndarray:
    """Breathy wooden flute: soft attack, vibrato, a little air noise."""
    t = _t(1.7)
    vib = 1 + 0.004 * np.sin(2 * math.pi * 5.2 * t) * np.clip(t / 0.3, 0, 1)
    phase = 2 * math.pi * np.cumsum(f * vib) / SR
    rng = np.random.default_rng(int(f))
    air = sosfilt(butter(2, [min(f * 1.5, 8000), min(f * 3, 12000)], "bandpass", fs=SR, output="sos"),
                  rng.standard_normal(len(t)))
    env = np.clip(t / 0.06, 0, 1) * np.exp(-t * 1.6)
    tone = np.sin(phase) + 0.18 * np.sin(2 * phase)
    tone += sum(a * np.sin(k * phase) for k, a in ((3, 0.09), (4, 0.045), (5, 0.025)) if f * k < 10000)
    return _attack((tone + 0.05 * air) * env * 0.55, 1, 30)


def bleep(f: float) -> np.ndarray:
    """Bit-crushed digital bleep."""
    t = _t(0.35)
    sig = np.sign(np.sin(2 * math.pi * f * t)) * 0.6 + 0.4 * np.sin(2 * math.pi * 2 * f * t)
    sig = np.round(sig * 4) / 4                                   # 3-bit amplitude
    hold = 3
    sig = np.repeat(sig[::hold], hold)[: len(t)]                  # sample-rate crush
    # keep the crushed steps but drop the aliasing fizz above ~7 kHz (razor edges = crackle on a phone)
    sig = sosfilt(butter(4, 7000, "lowpass", fs=SR, output="sos"), sig)
    return _attack(sig * 0.32 * np.exp(-t * 9), 1)


def harp(f: float) -> np.ndarray:
    """Soft plucked string (Karplus-Strong with a dark excitation)."""
    n = int(2.6 * SR)
    period = SR / f
    L = max(2, int(period - 0.5))
    rng = np.random.default_rng(int(f * 10))
    exc = np.zeros(n)
    burst = sosfilt(butter(2, 2200, "lowpass", fs=SR, output="sos"), rng.uniform(-1, 1, L * 2))
    exc[: len(burst)] = burst
    g = 0.996
    a = np.zeros(L + 2)
    a[0] = 1.0
    a[L] = -0.5 * g
    a[L + 1] = -0.5 * g
    sig = lfilter([1.0], a, exc) * np.exp(-_t(2.6) * 0.7)
    peak = np.max(np.abs(sig)) or 1.0
    return _attack(sig / peak * 0.5, 3)


INSTRUMENTS = {"neon_pluck": neon_pluck, "kalimba": kalimba, "marimba": marimba,
               "organ_bell": organ_bell, "epiano": epiano, "glass": glass, "chip": chip,
               "ping": ping, "flute": flute, "bleep": bleep, "harp": harp}


def tick() -> np.ndarray:
    rng = np.random.default_rng(7)
    t = _t(0.04)
    noise = rng.standard_normal(len(t)) * np.exp(-t * 140)
    return _attack(sosfilt(butter(2, [3000, 9000], "bandpass", fs=SR, output="sos"), noise) * 0.5, 0.7, 4)


# ----------------------------------------------------------------- theory
class Harmony:
    def __init__(self, style: Style, rng: np.random.Generator, static: bool = False):
        self.style = style
        self.intervals = MODES[style.musical_mode]
        self.root = int(rng.integers(style.root_midi[0], style.root_midi[1] + 1))
        self.progression = style.progressions[int(rng.integers(len(style.progressions)))]
        if static:                         # lane rules: fixed notes over a tonic drone
            self.progression = (0,)
        self.chord_seconds = 2 * 4 * 60.0 / style.bpm

        major = self.intervals[2] == 4
        if style.melody == "pentatonic":
            degrees = (0, 1, 2, 4, 5) if major else (0, 2, 3, 4, 6)
        else:
            degrees = tuple(range(7))
        lo, hi = self.root + 12, self.root + 12 + 24
        self.melody_notes = [m for m in range(lo, hi + 1)
                             if (m - self.root) % 12 in {self.intervals[d] for d in degrees}]

    def degree_midi(self, d: int, base: int) -> int:
        return base + 12 * (d // 7) + self.intervals[d % 7]

    def chord_degrees(self, d: int) -> tuple[int, ...]:
        kind = self.style.chord
        if kind == "seventh":
            return (d, d + 2, d + 4, d + 6)
        if kind == "open":
            return (d, d + 4, d + 8)
        return (d, d + 2, d + 4)

    def chord_index(self, t: float) -> int:
        return int(t / self.chord_seconds) % len(self.progression)

    def chord_pcs(self, t: float) -> set[int]:
        d = self.progression[self.chord_index(t)]
        return {self.degree_midi(x, self.root) % 12 for x in self.chord_degrees(d)}

    def pad_voicing(self, t: float) -> list[int]:
        d = self.progression[self.chord_index(t)]
        bass = self.degree_midi(d, self.root - 12)
        return [bass] + [self.degree_midi(x, self.root) for x in self.chord_degrees(d)]

    def ladder(self, count: int) -> list[int]:
        """`count` ascending notes of the melody scale, starting at the root.
        Used by lane-based rules (pendulums, arcs): each lane owns one note."""
        pcs = {m % 12 for m in self.melody_notes}
        notes, m = [], self.root
        while len(notes) < count:
            if m % 12 in pcs:
                notes.append(m)
            m += 1
        return notes


class Melody:
    """Random walk over the melody notes, preferring chord tones."""

    def __init__(self, harmony: Harmony, rng: np.random.Generator):
        self.h = harmony
        self.rng = rng
        notes = harmony.melody_notes
        self.i = min(range(len(notes)), key=lambda k: abs(notes[k] - (harmony.root + 12)))

    def next(self, t: float, intensity: float) -> int:
        notes = self.h.melody_notes
        pcs = self.h.chord_pcs(t)
        center = (len(notes) - 1) * (0.15 + 0.6 * intensity)
        best, weights = [], []
        for step, w in ((-2, 0.5), (-1, 1.0), (1, 1.0), (2, 0.5), (0, 0.15), (3, 0.15), (-3, 0.15)):
            j = self.i + step
            if not 0 <= j < len(notes):
                continue
            w *= 2.6 if notes[j] % 12 in pcs else 1.0
            w *= math.exp(-abs(j - center) / 4.0)
            best.append(j)
            weights.append(w)
        p = np.array(weights) / sum(weights)
        self.i = int(self.rng.choice(best, p=p))
        return notes[self.i]


# ---------------------------------------------------------------- the pad
def _pad_tone(kind: str, freqs: list[float], n: int, rng: np.random.Generator) -> np.ndarray:
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for j, f in enumerate(freqs):
        amp = 1.0 if j == 0 else 0.55
        for ch, det in ((0, 0.998), (1, 1.002)):
            ph = rng.uniform(0, 2 * math.pi)
            if kind == "saw_pad":
                s = sum((1 / k) * np.sin(2 * math.pi * k * f * det * t + ph * k) for k in range(1, 7))
                s *= 0.6
            elif kind == "organ_pad":
                vib = 0.002 * np.sin(2 * math.pi * 5.5 * t)
                s = sum(a * np.sin(2 * math.pi * hk * f * det * (t + vib) + ph)
                        for hk, a in ((1, 0.6), (2, 0.4), (3, 0.22), (4, 0.12)))
            elif kind == "warm_pad":
                s = np.sin(2 * math.pi * f * det * t + ph) + 0.25 * np.sin(4 * math.pi * f * det * t + ph)
            else:
                s = np.sin(2 * math.pi * f * det * t + ph)
            out[:, ch] += amp * s
    return out


def pad(h: Harmony, n: int, intensity_env: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    out = np.zeros((n, 2))
    seg = int(h.chord_seconds * SR)
    xf = int(min(0.8, h.chord_seconds / 3) * SR)
    start = 0
    while start < n:
        length = min(seg + xf, n - start)
        voicing = h.pad_voicing(start / SR + 0.01)
        tone = _pad_tone(h.style.pad, [mtof(m) for m in voicing], length, rng)
        win = np.ones(length)
        k = min(xf, length)
        win[:k] = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, k))
        if length == seg + xf:
            win[-xf:] = 0.5 + 0.5 * np.cos(np.linspace(0, math.pi, xf))
        out[start:start + length] += tone * win[:, None]
        start += seg
    # The pad is a bed, not the lead: it used to carry ~95% of the energy (60-400 Hz),
    # which muddied the mix and made phone speakers distort. Keep it low and lean.
    level = 0.012 * h.style.pad_level * (0.45 + 0.55 * intensity_env)
    out *= level[:, None]
    out = sosfilt(butter(2, 170, "highpass", fs=SR, output="sos"), out, axis=0)
    if h.style.pad == "saw_pad":                      # tame the buzz
        out = sosfilt(butter(2, 1400, "lowpass", fs=SR, output="sos"), out, axis=0)
    return out


# ---------------------------------------------------------------- master
# Every video is heard on a phone speaker at full volume (Telegram, TikTok). The old master
# normalised the full-band RMS to -18 dBFS: since the energy sat in sub-bass (kick/bass) or in
# 110-1000 Hz fundamentals, the mix was pushed until those frequencies reached the ceiling.
# That is exactly where a phone speaker's cone has to move the most (below its ~800 Hz
# resonance), so the peaks overdrove it ("estoura") while the part it plays efficiently
# (1-4 kHz) stayed weak. Measured with a simple phone model, the cone excursion peaks were as
# high as those of pop music mastered 6 dB louder.
# Now: phone-oriented EQ, loudness measured the way platforms do (BS.1770 integrated LUFS), a
# cap on the predicted cone excursion (a dynamic EQ on 150-1000 Hz, like a phone's own speaker
# protection but smooth), a gentle compressor and a smooth true-peak limiter.
TARGET_LUFS = -16.0
CEILING_DBTP = -3.0         # true peak before AAC; the encode adds ~0.1-0.5 dB
EXCURSION_DB = -7.5         # cap on the phone-cone excursion detector (pop at -10 LUFS peaks ~ -3 to -6)


def _biquad(kind: str, f0: float, q: float, gain_db: float = 0.0) -> np.ndarray:
    """RBJ cookbook biquad as one sos row: 'peak', 'lowshelf', 'highshelf', 'highpass', 'lowpass'."""
    a_ = 10 ** (gain_db / 40)
    w0 = 2 * math.pi * f0 / SR
    cw, al = math.cos(w0), math.sin(w0) / (2 * q)
    if kind == "peak":
        b = [1 + al * a_, -2 * cw, 1 - al * a_]
        a = [1 + al / a_, -2 * cw, 1 - al / a_]
    elif kind in ("lowshelf", "highshelf"):
        s = 1 if kind == "lowshelf" else -1
        sq = 2 * math.sqrt(a_) * al
        b = [a_ * ((a_ + 1) - s * (a_ - 1) * cw + sq), s * 2 * a_ * ((a_ - 1) - s * (a_ + 1) * cw),
             a_ * ((a_ + 1) - s * (a_ - 1) * cw - sq)]
        a = [(a_ + 1) + s * (a_ - 1) * cw + sq, -s * 2 * ((a_ - 1) + s * (a_ + 1) * cw),
             (a_ + 1) + s * (a_ - 1) * cw - sq]
    elif kind == "lowpass":
        b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
        a = [1 + al, -2 * cw, 1 - al]
    else:                                                  # highpass
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        a = [1 + al, -2 * cw, 1 - al]
    return np.array([[*(np.array(b) / a[0]), *(np.array(a) / a[0])]])


def loudness(x: np.ndarray) -> float:
    """BS.1770-4 integrated loudness in LUFS (K-weighting, 400 ms blocks, gated); -70 = silence."""
    y = sosfilt(np.vstack([_biquad("highshelf", 1500, 1 / math.sqrt(2), 4.0), _biquad("highpass", 38, 0.5)]),
                x, axis=0)
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    if len(y) < blk:
        return -70.0
    c = np.concatenate([np.zeros(1), np.cumsum(np.einsum("ij,ij->i", y, y))])
    starts = np.arange(0, len(y) - blk + 1, hop)
    ms = (c[starts + blk] - c[starts]) / blk
    ms = ms[-0.691 + 10 * np.log10(ms + 1e-20) > -70]
    if len(ms) == 0:
        return -70.0
    rel = -0.691 + 10 * np.log10(ms.mean()) - 10
    ms = ms[-0.691 + 10 * np.log10(ms) > rel]
    return float(-0.691 + 10 * np.log10(ms.mean()))


def _true_peak(x: np.ndarray) -> np.ndarray:
    """Per-sample peak including the inter-sample peaks (4x oversampled), chunked to keep memory low."""
    n = len(x)
    out = np.abs(x).max(axis=1)
    chunk, pad = SR * 5, 64
    for s in range(0, n, chunk):
        a, b = max(0, s - pad), min(n, s + chunk + pad)
        up = np.abs(resample_poly(x[a:b], 4, 1, axis=0)).max(axis=1)
        k = min(s + chunk, n) - s
        seg = up[4 * (s - a): 4 * (s - a + k)]
        seg = np.pad(seg, (0, 4 * k - len(seg)))
        out[s:s + k] = np.maximum(out[s:s + k], seg.reshape(k, 4).max(axis=1))
    return out


def _smooth_gain(need: np.ndarray, look: int, release_db_s: float) -> np.ndarray:
    """A gain curve that never exceeds `need` (per-sample max gain <= 1) and has no steps:
    hold each requirement `look` samples around its peak, release linearly in dB, then a
    triangular smoothing as wide as the hold (so the attack is a ramp that still reaches the
    required gain at the peak). The old limiter dropped the gain in one sample."""
    g = minimum_filter1d(need, size=2 * look + 1)
    gdb = 20 * np.log10(np.maximum(g, 1e-6))
    ramp = np.arange(len(gdb)) * (release_db_s / SR)
    gdb = np.minimum(0.0, np.minimum.accumulate(gdb - ramp) + ramp)   # out[i] = min(g[i], out[i-1] + step)
    g = 10 ** (gdb / 20)
    for _ in range(2):                                     # two boxes of look+1 = triangle of 2*look+1
        c = np.concatenate([np.zeros(1), np.cumsum(np.concatenate([np.full(look, g[0]), g]))])
        g = (c[look + 1:] - c[:-look - 1]) / (look + 1)
        g = np.concatenate([g[look // 2:], np.full(look // 2, g[-1])])[: len(need)]
    return np.minimum(g, 1.0)


def _normalize(mix: np.ndarray, target_lufs: float) -> np.ndarray:
    return mix * 10 ** ((target_lufs - loudness(mix)) / 20)


def master(mix: np.ndarray, target_lufs: float = TARGET_LUFS) -> np.ndarray:
    """Phone-safe master: EQ -> loudness -> excursion cap -> gentle compression -> true-peak limiter."""
    eq = np.vstack([
        butter(2, 100, "highpass", fs=SR, output="sos"),   # sub-bass: inaudible on a phone, eats headroom
        _biquad("peak", 250, 0.8, -3.0),                   # lean low-mids: where phone speakers overload
        _biquad("highshelf", 2500, 0.7, 1.5),              # a little presence: where the phone is loud
        butter(2, 14000, "lowpass", fs=SR, output="sos"),
    ])
    mix = sosfilt(eq, mix, axis=0)
    if loudness(mix) <= -69.0:                             # silence (or nearly): nothing to master
        return mix
    mix = _normalize(mix, target_lufs)
    # excursion cap: a phone speaker's cone (DSP high-pass ~150 Hz, resonance ~850 Hz) is
    # predicted from the mix; where it would exceed the cap, only the 150-1000 Hz band is turned
    # down (12 ms ramps, slow release), so the attack "click" of the notes stays. The band is a
    # 2nd-order band-pass: subtracting it can only lower the level, never boost it.
    detector = np.vstack([butter(2, 150, "highpass", fs=SR, output="sos"), _biquad("lowpass", 850, 1.2)])
    band = butter(1, [150, 1000], "bandpass", fs=SR, output="sos")
    cap = 10 ** (EXCURSION_DB / 20)
    for _ in range(3):                                     # the re-normalisation raises it again: repeat
        need = np.minimum(1.0, cap / np.maximum(np.abs(sosfilt(detector, mix, axis=0)).max(axis=1), 1e-9))
        if need.min() >= 0.99:
            break
        g = _smooth_gain(need, int(0.012 * SR), 15.0)
        mix += (g - 1.0)[:, None] * sosfilt(band, mix, axis=0)
        mix = _normalize(mix, target_lufs)
    # compressor: 2:1 on short-term peaks above target + 6 dB (note pile-ups, final chords),
    # 10 ms look-ahead ramp, slow release: tames the loudest moments without pumping
    a = math.exp(-1.0 / (0.010 * SR))
    env_db = 10 * np.log10(lfilter([1 - a], [1, -a], (mix ** 2).mean(axis=1)) + 1e-12)
    over = np.maximum(0.0, env_db - (target_lufs + 6.0))
    mix *= _smooth_gain(10 ** (-0.5 * over / 20), int(0.010 * SR), 12.0)[:, None]
    # loudness again, then the true-peak limiter (smooth 3 ms attack ramp, ~30 dB/s release); the
    # limiter costs a little loudness, so normalise and limit once more if it drifted
    ceiling = 10 ** (CEILING_DBTP / 20)
    for _ in range(3):
        mix = _normalize(mix, target_lufs)
        for _ in range(2):                                 # a second pass catches what the ramp let through
            need = np.minimum(1.0, ceiling / np.maximum(_true_peak(mix), 1e-9))
            if need.min() >= 1.0:
                break
            mix *= _smooth_gain(need, int(0.003 * SR), 30.0)[:, None]
        if loudness(mix) > target_lufs - 0.3:
            break
    return np.clip(mix, -ceiling, ceiling)


# ----------------------------------------------------------------- groove
def _bass(f: float) -> np.ndarray:
    # the fundamental (55-98 Hz) is below what a phone can play: the line is heard through its
    # harmonics, so they ring a little longer than before
    t = _t(0.32)
    sig = np.zeros_like(t)
    for k in range(1, 13):
        if k * f < 10000:
            sig += (1 / k) * np.sin(2 * math.pi * k * f * t) * np.exp(-t * (7 + 3.5 * k))
    return _attack(sig * 0.8, 2, 20)


def _kick() -> np.ndarray:
    # A pure 45-120 Hz thump is inaudible on a phone and only eats headroom (it was ~90% of the
    # energy of the groove videos). A higher, shorter body plus a soft beater click keeps the
    # punch where the phone can play it.
    t = _t(0.30)
    f = 55 + 110 * np.exp(-t * 30)
    body = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 14)
    click = _noise_burst(np.random.default_rng(13), len(t), 1200, 4500) * np.exp(-t * 220)
    return _attack(0.4 * body + 0.3 * click, 1, 20)


def _noise_burst(rng: np.random.Generator, n: int, lo: float, hi: float) -> np.ndarray:
    """Band-passed noise with its random spikes rounded off (peak 1). Raw Gaussian noise has
    rare peaks 4x its average: in a drum hit those spikes are what reached the ceiling, and
    what the AAC encode overshot."""
    bp = butter(3, [lo, hi], "bandpass", fs=SR, output="sos")
    x = sosfilt(bp, rng.standard_normal(n))
    x = sosfilt(bp, np.tanh(1.8 * x / np.abs(x).max()))       # round the spikes, filter what that adds
    return x / np.abs(x).max()


def _hat() -> np.ndarray:
    # The old hat was a white-noise burst (8-22 kHz, instant onset) whose peaks reached the
    # level of the whole mix: the hundreds of sample-to-sample jumps measured in the groove
    # videos, a harsh "tss" crackle on a phone. Now band-limited, faded in, its noise peaks
    # rounded off, and quieter.
    t = _t(0.05)
    return _attack(_noise_burst(np.random.default_rng(11), len(t), 5000, 10000) * np.exp(-t * 90) * 0.11, 1, 6)


def _blip(f: float) -> np.ndarray:
    t = _t(0.16)
    sig = (np.sin(2 * math.pi * f * t) + 0.3 * np.sin(2 * math.pi * 3 * f * t)) * np.exp(-t * 22)
    return _attack(sig * 0.5, 2)


def _gate(x: float, threshold: float, width: float = 0.15) -> float:
    return float(np.clip((x - threshold) / width, 0.0, 1.0))


def groove(h: "Harmony", n: int, intensity: np.ndarray, fps: int, stop_t: float,
           rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Synthwave bed on a 16th grid. Layers enter as the scene intensifies:
    bass (always, soft at first) -> kick -> offbeat hats -> 16th arpeggio -> 16th hats.
    Returns (stereo groove, pad sidechain gain curve)."""
    out = np.zeros((n, 2))
    pump = np.ones(n)
    beat = 60.0 / h.style.bpm
    step = beat / 4
    bass_cache: dict[int, np.ndarray] = {}
    blip_cache: dict[int, np.ndarray] = {}
    kick, hat = _kick(), _hat()
    duck = 1 - 0.45 * np.exp(-np.arange(int(beat * SR)) / SR * 7)

    def add(sig: np.ndarray, t0: float, gain: float, pan: float = 0.5) -> None:
        i0 = int(t0 * SR)
        if i0 >= n:
            return
        i1 = min(n, i0 + len(sig))
        a = pan * math.pi / 2
        out[i0:i1, 0] += sig[: i1 - i0] * gain * math.cos(a)
        out[i0:i1, 1] += sig[: i1 - i0] * gain * math.sin(a)

    arp_i = 0
    s = 0
    while True:
        t = s * step
        if t >= stop_t:
            break
        inten = float(intensity[min(len(intensity) - 1, int(t * fps))])
        voicing = h.pad_voicing(t + 1e-3)
        root = voicing[0]
        pos16 = s % 16
        # bass: 8ths, octave jump on the "and" of 2 and 4
        if pos16 % 2 == 0:
            m = root + (12 if pos16 in (6, 14) else 0)
            if m not in bass_cache:
                bass_cache[m] = _bass(mtof(m))
            add(bass_cache[m], t, 0.05 * (0.6 + 0.4 * inten))
        g_kick = 0.45 + 0.55 * _gate(inten, 0.10)          # soft pulse from the first second
        if pos16 % 4 == 0 and g_kick > 0:
            add(kick, t, 0.26 * g_kick)
            i0 = int(t * SR)
            i1 = min(n, i0 + len(duck))
            pump[i0:i1] = np.minimum(pump[i0:i1], 1 - (1 - duck[: i1 - i0]) * g_kick)
        g_hat8 = _gate(inten, 0.30)
        if pos16 % 4 == 2 and g_hat8 > 0:
            add(hat, t, 0.22 * g_hat8, 0.65)
        g_hat16 = _gate(inten, 0.65)
        if pos16 % 2 == 1 and g_hat16 > 0:
            add(hat, t, 0.10 * g_hat16, 0.35)
        g_arp = _gate(inten, 0.45)
        if g_arp > 0:
            tones = [m + 12 for m in voicing[1:]] + [m + 24 for m in voicing[1:]]
            m = tones[arp_i % len(tones)]
            arp_i += 1
            if m not in blip_cache:
                blip_cache[m] = _blip(mtof(m))
            add(blip_cache[m], t, 0.09 * g_arp, 0.5 + 0.35 * math.sin(arp_i * 0.7))
        s += 1
    return out, pump


def lofi_groove(h: "Harmony", n: int, intensity: np.ndarray, fps: int, stop_t: float,
                rng: np.random.Generator) -> np.ndarray:
    """Lazy swung boom-bap: soft kick, rim on 2 and 4, swung hats, vinyl crackle."""
    out = np.zeros((n, 2))
    beat = 60.0 / h.style.bpm
    kick = sosfilt(butter(2, 180, "lowpass", fs=SR, output="sos"), _kick())
    t_r = _t(0.12)
    rim = _attack(_noise_burst(np.random.default_rng(5), len(t_r), 900, 3500) * np.exp(-t_r * 30) * 0.32, 1.5, 10)
    hat = _hat()

    def add(sig, t0, gain, pan=0.5):
        i0 = int(t0 * SR)
        if i0 >= n:
            return
        i1 = min(n, i0 + len(sig))
        a = pan * math.pi / 2
        out[i0:i1, 0] += sig[: i1 - i0] * gain * math.cos(a)
        out[i0:i1, 1] += sig[: i1 - i0] * gain * math.sin(a)

    b = 0
    while b * beat < stop_t:
        t = b * beat
        inten = float(intensity[min(len(intensity) - 1, int(t * fps))])
        pos = b % 4
        if pos in (0, 2) or (pos == 1 and b % 8 == 5):
            add(kick, t, 0.45)                            # (the kick body is softer now)
        if pos in (1, 3):
            add(rim, t + rng.normal(0, 0.006), 0.22, 0.55)
        if inten > 0.15:
            g = 0.06 * min(1.0, (inten - 0.15) / 0.2)
            add(hat, t, g, 0.4)
            add(hat, t + beat * 0.62, g * 0.7, 0.6)                # swing
        b += 1
    # vinyl: low hiss + sparse crackles over the whole video
    hiss = sosfilt(butter(1, [300, 3500], "bandpass", fs=SR, output="sos"), rng.standard_normal(n)) * 0.0012
    out += hiss[:, None]
    # sparse, soft crackles: a rounded 1 ms grain, not a one-sample step
    grain = np.sin(np.linspace(0, math.pi, 44)) * np.exp(-np.arange(44) / 14)
    for _ in range(int(n / SR * 2)):
        i = int(rng.integers(0, n - 50))
        out[i:i + 44] += rng.uniform(-1, 1) * 0.012 * grain[:, None]
    return out


def riser(seconds: float, root_hz: float, rng: np.random.Generator) -> np.ndarray:
    n = int(seconds * SR)
    t = np.arange(n) / SR
    u = t / seconds
    f = root_hz * 2 ** (u * 3)
    phase = 2 * math.pi * np.cumsum(f) / SR
    tone = np.sin(phase) + 0.4 * np.sin(2 * phase)
    noise = sosfilt(butter(2, [900, 6000], "bandpass", fs=SR, output="sos"), rng.standard_normal(n))
    env = u ** 2.2 * (1 - np.clip((u - 0.93) / 0.07, 0, 1))
    mono = (0.18 * tone + 0.25 * noise) * env
    return np.stack([mono, mono], axis=1)


# ------------------------------------------------------------------ mixer
def synthesize(tl: Timeline, style: Style, rng: np.random.Generator, out_path: str) -> dict:
    n = int(math.ceil(tl.duration * SR)) + SR // 10
    mix = np.zeros((n, 2))
    lanes = int(tl.meta.get("lanes", 0))
    h = Harmony(style, rng, static=tl.meta.get("harmony") == "static")
    melody = Melody(h, rng)
    ladder = h.ladder(lanes) if lanes else []
    # lane hits landing together (alignments) are played as one balanced chord
    together: dict[int, int] = {}
    for ev in tl.events:
        if ev.kind == "lane":
            key = int(round(ev.t * 200))
            together[key] = together.get(key, 0) + 1
    instrument = INSTRUMENTS[style.instrument]
    cache: dict[int, np.ndarray] = {}
    env = np.interp(np.linspace(0, len(tl.intensity) - 1, n), np.arange(len(tl.intensity)), tl.intensity)

    def note(m: int) -> np.ndarray:
        if m not in cache:
            cache[m] = instrument(mtof(m))
        return cache[m]

    def place(sig: np.ndarray, t0: float, gain: float, x: float) -> None:
        i0 = int(t0 * SR)
        if i0 >= n:
            return
        i1 = min(n, i0 + len(sig))
        pan = (0.2 + 0.6 * x) * math.pi / 2
        seg = sig[: i1 - i0] * gain
        mix[i0:i1, 0] += seg * math.cos(pan)
        mix[i0:i1, 1] += seg * math.sin(pan)

    fps = tl.fps
    tick_sig = tick() if style.bounce_sound == "tick" else None
    last_tick = -1.0
    last_note = -1.0
    for ev in tl.events:
        inten = float(tl.intensity[min(len(tl.intensity) - 1, int(ev.t * fps))])
        if ev.kind in ("spawn", "pop"):
            m = melody.next(ev.t, inten) + (12 if ev.kind == "pop" else 0)   # pops ring an octave up
            close = ev.t - last_note < 0.2               # fast passages a bit softer
            g = 0.30 * (0.75 if close else 1.0) * rng.uniform(0.85, 1.0) * ev.strength
            t_note = ev.t
            if style.quantize:                           # lock to the groove's grid
                grid = 60.0 / style.bpm / style.quantize
                t_note = round(ev.t / grid) * grid
            place(note(m), t_note, g, ev.x)
            last_note = ev.t
        elif ev.kind == "lane":
            m = ladder[int(ev.pitch)]
            k = together.get(int(round(ev.t * 200)), 1)
            g = 0.24 * ev.strength / math.sqrt(k) * rng.uniform(0.9, 1.0)
            place(note(m), ev.t, g, ev.x)
        elif ev.kind == "bounce" and tick_sig is not None:
            if ev.t - last_tick > 0.09 and rng.random() < 0.6:
                place(tick_sig, ev.t, 0.05 * (1 - 0.5 * inten), ev.x)
                last_tick = ev.t
        elif ev.kind == "implode":
            seconds = tl.duration - ev.t
            if style.finale == "sweep":
                r = riser(seconds, mtof(h.root + 12), rng)
                i0 = int(ev.t * SR)
                i1 = min(n, i0 + len(r))
                mix[i0:i1] += r[: i1 - i0]
            # ascending shimmer through the current chord (all styles; quieter on sweep)
            pcs_chord = h.pad_voicing(ev.t)[1:]
            arp = [m + 12 * o for o in (1, 2) for m in pcs_chord] + [h.root + 36]
            for i, m in enumerate(arp):
                u = i / (len(arp) - 1)
                tt = ev.t + seconds * 0.85 * (1 - (1 - u) ** 1.7)
                g = (0.10 if style.finale == "sweep" else 0.20) * (0.6 + 0.4 * u)
                place(note(m), tt, g, 0.5 + 0.3 * math.sin(i))

    if not lanes:
        # birth of the very first object = tonic (also where the loop lands)
        place(note(h.root + 12), 0.0, 0.28, 0.5)

    pad_sig = pad(h, n, env, rng)
    bed = None
    if style.groove == "synthwave":
        implode = next((e.t for e in tl.events if e.kind == "implode"), tl.duration)
        bed, pump = groove(h, n, tl.intensity, fps, implode, rng)
        pad_sig *= pump[:, None]                         # sidechain "breathing"
    elif style.groove == "lofi":
        implode = next((e.t for e in tl.events if e.kind == "implode"), tl.duration)
        bed = lofi_groove(h, n, tl.intensity, fps, implode, rng)
    mix += pad_sig

    # reverb: decaying stereo noise impulse response
    rt = style.reverb_seconds
    ir_n = int(rt * SR)
    decay = np.exp(-np.arange(ir_n) / SR * 6.9 / rt)
    lp = butter(1, 4500, "lowpass", fs=SR, output="sos")
    wet = np.zeros_like(mix)
    for ch in range(2):
        ir = sosfilt(lp, rng.standard_normal(ir_n)) * decay
        ir /= np.sqrt(np.sum(ir ** 2))
        wet[:, ch] = fftconvolve(mix[:, ch], ir)[:n]
    mix = mix * (1 - style.reverb * 0.4) + wet * style.reverb * 0.6
    if bed is not None:
        mix += bed                                       # rhythm stays dry and punchy

    mix = master(mix)
    fade = int(0.02 * SR)
    mix[:fade] *= np.linspace(0, 1, fade)[:, None]
    mix = mix[: int(tl.duration * SR)]
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
    wavfile.write(out_path, SR, (mix * 32767).astype(np.int16))
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    return {"key": f"{names[h.root % 12]} {style.musical_mode}", "progression": list(h.progression)}


# ------------------------------------------------- effects only (no music)
# For videos where the creator adds a trending TikTok sound on top: only the
# impacts and interactions, as short unpitched-ish effects (nothing to clash with
# the key of whatever song goes over it), no pad, no groove, no melody.
def _fx_hit(level: int) -> np.ndarray:
    t = _t(0.05)
    f = 1500 + 230 * level
    return _attack(np.sin(2 * math.pi * f * t) * np.exp(-t * 140) * 0.55
                   + np.random.default_rng(level).standard_normal(len(t)) * np.exp(-t * 400) * 0.25, 0.5, 5)


def _fx_pop() -> np.ndarray:
    t = _t(0.09)
    f = 950 * np.exp(-t * 14) + 260                          # quick downward "bloop"
    return _attack(np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 38) * 0.8, 0.5, 10)


def _fx_rise() -> np.ndarray:
    t = _t(0.12)
    f = 380 + 1100 * (t / t[-1]) ** 1.5                      # upward "power-up" sweep
    return np.sin(2 * math.pi * np.cumsum(f) / SR) * np.sin(math.pi * t / t[-1]) * 0.6


def _fx_thud() -> np.ndarray:
    # a little higher than the old 55-150 Hz sweep, with two harmonics: audible on a phone
    t = _t(0.16)
    f = 200 * np.exp(-t * 9) + 75
    ph = 2 * math.pi * np.cumsum(f) / SR
    return _attack((np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)) * np.exp(-t * 26) * 0.8, 1, 15)


SFX_LUFS = -21.0


def synthesize_sfx(tl: Timeline, rng: np.random.Generator, out_path: str) -> dict:
    n = int(math.ceil(tl.duration * SR)) + SR // 10
    mix = np.zeros((n, 2))
    hits = [_fx_hit(i) for i in range(12)]
    sounds = {"pop": _fx_pop(), "spawn": _fx_rise(), "bounce": _fx_thud()}

    def place(sig, t0, gain, x):
        i0 = int(t0 * SR)
        if i0 >= n:
            return
        i1 = min(n, i0 + len(sig))
        pan = (0.2 + 0.6 * x) * math.pi / 2
        mix[i0:i1, 0] += sig[: i1 - i0] * gain * math.cos(pan)
        mix[i0:i1, 1] += sig[: i1 - i0] * gain * math.sin(pan)

    last = {}
    for ev in tl.events:
        gap = ev.t - last.get(ev.kind, -1.0)
        if ev.kind == "lane" and gap > 0.04:
            place(hits[int(ev.pitch) % 12], ev.t, 0.35 * ev.strength * rng.uniform(0.85, 1.0), ev.x)
        elif ev.kind in sounds and gap > 0.05:
            place(sounds[ev.kind], ev.t, 0.45 * ev.strength * rng.uniform(0.85, 1.0), ev.x)
        elif ev.kind == "implode":                           # tension: filtered noise swell to the end
            seconds = max(0.5, tl.duration - ev.t)
            sw = rng.standard_normal(int(seconds * SR)) * np.linspace(0, 1, int(seconds * SR)) ** 2
            sw = sosfilt(butter(2, [300, 2500], "bandpass", fs=SR, output="sos"), sw) * 0.25
            place(sw, ev.t, 1.0, 0.5)
        else:
            continue
        last[ev.kind] = ev.t
    mix = master(mix, SFX_LUFS)                              # quieter than music: the song goes on top
    mix = mix[: int(tl.duration * SR)]
    fade = int(0.02 * SR)
    mix[:fade] *= np.linspace(0, 1, fade)[:, None]
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
    wavfile.write(out_path, SR, (mix * 32767).astype(np.int16))
    return {"key": "sfx only", "progression": [], "audio": "sfx"}
