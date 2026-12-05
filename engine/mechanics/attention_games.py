"""Tracking games of the lunch series (engine/mechanics/attention.py):

- panelas, "Onde está o quiabo?": a mini okra jumps into one of 3 identical pots, the lids
  close and the pots shuffle: swaps that get faster, swaps across the middle, all three
  rotating, and fake moves (a pot hops, two pots start to swap and turn back). The pot
  passing in front is lower and bigger, the one behind higher and smaller, so a careful eye
  can always follow it. Then the pots get numbers: "Em qual panela está? Comenta 1, 2 ou 3!".
  The lids never open again.
- intruso, "Ache o diferente": a grid of identical pieces with lettered columns and numbered
  rows; one piece is slightly different (mirrored, turned, a slightly different shade, a
  little smaller). "Achou? Comenta a linha e a coluna!". Never highlighted.
- desfile, "Preste atenção!": mini okras and the Quiabo Mocassim walk past in three lanes;
  count only the ones with a crown / with a heart / with a cap, among look-alikes. Never
  counted on screen.

Difficulty (Dec 4 2026: every comment got every game right): one clear step harder for all
three, plus a gentle ramp by `day`, capped so it never becomes unfair.

meta "answer" keeps the answer for the creator (the video's json and the panel); it is
never drawn and never goes in the caption.
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from .. import sprites as sp
from . import attention as at
from .base import Event

# ================================================================== panelas
SLOTS = (0.22, 0.50, 0.78)          # pot centres (fractions of the width)
POT_Y = 1080 / 1920                 # pot body centre (while playing: the stage shrinks at the question)
POT_W, POT_H = 252 / 1080, 186 / 1080
T_LIDS_UP, T_JUMP, T_IN, T_SINK, T_LIDS_DOWN = 2.85, 3.25, 3.95, 4.2, 4.25
T_SHUFFLE = 5.35                    # first move ("SIGA A PANELA!" before it)
# Dec 4 2026: every comment got it right, so one clear step harder (was 11 s of moves, 0.72 ->
# 0.38 s each, never under 0.34 s, 0.20 -> 0.06 s apart, ~16 moves): ~21 moves that end chained
# back to back, more crossings and rotations, and a little faster every day (capped)
SHUFFLE = 12.0                      # natural seconds of moves
REST = 0.9                          # last move -> the numbers -> the question
D_START, D_END = 0.58, 0.30         # move durations (a swap of neighbours), slow to fast
MIN_MOVE = 0.28                     # never faster than this (a careful eye can follow)
FAR_MIN = 0.40                      # a move across the middle (0.56 of the width) never faster: a glide, not a jump
GAP_START, GAP_END = 0.14, 0.02     # pause between two moves: at the end they chain back to back
SPEED_RAMP, SPEED_MAX = 0.01, 1.12  # 1% faster every day, never more than 12% faster
DEPTH = 104 / 1080                  # how far a pot passes in front / behind
TEXT_PANELAS = {"follow": {"pt": "SIGA A PANELA!", "es": "¡SIGUE LA OLLA!", "en": "FOLLOW THE POT!"}}


def natural_duration_panelas() -> float:
    return round(T_SHUFFLE + SHUFFLE + REST + at.ASK_SECONDS + at.FINALE, 1)


def plan_moves(rng, t0: float, t1: float, day: int = 1) -> list[dict]:
    """The shuffle between t0 and t1: [{"t0", "t1", "type", "slots": {pot: (from, to)}, "front": pot,
    ...}]. Types: swap (adjacent), far (the two ends, across the middle), rotate (all three),
    hop and feint (fake moves: nobody changes place). Later days: a bit faster, a bit more
    crossing (capped: SPEED_MAX, and never under MIN_MOVE / FAR_MIN)."""
    span = t1 - t0
    day = max(1, int(day or 1))
    speed = min(SPEED_MAX, 1.0 + SPEED_RAMP * (day - 1))
    mix = min(1.0, (day - 1) / 20)                       # crossings grow over the first 3 weeks
    p_swap, p_far, p_rotate = 0.42 - 0.06 * mix, 0.64 - 0.03 * mix, 0.86
    moves, kinds = [], []
    t, i = 0.0, 0
    while True:
        u = min(1.0, t / span)
        d = max(MIN_MOVE, (D_START + (D_END - D_START) * u) / speed)
        r = rng.random()
        if i == 0 or r < p_swap:
            kind = "swap"
        elif r < p_far:
            kind = "far"
        elif r < p_rotate:
            kind = "rotate"
        else:
            kind = "hop" if rng.random() < 0.5 else "feint"
        if kind in ("hop", "feint") and kinds and kinds[-1] in ("hop", "feint"):
            kind = "swap"
        if kind in ("far", "rotate"):
            d = max(FAR_MIN, d * 1.3)                    # longer way: a little more time
        gap = GAP_START + (GAP_END - GAP_START) * u
        if t + d > span:
            break
        moves.append({"t0": t, "t1": t + d, "type": kind})
        kinds.append(kind)
        t += d + gap
        i += 1
    used = moves[-1]["t1"] if moves else span
    k = span / used                                      # stretch to end exactly at t1 (k >= 1)
    for m in moves:
        m["t0"], m["t1"] = t0 + m["t0"] * k, t0 + m["t1"] * k
    return moves


def assign_moves(moves: list[dict], rng) -> tuple[list[dict], list[int]]:
    """Which pots each move takes (by slot), and where each pot ends: (moves, final slot of each pot)."""
    slot = [0, 1, 2]                                     # slot of pot p
    for m in moves:
        at_slot = {s: p for p, s in enumerate(slot)}
        kind = m["type"]
        if kind == "swap" or kind == "feint":
            a = int(rng.integers(0, 2))
            pa, pb = at_slot[a], at_slot[a + 1]
            m["pots"] = {pa: (a, a + 1), pb: (a + 1, a)}
            m["front"] = pa if rng.random() < 0.5 else pb
        elif kind == "far":
            pa, pb = at_slot[0], at_slot[2]
            m["pots"] = {pa: (0, 2), pb: (2, 0)}
            m["front"] = pa if rng.random() < 0.5 else pb
        elif kind == "rotate":
            if rng.random() < 0.5:                       # to the right: the right one comes round the front
                m["pots"] = {at_slot[0]: (0, 1), at_slot[1]: (1, 2), at_slot[2]: (2, 0)}
                m["front"] = at_slot[2]
            else:
                m["pots"] = {at_slot[0]: (0, 2), at_slot[1]: (1, 0), at_slot[2]: (2, 1)}
                m["front"] = at_slot[0]
        else:                                            # hop: one pot jumps in place
            p = at_slot[int(rng.integers(0, 3))]
            m["pots"] = {p: (slot[p], slot[p])}
            m["front"] = p
        if kind not in ("feint", "hop"):
            for p, (_, b) in m["pots"].items():
                slot[p] = b
    return moves, slot


def pot_states(t: float, moves: list[dict], w: float, h: float, kk: float) -> list[tuple]:
    """[(x, y, scale, lift)] of pots 0..2 at time t (lift: a hop off the table, px)."""
    slot = [0, 1, 2]
    for m in moves:
        if t < m["t0"]:
            break
        if m["type"] not in ("feint", "hop") and t >= m["t1"]:
            for p, (_, b) in m["pots"].items():
                slot[p] = b
            continue
        if t >= m["t1"]:
            continue
        # t inside this move
        u = (t - m["t0"]) / (m["t1"] - m["t0"])
        out = []
        for p in range(3):
            x, y, s, lift = w * SLOTS[slot[p]], h * POT_Y, 1.0, 0.0
            if p in m["pots"]:
                a, b = m["pots"][p]
                if m["type"] == "hop":
                    lift = 70 * kk * math.sin(math.pi * u)
                else:
                    e = at.ease(u)
                    if m["type"] == "feint":
                        e = 0.32 * math.sin(math.pi * u)  # halfway to the swap... and back
                    x = w * (SLOTS[a] + (SLOTS[b] - SLOTS[a]) * e)
                    far = abs(b - a) == 2
                    bump = math.sin(math.pi * (e / 0.32 * 0.5 if m["type"] == "feint" else e))
                    amp = DEPTH * w * (1.25 if far else 1.0) * bump
                    if p == m["front"]:
                        y, s = y + amp, 1.0 + 0.12 * bump
                    else:
                        y, s = y - amp, 1.0 - 0.12 * bump
            out.append((x, y, s, lift))
        return out
    return [(w * SLOTS[slot[p]], h * POT_Y, 1.0, 0.0) for p in range(3)]


def okra_state(t: float, start_slot: int, w: float, h: float, kk: float):
    """(x, feet y, height, pose) of the mini okra before it hides; None once it is in the pot.
    It never comes out again (the answer is never shown)."""
    hh = 250 * kk
    x0, y0 = w * 0.5, h * POT_Y - 362 * kk
    x1, y1 = w * SLOTS[start_slot], h * POT_Y - POT_H * w * 0.5 + 10 * kk
    if t < T_JUMP:
        return (x0, y0 + 6 * kk * math.sin(t * 6), hh, sp.M_CHEER)
    if t < T_IN:
        u = (t - T_JUMP) / (T_IN - T_JUMP)
        x = x0 + (x1 - x0) * u
        y = y0 + (y1 - y0) * u - 260 * kk * math.sin(math.pi * u)
        return (x, y, hh, sp.M_CHEER)
    if t < T_SINK:
        u = (t - T_IN) / (T_SINK - T_IN)
        return (x1, y1 + u * 1.15 * hh, hh, sp.M_FRONT)
    return None


def lid_height(t: float, kk: float) -> float:
    """How far the lids are lifted (px): open only while the okra goes in, closed for good after."""
    up = at.ease((t - T_LIDS_UP) / 0.3) * (1 - at.ease((t - T_LIDS_DOWN) / 0.22))
    return 150 * kk * up


def draw_pot(ctx, x: float, y: float, s: float, w: float, kk: float, lid: float = 0.0, lift: float = 0.0,
             inside=None) -> None:
    """A steel pot (body centre x, y), `lid` px above its rim (0: closed), `lift` px off the
    table (a hop: its shadow stays down). `inside(ctx)` draws what is in the pot (behind
    the front wall)."""
    W, H = POT_W * w * s, POT_H * w * s
    ctx.save()
    ctx.translate(x, y + H / 2 + 6 * kk)                 # the shadow on the cloth
    ctx.scale(W * 0.56 * (1 - 0.25 * min(1.0, lift / (90 * kk))), W * 0.10)
    ctx.arc(0, 0, 1, 0, at.TAU)
    ctx.restore()
    ctx.set_source_rgba(0, 0, 0, 0.30)
    ctx.fill()
    y -= lift
    top, bot = y - H / 2, y + H / 2
    for side in (-1, 1):                                  # handles
        hx = x + side * (W * 0.5 + W * 0.035)
        at.rounded(ctx, hx - W * 0.06, top + H * 0.14, W * 0.12, H * 0.2, H * 0.08)
        ctx.set_source_rgb(0.20, 0.17, 0.22)
        ctx.fill_preserve()
        ctx.set_source_rgba(*at.INK, 1)
        ctx.set_line_width(4 * kk)
        ctx.stroke()
    if lid > 0.5:                                         # open: the dark inside, and what is in it
        ctx.save()
        ctx.translate(x, top)
        ctx.scale(W * 0.5, H * 0.16)
        ctx.arc(0, 0, 1, 0, at.TAU)
        ctx.restore()
        ctx.set_source_rgb(0.10, 0.09, 0.12)
        ctx.fill()
        if inside is not None:
            ctx.save()
            ctx.rectangle(x - W, top - 400 * kk, 2 * W, 400 * kk + H * 0.02)
            ctx.clip()
            inside(ctx)
            ctx.restore()
    ctx.move_to(x - W * 0.5, top)                          # the body
    ctx.line_to(x + W * 0.5, top)
    ctx.line_to(x + W * 0.45, bot - H * 0.14)
    ctx.curve_to(x + W * 0.44, bot, x + W * 0.38, bot, x + W * 0.30, bot)
    ctx.line_to(x - W * 0.30, bot)
    ctx.curve_to(x - W * 0.38, bot, x - W * 0.44, bot, x - W * 0.45, bot - H * 0.14)
    ctx.close_path()
    g = cairo.LinearGradient(x - W * 0.5, 0, x + W * 0.5, 0)
    g.add_color_stop_rgb(0.0, 0.52, 0.55, 0.60)
    g.add_color_stop_rgb(0.22, 0.92, 0.94, 0.97)
    g.add_color_stop_rgb(0.45, 0.70, 0.73, 0.78)
    g.add_color_stop_rgb(1.0, 0.40, 0.43, 0.48)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgba(*at.INK, 1)
    ctx.set_line_width(6 * kk)
    ctx.stroke()
    at.rounded(ctx, x - W * 0.52, top - H * 0.05, W * 1.04, H * 0.16, H * 0.07)   # the rim
    ctx.set_source_rgb(0.80, 0.82, 0.86)
    ctx.fill_preserve()
    ctx.set_source_rgba(*at.INK, 1)
    ctx.set_line_width(5 * kk)
    ctx.stroke()
    ly = top - H * 0.05 - lid                              # the lid: a dome with a knob
    ctx.move_to(x - W * 0.53, ly)
    ctx.curve_to(x - W * 0.45, ly - H * 0.42, x + W * 0.45, ly - H * 0.42, x + W * 0.53, ly)
    ctx.close_path()
    g = cairo.LinearGradient(x - W * 0.5, 0, x + W * 0.5, 0)
    g.add_color_stop_rgb(0.0, 0.58, 0.61, 0.66)
    g.add_color_stop_rgb(0.3, 0.96, 0.97, 0.99)
    g.add_color_stop_rgb(1.0, 0.46, 0.49, 0.54)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgba(*at.INK, 1)
    ctx.set_line_width(5 * kk)
    ctx.stroke()
    at.rounded(ctx, x - W * 0.08, ly - H * 0.42, W * 0.16, H * 0.14, H * 0.06)
    ctx.set_source_rgb(0.20, 0.17, 0.22)
    ctx.fill_preserve()
    ctx.set_source_rgba(*at.INK, 1)
    ctx.set_line_width(4 * kk)
    ctx.stroke()


def _cloth(ctx, w, h, kk):
    """A checked tablecloth under the pots."""
    x0, x1 = w * 0.06, w * 0.94
    y0, y1 = h * POT_Y - 300 * kk, h * POT_Y + 340 * kk
    ctx.save()
    at.rounded(ctx, x0, y0, x1 - x0, y1 - y0, 34 * kk)
    ctx.clip_preserve()
    ctx.set_source_rgb(0.98, 0.96, 0.92)
    ctx.fill()
    c = 64 * kk
    ctx.set_source_rgba(0.86, 0.20, 0.22, 0.55)
    for i, x in enumerate(np.arange(x0, x1, c)):
        if i % 2 == 0:
            ctx.rectangle(x, y0, c, y1 - y0)
    ctx.fill()
    for j, y in enumerate(np.arange(y0, y1, c)):
        if j % 2 == 0:
            ctx.rectangle(x0, y, x1 - x0, c)
    ctx.fill()
    ctx.restore()
    at.rounded(ctx, x0, y0, x1 - x0, y1 - y0, 34 * kk)
    ctx.set_source_rgba(*at.INK, 0.9)
    ctx.set_line_width(8 * kk)
    ctx.stroke()


def build_panelas(seed_rng, duration: float, day: int = 1):
    rng = np.random.default_rng([int(seed_rng.integers(2**31)), 73])
    start = int(rng.integers(0, 3))
    ask_t, _ = at.windows(duration)
    moves = plan_moves(rng, T_SHUFFLE, ask_t - REST, day)
    moves, final = assign_moves(moves, rng)
    pot = start                                          # the okra's pot keeps its index; it ends in final[pot]
    return start, moves, final[pot] + 1


def simulate_panelas(style, rng, *, width, height, fps, duration, day: int = 1):
    w, h, k = width, height, width / 1080
    start, moves, answer = build_panelas(rng, duration, day)
    ask_t, end_t = at.windows(duration)
    t_last = moves[-1]["t1"] if moves else T_SHUFFLE

    def stage(ctx, t, lang, kk):                      # the pots; the okra only before it hides
        _cloth(ctx, w, h, kk)
        lid = lid_height(t, kk)
        okra = okra_state(t, start, w, h, kk)
        states = pot_states(t, moves, w, h, kk)
        for p in sorted(range(3), key=lambda p: states[p][1]):        # the ones behind first
            x, y, s, lift = states[p]
            inside = None
            if okra is not None and p == start and t >= T_IN:
                ox, oy, oh, pose = okra
                inside = (lambda c, ox=ox, oy=oy, oh=oh, pose=pose:
                          sp.draw(c, sp.MINI, pose, ox, oy, oh, anchor="bottom"))
            draw_pot(ctx, x, y, s, w, kk, lid=lid, lift=lift, inside=inside)
        if okra is not None and t < T_IN:
            ox, oy, oh, pose = okra
            sp.draw(ctx, sp.MINI, pose, ox, oy, oh, anchor="bottom",
                    angle=0.25 * math.sin(math.pi * min(1.0, max(0.0, (t - T_JUMP) / (T_IN - T_JUMP)))))
        follow = at.tr(TEXT_PANELAS["follow"], lang)
        since = t - (T_LIDS_DOWN + 0.25)
        if 0 <= since < T_SHUFFLE - T_LIDS_DOWN - 0.25 + 0.4:
            a = min(1.0, since / 0.12) * (1 - at.ease((since - (T_SHUFFLE - T_LIDS_DOWN - 0.25)) / 0.4))
            at.label(ctx, follow, w / 2, h * POT_Y - 420 * kk, 96 * kk, a, scale=1 + 0.35 * math.exp(-since * 9),
                     fill=at.GOLD)
        for i, sx in enumerate(SLOTS):                   # the numbers, once the pots have stopped
            since = t - (t_last + 0.25 + 0.18 * i)
            if since >= 0:
                y = h * POT_Y + POT_H * w * 0.5 + 125 * kk
                at.rounded(ctx, w * sx - 56 * kk, y - 56 * kk, 112 * kk, 112 * kk, 56 * kk)
                ctx.set_source_rgba(*style.rgb("accent"), min(1.0, since / 0.15))
                ctx.fill_preserve()
                ctx.set_source_rgba(*at.INK, min(1.0, since / 0.15))
                ctx.set_line_width(6 * kk)
                ctx.stroke()
                at.label(ctx, str(i + 1), w * sx, y, 84 * kk, min(1.0, since / 0.15),
                         scale=1 + 0.5 * math.exp(-since * 10))

    def overlay(ctx, t, lang, kk):
        at.talk(ctx, t, ask_t, end_t, at.tr(at.ASK["panelas"], lang), lang, day, style, w, h, kk)

    draw = at.compose(stage, overlay, ask_t, w, h)

    events = [Event(T_LIDS_UP, "lane", 0.5, 0.4, 2, 0.5), Event(T_JUMP, "lane", 0.5, 0.3, 4, 0.5),
              Event(T_IN, "lane", SLOTS[start], 0.4, 6, 0.6)]
    events += [Event(T_LIDS_DOWN + 0.2, "lane", s, 0.5, 0, 0.6) for s in SLOTS]
    for m in moves:                                      # a soft note as each move starts
        events.append(Event(m["t0"], "lane", 0.5, 0.5, {"swap": 3, "far": 5, "rotate": 7}.get(m["type"], 1), 0.35))
    events += [Event(t_last + 0.25 + 0.18 * i, "lane", s, 0.6, 2 + 2 * i, 0.5) for i, s in enumerate(SLOTS)]

    def intensity(ts):
        return np.where(ts < T_SHUFFLE, 0.4, np.where(ts < t_last, 0.45 + 0.5 * (ts - T_SHUFFLE) /
                                                       max(1.0, t_last - T_SHUFFLE), 0.55))

    tl = at.timeline("panelas", style, width, height, fps, duration, draw, events,
                       {"answer": int(answer), "start_pot": start + 1, "moves": len(moves),
                        "fake_moves": sum(m["type"] in ("hop", "feint") for m in moves),
                        "fastest_move": round(min(m["t1"] - m["t0"] for m in moves), 2) if moves else 0.0,
                        "hidden_at": T_SINK, "ask_at": round(ask_t, 2),
                        "cover_at": round(T_JUMP + 0.35, 2), "salt": len(moves)}, intensity)
    tl.meta["_stage"] = stage                          # for the tests: the game without the talk zone
    return tl


# ================================================================== intruso
# Dec 4 2026: every comment got it right, so one clear step harder: 11 s on the clock (was 13),
# a smaller turn (18-26 degrees, 11-15 for the standing figure; was 31-43), the shade always a
# touch lighter (was lighter at 24% or darker at 22%: darker turned orange brown, an easy find,
# and barely showed on green/purple/turquoise), the hero grid one row taller (5x6, was 5x5)
# and a new subtle variant (one piece 12% smaller). The grid itself
# can't grow: 5x7 is the most that keeps cells >= 150 px and clear of TikTok's buttons
SEARCH_INTRUSO = 11.0
LETTERS = "ABCDEFGH"
# variant: (piece, what is different). Pieces: a token pose, or the hero
VARIANTS = ("espelho", "giro", "tom", "heroi", "tamanho")
TOKEN_SETS = {
    "espelho": [*sp.T_MOC, sp.T_GREEN, sp.T_PINK, sp.T_TURQUOISE, sp.T_JILO, sp.T_MAXIXE, sp.T_MOCASSIM],
    "giro": [sp.T_GREEN, sp.T_ORANGE, sp.T_PINK, sp.T_PURPLE, *sp.T_MOC[:3], sp.T_MINI],
    "tom": [sp.T_GREEN, sp.T_PINK, sp.T_PURPLE, sp.T_TURQUOISE, sp.T_ORANGE],
    "tamanho": [sp.T_GREEN, sp.T_ORANGE, sp.T_PINK, sp.T_PURPLE, sp.T_TURQUOISE, *sp.T_MOC[:3], sp.T_MAXIXE],
}
UPRIGHT = {sp.T_MINI: 0.6}          # a standing figure's tilt shows far more than a leaning okra's: a smaller turn
RAMP_DAYS = 30                     # the lunch games' subtlety ramp: day 1 -> day 31, then it stays


def ramp(day: int) -> float:
    """0 on day 1, growing to 1 by day 1 + RAMP_DAYS, then capped (never becomes unfair)."""
    return min(1.0, (max(1, int(day or 1)) - 1) / RAMP_DAYS)


def natural_duration_intruso() -> float:
    return round(at.T_TITLE + SEARCH_INTRUSO + at.ASK_SECONDS + at.FINALE, 1)


def grid_geometry(variant: str, width: int, height: int):
    """(cols, rows, x0, y0, cell_w, cell_h, piece height) of the grid. Whole pixels: every piece
    is drawn at the same sub-pixel offset, so the identical ones are identical to the pixel."""
    k = width / 1080
    cols, rows = (5, 6) if variant == "heroi" else (5, 7)
    top, bottom = round(at.GAME_TOP * height + 66 * k), at.PLAY_BOTTOM * height - 18 * k
    ch = int((bottom - top) / rows)
    cw = int(min(160 * k, ch))
    x0 = round((width - cols * cw) / 2 + 6 * k)            # row numbers on the left, clear of TikTok's buttons
    piece = min(cw, ch) * 0.86 if variant != "heroi" else ch * 0.88
    return cols, rows, x0, top, cw, ch, piece


def build_intruso(seed_rng, day: int = 1):
    """(variant, piece pose, odd col, odd row, odd change) for today. change: the turn (rad) for
    giro, the shade's alpha (+ lighter, - darker) for tom, the size for tamanho. Subtler as the
    days go by (ramp), always a clearly visible patch of pixels (tests/test_attention.py)."""
    rng = np.random.default_rng([int(seed_rng.integers(2**31)), 74])
    u = ramp(day)
    variant = VARIANTS[int(rng.integers(len(VARIANTS)))]
    pose = sp.H_PEACE if variant == "heroi" else int(rng.choice(TOKEN_SETS[variant]))
    cols, rows = (5, 6) if variant == "heroi" else (5, 7)
    col, row = int(rng.integers(0, cols)), int(rng.integers(0, rows))
    turn = float(rng.choice([-1, 1]) * rng.uniform(0.32, 0.45) * (1 - 0.2 * u)) * UPRIGHT.get(pose, 1.0)
    change = {"espelho": 1.0, "heroi": 1.0, "giro": turn,
              "tom": 0.22 - 0.01 * u,                  # always a lighter shade: a darker one turns orange brown
              "tamanho": 0.88 + 0.03 * u}[variant]
    return variant, pose, col, row, float(change)


def draw_piece(ctx, variant: str, pose: int, x: float, y: float, size: float, odd: bool, change: float) -> None:
    if variant == "heroi":
        sp.draw(ctx, sp.HERO, pose, x, y, size, flip=odd)
        return
    angle = change if (odd and variant == "giro") else 0.0
    if odd and variant == "tamanho":                     # the same piece, a little smaller
        size *= change
    sp.draw(ctx, sp.TOKEN, pose, x, y, size, flip=odd and variant == "espelho", angle=angle)
    if odd and variant == "tom":                         # a slightly different shade of the same token
        ctx.arc(x, y, size * 0.47, 0, at.TAU)
        ctx.set_source_rgba(*((1, 1, 1) if change > 0 else (0, 0, 0)), abs(change))
        ctx.fill()


def render_grid(variant, pose, col, row, change, width, height) -> cairo.ImageSurface:
    """The whole grid with its labels, drawn once (the video paints it every frame; the tests
    compare its cells)."""
    k = width / 1080
    cols, rows, x0, y0, cw, ch, piece = grid_geometry(variant, width, height)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(surf)
    at.rounded(ctx, x0 - 14 * k, y0 - 10 * k, cols * cw + 28 * k, rows * ch + 20 * k, 30 * k)
    ctx.set_source_rgba(1, 1, 1, 0.92)
    ctx.fill_preserve()
    ctx.set_source_rgba(*at.INK, 0.95)
    ctx.set_line_width(8 * k)
    ctx.stroke()
    ctx.set_source_rgba(*at.INK, 0.10)                   # faint cell lines
    ctx.set_line_width(2 * k)
    for i in range(1, cols):
        ctx.move_to(x0 + i * cw, y0)
        ctx.line_to(x0 + i * cw, y0 + rows * ch)
    for j in range(1, rows):
        ctx.move_to(x0, y0 + j * ch)
        ctx.line_to(x0 + cols * cw, y0 + j * ch)
    ctx.stroke()
    for i in range(cols):
        at.label(ctx, LETTERS[i], x0 + (i + 0.5) * cw, y0 - 42 * k, 64 * k, fill=at.GOLD)
    for j in range(rows):
        at.label(ctx, str(j + 1), x0 - 46 * k, y0 + (j + 0.5) * ch, 64 * k, fill=at.GOLD)
    for j in range(rows):
        for i in range(cols):
            draw_piece(ctx, variant, pose, x0 + (i + 0.5) * cw, y0 + (j + 0.5) * ch, piece,
                       (i, j) == (col, row), change)
    surf.flush()
    return surf


def cell_box(variant, i, j, width, height) -> tuple[int, int, int, int]:
    cols, rows, x0, y0, cw, ch, _ = grid_geometry(variant, width, height)
    return (int(x0 + i * cw), int(y0 + j * ch), int(x0 + (i + 1) * cw), int(y0 + (j + 1) * ch))


def simulate_intruso(style, rng, *, width, height, fps, duration, day: int = 1):
    variant, pose, col, row, change = build_intruso(rng, day)
    grid = render_grid(variant, pose, col, row, change, width, height)
    ask_t, end_t = at.windows(duration)
    t0 = at.T_TITLE

    def stage(ctx, t, lang, kk):                      # the grid, never marked
        u = at.ease(t / 0.35)
        ctx.save()
        ctx.translate(0, (1 - u) * 40 * kk)
        ctx.set_source_surface(grid, 0, 0)
        ctx.paint_with_alpha(min(1.0, t / 0.25))
        ctx.restore()

    def overlay(ctx, t, lang, kk):
        at.timer_bar(ctx, t, t0, ask_t, width, height, kk)
        at.alert(ctx, at.tr(at.TIME_UP, lang), t - ask_t, width / 2, height * 0.42, kk)
        at.talk(ctx, t, ask_t, end_t, at.tr(at.ASK["intruso"], lang), lang, day, style, width, height, kk)

    draw = at.compose(stage, overlay, ask_t, width, height)

    def intensity(ts):
        return np.where(ts < t0, 0.35, np.where(ts < ask_t, 0.4 + 0.5 * (ts - t0) / (ask_t - t0), 0.55))

    events = [Event(0.05, "lane", 0.5, 0.3, 3, 0.5)] + at.ticks(t0, ask_t, width)
    tl = at.timeline("intruso", style, width, height, fps, duration, draw, events,
                       {"answer": f"{LETTERS[col]}{row + 1}", "variant": variant, "piece": int(pose),
                        "ask_at": round(ask_t, 2), "cover_at": round(t0 + 0.6, 2), "salt": col * 7 + row},
                       intensity)
    tl.meta["_stage"] = stage                          # for the tests: the game without the talk zone
    return tl


# ================================================================== desfile
PARADE = 15.0
T_PARADE = 4.0                      # first walker enters (the task card before it)
LANES = (640 / 1920, 1000 / 1920, 1360 / 1920)    # feet of each lane
# Dec 4 2026: every comment got it right, so one clear step harder (was 3.0/2.7/3.3 s to cross,
# entries 0.7-1.05 s apart, 1.35 s in a lane, 4 on screen, ~15 walkers): faster and denser
# (~18 walkers, ~20 by day 26), look-alike decoys (gold stars over the head next to the crowns; a coin or a
# trophy in the hand where the heart would be), and every day a little faster (capped)
LANE_CROSS = (2.5, 2.25, 2.75)      # seconds to cross, per lane: one speed per lane, nobody catches up
ENTRY_GAP = (0.55, 0.85)            # between two entries (any lanes)
SAME_LANE = 1.1                     # between two entries in the same lane (still > 470 px apart)
MAX_ON = 5                          # never more than this many walkers on screen
PACE_RAMP, PACE_MAX = 0.004, 1.10   # 0.4% faster and denser every day, never more than 10%
TARGET_SHARE = (0.35, 0.6)          # share of the walkers that count
WALK_H = 265 / 1080                 # walker height
STAGE = (64 / 1080, 330 / 1920, 1016 / 1080, 1534 / 1920)   # the card they walk across (while playing)
DESFILE_TARGETS = {
    "coroa": {"pt": "de coroa", "es": "con corona", "en": "with a crown"},
    "coracao": {"pt": "com coração", "es": "con corazón", "en": "with a heart"},
    "bone": {"pt": "de boné", "es": "con gorra", "en": "with a cap"},
}
DESFILE_TASK = {"coroa": {"pt": "CONTE SÓ OS DE COROA!", "es": "¡CUENTA SOLO LOS DE CORONA!",
                          "en": "COUNT ONLY THE CROWNS!"},
                "coracao": {"pt": "CONTE SÓ OS COM CORAÇÃO!", "es": "¡CUENTA SOLO LOS DEL CORAZÓN!",
                            "en": "COUNT ONLY THE HEARTS!"},
                "bone": {"pt": "CONTE SÓ OS DE BONÉ!", "es": "¡CUENTA SOLO LOS DE GORRA!",
                         "en": "COUNT ONLY THE CAPS!"}}


def natural_duration_desfile() -> float:
    return round(T_PARADE + PARADE + at.ASK_SECONDS + at.FINALE, 1)


# decoys' items per target: the look-alikes come twice (gold on the head next to the crowns, something
# held at the heart's place next to the hearts), always distinguishable at a glance that looks
DECOY_ITEMS = {"coroa": ["stars", "stars", "heart", "coin", None],
               "coracao": ["coin", "coin", "trophy", "crown", None],
               "bone": ["crown", "stars", "heart", "coin", None]}


def build_desfile(seed_rng, duration: float, width: int, day: int = 1):
    """(target, walkers): walkers = [{"t0", "t1", "lane", "dir", "who", "item", "target"}]. who:
    "mini" or "hero" (the Quiabo Mocassim wears the cap); item: "crown", "heart", "coin",
    "trophy", "stars" (dizzy stars over the head) or None.
    Fair: one speed per lane (nobody overtakes or covers anybody), entries at least ENTRY_GAP
    apart, at most MAX_ON on screen, and everybody is fully across before the question."""
    rng = np.random.default_rng([int(seed_rng.integers(2**31)), 75])
    target = ("coroa", "coracao", "bone")[int(rng.integers(3))]
    pace = min(PACE_MAX, 1.0 + PACE_RAMP * (max(1, int(day or 1)) - 1))
    cross = [c / pace for c in LANE_CROSS]
    ask_t, _ = at.windows(duration)
    t_end = ask_t - 0.5
    walkers, last_in_lane, t = [], [-9.0] * 3, T_PARADE
    while t < t_end:
        lanes = [ln for ln in range(3) if t - last_in_lane[ln] >= SAME_LANE / pace and t + cross[ln] <= t_end]
        if not lanes or sum(1 for wk in walkers if wk["t0"] <= t < wk["t1"]) >= MAX_ON:
            t += 0.1
            continue
        lane = int(rng.choice(lanes))
        walkers.append({"t0": round(t, 3), "t1": round(t + cross[lane], 3), "lane": lane,
                        "dir": -1 if lane == 1 else 1})
        last_in_lane[lane] = t
        t += float(rng.uniform(*ENTRY_GAP)) / pace
    n_target = int(round(len(walkers) * float(rng.uniform(*TARGET_SHARE))))
    kinds = np.array([True] * n_target + [False] * (len(walkers) - n_target))
    rng.shuffle(kinds)
    want = {"coroa": "crown", "coracao": "heart"}.get(target)
    for wk, is_target in zip(walkers, kinds):
        if target == "bone":
            who, item = ("hero", None) if is_target else ("mini", rng.choice(DECOY_ITEMS["bone"]))
        elif is_target:
            who, item = "mini", want
        else:
            who = "hero" if rng.random() < 0.2 else "mini"
            item = None if who == "hero" else rng.choice(DECOY_ITEMS[target])
        wk.update(who=who, item=None if item is None else str(item), target=bool(is_target))
    return target, walkers


def walker_pos(wk: dict, t: float, width: int, height: int):
    """(x, feet y) of a walker at time t, or None when off the stage."""
    if not wk["t0"] <= t <= wk["t1"]:
        return None
    k = width / 1080
    u = (t - wk["t0"]) / (wk["t1"] - wk["t0"])
    xa, xb = STAGE[0] * width - 120 * k, STAGE[2] * width + 120 * k
    x = xa + (xb - xa) * u if wk["dir"] > 0 else xb + (xa - xb) * u
    return x, height * LANES[wk["lane"]] - abs(math.sin(t * 9 + wk["t0"])) * 10 * k


def draw_walker(ctx, wk: dict, x: float, y: float, kk: float, t: float) -> None:
    hh = WALK_H * 1080 * kk
    ctx.save()                                           # a shadow on the path
    ctx.translate(x, y + 4 * kk)
    ctx.scale(hh * 0.22, hh * 0.05)
    ctx.arc(0, 0, 1, 0, at.TAU)
    ctx.restore()
    ctx.set_source_rgba(0, 0, 0, 0.22)
    ctx.fill()
    if wk["who"] == "hero":
        sp.draw(ctx, sp.HERO, sp.H_RUN, x, y, hh * 1.08, anchor="bottom", flip=wk["dir"] < 0)
    else:
        sp.draw(ctx, sp.MINI, sp.M_FRONT, x, y, hh * 0.86, anchor="bottom", t=t, phase=wk["t0"])
    item = wk["item"]
    if item == "crown":
        sp.draw(ctx, sp.PROP, sp.P_CROWN, x, y - hh * 0.86 - 2 * kk, hh * 0.30)
    elif item == "stars":                                # gold over the head, but no crown
        sp.draw(ctx, sp.PROP, sp.P_DIZZY, x, y - hh * 0.86 - 6 * kk, hh * 0.21,
                angle=0.12 * math.sin(t * 5 + wk["t0"]))
    elif item in ("heart", "coin", "trophy"):
        side = 1 if wk["dir"] > 0 else -1
        pose = {"heart": sp.P_HEART, "coin": sp.P_COIN, "trophy": sp.P_TROPHY}[item]
        sp.draw(ctx, sp.PROP, pose, x + side * hh * 0.30, y - hh * 0.40, hh * 0.30)


def draw_stage(ctx, width: int, height: int, kk: float) -> None:
    """A park: sky, grass, three paths, a few bushes and flowers (always the same)."""
    x0, y0, x1, y1 = STAGE[0] * width, STAGE[1] * height, STAGE[2] * width, STAGE[3] * height
    at.rounded(ctx, x0, y0, x1 - x0, y1 - y0, 30 * kk)
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgb(0.0, 0.55, 0.80, 0.98)
    g.add_color_stop_rgb(0.16, 0.80, 0.92, 1.0)
    g.add_color_stop_rgb(0.16, 0.56, 0.80, 0.38)
    g.add_color_stop_rgb(1.0, 0.42, 0.68, 0.30)
    ctx.set_source(g)
    ctx.fill()
    for ly in LANES:
        y = height * ly
        ctx.rectangle(x0, y - 34 * kk, x1 - x0, 50 * kk)
        ctx.set_source_rgb(0.92, 0.82, 0.62)
        ctx.fill()
        ctx.rectangle(x0, y + 12 * kk, x1 - x0, 4 * kk)
        ctx.set_source_rgba(0, 0, 0, 0.12)
        ctx.fill()
    for i, (fx, fy) in enumerate(((0.12, 0.20), (0.86, 0.22), (0.30, 0.52), (0.70, 0.50), (0.18, 0.84),
                                  (0.80, 0.83))):
        cx, cy = x0 + (x1 - x0) * fx, y0 + (y1 - y0) * fy      # little flowers between the paths
        for j in range(5):
            a = j * at.TAU / 5
            ctx.arc(cx + math.cos(a) * 9 * kk, cy + math.sin(a) * 9 * kk, 7 * kk, 0, at.TAU)
            ctx.set_source_rgb(*((1.0, 0.85, 0.30) if i % 2 else (1.0, 0.55, 0.70)))
            ctx.fill()
        ctx.arc(cx, cy, 6 * kk, 0, at.TAU)
        ctx.set_source_rgb(1, 1, 1)
        ctx.fill()


def simulate_desfile(style, rng, *, width, height, fps, duration, day: int = 1):
    target, walkers = build_desfile(rng, duration, width, day)
    ask_t, end_t = at.windows(duration)
    x0, y0, x1, y1 = STAGE[0] * width, STAGE[1] * height, STAGE[2] * width, STAGE[3] * height

    def stage(ctx, t, lang, kk):                      # the park and the walkers; nothing is counted
        a = min(1.0, t / 0.25)
        ctx.push_group()
        draw_stage(ctx, width, height, kk)
        ctx.save()
        at.rounded(ctx, x0, y0, x1 - x0, y1 - y0, 30 * kk)
        ctx.clip()
        for wk in sorted(walkers, key=lambda w_: w_["lane"]):
            pos = walker_pos(wk, t, width, height)
            if pos:
                draw_walker(ctx, wk, pos[0], pos[1], kk, t)
        ctx.restore()
        at.rounded(ctx, x0, y0, x1 - x0, y1 - y0, 30 * kk)
        ctx.set_source_rgba(*at.INK, 0.95)
        ctx.set_line_width(9 * kk)
        ctx.stroke()
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)
        task = at.tr(DESFILE_TASK[target], lang)
        since = t - at.T_TITLE
        if 0 <= since and t < T_PARADE + 0.6:
            al = min(1.0, since / 0.15) * (1 - at.ease((t - T_PARADE) / 0.6))
            at.label(ctx, task, width / 2, height * (LANES[0] + LANES[1]) / 2 - 70 * kk, 88 * kk, al,
                     scale=1 + 0.3 * math.exp(-since * 8), fill=at.GOLD)

    def overlay(ctx, t, lang, kk):
        at.talk(ctx, t, ask_t, end_t, at.tr(at.ASK["desfile"], lang, what=at.tr(DESFILE_TARGETS[target], lang)),
                lang, day, style, width, height, kk)

    draw = at.compose(stage, overlay, ask_t, width, height)

    # a step sound as each one enters: the same for everybody (nobody counts by ear)
    events = [Event(wk["t0"] + 0.3, "lane", 0.1 if wk["dir"] > 0 else 0.9, 0.5, wk["lane"] * 2, 0.35)
              for wk in walkers]
    events += [Event(ask_t, "lane", 0.5, 0.5, p, 0.7) for p in (2, 4, 7)]
    last = max((wk["t1"] for wk in walkers), default=T_PARADE)

    def intensity(ts):
        return np.where(ts < T_PARADE, 0.4, np.where(ts < last, 0.5 + 0.4 * (ts - T_PARADE) / max(1.0, last - T_PARADE),
                                                      0.55))

    tl = at.timeline("desfile", style, width, height, fps, duration, draw, events,
                       {"answer": int(sum(wk["target"] for wk in walkers)), "target": target,
                        "walkers": len(walkers), "ask_at": round(ask_t, 2),
                        "cover_at": round(T_PARADE + 2.2, 2), "salt": len(walkers)}, intensity)
    tl.meta["_stage"] = stage                          # for the tests: the game without the talk zone
    return tl
