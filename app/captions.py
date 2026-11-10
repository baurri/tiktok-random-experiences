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
BATTLE_CTAS = {
    "pt": ["Qual cor você escolheu? 👇", "Comenta seu time antes de ver o fim.", "Sua cor venceu?"],
    "en": ["Which color did you pick? 👇", "Comment your team before the end.", "Did your color win?"],
    "es": ["¿Qué color elegiste? 👇", "Comenta tu equipo antes del final.", "¿Ganó tu color?"],
    "ko": ["어떤 색을 골랐나요? 👇", "끝나기 전에 팀을 댓글로 남기세요.", "당신의 색이 이겼나요?"],
}
ILLUSION_CTAS = {
    "pt": ["Funcionou com você?", "Comenta o que você viu.", "Funcionou de primeira?"],
    "en": ["Did it work on you?", "Comment what you saw.", "Did it work the first time?"],
    "es": ["¿Funcionó contigo?", "Comenta lo que viste.", "¿Funcionó a la primera?"],
    "ko": ["효과가 있었나요?", "무엇을 봤는지 댓글로 알려주세요.", "처음에 바로 됐나요?"],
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
    pool = BATTLE_CTAS if mechanic in ("battle", "territory", "royale", "race", "zone", "waves") else ILLUSION_CTAS if mechanic in ("spiral", "chaser", "afterimage") else CTAS
    cta = rng.choice(pool[lang])
    return f"{line}. {cta}\n\n{' '.join(list(dict.fromkeys(tags))[:6])}"
