"""On-screen hooks: small personal / social / mental challenges that make the
viewer commit to watching until the animation's natural goal.

Each video picks ONE language from settings "langs" (default pt only: one audience
per account); the hook and the post caption share that language.

Most hooks are short QUESTIONS that open a curiosity gap only the end of the video
closes (who survives, where it lands, does it make it). Viewers decide in the first
second: the question must be readable at a glance and the answer must really be in
the video. The older "don't blink until..." challenges stay as a minority.
"""
from __future__ import annotations

import numpy as np

LANGS = ("pt", "en", "es", "ko")

# Our character is the okra slice (quiabo); hooks name it in each language.
OBJECTS = {
    "pt": {"okra": {"sg": "quiabo", "pl": "quiabos"}},
    "en": {"okra": {"sg": "okra", "pl": "okras"}},
    "es": {"okra": {"sg": "quimbombó", "pl": "quimbombós"}},
    "ko": {"okra": {"n": "오크라", "ga": "오크라가", "ro": "오크라로"}},
}

# what "the end" means for each rule, per language ({sg}/{pl} or Korean forms)
GOALS = {
    "pt": {
        "multiply": "a tela encher de {pl}", "pendulum": "os {pl} se alinharem de novo",
        "arcs": "os {pl} baterem juntos de novo", "shatter": "o último {sg} sumir",
        "orbits": "os {pl} se alinharem de novo", "grow": "o {sg} encher o círculo",
        "escape": "o {sg} escapar do último anel", "spiro": "o {sg} completar o desenho",
        "chain": "o último {sg} explodir", "drops": "o último {sg} cair no lago",
    },
    "en": {
        "multiply": "the screen fills with {pl}", "pendulum": "the {pl} line up again",
        "arcs": "the {pl} all hit together again", "shatter": "the last {sg} is gone",
        "orbits": "the {pl} line up again", "grow": "the {sg} fills the circle",
        "escape": "the {sg} escapes the last ring", "spiro": "the {sg} finishes the drawing",
        "chain": "the last {sg} explodes", "drops": "the last {sg} hits the water",
    },
    "es": {
        "multiply": "la pantalla se llene de {pl}", "pendulum": "los {pl} se alineen de nuevo",
        "arcs": "los {pl} choquen juntos otra vez", "shatter": "desaparezca el último {sg}",
        "orbits": "los {pl} se alineen de nuevo", "grow": "el {sg} llene el círculo",
        "escape": "el {sg} escape del último anillo", "spiro": "el {sg} termine el dibujo",
        "chain": "explote el último {sg}", "drops": "caiga el último {sg} al lago",
    },
    "ko": {
        "multiply": "화면이 {ro} 가득 찰 때까지", "pendulum": "{n}들이 다시 정렬될 때까지",
        "arcs": "{n}들이 다시 동시에 닿을 때까지", "shatter": "마지막 {ga} 사라질 때까지",
        "orbits": "{n}들이 다시 정렬될 때까지", "grow": "{ga} 원을 가득 채울 때까지",
        "escape": "{ga} 마지막 고리를 탈출할 때까지", "spiro": "{ga} 그림을 완성할 때까지",
        "chain": "마지막 {ga} 터질 때까지", "drops": "마지막 {ga} 물에 떨어질 때까지",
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


# curiosity questions per rule: each one is answered by the rule's own ending
QUESTIONS = {
    "pt": {
        "multiply": ["Quantos quiabos cabem na tela?", "Até onde isso vai?", "Chuta: quantos no final?"],
        "pendulum": ["Eles vão se alinhar de novo?", "Espera o momento em que todos se alinham",
                     "Aposto que você não percebe quando se alinham"],
        "arcs": ["Eles vão bater juntos de novo?", "Espera o momento em que todos batem juntos",
                 "Chuta: quando eles batem juntos de novo?"],
        "shatter": ["Qual quiabo sobra no final?", "Escolhe um quiabo. Ele sobrevive?",
                    "Quem é o último a sumir?"],
        "orbits": ["Eles vão se alinhar de novo?", "Espera todos ficarem em linha",
                   "Aposto que você não percebe quando se alinham"],
        "grow": ["Será que ele enche o círculo?", "Ele consegue encher tudo?",
                 "Chuta: em quantos segundos enche?"],
        "escape": ["Ele consegue escapar?", "Quantos anéis ele atravessa?", "Aposto que ele não sai"],
        "spiro": ["Que desenho vai sair daqui?", "Adivinha o desenho antes do fim",
                  "Comenta o que você acha que vai virar"],
        "chain": ["Qual quiabo explode por último?", "Uma explosão muda tudo. Espera.",
                  "Chuta onde termina a reação"],
        "drops": ["Onde cai o último quiabo?", "Espera a última gota", "O último é diferente. Repara."],
    },
    "en": {
        "multiply": ["How many okras fit on the screen?", "How far does this go?", "Guess: how many at the end?"],
        "pendulum": ["Will they line up again?", "Wait for the moment they all line up",
                     "Bet you miss the moment they line up"],
        "arcs": ["Will they all hit together again?", "Wait for the moment they all hit at once",
                 "Guess: when do they hit together again?"],
        "shatter": ["Which okra is left at the end?", "Pick one okra. Does it survive?",
                    "Who's the last one standing?"],
        "orbits": ["Will they line up again?", "Wait until they're all in a line", "Bet you miss the moment they line up"],
        "grow": ["Will it fill the circle?", "Can it fill everything?", "Guess: how many seconds to fill?"],
        "escape": ["Can it escape?", "How many rings can it break?", "Bet it doesn't get out"],
        "spiro": ["What drawing comes out of this?", "Guess the drawing before the end",
                  "Nobody guesses this drawing"],
        "chain": ["Which okra explodes last?", "One explosion changes everything. Wait.",
                  "Guess where the reaction ends"],
        "drops": ["Where does the last okra land?", "Wait for the last drop", "The last one is different. Watch."],
    },
    "es": {
        "multiply": ["¿Cuántos quimbombós caben en la pantalla?", "¿Hasta dónde llega esto?",
                     "Adivina: ¿cuántos al final?"],
        "pendulum": ["¿Se van a alinear otra vez?", "Espera el momento en que todos se alinean",
                     "Apuesto a que no notas cuando se alinean"],
        "arcs": ["¿Van a chocar juntos otra vez?", "Espera el momento en que todos chocan juntos",
                 "Adivina: ¿cuándo vuelven a chocar juntos?"],
        "shatter": ["¿Qué quimbombó queda al final?", "Elige uno. ¿Sobrevive?", "¿Quién es el último en caer?"],
        "orbits": ["¿Se van a alinear otra vez?", "Espera a que estén todos en línea", "Apuesto a que no notas cuando se alinean"],
        "grow": ["¿Llenará el círculo?", "¿Puede llenarlo todo?", "Adivina: ¿en cuántos segundos se llena?"],
        "escape": ["¿Logrará escapar?", "¿Cuántos anillos atraviesa?", "Apuesto a que no sale"],
        "spiro": ["¿Qué dibujo saldrá de aquí?", "Adivina el dibujo antes del final", "Nadie adivina este dibujo"],
        "chain": ["¿Qué quimbombó explota al final?", "Una explosión lo cambia todo. Espera.",
                  "Adivina dónde termina la reacción"],
        "drops": ["¿Dónde cae el último quimbombó?", "Espera la última gota", "El último es distinto. Mira."],
    },
}
QUESTION_SHARE = 0.75       # the rest keep the "don't ... until" challenges

# game-ad formats: always a question, answered on screen at the end (Nov 2026)
ARCADE = {"horde", "crowd", "pixels", "merge", "bricks", "tower", "ballrun", "elim", "sort", "guess"}
QUESTIONS['pt'].update({
    'tower': ['Ele chega no topo da torre?', 'Chuta: ele vence o chefão lá em cima?', 'Aposto que ele não chega no topo'],
    'ballrun': ['Enche o copo até a meta?', 'Chuta: bate a meta ou falta pouco?', 'Aposto que não enche'],
    'elim': ['Escolhe um número. Ele sobrevive?', 'Comenta seu número antes de começar', 'Qual número vence?'],
    'sort': ['Resolve dentro do limite?', 'Chuta: resolve ou passa do limite?', 'Aposto que passa do limite'],
    'guess': ['Chuta quantos quiabos tem no pote', 'Quantos quiabos tem aqui? Comenta', 'Aposto que você erra a conta'],
})
QUESTIONS['en'].update({
    'tower': ['Does he reach the top of the tower?', 'Guess: does he beat the boss up top?', "Bet he doesn't make it to the top"],
    'ballrun': ['Does the cup reach the goal?', 'Guess: goal or just short?', "Bet it doesn't fill"],
    'elim': ['Pick a number. Does it survive?', 'Comment your number before it starts', 'Which number wins?'],
    'sort': ['Solved within the limit?', 'Guess: solved or over the limit?', 'Bet it goes over the limit'],
    'guess': ['Guess how many okras are in the jar', 'How many okras are here? Comment', 'Bet you get the count wrong'],
})
QUESTIONS['es'].update({
    'tower': ['¿Llega a la cima de la torre?', 'Adivina: ¿vence al jefe arriba?', 'Apuesto a que no llega a la cima'],
    'ballrun': ['¿Se llena el vaso hasta la meta?', 'Adivina: ¿meta o le falta poco?', 'Apuesto a que no se llena'],
    'elim': ['Elige un número. ¿Sobrevive?', 'Comenta tu número antes de empezar', '¿Qué número gana?'],
    'sort': ['¿Lo resuelve dentro del límite?', 'Adivina: ¿lo resuelve o se pasa?', 'Apuesto a que se pasa del límite'],
    'guess': ['Adivina cuántos quimbombós hay en el frasco', '¿Cuántos quimbombós hay? Comenta', 'Apuesto a que fallas la cuenta'],
})
QUESTIONS['pt'].update({
    'horde': ['O chefão cai a tempo?', 'Chuta: ele derrota o chefão?', 'O esquadrão aguenta até o fim?', 'Aposto que você não sabe quem ganha'],
    'crowd': ['A multidão vence o exército?', 'Chuta quantos sobram no final', 'Quantos chegam até o fim?', 'Você escolheria o mesmo portão?'],
    'pixels': ['A munição dá pro último pixel?', 'Sobra algum pixel no final?', 'Chuta: limpa tudo ou falta um?'],
    'merge': ['Chega na meta antes de transbordar?', 'Chuta: bate a meta ou transborda?', 'Aposto que transborda antes'],
    'bricks': ['Ele aguenta até a rodada meta?', 'Chuta: chega na última rodada?', 'Aposto que falta uma rodada'],
})
QUESTIONS['en'].update({
    'horde': ['Does the boss fall in time?', 'Guess: does he beat the boss?', 'Can the squad hold to the end?', "Bet you can't guess who wins"],
    'crowd': ['Does the crowd beat the army?', 'Guess how many are left at the end', 'How many make it to the end?', 'Would you pick the same gate?'],
    'pixels': ['Is there ammo for the last pixel?', 'Is any pixel left at the end?', 'Guess: all clear or one short?'],
    'merge': ['Does it hit the goal before it overflows?', 'Guess: goal or overflow?', 'Bet it overflows first'],
    'bricks': ['Does it last until the goal round?', 'Guess: does it reach the last round?', 'Bet it falls one round short'],
})
QUESTIONS['es'].update({
    'horde': ['¿Cae el jefe a tiempo?', 'Adivina: ¿derrota al jefe?', '¿El escuadrón aguanta hasta el final?', 'Apuesto a que no sabes quién gana'],
    'crowd': ['¿La multitud vence al ejército?', 'Adivina cuántos quedan al final', '¿Cuántos llegan al final?', '¿Elegirías la misma puerta?'],
    'pixels': ['¿Alcanza la munición para el último píxel?', '¿Queda algún píxel al final?', 'Adivina: ¿limpia todo o falta uno?'],
    'merge': ['¿Llega a la meta antes de desbordarse?', 'Adivina: ¿meta o se desborda?', 'Apuesto a que se desborda antes'],
    'bricks': ['¿Aguanta hasta la ronda meta?', 'Adivina: ¿llega a la última ronda?', 'Apuesto a que le falta una ronda'],
})


# color battles invite a choice: the comment section becomes the scoreboard
BATTLE_HOOKS = {
    "pt": ["Escolha uma cor antes de começar", "Qual cor vence? Escolha agora",
           "Não troque de time até o fim", "Escolha sua cor e não mude de ideia",
           "Aposto que a sua cor perde", "Escolha um time. Agora.",
           "Comenta sua cor ANTES de começar", "Escolhe uma cor e comenta"],
    "en": ["Pick a color before it starts", "Which color wins? Pick now",
           "Don't switch teams until the end", "Pick your color and don't change your mind",
           "Bet your color loses", "Pick a team. Now."],
    "es": ["Elige un color antes de empezar", "¿Qué color gana? Elige ya",
           "No cambies de equipo hasta el final", "Elige tu color y no cambies de idea",
           "Apuesto a que tu color pierde", "Elige un equipo. Ya.",
           "Comenta tu color ANTES de empezar", "Elige un color y comenta"],
    "ko": ["시작 전에 색을 고르세요", "어떤 색이 이길까요? 지금 고르세요",
           "끝까지 팀을 바꾸지 마세요", "색을 고르고 마음을 바꾸지 마세요",
           "당신의 색이 질 거예요", "팀을 고르세요. 지금."],
}


# illusions promise an effect, then the on-screen instructions take over
ILLUSION_HOOKS = {
    "spiral": {
        "pt": ["Esse vídeo vai mexer com a sua visão", "Fique até o fim e depois olhe para a sua mão"],
        "en": ["This video will mess with your eyes", "Stay to the end, then look at your hand"],
        "es": ["Este video va a engañar a tus ojos", "Quédate hasta el final y luego mira tu mano"],
        "ko": ["이 영상은 당신의 눈을 속입니다", "끝까지 보고 나서 손을 보세요"],
    },
    "chaser": {
        "pt": ["Seus olhos vão criar uma cor que não existe", "Encare a cruz e veja o que some"],
        "en": ["Your eyes will invent a color that isn't there", "Stare at the cross and watch what vanishes"],
        "es": ["Tus ojos van a crear un color que no existe", "Mira la cruz y ve qué desaparece"],
        "ko": ["당신의 눈이 없는 색을 만들어 냅니다", "십자가를 보면 무언가 사라집니다"],
    },
    "afterimage": {
        "pt": ["Você vai ver cores que não estão na tela", "Encare o ponto até a tela mudar"],
        "en": ["You'll see colors that aren't on the screen", "Stare at the dot until the screen changes"],
        "es": ["Vas a ver colores que no están en la pantalla", "Mira el punto hasta que cambie la pantalla"],
        "ko": ["화면에 없는 색이 보일 거예요", "화면이 바뀔 때까지 점을 보세요"],
    },
}


BATTLE_RULES = {"battle", "territory", "royale", "race", "zone", "waves"}

# last seconds: one clear ask, so watchers become commenters (0 comments so far)
END_CTAS = {
    "battle": {"pt": "Sua cor venceu? Comenta!", "en": "Did your color win? Comment!",
               "es": "¿Ganó tu color? ¡Comenta!", "ko": "당신의 색이 이겼나요? 댓글로!"},
    "question": {"pt": "Acertou? Comenta!", "en": "Did you guess it? Comment!",
                 "es": "¿Acertaste? ¡Comenta!", "ko": "맞혔나요? 댓글로!"},
    "challenge": {"pt": "Conseguiu? Comenta!", "en": "Did you make it? Comment!",
                  "es": "¿Lo lograste? ¡Comenta!", "ko": "성공했나요? 댓글로!"},
    "illusion": {"pt": "Funcionou? Comenta!", "en": "Did it work? Comment!",
                 "es": "¿Funcionó? ¡Comenta!", "ko": "효과 있었나요? 댓글로!"},
}


# daily counting series (Dec 2026): the hook is the title (it stays at the top of the screen).
# No episode number anywhere on screen: "#2" read as noise to viewers (Dec 2 2026). The end
# card asks again and invites people back with a phrase that changes every episode. Never
# "got it right?": the answer is never shown, people compare numbers in the comments
SERIES_TITLE = {"pt": "Desafio da contagem", "es": "Reto de conteo", "en": "Counting challenge"}
# the end text, where the presenter points (engine/mechanics/series.py draws it, not the generic end card)
SERIES_ASK = {"pt": "Comenta sua resposta!", "es": "¡Comenta tu respuesta!", "en": "Comment your answer!"}
SERIES_INVITE = {
    "pt": ["Amanhã tem mais!", "Desafie um amigo!", "Acompanhe os próximos jogos!", "Volta amanhã pro próximo!",
           "Marca quem conta errado!", "Segue pra não perder o próximo!", "Amanhã fica mais difícil!"],
    "es": ["¡Mañana hay más!", "¡Reta a un amigo!", "¡Sigue los próximos juegos!", "¡Vuelve mañana!",
           "¡Etiqueta a quien cuenta mal!", "¡Síguenos para el próximo!", "¡Mañana es más difícil!"],
    "en": ["More tomorrow!", "Challenge a friend!", "Follow for the next games!", "Come back tomorrow!",
           "Tag someone who can't count!", "Follow so you don't miss the next one!", "Tomorrow gets harder!"],
}


def series_invite(lang: str, episode: int) -> str:
    """Tomorrow's invitation, a different one each day (cycles through the list)."""
    options = SERIES_INVITE.get(lang, SERIES_INVITE["pt"])
    return options[(max(1, int(episode)) - 1) % len(options)]


def series_hook(lang: str, episode: int) -> str:
    return SERIES_TITLE.get(lang, SERIES_TITLE["pt"])


def series_cta(lang: str, episode: int) -> str:
    return SERIES_ASK.get(lang, SERIES_ASK["pt"]) + "\n" + series_invite(lang, episode)


def end_cta(mechanic: str, lang: str, hook: str) -> str:
    if mechanic in BATTLE_RULES:
        kind = "battle"
    elif mechanic in ILLUSION_HOOKS:
        kind = "illusion"
    elif hook in QUESTIONS.get(lang, {}).get(mechanic, []):
        kind = "question"
    else:
        kind = "challenge"
    return END_CTAS[kind].get(lang, END_CTAS[kind]["en"])


def pick_lang(rng: np.random.Generator, langs: list[str] | None = None) -> str:
    pool = [lang for lang in (langs or ["pt"]) if lang in LANGS] or ["pt"]
    return str(rng.choice(pool))


def pick_hook(mechanic: str, lang: str, rng: np.random.Generator) -> str:
    if mechanic in BATTLE_RULES:
        return str(rng.choice(BATTLE_HOOKS[lang]))
    if mechanic in ILLUSION_HOOKS:
        return str(rng.choice(ILLUSION_HOOKS[mechanic][lang]))
    if mechanic in ARCADE:
        return str(rng.choice(QUESTIONS.get(lang, QUESTIONS["en"])[mechanic]))
    questions = QUESTIONS.get(lang, {}).get(mechanic)
    if questions and rng.random() < QUESTION_SHARE:
        return str(rng.choice(questions))
    goal = (GOALS[lang].get(mechanic) or GOALS[lang]["shatter"]).format(**OBJECTS[lang]["okra"])
    return str(rng.choice(CHALLENGES[lang])).format(g=goal)
