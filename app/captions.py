"""Post captions: the hook as a one-liner, a call to comment, and hashtags."""
from __future__ import annotations

import random

from engine.styles import STYLES

CTAS = [
    "Até onde você aguentou? 👇",
    "Comenta se você chegou até o fim 👀",
    "Assiste de novo e repara no loop 🔁",
    "Marca alguém que precisa relaxar 😌",
    "Qual parte você mais curtiu? 👇",
    "Som ligado 🔊",
    "Salva pra ver antes de dormir 🌙",
    "Você piscou? 👁️",
]

RULE_TAGS = {
    "multiply": ["#satisfying"], "pendulum": ["#pendulumwave"], "arcs": ["#polyrhythm"],
    "shatter": ["#satisfying"], "orbits": ["#hipnotico"], "grow": ["#satisfying"],
    "escape": ["#escape"], "spiro": ["#spirograph"], "chain": ["#chainreaction"],
    "drops": ["#asmr"],
}
GENERIC = ["#fyp", "#paravoce", "#oddlysatisfying", "#relax", "#loop", "#viral"]


def make_caption(hook: str, style: str, mechanic: str, seed: int) -> str:
    rng = random.Random(seed)
    line = " ".join(hook.split())
    tags = list(dict.fromkeys(
        RULE_TAGS.get(mechanic, []) + ["#" + t for t in STYLES[style].tags[:2]] + rng.sample(GENERIC, 3)))
    return f"{line} {rng.choice(CTAS)}\n\n{' '.join(tags[:6])}"
