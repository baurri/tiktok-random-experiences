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


# Daily counting series. No episode number (Dec 2 2026: "#2" read as noise to viewers): the
# task, the comment ask, and an invitation back that changes every day (engine/hooks.py).
SERIES_CAPTION = {
    "pt": {"all": "Desafio da contagem: quantos quiabos caíram no pote?",
           "gold": "Desafio da contagem: quantos quiabos DOURADOS caíram no pote? Só os dourados contam!",
           "ask": "Comenta seu número e compara com a galera 👇"},
    "es": {"all": "Reto de conteo: ¿cuántos quimbombós cayeron en el frasco?",
           "gold": "Reto de conteo: ¿cuántos quimbombós DORADOS cayeron? ¡Solo cuentan los dorados!",
           "ask": "Comenta tu número y compáralo con los demás 👇"},
    "en": {"all": "Counting challenge: how many okras fell into the jar?",
           "gold": "Counting challenge: how many GOLDEN okras fell in? Only the golden ones count!",
           "ask": "Comment your number and compare 👇"},
}
# what each episode counts (engine/mechanics/series.py CYCLE): the caption says it too
SERIES_TASK_PT = {
    "maxixe": "Desafio da contagem: quantos MAXIXES caíram no pote? Só os maxixes contam!",
    "life": "Desafio da contagem: quantas fichas caíram no pote?",
    "mocassim": "Desafio da contagem: quantos MOCASSINS caíram no pote? Só os mocassins contam!",
    "jilo": "Desafio da contagem: quantos JILÓS caíram no pote? Só os jilós contam!",
    "flor": "Desafio da contagem: quantas FLORES caíram no pote? Só as flores contam!",
    "oculos": "Desafio da contagem: quantos quiabos DE ÓCULOS caíram no pote?",
}
SERIES_TAGS = {
    "pt": ["#quiabomocassim", "#desafiodacontagem", "#desafio", "#jogo", "#fyp"],
    "es": ["#quiabomocassim", "#retodeconteo", "#reto", "#juego", "#fyp"],
    "en": ["#quiabomocassim", "#countingchallenge", "#challenge", "#game", "#fyp"],
}


def series_caption(episode: int, lang: str = "pt", golden: bool = False) -> str:
    """Caption of the counting series: the task, the comment ask, the day's invitation back and a
    series hashtag (#desafiodacontagem) that collects every episode. No episode number."""
    from engine.hooks import series_invite
    from engine.mechanics.series import variant_of
    lang = lang if lang in SERIES_CAPTION else "pt"
    t = SERIES_CAPTION[lang]
    variant = "gold" if golden else variant_of(episode)
    task = SERIES_TASK_PT.get(variant) if lang == "pt" else None
    task = task or t["gold" if variant == "gold" else "all"]
    body = f"{task} {t['ask']}\n{series_invite(lang, episode)}"
    return f"{body}\n\n{' '.join(SERIES_TAGS[lang][:MAX_TAGS])}"


# Daily lunch series "Jogo de atenção" (Dec 2026): what to look for, the comment ask (compare with
# the others: the answer is never shown, not here either), the day's invitation back
# (engine/mechanics/attention.py) and hashtags; no number of any kind
ATTENTION_CAPTION = {
    "pt": {
        "diferencas": "Jogo de atenção: ache as diferenças entre as duas imagens! Quantas você achou? "
                      "Comenta e compara com a galera 👇",
        "mudou": "Jogo de atenção: a imagem pisca e uma coisa muda. O que mudou? "
                 "Comenta e vê se a galera viu o mesmo 👇",
        "panelas": "Jogo de atenção: o quiabo se escondeu numa das panelas. Em qual ele está? "
                   "Comenta 1, 2 ou 3 e compara com a galera 👇",
        "intruso": "Jogo de atenção: um deles é diferente dos outros. Achou? "
                   "Comenta a linha e a coluna e compara com a galera 👇",
        "desfile": "Jogo de atenção: quantos {what} passaram? Comenta seu número e compara com a galera 👇",
    },
    "es": {
        "diferencas": "Juego de atención: ¡encuentra las diferencias! ¿Cuántas encontraste? Comenta y compara 👇",
        "mudou": "Juego de atención: la imagen parpadea y algo cambia. ¿Qué cambió? Comenta 👇",
        "panelas": "Juego de atención: ¿en qué olla está el quimbombó? Comenta 1, 2 o 3 👇",
        "intruso": "Juego de atención: uno es diferente. ¿Lo encontraste? Comenta fila y columna 👇",
        "desfile": "Juego de atención: ¿cuántos {what} pasaron? Comenta tu número 👇",
    },
    "en": {
        "diferencas": "Attention game: spot the differences! How many did you find? Comment and compare 👇",
        "mudou": "Attention game: the picture blinks and one thing changes. What changed? Comment 👇",
        "panelas": "Attention game: which pot is the okra in? Comment 1, 2 or 3 👇",
        "intruso": "Attention game: one of them is different. Found it? Comment the row and column 👇",
        "desfile": "Attention game: how many {what} went by? Comment your number 👇",
    },
}
ATTENTION_TAG = {"diferencas": "#acheasdiferencas", "mudou": "#oquemudou", "panelas": "#testedeatencao",
                 "intruso": "#acheodiferente", "desfile": "#testedeatencao"}
ATTENTION_TAGS = {"pt": ["#quiabomocassim", "#jogodeatencao", None, "#desafio", "#fyp"],
                  "es": ["#quiabomocassim", "#juegodeatencion", "#reto", "#juego", "#fyp"],
                  "en": ["#quiabomocassim", "#attentiontest", "#challenge", "#game", "#fyp"]}


def attention_caption(game: str, day: int, lang: str = "pt", meta: dict | None = None) -> str:
    """Caption of the lunch attention game: the task and the comment ask, the day's invitation
    back and hashtags (at most 5, never a number). Never the answer."""
    from engine.mechanics import attention
    from engine.mechanics.attention_games import DESFILE_TARGETS
    lang = lang if lang in ATTENTION_CAPTION else "pt"
    target = (meta or {}).get("target", "coroa")
    what = attention.tr(DESFILE_TARGETS.get(target, DESFILE_TARGETS["coroa"]), lang)
    body = ATTENTION_CAPTION[lang].get(game, ATTENTION_CAPTION[lang]["diferencas"]).format(what=what)
    tags = [t or ATTENTION_TAG.get(game, "#testedeatencao") for t in ATTENTION_TAGS[lang]]
    tags = list(dict.fromkeys(tags))[:MAX_TAGS]
    return f"{body}\n{attention.invite(lang, day)}\n\n{' '.join(tags)}"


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
