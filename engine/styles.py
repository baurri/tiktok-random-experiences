"""Visual + sonic style definitions.

A Style is pure data: the renderer and the synthesizer read it. Adding a new
context (vaporwave, ocean, glitch...) means adding one entry to STYLES.

Music rule: every style has ONE fixed musical mode (its identity). Each video
only varies the root note and the chord progression (picked from the style's
list), so a style always "sounds like itself" without repeating.
"""
from __future__ import annotations

from dataclasses import dataclass, field

MODES: dict[str, tuple[int, ...]] = {
    "ionian":     (0, 2, 4, 5, 7, 9, 11),
    "dorian":     (0, 2, 3, 5, 7, 9, 10),
    "phrygian":   (0, 1, 3, 5, 7, 8, 10),
    "lydian":     (0, 2, 4, 6, 7, 9, 11),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "aeolian":    (0, 2, 3, 5, 7, 8, 10),
    "locrian":    (0, 1, 3, 5, 6, 8, 10),
}


def hex_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


@dataclass(frozen=True)
class Style:
    key: str
    name: str
    noun: tuple[str, str]        # (article, noun) for hooks: ("a", "bolinha")
    # --- visual ---
    look: str                    # "dark" (additive light) or "light" (paint on paper)
    bg_top: str
    bg_bottom: str
    palette: tuple[str, ...]
    accent: str                  # portals / highlights
    decor: str                   # "grid" | "enso" | "none"
    shape: str                   # "orb" | "ring" | "dot"
    trail_fade: float            # 0..1 alpha of the fade layer per frame (lower = longer trails)
    glow: float                  # glow strength (0 = off)
    glow_sigma: float            # in quarter-resolution px
    ball_radius: float           # base radius in px @1080 wide (shrinks as the crowd grows)
    speed: tuple[float, float]   # px/s @1080 wide
    crowd: tuple[int, ...]       # possible final object counts (one picked per video)
    ripple: bool                 # expanding ring when a new object is born
    text_color: str
    text_shadow: str
    font: str
    # --- sonic ---
    musical_mode: str            # key of MODES, fixed for the style
    root_midi: tuple[int, int]   # root note range (MIDI) picked per video
    progressions: tuple[tuple[int, ...], ...]   # chord roots as 0-based scale degrees
    chord: str                   # "triad" | "seventh" | "open" (root-5th-9th, never tense)
    melody: str                  # "mode" (all 7 notes) | "pentatonic" (no semitone clashes)
    bpm: float                   # chord changes every 2 bars
    instrument: str              # lead voice for births: "neon_pluck" | "kalimba" | "marimba"
    pad: str                     # "saw_pad" | "warm_pad" | "sine_pad"
    pad_level: float
    bounce_sound: str            # "none" | "tick"
    finale: str                  # "sweep" (riser) | "arp" (ascending shimmer)
    reverb: float                # wet amount 0..1
    reverb_seconds: float
    tags: tuple[str, ...] = field(default_factory=tuple)
    groove: str = "none"         # rhythmic bed that builds with intensity: "none" | "synthwave"
    quantize: int = 0            # snap birth notes to a grid of N steps per beat (0 = off)

    def rgb(self, name: str) -> tuple[float, float, float]:
        return hex_rgb(getattr(self, name))

    def palette_rgb(self) -> list[tuple[float, float, float]]:
        return [hex_rgb(c) for c in self.palette]


STYLES: dict[str, Style] = {
    "cyberpunk": Style(
        key="cyberpunk",
        name="Cyberpunk Neon",
        noun=("a", "bolinha"),
        look="dark",
        bg_top="#0b0221",
        bg_bottom="#1a0433",
        palette=("#ff2a6d", "#05d9e8", "#d300c5", "#f9f002", "#00ff9f"),
        accent="#05d9e8",
        decor="grid",
        shape="orb",
        trail_fade=0.14,
        glow=1.5,
        glow_sigma=10,
        ball_radius=30,
        speed=(480, 620),
        crowd=(50, 64, 80, 100, 128),
        ripple=True,
        text_color="#ffffff",
        text_shadow="#ff2a6d",
        font="Consolas",
        musical_mode="phrygian",         # dark, exotic b2: the Blade-Runner-ish edge
        root_midi=(45, 50),              # A2..D3
        progressions=((0, 1, 0, 6), (0, 1, 6, 0), (0, 5, 1, 0), (0, 6, 5, 1)),
        chord="triad",
        melody="mode",
        bpm=118,
        instrument="neon_pluck",
        pad="saw_pad",
        pad_level=1.0,
        bounce_sound="none",
        finale="sweep",
        reverb=0.30,
        reverb_seconds=2.0,
        tags=("cyberpunk", "neon", "synthwave"),
        groove="synthwave",
        quantize=8,                      # 32nd-note grid: tight but never more than ~32 ms off
    ),
    "zen": Style(
        key="zen",
        name="Zen Asiático",
        noun=("a", "lanterna"),
        look="dark",
        bg_top="#0e1a2b",
        bg_bottom="#1b2a3a",
        palette=("#e8c37e", "#f2e6c9", "#d98c5f", "#a8c3a0"),
        accent="#e8c37e",
        decor="enso",
        shape="ring",
        trail_fade=0.06,
        glow=0.9,
        glow_sigma=14,
        ball_radius=34,
        speed=(250, 330),
        crowd=(24, 30, 36, 40, 50),
        ripple=True,
        text_color="#f2e6c9",
        text_shadow="#0e1a2b",
        font="Georgia",
        musical_mode="ionian",           # calm major, melody limited to pentatonic
        root_midi=(48, 53),              # C3..F3
        progressions=((0, 3), (0, 5, 3, 0), (0, 3, 4, 3), (0, 1, 3, 0)),
        chord="open",
        melody="pentatonic",
        bpm=60,
        instrument="kalimba",
        pad="warm_pad",
        pad_level=0.7,
        bounce_sound="none",
        finale="arp",
        reverb=0.50,
        reverb_seconds=3.5,
        tags=("zen", "meditation", "relax"),
    ),
    "clean": Style(
        key="clean",
        name="Clean Minimal",
        noun=("a", "bolinha"),
        look="light",
        bg_top="#f7f5f2",
        bg_bottom="#ebe7e1",
        palette=("#2b2d42", "#ef8354", "#4f5d75", "#8fb8de", "#e0a458"),
        accent="#ef8354",
        decor="none",
        shape="dot",
        trail_fade=1.0,
        glow=0.0,
        glow_sigma=0,
        ball_radius=32,
        speed=(360, 480),
        crowd=(40, 50, 64, 80, 100),
        ripple=True,
        text_color="#2b2d42",
        text_shadow="#ffffff",
        font="Segoe UI",
        musical_mode="lydian",           # bright, airy
        root_midi=(53, 58),              # F3..A#3
        progressions=((0, 1), (0, 1, 0, 4), (0, 4, 1, 0), (0, 2, 1, 0)),
        chord="triad",
        melody="pentatonic",
        bpm=84,
        instrument="marimba",
        pad="sine_pad",
        pad_level=0.6,
        bounce_sound="none",
        finale="arp",
        reverb=0.30,
        reverb_seconds=2.2,
        tags=("satisfying", "minimal", "asmr"),
    ),
}
