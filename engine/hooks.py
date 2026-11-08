"""On-screen hooks for the first seconds: small "challenges" that make the
viewer commit to watching until the promised number.

Placeholders:
    {alvo}     -> "a bolinha 80"     (article + noun + number)
    {alvo_em}  -> "na bolinha 80"    (em + article)
    {alvo_de}  -> "da bolinha 80"    (de + article)
    {n}        -> "80"
    {coisa}    -> "bolinha"
    {coisas}   -> "bolinhas"
"""
from __future__ import annotations

import numpy as np

from .styles import Style

CHALLENGES = [
    # do-not-do-it challenges
    "Não pisque até\n{alvo}",
    "Não mexa os pés até\n{alvo}",
    "Não tire o olho da tela\naté {alvo}",
    "Não coce o nariz até\n{alvo}",
    "Não engula até\n{alvo}",
    "Não respire fundo até\n{alvo}",
    "Não pule este vídeo\naté {alvo}",
    "Não feche os olhos\naté {alvo}",
    "Não mexa no cabelo\naté {alvo}",
    "Não sorria até\n{alvo}",
    "Não morda os lábios\naté {alvo}",
    "Não olhe pro lado\naté {alvo}",
    "Não toque no rosto\naté {alvo}",
    "Não balance a perna\naté {alvo}",
    "Não estale os dedos\naté {alvo}",
    "Não boceje até\n{alvo}",
    "Não mexa o celular\naté {alvo}",
    "Não pense em nada\naté {alvo}",
    "Não fale nada\naté {alvo}",
    "Não deslize pra cima\naté {alvo}",
    "Não solte o ar\naté {alvo}",
    "Não pisque os dois olhos\naté {alvo}",
    "Fique parado até\n{alvo}",
    "Segure a respiração\naté {alvo}",
    "Fique em silêncio\naté {alvo}",
    "Relaxe os ombros\naté {alvo}",
    "Respire devagar\naté {alvo}",
    "Conte junto até {n}",
    # curiosity / promise
    "Espera {alvo}...",
    "Olha o que acontece\n{alvo_em}",
    "Fica até {alvo}.\nConfia.",
    "Algo muda {alvo_em}",
    "Ninguém aguenta\naté {alvo}",
    "Só 1% chega\naté {alvo}",
    "Você chega até\n{alvo}?",
    "Aposto que você não\naguenta até {alvo}",
    "Aguenta até {alvo}?",
    "O final {alvo_de}\né hipnotizante",
    "Repara {alvo_em}",
    "Quem chegar até\n{alvo} ganha paz",
    "Se você chegar até\n{alvo}, comenta",
    "Seu cérebro vai\nrelaxar até {alvo}",
    "Isso vai te acalmar\naté {alvo}",
    "Assista até {alvo}\npara relaxar",
    "Hipnose visual:\naté {alvo}",
    "Teste de foco:\naté {alvo}",
    "Teste de paciência:\naté {alvo}",
    "Desafio: aguentar\naté {alvo}",
    "Desafio de foco:\nnão pisque até {alvo}",
    "Você foi escolhido\npra ver {alvo}",
    "Esse vídeo foi feito\npra você ver {alvo}",
    "Fique até {alvo}\ne veja o loop",
    "{n} {coisas}.\nUm final perfeito.",
    "Cada toque no portal\nvira 2 {coisas}",
    "Bateu no portal?\nDuplica.",
    "Quantas {coisas}\nvocê consegue contar?",
    "Chega a {n}?",
    "Meta: {n} {coisas}",
    "Tente adivinhar quando\nchega a {n}",
    "Comente quando\nchegar a {n}",
]

GENERIC = ["Espera o final...", "Não pisque até o final", "Fique até o final.\nConfia."]


def _plural(noun: str) -> str:
    if noun.endswith("m"):
        return noun[:-1] + "ns"
    if noun.endswith(("r", "z", "s")):
        return noun + "es"
    if noun.endswith("l"):
        return noun[:-1] + "is"
    return noun + "s"


def goal_phrase(style: Style, goal: str) -> str:
    """Goal phrases for rules without a counter. {as} = plural article, {coisas} = plural noun."""
    art, noun = style.noun
    return goal.format(**{"as": ("as" if art == "a" else "os"), "coisas": _plural(noun),
                          "a": art, "coisa": noun})


def pick_hook(style: Style, n: int | None, rng: np.random.Generator, goal: str | None = None) -> str:
    if goal:
        # rules with a goal instead of a number: only templates of the form "... até {alvo}"
        templates = [c for c in CHALLENGES if "até {alvo}" in c or "até\n{alvo}" in c]
        return str(rng.choice(templates)).format(alvo=goal_phrase(style, goal))
    if n is None:
        return str(rng.choice(GENERIC))
    art, noun = style.noun
    alvo = f"{art} {noun} {n}"
    fields = {
        "alvo": alvo,
        "alvo_em": ("na " if art == "a" else "no ") + f"{noun} {n}",
        "alvo_de": ("da " if art == "a" else "do ") + f"{noun} {n}",
        "n": n, "coisa": noun, "coisas": _plural(noun),
    }
    return str(rng.choice(CHALLENGES)).format(**fields)
