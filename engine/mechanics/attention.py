"""Lunch series "Jogo de atenção" (Dec 2026): a daily game that only needs the viewer's
attention, never a tap. Something to look for, a timer, then the question; the answer is
NEVER shown: people compare and argue in the comments (the creator, Dec 2 2026).

The games (one a day in the attention slot, 12:30, rotating: app/planner.py attention_game):
- diferencas: two copies of a scene, top and bottom, with 3-7 differences    (attention_scene.py)
- mudou:      one scene, a blink, the same scene with ONE change, twice       (attention_scene.py)
- panelas:    the okra hides in one of 3 pots, the pots shuffle               (attention_games.py)
- intruso:    a grid of identical pieces, one is slightly different           (attention_games.py)
- desfile:    characters walk past, count only the ones with a given item     (attention_games.py)

Shared here: titles, asks, the end text with the day's invitation, the timer bar, the
"talk zone" at the bottom (the Quiabo Mocassim thinks next to the question, then points at
"Comenta sua resposta!" + the invitation: the creator wants the end text where he points,
Dec 2 2026), and the exact-tempo timeline (no speed ramp, like the counting series).

Screen layout (1080x1920; TikTok covers the top tabs, the caption at the bottom and the
buttons on the right): the title banner (render.py) sits at ~y 260. While the game plays it
gets everything from GAME_TOP down to PLAY_BOTTOM (the timer bar just under it): on a phone
the details must be as big as possible. When the question comes, the whole game ("the
stage") shrinks smoothly into GAME_TOP..GAME_BOTTOM, and the talk zone opens below it.
Nothing that matters goes right of x ~ 950 below y ~ 950 (TikTok's like/comment/share column).
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from .. import gametext, sprites as sp
from .base import N_EXT, Event, Timeline

TAU = 2 * math.pi
KEYS = ("diferencas", "mudou", "panelas", "intruso", "desfile")

T_TITLE = 2.8          # the title card has shrunk into the top banner by now (render.HOOK_SHRINK)
ASK_SECONDS = 3.0      # the question alone, before the end text
FINALE = 3.8           # last seconds: the Quiabo points at "Comenta sua resposta!" + the invitation
GAME_TOP, GAME_BOTTOM = 322 / 1920, 1262 / 1920   # the stage once the question is up (above the presenter)
PLAY_BOTTOM = 1540 / 1920                           # ...and while the game plays
TIMER_Y = 1566 / 1920
SHRINK = (GAME_BOTTOM - GAME_TOP) / (PLAY_BOTTOM - GAME_TOP)   # the stage's size during the question
SHRINK_SECONDS = 0.45
TALK_DELAY = 0.35      # the question and the presenter come in once the stage has made room
TALK_Y = 1428 / 1920   # centre of the ask / end text
TALK_X, TALK_W = 0.605, 0.56     # ...centred right of the presenter, at most this wide (fractions of width)
HERO_X, HERO_FEET, HERO_H = 0.155, 1588 / 1920, 318 / 1080

INK = (0.13, 0.06, 0.17)
WHITE = (1.0, 1.0, 1.0)
GOLD = (1.0, 0.86, 0.22)
RED = (0.93, 0.28, 0.30)
GREEN = (0.30, 0.82, 0.42)

TITLE = {
    "diferencas": {"pt": "Ache as diferenças", "es": "Encuentra las diferencias", "en": "Spot the difference"},
    "mudou": {"pt": "O que mudou?", "es": "¿Qué cambió?", "en": "What changed?"},
    "panelas": {"pt": "Onde está o quiabo?", "es": "¿Dónde está el quimbombó?", "en": "Where is the okra?"},
    "intruso": {"pt": "Ache o diferente", "es": "Encuentra el diferente", "en": "Find the odd one"},
    "desfile": {"pt": "Preste atenção!", "es": "¡Presta atención!", "en": "Pay attention!"},
}
ASK = {
    "diferencas": {"pt": "Quantas diferenças\nvocê achou?", "es": "¿Cuántas diferencias\nencontraste?",
                   "en": "How many differences\ndid you find?"},
    "mudou": {"pt": "O que mudou?\nComenta!", "es": "¿Qué cambió?\n¡Comenta!", "en": "What changed?\nComment!"},
    "panelas": {"pt": "Em qual panela está?\nComenta 1, 2 ou 3!", "es": "¿En qué olla está?\n¡Comenta 1, 2 o 3!",
                "en": "Which pot is it in?\nComment 1, 2 or 3!"},
    "intruso": {"pt": "Achou? Comenta a\nlinha e a coluna!", "es": "¿Lo encontraste?\n¡Comenta fila y columna!",
                "en": "Found it? Comment\nthe row and column!"},
    "desfile": {"pt": "Quantos {what}\npassaram?", "es": "¿Cuántos {what}\npasaron?",
                "en": "How many {what}\nwent by?"},
}
END_ASK = {"pt": "Comenta sua resposta!", "es": "¡Comenta tu respuesta!", "en": "Comment your answer!"}
# the day's invitation back (a different one each day; the counting series has its own list in
# engine/hooks.py). Short: it shares the talk zone with the presenter
INVITE = {
    "pt": ["Amanhã tem mais!", "Desafie um amigo!", "Marca quem não achou!", "Volta amanhã pro próximo!",
           "Segue pra não perder!", "Amanhã tem outro jogo!"],
    "es": ["¡Mañana hay más!", "¡Reta a un amigo!", "¡Etiqueta a quien no lo vio!", "¡Vuelve mañana!",
           "¡Síguenos para no perderte!", "¡Mañana hay otro juego!"],
    "en": ["More tomorrow!", "Challenge a friend!", "Tag someone who missed it!", "Come back tomorrow!",
           "Follow so you don't miss it!", "Another game tomorrow!"],
}
TIME_UP = {"pt": "TEMPO!", "es": "¡TIEMPO!", "en": "TIME'S UP!"}


def tr(table: dict, lang: str, **kw) -> str:
    return table.get(lang, table["pt"]).format(**kw)


def hook(key: str, lang: str) -> str:
    """The game's title: the hook card, then the banner at the top for the whole video."""
    return tr(TITLE[key], lang)


def invite(lang: str, day: int) -> str:
    """The day's invitation back: cycles through the list, one step per day."""
    options = INVITE.get(lang, INVITE["pt"])
    return options[(max(1, int(day or 1)) - 1) % len(options)]


def end_text(lang: str, day: int) -> str:
    return f"{tr(END_ASK, lang)}\n{invite(lang, day)}"


# ------------------------------------------------------------------ drawing helpers
def ease(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def rounded(ctx, x, y, w, h, r):
    r = max(0.0, min(r, w / 2, h / 2))
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def label(ctx, text, x, y, size, alpha=1.0, scale=1.0, fill=WHITE, angle=0.0):
    """Game label (white, thick dark outline) centred on (x, y)."""
    if alpha > 0.01 and size > 4:
        gametext.draw(ctx, str(text), x, y, size, fill, INK, min(1.0, alpha), scale=scale, angle=angle)


def sticker(ctx, text: str, cx: float, cy: float, max_w: float, style, alpha: float, kk: float,
            scale: float = 1.0, base: float = 92.0) -> None:
    """Caption 'stickers' like render.draw_hook_card (one rounded box per line, accent colour,
    glossy top), but centred on (cx, cy), lines as given ("\\n") and fitted into max_w."""
    if alpha <= 0.01:
        return
    lines = [ln for ln in text.split("\n") if ln.strip()]
    size = base * kk
    widest = max(gametext.width(ctx, ln, size) for ln in lines)
    size *= min(1.0, max_w / (widest + 0.72 * size)) * scale
    box = style.rgb("accent")
    lum = 0.2126 * box[0] + 0.7152 * box[1] + 0.0722 * box[2]
    ink = tuple(v * 0.18 for v in style.rgb("bg_top")) if lum > 0.55 else (1.0, 1.0, 1.0)
    _, _, cap = gametext.metrics(size)
    pad_x, pad_y = size * 0.36, size * 0.24
    line_h = size * 1.30
    top = cy - len(lines) * line_h / 2
    for i, line in enumerate(lines):
        tw = gametext.width(ctx, line, size)
        bw, bh = tw + 2 * pad_x, cap + 2 * pad_y + size * 0.12
        bx, by = cx - bw / 2, top + i * line_h
        rad = bh * 0.32
        ctx.save()
        ctx.translate(cx, by + bh / 2)
        ctx.rotate(-0.018 if i % 2 == 0 else 0.014)
        ctx.translate(-cx, -(by + bh / 2))
        rounded(ctx, bx + 5 * kk, by + 10 * kk, bw, bh, rad)          # drop shadow
        ctx.set_source_rgba(0, 0, 0, 0.32 * alpha)
        ctx.fill()
        rounded(ctx, bx, by, bw, bh, rad)
        g = cairo.LinearGradient(0, by, 0, by + bh)
        g.add_color_stop_rgba(0, *[v + (1 - v) * 0.22 for v in box], 0.98 * alpha)
        g.add_color_stop_rgba(1, *[v * 0.82 for v in box], 0.98 * alpha)
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgba(*[v * 0.55 for v in box], 0.9 * alpha)
        ctx.set_line_width(4 * kk)
        ctx.stroke()
        rounded(ctx, bx + bh * 0.18, by + bh * 0.1, bw - bh * 0.36, bh * 0.3, bh * 0.15)
        ctx.set_source_rgba(1, 1, 1, 0.16 * alpha)
        ctx.fill()
        ctx.new_path()
        gametext.path(ctx, line, cx - tw / 2, by + bh / 2 + cap / 2, size)
        ctx.set_source_rgba(*ink, alpha)
        ctx.fill()
        ctx.restore()


def timer_bar(ctx, t: float, t0: float, t1: float, w: float, h: float, kk: float) -> None:
    """The time left: a bar that drains from t0 to t1 (green, yellow, then a pulsing red),
    with a little clock. Gone shortly after the time is up."""
    if t < t0 - 0.3 or t > t1 + 0.4:
        return
    a = min(1.0, (t - t0 + 0.3) / 0.3) * (1.0 - min(1.0, max(0.0, (t - t1) / 0.4)))
    left = 1.0 - min(1.0, max(0.0, (t - t0) / (t1 - t0)))
    x0, x1 = w * 0.17, w * 0.86
    y, bh = h * TIMER_Y, 30 * kk
    rounded(ctx, x0, y - bh / 2, x1 - x0, bh, bh / 2)
    ctx.set_source_rgba(*INK, 0.75 * a)
    ctx.fill_preserve()
    ctx.set_source_rgba(1, 1, 1, 0.5 * a)
    ctx.set_line_width(3 * kk)
    ctx.stroke()
    col = GREEN if left > 0.5 else GOLD if left > 0.25 else RED
    pulse = 0.5 + 0.5 * math.sin(t * 14) if left <= 0.25 else 0.0
    if left > 0.002:
        inner = bh - 8 * kk
        rounded(ctx, x0 + 4 * kk, y - inner / 2, max(inner, (x1 - x0 - 8 * kk) * left), inner, inner / 2)
        ctx.set_source_rgba(*[c + (1 - c) * 0.35 * pulse for c in col], a)
        ctx.fill()
    cx, cr = x0 - 34 * kk, 26 * kk                                  # the clock
    ctx.arc(cx, y, cr, 0, TAU)
    ctx.set_source_rgba(1, 1, 1, a)
    ctx.fill_preserve()
    ctx.set_source_rgba(*INK, a)
    ctx.set_line_width(5 * kk)
    ctx.stroke()
    ang = -math.pi / 2 + TAU * (1.0 - left)
    ctx.move_to(cx, y)
    ctx.line_to(cx + math.cos(ang) * cr * 0.7, y + math.sin(ang) * cr * 0.7)
    ctx.move_to(cx, y)
    ctx.line_to(cx, y - cr * 0.5)
    ctx.set_line_width(4 * kk)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()
    ctx.set_line_cap(cairo.LINE_CAP_BUTT)


def alert(ctx, text: str, since: float, x: float, y: float, kk: float, fill=RED, max_w: float = 800) -> None:
    """A word that pops in big, holds a second and fades ("TEMPO!")."""
    if not 0 <= since < 1.3:
        return
    a = min(1.0, since / 0.12) * max(0.0, min(1.0, (1.3 - since) / 0.3))
    size = gametext.fit(ctx, text, 120 * kk, max_w * kk)
    label(ctx, text, x, y, size, a, scale=1 + 0.4 * math.exp(-since * 9), fill=fill, angle=-0.05)


def talk(ctx, t: float, ask_t: float, end_t: float, ask_text: str, lang: str, day: int, style,
         w: float, h: float, kk: float) -> None:
    """The talk zone at the bottom. From ask_t: the question, the Quiabo Mocassim thinking next
    to it. From end_t: he points at "Comenta sua resposta!" + the day's invitation, right where
    his finger is. Nothing here ever gives the answer. It opens once the stage has (almost) shrunk
    out of its way, never over the game at full size."""
    ask_t += TALK_DELAY
    if t < ask_t:
        return
    pose, since = (sp.H_POINT, t - end_t) if t >= end_t else (sp.H_THINK, t - ask_t)
    u = min(1.0, (t - ask_t) / 0.35)
    hop = (1 - u) * 260 * kk + (max(0.0, 1.0 - since / 0.25) * 30 * kk if t >= end_t else 0.0)
    hh = HERO_H * w
    sp.draw(ctx, sp.HERO, pose, w * HERO_X, h * HERO_FEET + hop, hh * (0.85 + 0.15 * u), anchor="bottom")
    cx, cy, mw = w * TALK_X, h * TALK_Y, w * TALK_W
    if t < end_t:
        a = min(1.0, (t - ask_t) / 0.25) * (1.0 - min(1.0, max(0.0, (t - end_t + 0.25) / 0.25)))
        pop = 1.0 + 0.15 * max(0.0, 1.0 - (t - ask_t) / 0.3) + 0.02 * math.sin(t * 4)
        sticker(ctx, ask_text, cx, cy, mw, style, a, kk, scale=pop)
    else:
        a = min(1.0, (t - end_t) / 0.25)
        pop = 1.0 + 0.15 * max(0.0, 1.0 - (t - end_t) / 0.3) + 0.02 * math.sin(t * 4)
        sticker(ctx, end_text(lang, day), cx, cy, mw, style, a, kk, scale=pop, base=84)


# ------------------------------------------------------------------ sounds
def ticks(t0: float, t1: float, w: int) -> list[Event]:
    """One soft tick per second of the timer, two per second in the last 3 s, and a chord
    when the time is up."""
    out, t, i = [], t0, 0
    while t < t1 - 0.05:
        last = t1 - t <= 3.0
        out.append(Event(t, "lane", 0.5, 0.5, 6 if last else (1 if i % 2 else 0), 0.55 if last else 0.4))
        t += 0.5 if last else 1.0
        i += 1
    out += [Event(t1, "lane", 0.5, 0.5, p, 0.7) for p in (2, 4, 7)]
    return out


# ------------------------------------------------------------------ timeline
def brand_background(style, salt: int) -> str:
    """Dark styles play over one of the logo-style backgrounds (like the counting series)."""
    if style.look != "dark" or not sp.available():
        return ""
    return sp.BACKGROUNDS[salt % len(sp.BACKGROUNDS)]


def timeline(key: str, style, width: int, height: int, fps: int, duration: float, draw, events: list[Event],
             meta: dict, intensity=None, lanes: int = 8) -> Timeline:
    """Exact tempo: frame f is story time f / fps, no speed ramp. Everything is drawn by
    draw(ctx, t, lang, kk) on top of the background (no object rows: the games place their
    sprites themselves, mirrored, rotated, behind lids...)."""
    n = int(round(duration * fps))
    empty = np.zeros((0, N_EXT), np.float32)
    ts = np.arange(n) / fps
    inten = (np.clip(np.asarray(intensity(ts), np.float32), 0, 1) if intensity is not None
             else np.clip(0.35 + 0.65 * ts / max(1.0, duration), 0, 1).astype(np.float32))
    evs = sorted([e for e in events if 0 <= e.t < duration - 0.05], key=lambda e: e.t)
    evs.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))
    state = {"lang": "pt"}

    def hud(ctx, f, t, light, kk):
        draw(ctx, f / fps, state["lang"], kk)

    tl = Timeline(width, height, fps, duration, [empty] * n, [0] * n, evs, inten,
                  meta={"rule": "attention", "game": key, "mechanic": key, "lanes": lanes, "pop_label": "",
                        "juice": True, "hook_banner": True, "answer_shown": False, "fit_speed": 1.0,
                        "brand_bg": brand_background(style, int(meta.get("salt", 0))), **meta},
                  arena=None, hud=hud)
    tl.meta.pop("salt", None)
    tl.meta["_decor_state"] = state
    return tl


def stage_scale(t: float, ask_t: float) -> float:
    """Size of the stage at time t: full while playing, SHRINK once the question is up."""
    return 1.0 - (1.0 - SHRINK) * ease((t - ask_t) / SHRINK_SECONDS)


def compose(stage, overlay, ask_t: float, width: int, height: int):
    """draw(ctx, t, lang, kk) for at.timeline: the stage (the game itself) scaled about the top
    centre so it makes room for the talk zone at the question, then the overlay (timer, "TEMPO!",
    the question, the presenter, the end text) on top at its real size."""
    def draw(ctx, t, lang, kk):
        s = stage_scale(t, ask_t)
        ctx.save()
        if s < 0.9999:
            ctx.translate(width / 2, GAME_TOP * height)
            ctx.scale(s, s)
            ctx.translate(-width / 2, -GAME_TOP * height)
        stage(ctx, t, lang, kk)
        ctx.restore()
        overlay(ctx, t, lang, kk)
    return draw


def windows(duration: float) -> tuple[float, float]:
    """(ask time, end time): the question ASK_SECONDS before the end text, the end text over the
    last FINALE seconds. The game plays before ask time (a longer video plays longer)."""
    end_t = duration - FINALE
    return end_t - ASK_SECONDS, end_t
