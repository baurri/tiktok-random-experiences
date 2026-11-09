"""On-screen hooks: small personal / social / mental challenges that make the
viewer commit to watching until the animation's natural goal.

Each video picks ONE language at random (pt, en, es, ko); the hook and the
post caption share that language. No gimmicks ("watch the loop again"):
the challenge is the hook, the animation is the timer.
"""
from __future__ import annotations

import numpy as np

LANGS = ("pt", "en", "es", "ko")

# what "the end" means for each rule, per language
GOALS = {
    "pt": {
        "multiply": "a tela encher", "pendulum": "tudo se alinhar de novo",
        "arcs": "tudo bater junto de novo", "shatter": "sumir tudo",
        "orbits": "tudo se alinhar de novo", "grow": "o círculo encher",
        "escape": "ela escapar do último anel", "spiro": "a figura se completar",
        "chain": "a última explodir", "drops": "a última gota cair",
    },
    "en": {
        "multiply": "the screen fills up", "pendulum": "everything lines up again",
        "arcs": "they all hit together again", "shatter": "everything is gone",
        "orbits": "everything lines up again", "grow": "the circle is full",
        "escape": "it escapes the last ring", "spiro": "the drawing is complete",
        "chain": "the last one explodes", "drops": "the last drop falls",
    },
    "es": {
        "multiply": "la pantalla se llene", "pendulum": "todo se alinee de nuevo",
        "arcs": "todos choquen juntos otra vez", "shatter": "todo desaparezca",
        "orbits": "todo se alinee de nuevo", "grow": "el círculo se llene",
        "escape": "escape del último anillo", "spiro": "el dibujo se complete",
        "chain": "explote la última", "drops": "caiga la última gota",
    },
    "ko": {
        "multiply": "화면이 가득 찰 때까지", "pendulum": "모두 다시 정렬될 때까지",
        "arcs": "모두 다시 동시에 닿을 때까지", "shatter": "모두 사라질 때까지",
        "orbits": "모두 다시 정렬될 때까지", "grow": "원이 가득 찰 때까지",
        "escape": "마지막 고리를 탈출할 때까지", "spiro": "그림이 완성될 때까지",
        "chain": "마지막 하나가 터질 때까지", "drops": "마지막 물방울이 떨어질 때까지",
    },
}

CHALLENGES = {
    "pt": [
        "Não pisque até {g}", "Não coce o nariz até {g}", "Não mexa os dedos do pé até {g}",
        "Não olhe para os seus dedos até {g}", "Não engula até {g}", "Não toque no rosto até {g}",
        "Não mexa as sobrancelhas até {g}", "Não pense num elefante até {g}", "Não sorria até {g}",
        "Não balance a perna até {g}", "Não estale os dedos até {g}", "Não olhe para o lado até {g}",
        "Não morda os lábios até {g}", "Fique em silêncio até {g}", "Não mexa a língua até {g}",
        "Segure o celular imóvel até {g}", "Não mexa os ombros até {g}", "Não boceje até {g}",
        "Não pense em comida até {g}", "Não pense no seu ex até {g}", "Não respire pela boca até {g}",
        "Não toque no cabelo até {g}",
    ],
    "en": [
        "Don't blink until {g}", "Don't scratch your nose until {g}", "Don't move your toes until {g}",
        "Don't look at your fingers until {g}", "Don't swallow until {g}", "Don't touch your face until {g}",
        "Don't move your eyebrows until {g}", "Don't think of an elephant until {g}", "Don't smile until {g}",
        "Don't bounce your leg until {g}", "Don't look away until {g}", "Don't bite your lip until {g}",
        "Stay completely silent until {g}", "Don't move your tongue until {g}",
        "Keep your phone perfectly still until {g}", "Don't move your shoulders until {g}",
        "Don't yawn until {g}", "Don't think about food until {g}", "Don't think about your ex until {g}",
        "Don't breathe through your mouth until {g}", "Don't touch your hair until {g}",
    ],
    "es": [
        "No parpadees hasta que {g}", "No te rasques la nariz hasta que {g}",
        "No muevas los dedos del pie hasta que {g}", "No mires tus dedos hasta que {g}",
        "No tragues hasta que {g}", "No te toques la cara hasta que {g}",
        "No muevas las cejas hasta que {g}", "No pienses en un elefante hasta que {g}",
        "No sonrías hasta que {g}", "No muevas la pierna hasta que {g}", "No mires a un lado hasta que {g}",
        "No te muerdas el labio hasta que {g}", "Quédate en silencio hasta que {g}",
        "No muevas la lengua hasta que {g}", "Mantén el celular quieto hasta que {g}",
        "No muevas los hombros hasta que {g}", "No bosteces hasta que {g}",
        "No pienses en comida hasta que {g}", "No pienses en tu ex hasta que {g}",
        "No respires por la boca hasta que {g}", "No te toques el pelo hasta que {g}",
    ],
    "ko": [
        "{g} 눈 깜빡이지 마세요", "{g} 코 긁지 마세요", "{g} 발가락 움직이지 마세요",
        "{g} 손가락 보지 마세요", "{g} 침 삼키지 마세요", "{g} 얼굴 만지지 마세요",
        "{g} 눈썹 움직이지 마세요", "{g} 코끼리 생각하지 마세요", "{g} 웃지 마세요",
        "{g} 다리 떨지 마세요", "{g} 다른 곳 보지 마세요", "{g} 입술 깨물지 마세요",
        "{g} 아무 말도 하지 마세요", "{g} 혀 움직이지 마세요", "{g} 휴대폰을 움직이지 마세요",
        "{g} 어깨 움직이지 마세요", "{g} 하품하지 마세요", "{g} 음식 생각하지 마세요",
        "{g} 전 애인 생각하지 마세요", "{g} 입으로 숨 쉬지 마세요", "{g} 머리 만지지 마세요",
    ],
}


def pick_lang(rng: np.random.Generator) -> str:
    return str(rng.choice(LANGS))


def pick_hook(mechanic: str, lang: str, rng: np.random.Generator) -> str:
    goal = GOALS[lang].get(mechanic) or GOALS[lang]["shatter"]
    return str(rng.choice(CHALLENGES[lang])).format(g=goal)
