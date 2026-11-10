"""Post captions, in the video's language: the challenge, an honest question
that invites a comment, and hashtags. No "watch it again" bait."""
from __future__ import annotations

import random

from engine.styles import STYLES

CTAS = {
    "pt": ["Conseguiu?", "Seja honesto: aguentou?", "Em que momento você falhou?",
           "Marca alguém que não ia conseguir.", "Quem desistiu primeiro aí?"],
    "en": ["Did you make it?", "Be honest: did you last?", "When did you break?",
           "Tag someone who'd fail this.", "Who gave up first?"],
    "es": ["¿Lo lograste?", "Sé honesto: ¿aguantaste?", "¿En qué momento fallaste?",
           "Etiqueta a alguien que no lo lograría.", "¿Quién se rindió primero?"],
    "ko": ["성공했나요?", "솔직히, 버텼나요?", "언제 실패했나요?",
           "못 버틸 친구를 태그하세요.", "누가 먼저 포기했나요?"],
}
TAGS = {
    "pt": ["#desafio", "#satisfatorio", "#hipnotico", "#relaxante", "#arte"],
    "en": ["#challenge", "#satisfying", "#oddlysatisfying", "#hypnotic", "#art"],
    "es": ["#reto", "#satisfactorio", "#hipnotico", "#relajante", "#arte"],
    "ko": ["#챌린지", "#힐링", "#만족", "#최면", "#아트"],
}


def make_caption(hook: str, style: str, mechanic: str, seed: int, lang: str = "pt") -> str:
    lang = lang if lang in CTAS else "pt"
    rng = random.Random(seed)
    line = " ".join(hook.split())
    tags = ["#quiabomocassim"] + rng.sample(TAGS[lang], 3) + ["#" + STYLES[style].tags[0], "#fyp"]
    return f"{line}. {rng.choice(CTAS[lang])}\n\n{' '.join(list(dict.fromkeys(tags))[:6])}"
