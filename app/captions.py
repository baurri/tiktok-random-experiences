"""Post captions, in the video's language: the challenge, an honest question
that invites a comment, and hashtags. No "watch it again" bait."""
from __future__ import annotations

import random

from engine.hooks import ARCADE, QUESTIONS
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
QUESTION_CTAS = {        # question hooks: the comment section becomes the guessing game
    "pt": ["Qual foi o seu chute? 👇", "Acertou? Comenta 👇", "Comenta seu palpite antes do fim 👇",
           "Você acertou de primeira?"],
    "en": ["What was your guess? 👇", "Did you get it right? 👇", "Comment your guess before the end 👇",
           "Did you guess it first try?"],
    "es": ["¿Cuál fue tu apuesta? 👇", "¿Acertaste? Comenta 👇", "Comenta tu apuesta antes del final 👇",
           "¿Acertaste a la primera?"],
    "ko": ["예상이 뭐였나요? 👇", "맞혔나요? 👇", "끝나기 전에 예상을 댓글로 👇", "한 번에 맞혔나요?"],
}
MAX_TAGS = 5                # TikTok rejects captions with more than 5 hashtags
TAGS = {
    "pt": ["#curiosidades", "#satisfatorio", "#hipnotico", "#desafio", "#paravoce"],
    "en": ["#challenge", "#satisfying", "#oddlysatisfying", "#hypnotic", "#art"],
    "es": ["#reto", "#satisfactorio", "#hipnotico", "#relajante", "#arte"],
    "ko": ["#챌린지", "#힐링", "#만족", "#최면", "#아트"],
}


# Daily counting series. The episode is written "nº 12", not "#12": in a TikTok caption "#12"
# turns into a hashtag (and a 6th one: see MAX_TAGS). The on-screen title keeps "#12".
SERIES_CAPTION = {
    "pt": {"all": "Desafio da contagem nº {n}: quantos quiabos caíram no pote?",
           "gold": "Desafio da contagem nº {n}: quantos quiabos DOURADOS caíram no pote? Só os dourados contam!",
           "ask": "Comenta seu número antes da resposta 👇", "next": "Amanhã tem o nº {next}."},
    "es": {"all": "Reto de conteo nº {n}: ¿cuántos quimbombós cayeron en el frasco?",
           "gold": "Reto de conteo nº {n}: ¿cuántos quimbombós DORADOS cayeron? ¡Solo cuentan los dorados!",
           "ask": "Comenta tu número antes de la respuesta 👇", "next": "Mañana llega el nº {next}."},
    "en": {"all": "Counting challenge no. {n}: how many okras fell into the jar?",
           "gold": "Counting challenge no. {n}: how many GOLDEN okras fell in? Only the golden ones count!",
           "ask": "Comment your number before the answer 👇", "next": "Tomorrow: no. {next}."},
}
SERIES_TAGS = {
    "pt": ["#quiabomocassim", "#desafiodacontagem", "#desafio", "#jogo", "#fyp"],
    "es": ["#quiabomocassim", "#retodeconteo", "#reto", "#juego", "#fyp"],
    "en": ["#quiabomocassim", "#countingchallenge", "#challenge", "#game", "#fyp"],
}


def series_caption(episode: int, lang: str = "pt", golden: bool = False) -> str:
    """Caption of "Desafio da contagem #N": the episode, the task, the comment ask, tomorrow's
    episode and a series hashtag (#desafiodacontagem) that collects every episode."""
    lang = lang if lang in SERIES_CAPTION else "pt"
    t = SERIES_CAPTION[lang]
    body = f"{t['gold' if golden else 'all'].format(n=episode)} {t['ask']}\n{t['next'].format(next=episode + 1)}"
    return f"{body}\n\n{' '.join(SERIES_TAGS[lang][:MAX_TAGS])}"


def make_caption(hook: str, style: str, mechanic: str, seed: int, lang: str = "pt") -> str:
    lang = lang if lang in CTAS else "pt"
    rng = random.Random(seed)
    line = " ".join(hook.split())
    tags = ["#quiabomocassim"] + (["#jogo"] if lang == "pt" and mechanic in ARCADE else []) + rng.sample(TAGS[lang], 3) + ["#" + STYLES[style].tags[0], "#fyp"]
    pool = BATTLE_CTAS if mechanic in ("battle", "territory", "royale", "race", "zone", "waves") else ILLUSION_CTAS if mechanic in ("spiral", "chaser", "afterimage") else CTAS
    if line in QUESTIONS.get(lang, {}).get(mechanic, []):
        pool = QUESTION_CTAS
    cta = rng.choice(pool[lang])
    end = "" if line[-1:] in "?.!" else "."
    return f"{line}{end} {cta}\n\n{' '.join(list(dict.fromkeys(tags))[:MAX_TAGS])}"
