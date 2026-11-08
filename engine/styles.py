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
    mood: str = "balanced"       # "calm" | "balanced" | "energetic": which rules suit it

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
        mood="energetic",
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
        mood="calm",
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
    "gotico": Style(
        key="gotico",
        name="Dark Gótico",
        noun=("a", "esfera"),
        look="dark",
        bg_top="#050304",
        bg_bottom="#1c0508",
        palette=("#8e2a35", "#b3a594", "#6b5a7e", "#9c8250", "#6e2433"),   # wine, bone, dusk, old gold
        accent="#8e2a35",
        decor="mist",
        shape="ring",                    # wrought-iron rings, no white neon core
        trail_fade=0.10,
        glow=0.35,
        glow_sigma=9,
        ball_radius=30,
        speed=(300, 400),
        crowd=(30, 40, 50, 64),
        ripple=True,
        text_color="#e8e2d8",
        text_shadow="#3a0008",
        font="Georgia",
        musical_mode="phrygian",
        root_midi=(40, 45),              # E2..A2: deep
        progressions=((0, 1, 0, 6), (0, 5, 6, 0), (0, 1, 5, 0)),
        chord="triad",
        melody="mode",
        bpm=72,
        instrument="organ_bell",
        pad="organ_pad",
        pad_level=0.9,
        bounce_sound="none",
        finale="sweep",
        reverb=0.60,
        reverb_seconds=4.5,
        tags=("dark", "gothic", "aesthetic"),
        mood="balanced",
    ),
    "vaporwave": Style(
        key="vaporwave",
        name="Vaporwave",
        noun=("a", "bolinha"),
        look="dark",
        bg_top="#1a0b3d",
        bg_bottom="#5b2a86",
        palette=("#ff71ce", "#01cdfe", "#05ffa1", "#b967ff", "#fffb96"),
        accent="#01cdfe",
        decor="sun",
        shape="orb",
        trail_fade=0.12,
        glow=1.1,
        glow_sigma=10,
        ball_radius=28,
        speed=(380, 500),
        crowd=(40, 50, 64, 80),
        ripple=True,
        text_color="#fffb96",
        text_shadow="#c2187a",
        font="Trebuchet MS",
        musical_mode="dorian",           # the major IV is the dreamy dorian color
        root_midi=(48, 53),
        progressions=((0, 3), (0, 6, 3, 0), (0, 1, 3, 4)),
        chord="seventh",
        melody="mode",
        bpm=80,
        instrument="epiano",
        pad="warm_pad",
        pad_level=0.8,
        bounce_sound="none",
        finale="arp",
        reverb=0.45,
        reverb_seconds=3.0,
        tags=("vaporwave", "aesthetic", "retro"),
        mood="balanced",
    ),
    "synthwave": Style(
        key="synthwave",
        name="Synthwave 80s",
        noun=("a", "bolinha"),
        look="dark",
        bg_top="#0d0221",
        bg_bottom="#2a0d4a",
        palette=("#ff3864", "#2de2e6", "#f6019d", "#ffd319", "#9700cc"),
        accent="#ffd319",
        decor="sunset",
        shape="orb",
        trail_fade=0.14,
        glow=1.4,
        glow_sigma=10,
        ball_radius=28,
        speed=(450, 600),
        crowd=(50, 64, 80, 100),
        ripple=True,
        text_color="#ffffff",
        text_shadow="#f6019d",
        font="Arial Black",
        musical_mode="mixolydian",       # I - bVII - IV: the 80s anthem move
        root_midi=(45, 50),
        progressions=((0, 6, 3, 0), (0, 3, 6, 3), (0, 4, 6, 0)),
        chord="triad",
        melody="mode",
        bpm=112,
        instrument="neon_pluck",
        pad="saw_pad",
        pad_level=1.0,
        bounce_sound="none",
        finale="sweep",
        reverb=0.30,
        reverb_seconds=2.0,
        tags=("synthwave", "retrowave", "80s"),
        groove="synthwave",
        quantize=8,
        mood="energetic",
    ),
    "oceano": Style(
        key="oceano",
        name="Oceano Profundo",
        noun=("a", "bolha"),
        look="dark",
        bg_top="#00263d",
        bg_bottom="#000d17",
        palette=("#7fdbff", "#39cccc", "#b3ecff", "#5ce0b8", "#ffffff"),
        accent="#7fdbff",
        decor="caustics",
        shape="bubble",
        trail_fade=0.07,
        glow=0.8,
        glow_sigma=14,
        ball_radius=34,
        speed=(240, 320),
        crowd=(24, 30, 36, 45),
        ripple=True,
        text_color="#e0f7ff",
        text_shadow="#001a2c",
        font="Segoe UI",
        musical_mode="dorian",
        root_midi=(45, 50),
        progressions=((0, 3), (0, 1, 0, 3), (0, 6, 3, 0)),
        chord="open",
        melody="pentatonic",
        bpm=66,
        instrument="glass",
        pad="warm_pad",
        pad_level=0.8,
        bounce_sound="none",
        finale="arp",
        reverb=0.60,
        reverb_seconds=4.0,
        tags=("ocean", "relax", "asmr"),
        mood="calm",
    ),
    "arcade": Style(
        key="arcade",
        name="Arcade 8-bit",
        noun=("o", "pixel"),
        look="dark",
        bg_top="#0f0f1b",
        bg_bottom="#1d1d33",
        palette=("#ff004d", "#00e436", "#29adff", "#ffec27", "#ff77a8"),
        accent="#ffec27",
        decor="pixels",
        shape="square",
        trail_fade=0.30,
        glow=0.35,
        glow_sigma=5,
        ball_radius=24,
        speed=(450, 600),
        crowd=(50, 64, 80, 100),
        ripple=False,
        text_color="#ffffff",
        text_shadow="#ff004d",
        font="Consolas",
        musical_mode="ionian",
        root_midi=(48, 55),
        progressions=((0, 4, 5, 3), (0, 5, 3, 4), (0, 3, 4, 0)),
        chord="triad",
        melody="mode",
        bpm=128,
        instrument="chip",
        pad="sine_pad",
        pad_level=0.5,
        bounce_sound="none",
        finale="arp",
        reverb=0.12,
        reverb_seconds=1.0,
        tags=("8bit", "retro", "gaming"),
        groove="synthwave",
        quantize=4,
        mood="energetic",
    ),
}
