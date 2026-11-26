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
from scipy.ndimage import maximum_filter1d, minimum_filter1d
from scipy.signal import butter, fftconvolve, lfilter, sosfilt

from .mechanics.base import Timeline
from .styles import MODES, Style

SR = 44100


def mtof(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def _t(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * SR)) / SR


def _attack(sig: np.ndarray, ms: float) -> np.ndarray:
    n = min(len(sig), max(1, int(SR * ms / 1000)))
    sig[:n] *= np.linspace(0, 1, n)
    return sig


# ------------------------------------------------------------ instruments
def neon_pluck(f: float) -> np.ndarray:
    """Saw-like pluck; high harmonics decay faster = closing filter feel."""
    t = _t(1.2)
    sig = np.zeros_like(t)
    kmax = int(min(16, (SR / 2 - 500) // f))
    for k in range(1, kmax + 1):
        for det in (1.0, 1.005):
            sig += (1 / k) * np.sin(2 * math.pi * k * f * det * t) * np.exp(-t * (3 + k * 2.2))
    sig += 0.3 * np.sin(2 * math.pi * f / 2 * t) * np.exp(-t * 4)
    return _attack(sig / 3.2, 3)


def kalimba(f: float) -> np.ndarray:
    t = _t(2.8)
    sig = (np.sin(2 * math.pi * f * t) * np.exp(-t * 1.8)
           + 0.10 * np.sin(2 * math.pi * 2 * f * t) * np.exp(-t * 5)
           + 0.05 * np.sin(2 * math.pi * 5.9 * f * t) * np.exp(-t * 14))
    return _attack(sig * 0.6, 6)


def marimba(f: float) -> np.ndarray:
    t = _t(1.6)
    sig = (np.sin(2 * math.pi * f * t) * np.exp(-t * 3.5)
           + 0.22 * np.sin(2 * math.pi * 4 * f * t) * np.exp(-t * 11)
           + 0.05 * np.sin(2 * math.pi * 9.9 * f * t) * np.exp(-t * 30))
    return _attack(sig * 0.6, 2)


def organ_bell(f: float) -> np.ndarray:
    """Dark church bell: slow, slightly inharmonic partials."""
    t = _t(3.2)
    sig = np.zeros_like(t)
    for ratio, amp, dec in ((1.0, 1.0, 1.1), (2.0, 0.45, 1.8), (2.4, 0.25, 2.6),
                            (3.0, 0.2, 2.4), (4.2, 0.12, 4.0)):
        if f * ratio < SR / 2 - 500:
            sig += amp * np.sin(2 * math.pi * f * ratio * t) * np.exp(-t * dec)
    return _attack(sig * 0.45, 4)


def epiano(f: float) -> np.ndarray:
    """Rhodes-like electric piano with a soft tine and slow tremolo."""
    t = _t(2.2)
    trem = 1 + 0.08 * np.sin(2 * math.pi * 4.5 * t)
    sig = (np.sin(2 * math.pi * f * t) * np.exp(-t * 1.6)
           + 0.22 * np.sin(2 * math.pi * 2 * f * t) * np.exp(-t * 3)
           + 0.06 * np.sin(2 * math.pi * 14 * f * t) * np.exp(-t * 40)) * trem
    return _attack(sig * 0.6, 4)


def glass(f: float) -> np.ndarray:
    """Glassy, watery chime."""
    t = _t(2.6)
    sig = np.zeros_like(t)
    for ratio, amp, dec in ((1.0, 1.0, 1.8), (2.32, 0.35, 3.5), (4.25, 0.15, 6.0), (6.63, 0.06, 9.0)):
        if f * ratio < SR / 2 - 500:
            sig += amp * np.sin(2 * math.pi * f * ratio * t) * np.exp(-t * dec)
    return _attack(sig * 0.5, 5)


def chip(f: float) -> np.ndarray:
    """8-bit square lead with a tiny pitch blip at the start."""
    t = _t(0.45)
    fr = f * (1 + 0.03 * np.exp(-t * 60))
    phase = 2 * math.pi * np.cumsum(fr) / SR
    sig = np.zeros_like(t)
    for k in range(1, 16, 2):
        if f * k < SR / 2 - 500:
            sig += np.sin(k * phase) / k
    return _attack(sig * 0.45 * np.exp(-t * 5), 1)


def ping(f: float) -> np.ndarray:
    """Long shimmering sine ping (two detuned voices beating slowly)."""
    t = _t(3.6)
    sig = (np.sin(2 * math.pi * f * t) + np.sin(2 * math.pi * f * 1.0035 * t)) * 0.5 * np.exp(-t * 1.1)
    sig += 0.15 * np.sin(2 * math.pi * 3 * f * t) * np.exp(-t * 3)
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
    sig = (np.sin(phase) + 0.18 * np.sin(2 * phase) + 0.05 * air) * env
    return sig * 0.55


def bleep(f: float) -> np.ndarray:
    """Bit-crushed digital bleep."""
    t = _t(0.35)
    sig = np.sign(np.sin(2 * math.pi * f * t)) * 0.6 + 0.4 * np.sin(2 * math.pi * 2 * f * t)
    sig = np.round(sig * 4) / 4                                   # 3-bit amplitude
    hold = 3
    sig = np.repeat(sig[::hold], hold)[: len(t)]                  # sample-rate crush
    return _attack(sig * 0.32 * np.exp(-t * 9), 1)


def harp(f: float) -> np.ndarray:
    """Soft plucked string (Karplus-Strong with a dark excitation)."""
    n = int(2.6 * SR)
    period = SR / f
    L = max(2, int(period - 0.5))
    rng = np.random.default_rng(int(f * 10))
    exc = np.zeros(n)
    burst = sosfilt(butter(2, min(2500, SR / 2 - 100), "lowpass", fs=SR, output="sos"), rng.uniform(-1, 1, L * 2))
    exc[: len(burst)] = burst
    g = 0.996
    a = np.zeros(L + 2)
    a[0] = 1.0
    a[L] = -0.5 * g
    a[L + 1] = -0.5 * g
    sig = lfilter([1.0], a, exc) * np.exp(-_t(2.6) * 0.7)
    peak = np.max(np.abs(sig)) or 1.0
    return _attack(sig / peak * 0.5, 2)


INSTRUMENTS = {"neon_pluck": neon_pluck, "kalimba": kalimba, "marimba": marimba,
               "organ_bell": organ_bell, "epiano": epiano, "glass": glass, "chip": chip,
               "ping": ping, "flute": flute, "bleep": bleep, "harp": harp}


def tick() -> np.ndarray:
    rng = np.random.default_rng(7)
    t = _t(0.04)
    noise = rng.standard_normal(len(t)) * np.exp(-t * 140)
    return sosfilt(butter(2, 7000, "highpass", fs=SR, output="sos"), noise) * 0.5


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


def master(mix: np.ndarray) -> np.ndarray:
    """Clean master: EQ, gentle RMS compression, loudness target, peak ceiling.
    (Replaces a tanh soft-clipper that squashed the mix and added intermodulation hiss.)"""
    mix = sosfilt(butter(2, 45, "highpass", fs=SR, output="sos"), mix, axis=0)
    mix = sosfilt(butter(2, 15000, "lowpass", fs=SR, output="sos"), mix, axis=0)
    mono_sq = (mix ** 2).mean(axis=1)
    a = math.exp(-1.0 / (0.08 * SR))                       # 80 ms RMS detector
    env = np.sqrt(lfilter([1 - a], [1, -a], mono_sq)) + 1e-9
    env_db = 20 * np.log10(env)
    thr_db = np.percentile(env_db[env_db > -70], 75) + 3  # only the loudest moments
    gain_db = np.minimum(0.0, (thr_db - env_db) * (1 - 1 / 2.5))
    g = math.exp(-1.0 / (0.05 * SR))                       # smooth gain changes (no pumping)
    gain = 10 ** (lfilter([1 - g], [1, -g], gain_db) / 20)
    mix = mix * gain[:, None]
    rms = math.sqrt(float((mix ** 2).mean())) or 1.0
    mix *= 10 ** (-18 / 20) / rms                          # comfortable loudness
    # Look-ahead peak limiter. AAC encoding overshoots sample peaks (we measured
    # true peaks of 1.14 after encoding = audible crackle), so the ceiling sits at
    # -3 dBFS and only the rare transients are turned down, not the whole track.
    ceiling = 10 ** (-3 / 20)
    look = int(0.005 * SR)
    peak_env = maximum_filter1d(np.abs(mix).max(axis=1), size=2 * look + 1)
    g = np.minimum(1.0, ceiling / np.maximum(peak_env, 1e-9))
    g = minimum_filter1d(g, size=2 * look + 1)             # start reducing before the peak
    rel = math.exp(-1.0 / (0.08 * SR))
    g = np.minimum(g, lfilter([1 - rel], [1, -rel], g))    # smooth release, never above target
    mix *= g[:, None]
    return np.clip(mix, -ceiling, ceiling)


# ----------------------------------------------------------------- groove
def _bass(f: float) -> np.ndarray:
    t = _t(0.32)
    sig = np.zeros_like(t)
    for k in range(1, 9):
        sig += (1 / k) * np.sin(2 * math.pi * k * f * t) * np.exp(-t * (7 + 5 * k))
    return _attack(sig * 0.8, 2)


def _kick() -> np.ndarray:
    t = _t(0.35)
    f = 45 + 75 * np.exp(-t * 35)
    sig = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 9)
    return _attack(sig, 1)


def _hat() -> np.ndarray:
    rng = np.random.default_rng(11)
    t = _t(0.05)
    noise = rng.standard_normal(len(t)) * np.exp(-t * 90)
    return sosfilt(butter(2, 8000, "highpass", fs=SR, output="sos"), noise) * 0.4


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
            add(bass_cache[m], t, 0.085 * (0.6 + 0.4 * inten))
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
    rim = sosfilt(butter(2, [900, 4200], "bandpass", fs=SR, output="sos"),
                  np.random.default_rng(5).standard_normal(len(t_r))) * np.exp(-t_r * 30)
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
            add(kick, t, 0.22)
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
    for _ in range(int(n / SR * 2)):                                 # sparse, soft crackles
        i = int(rng.integers(0, n - 50))
        out[i:i + 30] += rng.uniform(-1, 1) * 0.012 * np.exp(-np.arange(30) / 6)[:, None]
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
    return (np.sin(2 * math.pi * f * t) * np.exp(-t * 140) * 0.55
            + np.random.default_rng(level).standard_normal(len(t)) * np.exp(-t * 400) * 0.25)


def _fx_pop() -> np.ndarray:
    t = _t(0.09)
    f = 950 * np.exp(-t * 14) + 260                          # quick downward "bloop"
    return np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 38) * 0.8


def _fx_rise() -> np.ndarray:
    t = _t(0.12)
    f = 380 + 1100 * (t / t[-1]) ** 1.5                      # upward "power-up" sweep
    return np.sin(2 * math.pi * np.cumsum(f) / SR) * np.sin(math.pi * t / t[-1]) * 0.6


def _fx_thud() -> np.ndarray:
    t = _t(0.16)
    f = 150 * np.exp(-t * 9) + 55
    return np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 26) * 0.9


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
    peak = float(np.abs(mix).max()) or 1.0
    mix *= 10 ** (-4 / 20) / peak                            # quieter than music: the song goes on top
    mix = mix[: int(tl.duration * SR)]
    fade = int(0.02 * SR)
    mix[:fade] *= np.linspace(0, 1, fade)[:, None]
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
    wavfile.write(out_path, SR, (mix * 32767).astype(np.int16))
    return {"key": "sfx only", "progression": [], "audio": "sfx"}
