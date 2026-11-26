"""Arcade: five "what happens next?" formats, after the mobile-game ads people watch to
the end without ever installing the game (Nov 2026). Our okra slices, palettes and
sounds, with game stakes: numbers that tick down, upgrades, a boss, a final count.

- horde:  a squad of okra slices shoots the hordes coming down; gates add or take
          guns; a boss with a huge number arrives at the end: does it fall in time?
- crowd:  a crowd runs through + / x / - / ÷ gates and past saws; at the end it
          clashes with an enemy army, one for one: who has slices left?
- pixels: shooters with ammo counters circle a pixel-art okra and shoot the exposed
          pixels of their own color: is there ammo for the very last pixel?
- merge:  numbered slices drop into a jar; equal numbers merge and double:
          does it reach the goal before the jar overflows?
- bricks: a stream of slices bounces into numbered blocks that step down every
          round: does it survive to the goal round before a block reaches the line?

Every story is simulated at a fixed step until its outcome, then played back fitted
to the video: the outcome lands a few seconds before the end, then the result banner.
Drama rules (Nov 2026): the outcome is a coin flip (WIN_P), the finish is close either
way, and the way there has setbacks (wrong doors, wrong moves, traps) before the comeback.
Numbers are on screen here on purpose: counting down is the tension.
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from .. import gametext, sprites as sp
from ..styles import Style
from .base import ALPHA, COLOR, EXPR, FLASH, KIND, N_EXT, R, X, Y, Event, Timeline, safe_arena
from .battles import pick_teams

TAU = 2 * math.pi
STEP = 1 / 60                 # simulation step (seconds of story)
HOLD = 4.2                    # rule seconds from the outcome to the end (banner + comment card)
EXTRA = int(HOLD * 2.4 / STEP)   # steps simulated after the outcome (covers the fastest fit)
MIN_SPEED, MAX_SPEED = 0.6, 2.0  # how much the fitted playback may stretch the story
WIN_P = 0.5                   # victory or heartbreak: a coin flip, so nobody can call the ending
GOOD = (0.25, 0.80, 0.42)
BAD = (0.93, 0.28, 0.30)
INK = (0.13, 0.06, 0.17)          # outline of every game label
WHITE = (1.0, 1.0, 1.0)
GOLD = (1.0, 0.86, 0.22)

TEXT = {
    "win": {"pt": "VENCEU!", "en": "VICTORY!", "es": "¡GANÓ!", "ko": "승리!"},
    "close": {"pt": "QUASE!", "en": "SO CLOSE!", "es": "¡CASI!", "ko": "아깝다!"},
    "lost": {"pt": "PERDEU!", "en": "DEFEAT!", "es": "¡PERDIÓ!", "ko": "패배!"},
    "boss": {"pt": "CHEFÃO!", "en": "BOSS!", "es": "¡JEFE!", "ko": "보스!"},
    "kept": {"pt": "SOBRARAM {n}!", "en": "{n} LEFT!", "es": "¡QUEDARON {n}!", "ko": "{n}개 생존!"},
    "clear": {"pt": "LIMPOU TUDO!", "en": "ALL CLEAR!", "es": "¡TODO LIMPIO!", "ko": "클리어!"},
    "left": {"pt": "FALTOU {n}!", "en": "{n} LEFT!", "es": "¡FALTÓ {n}!", "ko": "{n}개 남음!"},
    "overflow": {"pt": "TRANSBORDOU!", "en": "OVERFLOW!", "es": "¡SE DESBORDÓ!", "ko": "넘쳤다!"},
    "goal": {"pt": "META {n}", "en": "GOAL {n}", "es": "META {n}", "ko": "목표 {n}"},
    "round": {"pt": "RODADA {n}", "en": "ROUND {n}", "es": "RONDA {n}", "ko": "{n} 라운드"},
    "out": {"pt": "FIM NA RODADA {n}!", "en": "OUT ON ROUND {n}!", "es": "¡FIN EN LA RONDA {n}!",
            "ko": "{n} 라운드 종료!"},
    # setbacks: the frustration before the comeback (or the heartbreak)
    "ambush": {"pt": "EMBOSCADA!", "en": "AMBUSH!", "es": "¡EMBOSCADA!", "ko": "기습!"},
    "trip": {"pt": "TROPEÇOU!", "en": "TRIPPED!", "es": "¡TROPEZÓ!", "ko": "넘어졌다!"},
    "trap": {"pt": "ARMADILHA!", "en": "TRAP!", "es": "¡TRAMPA!", "ko": "함정!"},
    "lucky": {"pt": "SORTE!", "en": "LUCKY!", "es": "¡SUERTE!", "ko": "행운!"},
    "wrong": {"pt": "PORTA ERRADA!", "en": "WRONG DOOR!", "es": "¡PUERTA EQUIVOCADA!", "ko": "잘못된 문!"},
    "oops": {"pt": "OPS!", "en": "OOPS!", "es": "¡UPS!", "ko": "앗!"},
    "round_of": {"pt": "RODADA {n}/{m}", "en": "ROUND {n}/{m}", "es": "RONDA {n}/{m}", "ko": "{n}/{m} 라운드"},
    "survived": {"pt": "SOBREVIVEU!", "en": "SURVIVED!", "es": "¡SOBREVIVIÓ!", "ko": "생존!"},
    "one_short": {"pt": "FALTOU 1 RODADA!", "en": "ONE ROUND SHORT!", "es": "¡FALTÓ 1 RONDA!", "ko": "1라운드 부족!"},
}


def _tx(key: str, lang: str, **kw) -> str:
    return TEXT[key].get(lang, TEXT[key]["en"]).format(**kw)


# ------------------------------------------------------------------ shared
class Run:
    """A story simulated at a fixed step: per-step states, sound events, outcome step."""

    def __init__(self):
        self.states: list = []
        self.events: list = []
        self.end: int | None = None
        self.win = False
        self.info: dict = {}

    def ev(self, step, kind, x, y, pitch=0.5, strength=1.0):
        self.events.append((step, kind, min(1.0, max(0.0, float(x))), min(1.0, max(0.0, float(y))),
                            pitch, strength))


def _pack(parts, ox, oy) -> np.ndarray:
    """parts: (xs, ys, radii, colors, alphas, flashes[, kind[, expr]]), scalars broadcast.
    kind/expr pick the sprite (engine/sprites.py); expr -1 = automatic face."""
    out = []
    for part in parts:
        xs, ys, rs, cs, al, fl = part[:6]
        kind = part[6] if len(part) > 6 else sp.SLICE
        expr = part[7] if len(part) > 7 else -1
        xs = np.atleast_1d(np.asarray(xs, np.float32))
        m = len(xs)
        if m == 0:
            continue
        a = np.zeros((m, N_EXT), np.float32)
        a[:, X] = xs + ox
        a[:, Y] = np.broadcast_to(np.asarray(ys, np.float32), (m,)) + oy
        a[:, R] = np.broadcast_to(np.asarray(rs, np.float32), (m,))
        a[:, COLOR] = np.broadcast_to(np.asarray(cs, np.float32), (m,))
        a[:, ALPHA] = np.clip(np.broadcast_to(np.asarray(al, np.float32), (m,)), 0, 1)
        a[:, FLASH] = np.broadcast_to(np.asarray(fl, np.float32), (m,))
        a[:, KIND] = np.broadcast_to(np.asarray(kind, np.float32), (m,))
        a[:, EXPR] = np.broadcast_to(np.asarray(expr, np.float32), (m,))
        out.append(a)
    return np.concatenate(out) if out else np.zeros((0, N_EXT), np.float32)


def _label(ctx, text, x, y, size, style=None, alpha=1.0, scale=1.0, fill=WHITE, angle=0.0):
    """Mobile-game number/label centred on (x, y): white, thick dark outline, shadow."""
    if alpha > 0.01 and size > 4:
        gametext.draw(ctx, str(text), x, y, size, fill, INK, min(1.0, alpha), scale=scale, angle=angle)


class Bouncer:
    """Numbers that pop when they change: scale(key, value, t) -> 1.0 .. 1.35."""

    def __init__(self):
        self.seen: dict = {}

    def __call__(self, key, value, t) -> float:
        v0, t0 = self.seen.get(key, (value, -10.0))
        if value != v0:
            t0 = t
        self.seen[key] = (value, t0)
        dt = t - t0
        return 1.0 + (0.35 * math.exp(-dt * 9) if dt >= 0 else 0.0)


def _banner(ctx, style, text, width, y, kk, since):
    """Result banner: lands with a springy bounce, gold game font."""
    if since < 0:
        return
    u = min(1.0, since / 0.3)
    size = gametext.fit(ctx, text, 120 * kk, 0.88 * width)
    pop = 1 + 0.35 * math.exp(-since * 9) * math.cos(since * 22)
    gametext.draw(ctx, text, width / 2, y, size, GOLD, INK, u, scale=pop, outline_w=0.2, angle=-0.04)


def _alert(ctx, style, text, since, x, y, max_w, kk, good=False):
    """A setback (or a lucky break) spelled out: pops in big, holds a second, fades."""
    if not 0 <= since < 1.3:
        return
    a = min(1.0, since / 0.12) * max(0.0, min(1.0, (1.3 - since) / 0.3))
    size = gametext.fit(ctx, text, 92 * kk, max_w)
    _label(ctx, text, x, y, size, style, a, scale=1 + 0.4 * math.exp(-since * 9), fill=GOLD if good else BAD,
           angle=-0.05)


def _rounded(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def _shade(c, k):
    return tuple(max(0.0, min(1.0, v * k)) for v in c)


def _lift(c, k):
    return tuple(v + (1 - v) * k for v in c)


def _panel(ctx, x, y, w, h, r, color, alpha=1.0, kk=1.0, gloss=True, depth=8.0):
    """Mobile-game button/block: drop shadow, darker base for depth, top-lit body, dark rim,
    glossy highlight."""
    if alpha <= 0.01:
        return
    d = depth * kk
    _rounded(ctx, x + 3 * kk, y + d + 4 * kk, w, h, r)               # soft shadow
    ctx.set_source_rgba(0, 0, 0, 0.30 * alpha)
    ctx.fill()
    _rounded(ctx, x, y + d, w, h, r)                                 # side (depth)
    ctx.set_source_rgba(*_shade(color, 0.55), alpha)
    ctx.fill()
    _rounded(ctx, x, y, w, h, r)                                     # face
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgba(0, *_lift(color, 0.25), alpha)
    g.add_color_stop_rgba(1, *_shade(color, 0.85), alpha)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgba(*INK, 0.85 * alpha)
    ctx.set_line_width(4 * kk)
    ctx.stroke()
    if gloss:
        _rounded(ctx, x + r * 0.5, y + h * 0.1, w - r, h * 0.28, h * 0.14)
        ctx.set_source_rgba(1, 1, 1, 0.28 * alpha)
        ctx.fill()


def _glass(ctx, path_fn, kk, alpha=1.0, tint=(1, 1, 1)):
    """Glass container outline (jar, cup, tube): faint fill, dark rim, white rim light, shine."""
    path_fn()
    ctx.set_source_rgba(*tint, 0.07 * alpha)
    ctx.fill_preserve()
    ctx.set_source_rgba(*INK, 0.8 * alpha)
    ctx.set_line_width(9 * kk)
    ctx.stroke_preserve()
    ctx.set_source_rgba(1, 1, 1, 0.55 * alpha)
    ctx.set_line_width(3.5 * kk)
    ctx.stroke()


def _presenter(ctx, t, over_t, mode, ox, oy, aw, ah, kk, think_from=None):
    """The Quiabo Mocassim reacts to the result in the corner: jumps in at the outcome.
    mode: "win" | "lose" | "show" (neutral result, he points at it)."""
    pose = None
    if think_from is not None and think_from <= t < over_t:
        pose, since = sp.H_THINK, t - think_from
    elif t >= over_t:
        pose = {"win": sp.H_VICTORY, "lose": sp.H_SAD, "show": sp.H_POINT}[mode]
        since = t - over_t
    if pose is None:
        return
    u = min(1.0, since / 0.35)
    hop = (1 - u) * 260 * kk + abs(math.sin(since * 7)) * (14 * kk if mode == "win" else 0)
    h = 330 * kk
    sp.draw(ctx, sp.HERO, pose, ox + aw * 0.13, oy + ah * 0.74 + hop, h * (0.85 + 0.15 * u),
            anchor="bottom", angle=0.06 * math.sin(since * 5) if mode == "win" else 0.0)


def _brand_background(style, salt: int):
    """Arcade formats on dark styles play over one of the logo-style backgrounds."""
    if style.look != "dark" or not sp.available():
        return None
    return sp.BACKGROUNDS[salt % len(sp.BACKGROUNDS)]


def _timeline(mech, style, width, height, fps, duration, run, rows_of, decor, hud, meta, lanes):
    """Fit the story so its outcome lands HOLD seconds before the end."""
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    end_t = duration - HOLD
    speed = run.end * STEP / end_t
    n = int(round(duration * fps))
    last = len(run.states) - 1
    sel = [min(last, int(round(f / fps * speed / STEP))) for f in range(n)]
    frames = [rows_of(run.states[s]) for s in sel]
    events = [Event(st * STEP / speed, kind, x, y, p, s) for st, kind, x, y, p, s in run.events
              if st * STEP / speed < duration - 0.05]
    events.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))
    events.sort(key=lambda e: e.t)
    # rises from the first frame: the warm-up skip never cuts the setup of the story
    intensity = np.clip(0.35 + 0.65 * np.arange(n) / fps / end_t, 0, 1).astype(np.float32)
    state = {"lang": "pt"}

    def dec(ctx, f, t, light, kk):
        decor(ctx, run.states[sel[min(f, n - 1)]], state["lang"], light, kk)

    def hd(ctx, f, t, light, kk):
        hud(ctx, run.states[sel[min(f, n - 1)]], state["lang"], light, kk)

    tl = Timeline(width, height, fps, duration, frames, [0] * n, events, intensity,
                  meta={**meta, "mechanic": mech, "lanes": lanes, "pop_label": "", "win": bool(run.win),
                        "fit_speed": round(speed, 2), "juice": True,
                        "brand_bg": _brand_background(style, run.end + len(run.events)) or ""},
                  arena=(ax0, ay0, ax1, ay1), decor=dec, hud=hd)
    tl.meta["_decor_state"] = state
    return tl


def _spread(rng, lo, hi, m, gap=2):
    """Up to m indices in [lo, hi), at least `gap` apart: where the setbacks go."""
    idx = list(range(lo, hi))
    if not idx or m <= 0:
        return []
    pick = idx[:1]
    for _ in range(60):
        pick = sorted(int(x) for x in rng.choice(idx, size=min(m, len(idx)), replace=False))
        if all(b - a >= gap for a, b in zip(pick, pick[1:])):
            return pick
    return pick[:1]


def _geometry(width, height):
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    return k, ax0, ay0, ax1 - ax0, ay1 - ay0


# gates (horde, crowd) ----------------------------------------------------
def _apply(op, n):
    kind, a = op
    return {"+": n + a, "x": n * a, "-": n - a, "/": n // a}[kind]


def _oplabel(op):
    kind, a = op
    return {"+": f"+{a}", "x": f"x{a}", "-": f"-{a}", "/": f"÷{a}"}[kind]


def _ops_pair(rng, n, cap, scale=1.0, force_bad=False):
    """One gate pair: usually one good and one bad, sometimes two goods of different size.
    Additions are mostly absolute (scale) so growth stays readable instead of exploding.
    force_bad: always one bad gate (a planned wrong door needs one to walk into)."""
    def good():
        if n * 2 <= cap * 0.35 and rng.random() < 0.3:
            return ("x", 3 if n * 3 <= cap * 0.2 and rng.random() < 0.3 else 2)
        return ("+", max(1, int(round(rng.uniform(4, 16) * scale + n * rng.uniform(0.08, 0.3)))))

    def bad():
        if n >= 8 and rng.random() < 0.3:
            return ("/", 2)
        return ("-", max(1, int(round(rng.uniform(3, 10) * scale + n * rng.uniform(0.08, 0.25)))))

    a = good()
    b = bad() if force_bad or rng.random() < 0.72 else good()
    if b == a:
        b = ("+", a[1] + 1) if a[0] == "+" else ("+", max(1, n // 2))
    return [a, b] if rng.random() < 0.5 else [b, a]


def _choose(rng, ops, n, wrong=False):
    """The door the runners head for: the best one, except on the planned wrong doors
    (the frustration the comeback needs) and a rare unplanned slip."""
    vals = [_apply(o, n) for o in ops]
    best = int(np.argmax(vals))
    return 1 - best if wrong or rng.random() < 0.06 else best


def _draw_gates(ctx, gates, ox, oy, aw, pass_y, style, kk):
    for (y, ops, pick, done) in gates:
        fade = 1.0 if y < pass_y else max(0.0, 1 - (y - pass_y) / (70 * kk))
        if fade <= 0 or y < -150 * kk:
            continue
        for side, op in enumerate(ops):
            col = GOOD if op[0] in "+x" else BAD
            x0 = ox + side * aw / 2 + 12 * kk
            w, h = aw / 2 - 24 * kk, 96 * kk
            _panel(ctx, x0, oy + y - h / 2, w, h, 24 * kk, col, 0.92 * fade, kk)
            _label(ctx, _oplabel(op), x0 + w / 2, oy + y, 68 * kk, style, fade)


def _popups(ctx, pops, t, ox, oy, style, kk):
    for (pt, px, py, text, good) in pops:
        age = t - pt
        if 0 <= age < 0.9:
            _label(ctx, text, ox + px, oy + py - 90 * kk * age, 76 * kk, style, 1 - age / 0.9,
                   scale=1 + 0.4 * math.exp(-age * 10), fill=GOOD if good else BAD)


# -------------------------------------------------------------------- horde
SQUAD = [(0, 0), (-46, 22), (46, 22), (-92, 36), (92, 36), (-23, 64), (23, 64), (-69, 72), (69, 72)]
H_RATE, H_WAVE, H_BOSS = 7.0, 1.5, 9.0     # volleys/s, seconds between rows, boss approach time


def _play_horde(seed, k, aw, ah, waves, boss_hp):
    rng = np.random.default_rng(seed)
    run = Run()
    ys = ah - 160 * k                       # squad line (its count goes under it)
    t_boss = waves * H_WAVE + 3.5
    rb = 130 * k
    by0, by1 = -rb, ys - 90 * k - rb
    run.info.update(t_boss=t_boss, rb=rb, ys=ys)
    sx, guns = aw / 2, 1
    E = np.zeros((0, 7))                    # x, y, hp, maxhp, r, popt (inf = alive), hit time
    B = np.zeros((0, 3))                    # bullets: x, y, damage
    P = np.zeros((0, 5))                    # boss burst: x, y, vx, vy, born
    gates, pops, alerts = [], [], []
    boss = None
    nxt_wave, wave_i, nxt_gate, nxt_fire = 0.2, 0, 1.6, 0.0
    n_gates = int((t_boss - 4.5 - 1.6) / 3.9) + 1
    wrong = set(_spread(rng, 1, n_gates, 2))          # planned wrong doors: the frustration
    gi = 0
    note_t = pop_t = leak_t = -10.0
    dead_t = math.inf
    step = 0
    while True:
        t = step * STEP
        live = run.end is None
        if live and wave_i < waves and t >= nxt_wave:
            m = int(rng.integers(3, 6))
            grow = 0.45 + 0.4 * wave_i / max(1, waves)      # rows get tougher, but the squad keeps up
            hp = np.maximum(1, np.round(H_RATE * guns * H_WAVE * grow * rng.uniform(0.6, 1.3, m) / m))
            r = np.clip(34 * k + 9 * k * np.log10(hp + 1), 34 * k, 56 * k)   # big enough to read the number
            x = (np.arange(m) + 0.5) / m * aw + rng.normal(0, 12 * k, m)
            E = np.vstack([E, np.column_stack([x, -r, hp, hp, r, np.full(m, np.inf), np.full(m, -10.0)])])
            wave_i += 1
            nxt_wave += H_WAVE
        if live and t >= nxt_gate and t < t_boss - 4.5:
            gates.append({"y": -60 * k, "ops": _ops_pair(rng, guns, 30, 0.2, gi in wrong), "pick": None,
                          "done": False, "wrong": gi in wrong})
            gi += 1
            nxt_gate += float(rng.uniform(3.4, 4.4))
        if live and boss is None and t >= t_boss:
            boss = {"y": by0, "dmg": 0.0, "popt": math.inf, "hitt": -10.0}
            run.ev(step, "implode", 0.5, 0.0, 0.5, 1.0)
        alive = np.isinf(E[:, 5])
        # steering: the gate ahead, else the lowest enemy, else the boss
        target = aw / 2
        ahead = [g for g in gates if not g["done"] and g["y"] > ys - 760 * k]
        low = alive & (E[:, 1] > 0)
        if ahead:
            g = ahead[0]
            if g["pick"] is None:
                g["pick"] = _choose(rng, g["ops"], guns, g["wrong"])
            target = aw * (0.25 + 0.5 * g["pick"])
        elif low.any() and (boss is None or E[low, 1].max() > ys - 330 * k):
            target = float(E[np.argmax(np.where(low, E[:, 1], -1e9)), 0])
        if live:
            sx += float(np.clip(target - sx, -1000 * k * STEP, 1000 * k * STEP))
            if t >= nxt_fire:
                s = min(guns, 5)
                off = (np.arange(s) - (s - 1) / 2) * 20 * k
                B = np.vstack([B, np.column_stack([sx + off, np.full(s, ys - 40 * k),
                                                   np.full(s, math.ceil(guns / s))])])
                nxt_fire += 1 / H_RATE
        B[:, 1] -= 1800 * k * STEP
        B = B[B[:, 1] > -40 * k]
        E[alive, 1] += 95 * k * STEP
        if live and boss is not None:
            boss["y"] = by0 + (by1 - by0) * min(1.0, (t - t_boss) / H_BOSS)
        if len(B) and live:
            used = np.zeros(len(B), bool)
            idx = np.nonzero(alive)[0]
            if len(idx):
                d2 = (B[:, None, 0] - E[None, idx, 0]) ** 2 + (B[:, None, 1] - E[None, idx, 1]) ** 2
                close = d2 < (E[None, idx, 4] + 6 * k) ** 2
                hb = close.any(1)
                if hb.any():
                    tgt = idx[np.argmax(close[hb], 1)]
                    np.subtract.at(E[:, 2], tgt, B[hb, 2])
                    E[tgt, 6] = t
                    used |= hb
                    if t - note_t > 0.09:
                        j = tgt[0]
                        run.ev(step, "lane", E[j, 0] / aw, E[j, 1] / ah,
                               int(5 * (1 - max(0.0, E[j, 2]) / E[j, 3])), 0.4)
                        note_t = t
                    for j in np.unique(tgt):
                        if E[j, 2] <= 0:
                            E[j, 5] = t
                            if t - pop_t > 0.07:
                                run.ev(step, "pop", E[j, 0] / aw, E[j, 1] / ah, 0.6, 0.7)
                                pop_t = t
            if boss is not None and math.isinf(boss["popt"]):
                hb = ((B[:, 0] - aw / 2) ** 2 + (B[:, 1] - boss["y"]) ** 2 < (rb + 6 * k) ** 2) & ~used
                if hb.any():
                    boss["dmg"] += float(B[hb, 2].sum())
                    boss["hitt"] = t
                    used |= hb
                    if t - note_t > 0.08:
                        run.ev(step, "lane", 0.5, boss["y"] / ah, int(5 * min(1.0, boss["dmg"] / boss_hp)), 0.5)
                        note_t = t
                    if boss["dmg"] >= boss_hp:          # the boss falls
                        boss["popt"] = t
                        run.end, run.win = step, True
                        a = rng.uniform(0, TAU, 30)
                        v = rng.uniform(300, 950, 30) * k
                        P = np.column_stack([aw / 2 + np.cos(a) * rb * 0.5, boss["y"] + np.sin(a) * rb * 0.5,
                                             np.cos(a) * v, np.sin(a) * v - 300 * k, np.full(30, t)])
                        for q in range(4):
                            run.ev(step + q * 6, "pop", 0.5, boss["y"] / ah, 0.6, 1.2)
                        run.ev(step, "spawn", 0.5, 0.3, 0.9, 1.5)
            B = B[~used]
        leak = np.isinf(E[:, 5]) & (E[:, 1] > ys + 10 * k)
        if leak.any():
            E[leak, 5] = t
            if live:
                leak_t = t
                run.ev(step, "bounce", 0.5, 1.0, 0.2, 0.8)
                lost = min(guns - 1, int(leak.sum())) if boss is None else 0
                if lost > 0:                                 # a Maxixe that slips through takes a gun
                    guns -= lost
                    pops.append((t, sx, ys - 110 * k, f"-{lost}", False))
                    run.ev(step, "lane", sx / aw, 0.9, 0, 0.6)
        for g in gates:
            g["y"] += 300 * k * STEP
            if live and not g["done"] and g["y"] >= ys:
                g["done"] = True
                op = g["ops"][0 if sx < aw / 2 else 1]
                new = max(1, min(30, _apply(op, guns)))
                good = new >= guns
                pops.append((t, sx, ys - 110 * k, _oplabel(op), good))
                if good:
                    run.ev(step, "spawn", sx / aw, 0.9, 0.9, 1.3)
                else:
                    alerts.append(t)
                    run.ev(step, "lane", sx / aw, 0.9, 0, 0.6)
                    run.ev(step, "pop", sx / aw, 0.9, 0.4, 0.9)
                guns = new
        gates = [g for g in gates if g["y"] < ah + 100 * k]
        if live and boss is not None and t >= t_boss + H_BOSS:   # the boss reaches the squad
            run.end, run.win = step, False
            run.info["boss_damage"] = boss["dmg"]
            dead_t = t
            run.ev(step, "pop", sx / aw, 0.95, 0.5, 1.2)
        if len(P):
            P[:, 0] += P[:, 2] * STEP
            P[:, 1] += P[:, 3] * STEP
            P[:, 3] += 900 * k * STEP
        run.states.append((t, sx, guns, E[:, [0, 1, 2, 4, 5, 6]].astype(np.float32),
                           B[:, :2].astype(np.float32), P[:, [0, 1, 4]].copy(),
                           [(g["y"], g["ops"], g["pick"], g["done"]) for g in gates],
                           None if boss is None else (boss["y"], boss_hp - boss["dmg"], boss["popt"], boss["hitt"]),
                           pops[-5:], leak_t, dead_t, alerts[-1] if alerts else -10.0))
        step += 1
        if run.end is not None and step > run.end + EXTRA:
            return run
        if step * STEP > 240:
            raise RuntimeError("horde: no outcome")


def simulate_horde(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    tcol, _ = pick_teams(style, rng, options=(3,))
    c_sq, c_en, c_boss = tcol[0], tcol[1], tcol[-1]
    end_t = duration - HOLD
    waves = max(5, int((end_t - H_BOSS - 4.0) / H_WAVE))
    seed = [int(rng.integers(2**31)), 41]
    dmg = _play_horde(seed, k, aw, ah, waves, math.inf).info["boss_damage"]
    win = rng.random() < WIN_P
    hp = (max(10, int(dmg * rng.uniform(0.955, 0.985))) if win       # falls just before reaching them
          else int(math.ceil(dmg * rng.uniform(1.015, 1.045))) + 2)  # reaches them with a sliver left
    run = _play_horde(seed, k, aw, ah, waves, hp)
    ys, rb, t_boss = run.info["ys"], run.info["rb"], run.info["t_boss"]
    over_t = run.end * STEP
    sq_dx = np.array([d[0] for d in SQUAD]) * k * 1.15
    sq_dy = np.array([d[1] for d in SQUAD]) * k + 18 * k
    hero_r = 70 * k                                    # the Quiabo Mocassim leads the squad
    mini_r = 34 * k
    bump = Bouncer()

    def rows_of(s):
        t, sx, guns, E, B, P, gates, boss, pops, leak_t, dead_t, alert_t = s
        over = t >= over_t
        n_mini = len(SQUAD) - 1
        ma = (np.arange(1, len(SQUAD)) < guns).astype(float)
        mpose = sp.M_BACK
        if over:
            mpose = sp.M_CHEER if run.win else sp.M_FALL
            if not run.win:
                ma *= max(0.0, 1 - (t - dead_t) / 0.6)
        parts = [(sx + sq_dx[1:], ys + sq_dy[1:], mini_r, c_sq, ma, 0.0, sp.MINI, mpose)]
        if boss is None:
            parts.append(([aw / 2], -3 * rb, rb * 1.1, c_boss, 0.0, 0.0, sp.BOSS, sp.B_IDLE))
        else:
            by, left, popt, hitt = boss
            hurt = t - hitt < 0.12 and int(t * 20) % 2 == 0
            pose = sp.B_ROAR if t > t_boss + H_BOSS * 0.35 else sp.B_IDLE
            if hurt:
                pose = sp.B_HURT
            if t >= popt:
                pose = sp.B_DEFEATED
            fade = max(0.0, 1 - (t - popt - 1.2) / 0.6) if t >= popt else 1.0
            parts.append(([aw / 2], by, rb * 1.1, c_boss, fade, 0.5 * math.exp(-(t - hitt) * 10), sp.BOSS, pose))
        dying = t - E[:, 4]
        since = np.clip(dying / 0.35, 0, 1)
        hit = np.clip(t - E[:, 5], 0, 9) < 0.12
        pose = np.where(dying >= 0, sp.X_KO, np.where(hit, sp.X_HIT, sp.X_WALK))
        parts.append((E[:, 0], E[:, 1], E[:, 3] * 1.15, c_en, 1 - since,
                      0.6 * np.exp(-np.clip(t - E[:, 5], 0, 9) * 14), sp.MAXIXE, pose))
        hpose = sp.H_SHOOT
        if over:
            hpose = sp.H_VICTORY if run.win else sp.H_HIT
        parts.append(([sx], ys + 4 * k, hero_r, c_sq, 1.0, 0.0, sp.HERO, hpose))
        parts.append((P[:, 0], P[:, 1], 16 * k, c_boss, np.clip(1 - (t - P[:, 2]) / 1.4, 0, 1), 0.0,
                      sp.SLICE, sp.S_KO))
        parts.append((B[:, 0], B[:, 1], 8 * k, c_sq, 1.0, 0.0))
        return _pack(parts, ox, oy)

    def decor(ctx, s, lang, light, kk):
        t, sx, guns, E, B, P, gates, boss, pops, leak_t, dead_t, alert_t = s
        _draw_gates(ctx, gates, ox, oy, aw, ys, style, kk)
        a = 0.35 + 0.6 * math.exp(-(t - leak_t) * 4)          # the line the horde must not cross
        ctx.set_source_rgba(*BAD, a)
        ctx.set_line_width(7 * kk)
        ctx.set_dash([20 * kk, 14 * kk])
        ctx.move_to(ox, oy + ys + 60 * kk)
        ctx.line_to(ox + aw, oy + ys + 60 * kk)
        ctx.stroke()
        ctx.set_dash([])

    def hud(ctx, s, lang, light, kk):
        t, sx, guns, E, B, P, gates, boss, pops, leak_t, dead_t, alert_t = s
        for x, y, hp_, r, popt, _ in E:
            if math.isinf(popt) and y > -r:
                _label(ctx, int(math.ceil(hp_)), ox + x, oy + y + r * 0.45, r * 0.9, style)
        if boss is not None:
            by, left, popt, _ = boss
            if t - popt < 0.25:                                # boss HP bar + number above the crown
                bw, bh = 300 * kk, 30 * kk
                bx, byy = ox + aw / 2 - bw / 2, oy + by - rb * 1.25 - 40 * kk
                frac = max(0.0, min(1.0, left / max(1, hp)))
                _rounded(ctx, bx, byy, bw, bh, bh / 2)
                ctx.set_source_rgba(0.1, 0.05, 0.12, 0.85)
                ctx.fill()
                if frac > 0:
                    _rounded(ctx, bx + 4 * kk, byy + 4 * kk, (bw - 8 * kk) * frac, bh - 8 * kk, (bh - 8 * kk) / 2)
                    ctx.set_source_rgb(*BAD)
                    ctx.fill()
                _label(ctx, max(0, int(math.ceil(left))), ox + aw / 2, byy - 34 * kk, 66 * kk, style,
                       scale=bump("boss", int(left) // 10, t))
        if t < dead_t:
            _label(ctx, f"x{guns}", ox + sx, oy + ys + 128 * kk, 54 * kk, style, scale=bump("guns", guns, t),
                   fill=GOLD)
        _popups(ctx, pops, t, ox, oy, style, kk)
        _alert(ctx, style, _tx("wrong", lang), t - alert_t, ox + aw / 2, oy + ah * 0.5, aw * 0.92, kk)
        if t_boss <= t < t_boss + 1.6 and t < over_t:
            _label(ctx, _tx("boss", lang), ox + aw / 2, oy + ah * 0.45, 130 * kk, style,
                   0.55 + 0.45 * math.sin((t - t_boss) * 14), scale=1 + 0.3 * math.exp(-(t - t_boss) * 6), fill=BAD)
        if t >= over_t:
            _banner(ctx, style, _tx("win" if run.win else "close", lang), width, oy + ah * 0.36, kk, t - over_t)

    return _timeline("horde", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "horde_boss", "waves": waves, "boss_hp": int(hp)}, lanes=6)


# -------------------------------------------------------------------- crowd
CAP = 110


def _phyllo(n, sp):
    i = np.arange(n)
    r = sp * np.sqrt(i + 0.5)
    a = i * 2.399963
    return np.column_stack([r * np.cos(a), r * np.sin(a)])


class _Blob:
    """Up to CAP visible slices standing for a count; fixed slots keep each slice's shape."""

    def __init__(self, sp, rs):
        self.P = np.zeros((CAP, 2))
        self.alive = np.zeros(CAP, bool)
        self.popt = np.full(CAP, -10.0)
        self.born = np.full(CAP, -10.0)
        self.lay = _phyllo(CAP, sp)
        self.sp, self.rs = sp, rs

    def radius(self):
        return self.sp * math.sqrt(max(1, int(self.alive.sum()))) + self.rs

    def sync(self, n, t, center, front, place=False):
        want, have = min(n, CAP), int(self.alive.sum())
        if want > have:
            dead = np.nonzero(~self.alive)[0]
            new = dead[np.argsort(self.popt[dead], kind="stable")][: want - have]
            self.alive[new] = True
            self.born[new] = -10.0 if place else t
            self.P[new] = center
            if place:
                self.move(center, 1, snap=True)
        elif want < have:
            idx = np.nonzero(self.alive)[0]
            gone = idx[np.argsort(front * self.P[idx, 1], kind="stable")][: have - want]   # front first
            self.alive[gone] = False
            self.popt[gone] = t

    def move(self, center, flip, snap=False):
        idx = np.nonzero(self.alive)[0]
        tgt = center + self.lay[: len(idx)] * [1, flip]
        self.P[idx] += (tgt - self.P[idx]) * (1.0 if snap else min(1.0, 10 * STEP))

    def rows(self, t, color, ox, oy):
        u = np.clip((t - self.born) / 0.2, 0, 1)
        since = np.clip((t - self.popt) / 0.25, 0, 1)
        r = np.where(self.alive, self.rs * (0.4 + 0.6 * u), self.rs * (1 + 1.2 * since))
        a = np.where(self.alive, 1.0, np.where(since < 1, 1 - since, 0.0))
        return (self.P[:, 0], self.P[:, 1], r, color, a, np.where(self.alive, 1 - u, 0.0))


C_GAP, C_SPEED = 2.5, 360         # seconds between gates, scroll speed (px/s at 1080 wide)


def _play_crowd(seed, k, aw, ah, n_gates, enemy_n):
    rng = np.random.default_rng(seed)
    run = Run()
    rs = 17 * k
    sp = 2 * rs * 0.62
    cy = ah - 300 * k
    cx = aw / 2
    vg = C_SPEED * k
    crowd, foe = _Blob(sp, rs), _Blob(sp, rs)
    N = int(rng.integers(5, 11))
    crowd.sync(N, 0.0, np.array([cx, cy]), 1, place=True)
    M = None
    ey = 0.0
    N0 = M0 = 0
    clash = None
    acc = 0.0
    gates, saws, pops = [], [], []
    n_saws = max(1, n_gates // 3)
    saw_r = 54 * k
    nxt_gate, gi = 0.3, 0
    note_t = pop_t = -10.0
    alert_t = -10.0
    wrong = set(_spread(rng, 1, n_gates, 2))          # planned wrong doors: the frustration
    run.info.update(cy=cy, n_saws=n_saws, saw_r=saw_r)
    step = 0
    while True:
        t = step * STEP
        live = run.end is None
        if gi < n_gates and t >= nxt_gate:
            gates.append({"y": -60 * k, "ops": _ops_pair(rng, N, 400, force_bad=gi in wrong), "pick": None,
                          "done": False, "wrong": gi in wrong})
            if gi % 3 == 1 and len(saws) < n_saws:
                saws.append({"y": -60 * k - vg * C_GAP * 0.5, "x": aw / 2,
                             "ph": float(rng.uniform(0, TAU)), "w": float(rng.uniform(1.6, 2.4))})
            gi += 1
            nxt_gate += C_GAP
        R_c = crowd.radius()
        if M is None and gi == n_gates and all(g["done"] for g in gates) \
                and all(s_["y"] > cy + R_c + saw_r for s_ in saws):
            if enemy_n is None:                       # probe: how many reach the end?
                run.info["N"] = N
                return run
            M = M0 = enemy_n
            N0 = N
            foe.sync(M, t, np.array([aw / 2, 0.0]), -1, place=True)
            ey = -foe.radius() - 20 * k
            foe.move(np.array([aw / 2, ey]), -1, snap=True)
            run.ev(step, "implode", 0.5, 0.0, 0.5, 1.0)
        # steering: the gate ahead, else dodge the saw, else centre
        target = cx
        ahead = [g for g in gates if not g["done"] and g["y"] > cy - 900 * k]
        if ahead:
            g = ahead[0]
            if g["pick"] is None:
                g["pick"] = _choose(rng, g["ops"], N, g["wrong"])
            target = aw * (0.25 + 0.5 * g["pick"])
        else:
            near = [s_ for s_ in saws if cy - 700 * k < s_["y"] < cy]
            if near:
                target = aw * (0.2 if near[0]["x"] > aw / 2 else 0.8)
            elif M is not None:
                target = aw / 2
        if live:
            cx += float(np.clip(target - cx, -700 * k * STEP, 700 * k * STEP))
            lim = min(R_c * 0.6, aw / 2)
            cx = float(np.clip(cx, lim, aw - lim))
        for g in gates:
            g["y"] += vg * STEP
            if not g["done"] and g["y"] >= cy:
                g["done"] = True
                op = g["ops"][0 if cx < aw / 2 else 1]
                new = max(1, min(400, _apply(op, N)))
                good = new >= N
                pops.append((t, cx, cy - R_c - 120 * k, _oplabel(op), good))
                if good:
                    for q in range(min(6, 1 + (new - N) // 4)):
                        run.ev(step + q * 3, "spawn", cx / aw, cy / ah, 0.9, 0.8)
                else:
                    alert_t = t
                    run.ev(step, "lane", cx / aw, cy / ah, 0, 0.7)
                    run.ev(step, "pop", cx / aw, cy / ah, 0.5, 0.9)
                N = new
        for s_ in saws:
            s_["y"] += vg * STEP
            s_["x"] = aw / 2 + 0.36 * aw * math.sin(s_["ph"] + t * s_["w"])
            if abs(s_["y"] - cy) < R_c + saw_r:
                idx = np.nonzero(crowd.alive)[0]
                d = np.hypot(crowd.P[idx, 0] - s_["x"], crowd.P[idx, 1] - s_["y"])
                hit = idx[d < saw_r + rs * 0.4]
                if len(hit):
                    lost = max(len(hit), int(round(len(hit) * N / max(1, len(idx)))))
                    N = max(1, N - lost)
                    crowd.alive[hit] = False
                    crowd.popt[hit] = t
                    if t - pop_t > 0.06:
                        run.ev(step, "pop", s_["x"] / aw, cy / ah, 0.5, 0.9)
                        pop_t = t
        if M is not None and live:
            R_f = foe.radius()
            if clash is None:
                ey += vg * STEP
                if ey + R_f >= cy - R_c - 6 * k:
                    clash = max(7.0, min(N, M) / 3.0)
            else:
                acc += clash * STEP
                while acc >= 1 and N > 0 and M > 0:
                    acc -= 1
                    N -= 1
                    M -= 1
                    if t - note_t > 0.05:
                        run.ev(step, "lane", 0.5, cy / ah, int(5 * (1 - min(N, M) / max(1, min(N0, M0)))), 0.45)
                        note_t = t
                    if t - pop_t > 0.08:
                        run.ev(step, "pop", 0.5, (cy - R_c) / ah, 0.6, 0.7)
                        pop_t = t
                if N == 0 or M == 0:
                    run.end, run.win = step, N > 0
                    run.ev(step, "spawn", 0.5, 0.5, 0.9, 1.4)
                ey = cy - R_c - R_f - 4 * k                # the two armies stay pressed together
        crowd.sync(N, t, np.array([cx, cy]), 1)
        crowd.move(np.array([cx, cy]), 1)
        if M is not None:
            foe.sync(M, t, np.array([aw / 2, ey]), -1)
            foe.move(np.array([aw / 2, ey]), -1)
        run.states.append((t, cx, N, M, ey,
                           (crowd.P.astype(np.float32), crowd.alive.copy(), crowd.popt.copy(), crowd.born.copy()),
                           (foe.P.astype(np.float32), foe.alive.copy(), foe.popt.copy(), foe.born.copy()),
                           [(g["y"], g["ops"], g["pick"], g["done"]) for g in gates],
                           [(s_["x"], s_["y"]) for s_ in saws], pops[-5:], crowd.radius(), foe.radius(), alert_t))
        step += 1
        if run.end is not None and step > run.end + EXTRA:
            return run
        if step * STEP > 240:
            raise RuntimeError("crowd: no outcome")


def simulate_crowd(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    tcol, _ = pick_teams(style, rng, options=(2,))
    c_me, c_foe = tcol[0], tcol[1]
    end_t = duration - HOLD
    n_gates = max(4, int((end_t - 10.0) / C_GAP))
    seed = [int(rng.integers(2**31)), 43]
    N = _play_crowd(seed, k, aw, ah, n_gates, None).info["N"]
    win = N > 2 and rng.random() < WIN_P
    M = (max(2, min(N - 1, int(N * rng.uniform(0.90, 0.97)))) if win      # down to the last few slices
         else int(math.ceil(N * rng.uniform(1.03, 1.09))) + 1)
    run = _play_crowd(seed, k, aw, ah, n_gates, M)
    cy, n_saws, saw_r = run.info["cy"], run.info["n_saws"], run.info["saw_r"]
    over_t = run.end * STEP
    proto = _Blob(1, 1)
    bump = Bouncer()

    def blob_rows(b, t, color, kind, pose, dead_pose):
        proto.P, proto.alive, proto.popt, proto.born = b
        proto.rs = 17 * k
        xs, ys, r, col, a, fl = proto.rows(t, color, ox, oy)
        since = np.clip((t - proto.popt) / 0.25, 0, 1)
        r = np.where(proto.alive, r, proto.rs * (1 - 0.3 * since)) * 1.6     # characters: half-height
        return (xs, ys, r, col, a, fl, kind, np.where(proto.alive, pose, dead_pose))

    def rows_of(s):
        t, cx, N, M, ey, me, foe, gates, saws, pops, R_c, R_f, alert_t = s
        over = t >= over_t
        me_pose = (sp.M_CHEER if run.win else sp.M_FALL) if over else sp.M_BACK
        foe_pose = (sp.X_KO if run.win else sp.X_LAUGH) if over else sp.X_WALK
        parts = [blob_rows(foe, t, c_foe, sp.MAXIXE, foe_pose, sp.X_KO),
                 blob_rows(me, t, c_me, sp.MINI, me_pose, sp.M_FALL)]
        return _pack(parts, ox, oy)

    def decor(ctx, s, lang, light, kk):
        t, cx, N, M, ey, me, foe, gates, saws, pops, R_c, R_f, alert_t = s
        _draw_gates(ctx, gates, ox, oy, aw, cy, style, kk)
        for (x, y) in saws:                                   # spinning angry slices = saws
            inside = max(0.0, min(1.0, min(y + saw_r, ah - y + saw_r) / (2 * saw_r)))
            if inside <= 0:
                continue
            ctx.set_source_rgba(*BAD, 0.35 * inside)
            ctx.set_line_width(6 * kk)
            ctx.arc(ox + x, oy + y, saw_r * 1.25, 0, TAU)
            ctx.stroke()
            sp.draw(ctx, sp.SLICE, sp.S_ANGRY, ox + x, oy + y, saw_r * 2.3, rgb=style.palette_rgb()[c_foe],
                    alpha=inside, angle=t * 9)

    def hud(ctx, s, lang, light, kk):
        t, cx, N, M, ey, me, foe, gates, saws, pops, R_c, R_f, alert_t = s
        if N > 0:
            _label(ctx, N, ox + cx, oy + cy + R_c + 60 * kk, 84 * kk, style, scale=bump("N", N, t), fill=GOLD)
        if M is not None and M > 0:
            _label(ctx, M, ox + aw / 2, oy + max(34 * kk, ey - R_f - 56 * kk), 84 * kk, style,
                   scale=bump("M", M, t), fill=BAD)
        _popups(ctx, pops, t, ox, oy, style, kk)
        _alert(ctx, style, _tx("wrong", lang), t - alert_t, ox + aw / 2, oy + ah * 0.42, aw * 0.92, kk)
        if t >= over_t:
            text = _tx("kept", lang, n=N) if run.win else _tx("lost", lang)
            _banner(ctx, style, text, width, oy + ah * 0.36, kk, t - over_t)
            _presenter(ctx, t, over_t, "win" if run.win else "lose", ox, oy, aw, ah, kk)

    return _timeline("crowd", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "crowd_gates", "gates": n_gates, "enemy": int(M)}, lanes=6)


# ------------------------------------------------------------------- pixels
P_SPEED, P_COOL, P_SLOTS = 430, 0.07, 4      # track speed (px/s), seconds between shots, shooters on track
P_SIZES = (10, 15, 20, 25, 30, 40, 50)


def _okra_grid(n, rng) -> np.ndarray:
    """Pixel-art okra slice: 0 background, 1 skin, 2 flesh, 3 seeds."""
    j, i = np.mgrid[0:n, 0:n]
    c = (n - 1) / 2
    dx, dy = i - c, j - c
    rho, th = np.hypot(dx, dy), np.arctan2(dy, dx)
    lobes = int(rng.integers(5, 7))
    ph = float(rng.uniform(0, TAU))
    r0 = n / 2 - 0.4
    star = r0 * (0.84 + 0.16 * np.cos(lobes * (th - ph)))
    g = np.zeros((n, n), np.int8)
    g[rho <= star] = 1
    g[rho <= star * 0.78] = 2
    for m in range(lobes):
        a = ph + m * TAU / lobes
        g[np.hypot(i - c - 0.47 * r0 * math.cos(a), j - c - 0.47 * r0 * math.sin(a)) <= max(0.9, 0.13 * r0)] = 3
    g[rho <= max(0.8, 0.09 * r0)] = 1
    return g


def _play_pixels(seed, k, aw, ah, n, miss):
    rng = np.random.default_rng(seed)
    run = Run()
    g = _okra_grid(n, rng).astype(int)
    total = int(g.size)
    cell = min(aw * 0.80 / n, 46 * k)
    gw = n * cell
    gx, gy = (aw - gw) / 2, 76 * k
    m = 44 * k
    tx0, ty0, tx1, ty1 = gx - m, gy - m, gx + gw + m, gy + gw + m
    W, H = tx1 - tx0, ty1 - ty0
    L = 2 * (W + H)
    run.info.update(grid0=g.copy(), cell=cell, gx=gx, gy=gy, track=(tx0, ty0, tx1, ty1))

    def track(u):
        u %= L
        if u < W:
            return tx0 + u, ty1, 0
        u -= W
        if u < H:
            return tx1, ty1 - u, 1
        u -= H
        if u < W:
            return tx1 - u, ty0, 2
        return tx0, ty0 + u - W, 3

    def first(side, x, y):
        if side in (0, 2):
            c = int((x - gx) // cell)
            if not 0 <= c < n:
                return None
            col = np.nonzero(g[:, c] >= 0)[0]
            return None if not len(col) else ((col[-1] if side == 0 else col[0]), c)
        r = int((y - gy) // cell)
        if not 0 <= r < n:
            return None
        row = np.nonzero(g[r] >= 0)[0]
        return None if not len(row) else (r, (row[-1] if side == 1 else row[0]))

    def exposed():
        cnt = np.zeros(4)
        seen = set()
        for c in range(n):
            col = np.nonzero(g[:, c] >= 0)[0]
            if len(col):
                seen.update({(col[0], c), (col[-1], c)})
        for r in range(n):
            row = np.nonzero(g[r] >= 0)[0]
            if len(row):
                seen.update({(r, row[0]), (r, row[-1])})
        for (r, c) in seen:
            cnt[g[r, c]] += 1
        return cnt

    left = {c: int((g == c).sum()) for c in range(4)}       # ammo not handed out yet
    if miss:
        left[3] = max(0, left[3] - miss)                    # short on seed ammo: the last pixels stay
    items = []                                               # every shooter ever: color, ammo, u, enter, popt, cool
    bullets = []                                             # x0, y0, x1, y1, t0, dur, r, c, color
    targeted = np.zeros((n, n), bool)
    pops = []
    cleared = 0
    last_enter = last_shot = -10.0
    note_t = -10.0
    bonus = 0
    v = P_SPEED * k
    step = 0
    while True:
        t = step * STEP
        live = run.end is None
        active = [q for q in items if q["on"]]
        if live and len(active) < P_SLOTS + bonus and any(left.values()) \
                and v * (t - last_enter) >= L / (P_SLOTS + 0.6):
            ex = exposed()
            ammo_on = np.zeros(4)
            for q in active:
                ammo_on[q["color"]] += q["ammo"]
            cands = [c for c in range(4) if left[c] > 0]
            c = max(cands, key=lambda c: (ex[c] - 0.3 * ammo_on[c], left[c]))
            sizes = [s for s in P_SIZES if s <= left[c]] or [left[c]]
            a = int(rng.choice(sizes))
            if left[c] - a < 6:
                a = left[c]
            left[c] -= a
            items.append({"color": c, "ammo0": a, "ammo": a, "u": 0.0, "enter": t, "popt": math.inf,
                          "cool": t + 0.3, "on": True})
            last_enter = t
            run.ev(step, "spawn", tx0 / aw, ty1 / ah, 0.7, 0.8)
        for q in items:
            if not q["on"]:
                continue
            q["u"] += v * STEP
            x, y, side = track(q["u"])
            if live and q["ammo"] > 0 and t >= q["cool"]:
                hit = first(side, x, y)
                if hit and g[hit] == q["color"] and not targeted[hit]:
                    r, c = hit
                    x1, y1 = gx + (c + 0.5) * cell, gy + (r + 0.5) * cell
                    bullets.append((x, y, x1, y1, t, math.hypot(x1 - x, y1 - y) / (2600 * k), r, c, q["color"]))
                    targeted[hit] = True
                    q["ammo"] -= 1
                    q["cool"] = t + P_COOL
                    last_shot = t
            if q["ammo"] == 0 and t > q["cool"] + 0.25:      # empty: it leaves the track
                q["on"] = False
                q["popt"] = t
                run.ev(step, "pop", x / aw, y / ah, 0.6, 0.6)
        keep = []
        for b in bullets:
            if t >= b[4] + b[5]:
                g[b[6], b[7]] = -1
                pops.append((t, b[6], b[7], b[8]))
                cleared += 1
                if t - note_t > 0.05:
                    run.ev(step, "lane", b[2] / aw, b[3] / ah, min(7, int(8 * cleared / total)), 0.42)
                    note_t = t
            else:
                keep.append(b)
        bullets = keep
        pops = [p for p in pops if t - p[0] < 0.4]
        remaining = int((g >= 0).sum())
        if live:
            if remaining == 0:
                run.end, run.win = step, True
                run.ev(step, "spawn", 0.5, 0.3, 0.9, 1.5)
            elif not bullets and not any(q["on"] for q in items) and not any(left.values()):
                run.end, run.win = step, False
                run.info["left"] = remaining
            elif t - last_shot > 4.0 and bonus < 2 and any(left.values()):
                bonus += 1                                   # everyone waiting on hidden colors: one more slot
                last_shot = t
            elif t - last_shot > 14.0:
                run.end, run.win = step, False
                run.info["left"] = remaining
        bxy = np.array([[b[0] + (b[2] - b[0]) * (t - b[4]) / b[5], b[1] + (b[3] - b[1]) * (t - b[4]) / b[5], b[8]]
                        for b in bullets], np.float32).reshape(-1, 3)
        run.states.append((t, g.astype(np.int8), len(items),
                           np.array([[q["ammo"], q["u"], q["popt"], q["enter"]] for q in items]).reshape(-1, 4),
                           bxy, list(pops), remaining, last_enter))
        step += 1
        if run.end is not None and step > run.end + EXTRA:
            run.info["items"] = [(q["color"], q["ammo0"]) for q in items]
            run.info["track_fn"] = track
            return run
        if step * STEP > 240:
            raise RuntimeError("pixels: no outcome")


def simulate_pixels(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    tcol, _ = pick_teams(style, rng, options=(4,))
    while len(tcol) < 4:
        tcol.append(tcol[len(tcol) % 2])
    pal = style.palette_rgb()
    end_t = duration - HOLD
    win = rng.random() < WIN_P
    miss = 0 if win else 1                       # short by one pixel: the most painful miss
    seed = [int(rng.integers(2**31)), 47]
    n = int(np.clip(round(math.sqrt(end_t * 8.0)), 14, 22))
    run = None
    for _ in range(4):
        run = _play_pixels(seed, k, aw, ah, n, miss)
        speed = run.end * STEP / end_t
        if MIN_SPEED <= speed <= MAX_SPEED:
            break
        n = int(np.clip(round(n * math.sqrt(1.1 / speed)), 12, 26))
    info = run.info
    cell, gx, gy = info["cell"], info["gx"], info["gy"]
    gw_ = info["grid0"].shape[0] * cell
    tx0, ty0, tx1, ty1 = info["track"]
    track = info["track_fn"]
    items = info["items"]
    n_items = len(items)
    colors = np.array([tcol[c] for c, _ in items], float)
    qslots = [(aw / 2 + (i % 3 - 1) * 170 * k, ty1 + 150 * k + (i // 3) * 128 * k) for i in range(10)]
    over_t = run.end * STEP
    bump = Bouncer()

    def rows_of(s):
        t, g, entered, Q, bxy, pops, remaining, last_enter = s
        xs, ys, rs, al = np.zeros(n_items), np.full(n_items, -500.0), np.full(n_items, 34 * k), np.zeros(n_items)
        ex = np.full(n_items, float(sp.S_NEUTRAL))
        slide = max(0.0, 1 - (t - last_enter) / 0.25)
        for i in range(n_items):
            if i < entered:
                ammo, u, popt, _ = Q[i]
                x, y, _ = track(u)
                since = max(0.0, t - popt)
                xs[i], ys[i] = x, y
                rs[i] = 34 * k * (1 + min(1.0, since / 0.25))
                al[i] = max(0.0, 1 - since / 0.25)
                ex[i] = sp.S_HAPPY if t >= popt else (sp.S_CONFIDENT if ammo > 5 else sp.S_SCARED)
            else:
                rank = i - entered
                if rank < 9:
                    (x0, y0), (x1, y1) = qslots[rank], qslots[rank + 1]
                    xs[i], ys[i] = x0 + (x1 - x0) * slide, y0 + (y1 - y0) * slide
                    rs[i], al[i] = 40 * k, 1.0
        parts = [(xs, ys, rs, colors, al, 0.0, sp.SLICE, ex)]
        if len(bxy):
            parts.append((bxy[:, 0], bxy[:, 1], 9 * k, [tcol[int(c)] for c in bxy[:, 2]], 1.0, 0.0))
        return _pack(parts, ox, oy)

    def decor(ctx, s, lang, light, kk):
        t, g, entered, Q, bxy, pops, remaining, last_enter = s
        text_rgb = style.rgb("text_color")
        _rounded(ctx, ox + tx0, oy + ty0, tx1 - tx0, ty1 - ty0, 30 * kk)   # the conveyor the shooters ride on
        ctx.set_source_rgba(*INK, 0.85)
        ctx.set_line_width(58 * kk)
        ctx.stroke_preserve()
        ctx.set_source_rgba(0.32, 0.30, 0.38, 1.0)
        ctx.set_line_width(46 * kk)
        ctx.stroke()
        ctx.set_source_rgba(*text_rgb, 0.28)
        ctx.set_line_width(4 * kk)
        ctx.set_dash([14 * kk, 18 * kk], -t * 430 * kk)
        _rounded(ctx, ox + tx0, oy + ty0, tx1 - tx0, ty1 - ty0, 30 * kk)
        ctx.stroke()
        ctx.set_dash([])
        gap = max(1.0, cell * 0.08)
        lonely = run.end is not None and t >= over_t and not run.win
        for r, c in zip(*np.nonzero(g >= 0)):
            cr, cg, cb = pal[tcol[int(g[r, c])]]
            x, y = ox + gx + c * cell + gap / 2, oy + gy + r * cell + gap / 2
            _rounded(ctx, x, y, cell - gap, cell - gap, cell * 0.22)
            ctx.set_source_rgb(cr, cg, cb)
            ctx.fill()
            ctx.rectangle(x + cell * 0.14, y + cell * 0.12, cell * 0.3, cell * 0.16)   # little shine
            ctx.set_source_rgba(1, 1, 1, 0.35)
            ctx.fill()
            if lonely:                                         # the pixels nobody could shoot
                ctx.set_source_rgba(1, 1, 1, 0.5 + 0.5 * math.sin((t - over_t) * 10))
                ctx.set_line_width(4 * kk)
                _rounded(ctx, x - 3 * kk, y - 3 * kk, cell - gap + 6 * kk, cell - gap + 6 * kk, cell * 0.25)
                ctx.stroke()
        for (pt, r, c, col) in pops:
            u = (t - pt) / 0.4
            if 0 <= u < 1:
                sz = cell * (1 + 0.8 * u)
                x, y = ox + gx + (c + 0.5) * cell, oy + gy + (r + 0.5) * cell
                ctx.set_source_rgba(*pal[tcol[int(col)]], 0.7 * (1 - u))
                ctx.rectangle(x - sz / 2, y - sz / 2, sz, sz)
                ctx.fill()

    def hud(ctx, s, lang, light, kk):
        t, g, entered, Q, bxy, pops, remaining, last_enter = s
        for i in range(min(n_items, entered + 9)):
            if i < entered:
                ammo, u, popt, _ = Q[i]
                if math.isinf(popt):                         # ammo badge on the shooter's shoulder
                    x, y, _ = track(u)
                    _label(ctx, int(ammo), ox + x + 26 * kk, oy + y - 30 * kk, 34 * kk, style,
                           scale=bump(i, int(ammo) // 5, t), fill=GOLD)
            else:
                rank = i - entered
                slide = max(0.0, 1 - (t - last_enter) / 0.25)
                (x0, y0), (x1, y1) = qslots[rank], qslots[rank + 1]
                _label(ctx, items[i][1], ox + x0 + (x1 - x0) * slide + 30 * kk, oy + y0 + (y1 - y0) * slide - 34 * kk,
                       36 * kk, style, fill=GOLD)
        if t < over_t:
            _label(ctx, remaining, ox + aw / 2, oy + ty1 + 62 * kk, 56 * kk, style, scale=bump("left", remaining, t))
        else:
            text = _tx("clear", lang) if run.win else _tx("left", lang, n=run.info.get("left", remaining))
            _banner(ctx, style, text, width, oy + gy + gw_ / 2, kk, t - over_t)
            _presenter(ctx, t, over_t, "win" if run.win else "lose", ox, oy, aw, ah, kk)

    return _timeline("pixels", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "pixel_shooters", "grid": n, "shooters": n_items}, lanes=8)


# -------------------------------------------------------------------- merge
M_VALUES, M_ODDS = (2, 4, 8, 16), (0.42, 0.32, 0.18, 0.08)


def _play_merge(seed, k, aw, ah, gap, max_t, stop_step=None):
    rng = np.random.default_rng(seed)
    run = Run()
    jx0, jx1 = aw * 0.17, aw * 0.83           # narrow jar: the pile climbs toward the line
    jy0, jy1 = ah * 0.27, ah - 24 * k
    danger = jy0 + 160 * k
    drop_y = jy0 - 100 * k
    grav = 2600 * k
    r0 = 34 * k
    run.info.update(jar=(jx0, jy0, jx1, jy1), danger=danger, drop_y=drop_y, r0=r0)

    def rad(v):
        return r0 * (1 + 0.30 * (math.log2(v) - 1))

    pos = np.zeros((0, 2))
    prev = np.zeros((0, 2))
    val = np.zeros(0, int)
    rr = np.zeros(0)
    ids = np.zeros(0, int)
    born = np.zeros(0)
    above = np.zeros(0)
    next_id = 0
    reached: dict[int, int] = {}
    held_v = int(rng.choice(M_VALUES, p=M_ODDS))
    held_id = next_id
    next_id += 1
    dx, tgt = aw / 2, aw / 2
    nxt_drop = 0.4
    gone = []                                     # (id, x, y, v, t): merged away this instant
    overflow_t = -10.0

    def choose_x(v):
        if not len(pos):
            return aw / 2 + rng.normal(0, 60 * k)
        exp = []
        for i in range(len(pos)):
            over = (np.abs(pos[:, 0] - pos[i, 0]) < (rr + rr[i]) * 0.8) & (pos[:, 1] < pos[i, 1] - 1)
            if not over.any():
                exp.append(i)
        same = [i for i in exp if val[i] == v]
        if same and rng.random() < 0.85:
            i = min(same, key=lambda i: pos[i, 1])
            return float(pos[i, 0] + rng.normal(0, 4 * k))
        if exp and rng.random() < 0.6:
            i = min(exp, key=lambda i: (val[i], -pos[i, 1]))
            return float(pos[i, 0] + rng.normal(0, 20 * k))
        return float(rng.uniform(jx0 + rad(v), jx1 - rad(v)))

    step = 0
    while True:
        t = step * STEP
        playing = stop_step is None or step <= stop_step
        if playing and t >= nxt_drop:                   # release the held slice
            pos = np.vstack([pos, [dx, drop_y]])
            prev = np.vstack([prev, [dx, drop_y - 4 * k]])
            val = np.append(val, held_v)
            rr = np.append(rr, rad(held_v))
            ids = np.append(ids, held_id)
            born = np.append(born, t)
            above = np.append(above, 0.0)
            run.ev(step, "bounce", dx / aw, 0.2, 0.5, 0.6)
            held_v = int(rng.choice(M_VALUES, p=M_ODDS))
            held_id = next_id
            next_id += 1
            tgt = float(np.clip(choose_x(held_v), jx0 + rad(held_v), jx1 - rad(held_v)))
            nxt_drop += gap
        dx += float(np.clip(tgt - dx, -1600 * k * STEP, 1600 * k * STEP))
        for _ in range(2):                              # position-based physics, 2 substeps
            dt = STEP / 2
            vel = (pos - prev) * 0.992
            prev = pos.copy()
            pos = pos + vel
            pos[:, 1] += grav * dt * dt
            for _it in range(4):
                if len(pos) > 1:
                    d = pos[:, None, :] - pos[None, :, :]
                    dist = np.sqrt((d ** 2).sum(-1)) + 1e-9
                    ov = np.maximum(rr[:, None] + rr[None, :] - dist, 0)
                    np.fill_diagonal(ov, 0)
                    w = 1 / rr ** 2
                    share = w[:, None] / (w[:, None] + w[None, :])
                    pos = pos + ((ov * share / dist)[:, :, None] * d).sum(1) * 0.7
                pos[:, 0] = np.clip(pos[:, 0], jx0 + rr, jx1 - rr)
                floor = pos[:, 1] > jy1 - rr
                pos[:, 1] = np.minimum(pos[:, 1], jy1 - rr)
                prev[floor, 0] += (pos[floor, 0] - prev[floor, 0]) * 0.2      # floor friction
        gone = [x for x in gone if t - x[4] < 0.3]
        if playing and len(pos) > 1:                    # equal numbers touching merge and double
            d = pos[:, None, :] - pos[None, :, :]
            dist = np.sqrt((d ** 2).sum(-1))
            m = np.triu((dist < (rr[:, None] + rr[None, :]) * 1.04) & (val[:, None] == val[None, :]), 1)
            used, new = set(), []
            for i, j in zip(*np.nonzero(m)):
                if i in used or j in used:
                    continue
                used.update((int(i), int(j)))
                v = int(val[i] * 2)
                wi, wj = rr[i] ** 2, rr[j] ** 2
                new.append(((pos[i] * wi + pos[j] * wj) / (wi + wj), v))
                gone += [(int(ids[i]), *pos[i], int(val[i]), t), (int(ids[j]), *pos[j], int(val[j]), t)]
            if used:
                keep = np.array([i not in used for i in range(len(pos))])
                pos, prev, val, rr, ids, born, above = (a[keep] for a in (pos, prev, val, rr, ids, born, above))
                for p, v in new:
                    pos = np.vstack([pos, p])
                    prev = np.vstack([prev, p + [0, 3 * k]])          # a little hop up
                    val = np.append(val, v)
                    rr = np.append(rr, rad(v))
                    ids = np.append(ids, next_id)
                    next_id += 1
                    born = np.append(born, t)
                    above = np.append(above, 0.0)
                    lv = int(math.log2(v))
                    run.ev(step, "pop", p[0] / aw, p[1] / ah, 0.6, 0.8)
                    run.ev(step, "lane", p[0] / aw, p[1] / ah, min(10, lv - 1), 0.5)
                    if v not in reached:
                        reached[v] = step
        # overflow: something resting above the line for a full second
        slow = np.hypot(*(pos - prev).T) < 1.5 * k if len(pos) else np.zeros(0, bool)
        high = (pos[:, 1] - rr < danger) & slow & (t - born > 0.8) if len(pos) else np.zeros(0, bool)
        above = np.where(high, above + STEP, 0.0)
        if len(above) and above.max() > 1.0 and playing:
            overflow_t = t
            if "overflow" not in run.info:
                run.info["overflow"] = step
                run.info["max_before"] = max(reached) if reached else 4
            if stop_step is None:
                run.end = step
        run.states.append((t, pos.astype(np.float32), val.copy(), rr.astype(np.float32), ids.copy(), born.copy(),
                           (dx, held_v, held_id, playing), list(gone), max(reached) if reached else 0,
                           overflow_t))
        step += 1
        if run.end is not None and step > run.end + EXTRA:
            break
        if stop_step is not None and step > stop_step + EXTRA:
            break
        if stop_step is None and step * STEP > max_t:
            break
    run.info.update(reached=reached, n_ids=next_id)
    return run


def simulate_merge(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    tcol, _ = pick_teams(style, rng, options=(6,))
    end_t = duration - HOLD
    choice = None
    for attempt in range(6):
        seed = [int(rng.integers(2**31)), 53]
        gap = float(rng.uniform(0.28, 0.36))     # fast drops: the pile climbs toward the line
        probe = _play_merge(seed, k, aw, ah, gap, end_t * MAX_SPEED)
        reached, over = probe.info["reached"], probe.info.get("overflow")
        wins = [(v, s) for v, s in reached.items() if v >= 64 and MIN_SPEED <= s * STEP / end_t <= MAX_SPEED
                and (over is None or s < over)]
        lose = None
        if over is not None and MIN_SPEED <= over * STEP / end_t <= MAX_SPEED:
            lose = (2 * probe.info["max_before"], over)
        if wins and (lose is None or rng.random() < WIN_P):
            def tense(w):                        # prefer a goal reached as the jar was about to overflow
                close = 0.0 if over is None else min(1.0, (over - w[1]) * STEP / 6.0)
                return abs(math.log(w[1] * STEP / end_t / 1.15)) - 0.05 * math.log2(w[0]) + 0.5 * close
            v, s = min(wins, key=tense)
            choice = (seed, gap, v, s, True)
        elif lose:
            choice = (seed, gap, lose[0], lose[1], False)
        if choice:
            break
    if choice is None:
        raise RuntimeError("merge: could not fit")
    seed, gap, goal, stop, win = choice
    run = _play_merge(seed, k, aw, ah, gap, end_t * MAX_SPEED, stop_step=stop)
    run.end, run.win = stop, win
    info = run.info
    jx0, jy0, jx1, jy1 = info["jar"]
    danger, drop_y = info["danger"], info["drop_y"]
    n_ids = info["n_ids"]
    over_t = stop * STEP

    def color(v):
        return tcol[(int(math.log2(v)) - 1) % len(tcol)]

    bump = Bouncer()

    def rows_of(s):
        t, pos, val, rr, ids, born, held, gone, best, overflow_t = s
        xs, ys, rs = np.zeros(n_ids), np.full(n_ids, -500.0), np.zeros(n_ids)
        cs, al, fl = np.zeros(n_ids), np.zeros(n_ids), np.zeros(n_ids)
        u = np.clip((t - born) / 0.18, 0, 1)
        xs[ids], ys[ids], rs[ids] = pos[:, 0], pos[:, 1], rr * (0.5 + 0.5 * u)
        cs[ids], al[ids], fl[ids] = [color(v) for v in val], 1.0, 1 - u
        ex = np.full(n_ids, -1.0)                       # faces: fresh merges smile, the top of the pile panics
        ex[ids] = np.where(t - born < 0.7, sp.S_HAPPY,
                           np.where(pos[:, 1] - rr < danger + 90 * k, sp.S_SCARED, -1))
        dx, held_v, held_id, playing = held
        if playing and held_id < n_ids:
            xs[held_id], ys[held_id] = dx, drop_y
            rs[held_id] = 34 * k * (1 + 0.30 * (math.log2(held_v) - 1))
            cs[held_id], al[held_id] = color(held_v), 1.0
            ex[held_id] = sp.S_CONFIDENT
        for (i, x, y, v, gt) in gone:
            q = (t - gt) / 0.3
            if 0 <= q < 1:
                xs[i], ys[i] = x, y
                rs[i] = 34 * k * (1 + 0.30 * (math.log2(v) - 1)) * (1 - 0.6 * q)
                cs[i], al[i] = color(v), 1 - q
        return _pack([(xs, ys, rs, cs, al, fl, sp.SLICE, ex)], ox, oy)

    def decor(ctx, s, lang, light, kk):
        t, pos, val, rr, ids, born, held, gone, best, overflow_t = s
        text_rgb = style.rgb("text_color")

        def jar():
            ctx.move_to(ox + jx0 - 8 * kk, oy + jy0 - 20 * kk)
            ctx.line_to(ox + jx0 - 8 * kk, oy + jy1 - 30 * kk)
            ctx.curve_to(ox + jx0 - 8 * kk, oy + jy1 + 8 * kk, ox + jx0 + 20 * kk, oy + jy1 + 8 * kk,
                         ox + jx0 + 40 * kk, oy + jy1 + 8 * kk)
            ctx.line_to(ox + jx1 - 40 * kk, oy + jy1 + 8 * kk)
            ctx.curve_to(ox + jx1 - 20 * kk, oy + jy1 + 8 * kk, ox + jx1 + 8 * kk, oy + jy1 + 8 * kk,
                         ox + jx1 + 8 * kk, oy + jy1 - 30 * kk)
            ctx.line_to(ox + jx1 + 8 * kk, oy + jy0 - 20 * kk)

        _glass(ctx, jar, kk)
        warn = math.exp(-max(0.0, t - overflow_t) * 3) if overflow_t > 0 else 0.0
        ctx.set_source_rgba(*BAD, 0.45 + 0.5 * warn)            # overflow line
        ctx.set_line_width(5 * kk)
        ctx.set_dash([18 * kk, 12 * kk])
        ctx.move_to(ox + jx0, oy + danger)
        ctx.line_to(ox + jx1, oy + danger)
        ctx.stroke()
        ctx.set_dash([])
        dx, held_v, held_id, playing = held
        if playing:                                            # aim line under the held slice
            ctx.set_source_rgba(*text_rgb, 0.25)
            ctx.set_line_width(3 * kk)
            ctx.set_dash([8 * kk, 10 * kk])
            ctx.move_to(ox + dx, oy + drop_y)
            ctx.line_to(ox + dx, oy + jy1)
            ctx.stroke()
            ctx.set_dash([])

    def hud(ctx, s, lang, light, kk):
        t, pos, val, rr, ids, born, held, gone, best, overflow_t = s
        for (x, y), v, r in zip(pos, val, rr):                 # the number sits on the slice's chin
            _label(ctx, int(v), ox + x, oy + y + r * 0.42, r * min(0.62, 1.45 / len(str(v))), style)
        dx, held_v, held_id, playing = held
        if playing:
            hr = 34 * kk * (1 + 0.3 * (math.log2(held_v) - 1))
            _label(ctx, held_v, ox + dx, oy + drop_y + hr * 0.42, hr * 0.6, style)
        _label(ctx, _tx("goal", lang, n=goal), ox + aw / 2, oy + drop_y - 120 * kk, 72 * kk, style, fill=GOLD,
               scale=bump("best", best, t) if best else 1.0)
        if t >= over_t:
            text = f"{goal}!" if win else _tx("overflow", lang)
            _banner(ctx, style, text, width, oy + jy0 + 110 * kk, kk, t - over_t)
            _presenter(ctx, t, over_t, "win" if win else "lose", ox, oy, aw, ah, kk)

    return _timeline("merge", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "merge_jar", "goal": int(goal)}, lanes=11)


# ------------------------------------------------------------------- bricks
B_COLS, B_SPEED = 7, 1500         # columns, ball speed (px/s at 1080 wide)


def _play_bricks(seed, k, aw, ah, mult, max_t):
    rng = np.random.default_rng(seed)
    run = Run()
    bw = aw / B_COLS
    bh = bw * 0.72
    top = 30 * k
    ly = ah - 60 * k
    rows_max = int((ly - 130 * k - top) // bh)
    br = 16 * k
    run.info.update(bw=bw, bh=bh, top=top, ly=ly, rows_max=rows_max, br=br)
    blocks: dict = {}               # (row, col) -> [hp, maxhp, hit time]
    picks: set = set()
    balls = []                      # x, y, vx, vy, state ("home" | "fly" | "back")
    lx, nlx = aw / 2, None
    turn = 0
    pops = []
    note_t = pop_t = -10.0
    shift_t = -10.0

    def new_turn(t):
        nonlocal turn
        turn += 1
        for key in sorted(blocks, reverse=True):
            blocks[(key[0] + 1, key[1])] = blocks.pop(key)
        for key in sorted(picks, reverse=True):
            picks.discard(key)
            picks.add((key[0] + 1, key[1]))
        cols = rng.permutation(B_COLS)
        m = int(rng.integers(2, 6))
        for c in cols[:m]:
            hp = max(1, int(round(turn * mult * rng.uniform(0.7, 1.5))))
            if rng.random() < 0.15:
                hp *= 2
            blocks[(0, int(c))] = [hp, hp, -10.0]
        if rng.random() < 0.85:
            picks.add((0, int(cols[m])))
        return any(r >= rows_max for r, _ in blocks)

    for _ in range(3):
        new_turn(0.0)
    for _ in range(3):
        balls.append([lx, ly, 0.0, 0.0, "home"])
    phase, phase_t, aim = "aim", 0.0, -math.pi / 2
    launched = 0

    def pick_aim():
        low = max((r for r, _ in blocks), default=0)
        cands = [key for key in blocks if key[0] >= low - 1]
        if picks and rng.random() < 0.25:
            cands = list(picks)
        r, c = cands[int(rng.integers(len(cands)))]
        tx, ty = (c + 0.5) * bw + rng.normal(0, bw * 0.2), top + (r + 1) * bh
        a = math.atan2(ty - ly, tx - lx) + rng.normal(0, 0.03)
        return float(np.clip(a, -math.pi + 0.2, -0.2))

    step = 0
    dt = STEP / 3
    sp = B_SPEED * k
    while True:
        t = step * STEP
        live = run.end is None
        if live and phase == "aim" and t - phase_t > 0.35:
            phase, phase_t, launched = "launch", t, 0
            nlx = None
        if live and phase == "launch":
            due = min(len(balls), int((t - phase_t) / 0.06) + 1)
            while launched < due:
                b = balls[launched]
                b[0], b[1], b[2], b[3], b[4] = lx, ly, math.cos(aim) * sp, math.sin(aim) * sp, "fly"
                launched += 1
                if launched == 1:
                    run.ev(step, "bounce", lx / aw, 1.0, 0.5, 0.5)
            if launched == len(balls):
                phase = "fly"
        for _sub in range(3):
            for b in balls:
                if b[4] == "fly":
                    b[0] += b[2] * dt
                    b[1] += b[3] * dt
                    if b[0] < br:
                        b[0], b[2] = br, abs(b[2])
                    elif b[0] > aw - br:
                        b[0], b[2] = aw - br, -abs(b[2])
                    if b[1] < br:
                        b[1], b[3] = br, abs(b[3])
                    row, col = int((b[1] - top) // bh), int(b[0] // bw)
                    done = False
                    for r in (row - 1, row, row + 1):
                        for c in (col - 1, col, col + 1):
                            blk = blocks.get((r, c))
                            if blk is None or done:
                                continue
                            x0, x1 = c * bw + 4 * k, (c + 1) * bw - 4 * k
                            y0, y1 = top + r * bh + 4 * k, top + (r + 1) * bh - 4 * k
                            px, py = min(max(b[0], x0), x1), min(max(b[1], y0), y1)
                            ddx, ddy = b[0] - px, b[1] - py
                            d2 = ddx * ddx + ddy * ddy
                            if d2 >= br * br:
                                continue
                            if d2 < 1e-9:
                                b[3] = -b[3]
                            else:
                                d = math.sqrt(d2)
                                nx, ny = ddx / d, ddy / d
                                vn = b[2] * nx + b[3] * ny
                                if vn < 0:
                                    b[2] -= 2 * vn * nx
                                    b[3] -= 2 * vn * ny
                                b[0], b[1] = px + nx * br, py + ny * br
                            blk[0] -= 1
                            blk[2] = t
                            done = True
                            if t - note_t > 0.06:
                                run.ev(step, "lane", b[0] / aw, b[1] / ah, int(5 * (1 - max(0, blk[0]) / blk[1])), 0.4)
                                note_t = t
                            if blk[0] <= 0:
                                del blocks[(r, c)]
                                pops.append((t, r, c, blk[1]))
                                if t - pop_t > 0.05:
                                    run.ev(step, "pop", b[0] / aw, b[1] / ah, 0.6, 0.7)
                                    pop_t = t
                    for key in list(picks):
                        cx_, cy_ = (key[1] + 0.5) * bw, top + (key[0] + 0.5) * bh
                        if (b[0] - cx_) ** 2 + (b[1] - cy_) ** 2 < (br + 22 * k) ** 2:
                            picks.discard(key)
                            balls.append([cx_, cy_, 0.0, 0.0, "back"])     # the new ball falls home
                            run.ev(step, "spawn", cx_ / aw, cy_ / ah, 0.9, 0.9)
                    if b[3] > 0 and b[1] >= ly:
                        b[1], b[4] = ly, "back"
                        if nlx is None:
                            nlx = float(np.clip(b[0], br * 2, aw - br * 2))
                elif b[4] == "back":
                    goal = nlx if nlx is not None else lx
                    b[1] += (ly - b[1]) * min(1.0, 18 * dt)
                    b[0] += float(np.clip(goal - b[0], -2400 * k * dt, 2400 * k * dt))
                    if abs(goal - b[0]) < 1 and abs(ly - b[1]) < 1 and phase != "launch":
                        b[0], b[4] = goal, "home"
        pops = [p for p in pops if t - p[0] < 0.4]
        if live and phase == "fly" and all(b[4] == "home" for b in balls):
            lx = nlx if nlx is not None else lx
            shift_t = t
            if new_turn(t):
                run.end, run.win = step, False
                run.info["turn"] = turn
                run.ev(step, "implode", 0.5, 0.9, 0.5, 1.0)
            else:
                phase, phase_t = "aim", t
                aim = pick_aim()
        if live and phase == "aim" and step == 0:
            aim = pick_aim()
        run.states.append((t, turn, {key: (v[0], v[1], v[2]) for key, v in blocks.items()}, set(picks),
                           np.array([[b[0], b[1], 1.0 if b[4] != "home" else 0.0] for b in balls], np.float32),
                           lx, phase, aim, shift_t, list(pops), len(balls)))
        step += 1
        if run.end is not None and step > run.end + EXTRA:
            return run
        if step * STEP > max_t:
            run.info["timeout"] = True
            return run


def simulate_bricks(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    tcol, _ = pick_teams(style, rng, options=(4,))
    pal = style.palette_rgb()
    end_t = duration - HOLD
    mult, run, best = 1.0, None, None
    for attempt in range(7):
        seed = [int(rng.integers(2**31)), 59]
        r_ = _play_bricks(seed, k, aw, ah, mult, end_t * MAX_SPEED + 1)
        if r_.end is None:                                     # survived too long: tougher blocks
            mult *= 1.6
            continue
        speed = r_.end * STEP / end_t
        if best is None or abs(math.log(speed / 1.1)) < abs(math.log(best[0] / 1.1)):
            best = (speed, r_)
        if MIN_SPEED <= speed <= MAX_SPEED:
            break
        mult *= 0.7 if speed < MIN_SPEED else 1.4
    if best is None or not MIN_SPEED * 0.8 <= best[0] <= MAX_SPEED * 1.15:
        raise RuntimeError("bricks: could not fit")
    run = best[1]
    info = run.info
    bw, bh, top, ly, rows_max, br = (info[x] for x in ("bw", "bh", "top", "ly", "rows_max", "br"))
    # a goal round, so it can be won: survive it with the blocks one step from the line,
    # or go down one round short of it
    out = info["turn"]
    win = out - 1 > 5 and rng.random() < WIN_P
    goal = out - 1 if win else out + 1
    if win:
        end = next(i for i, st in enumerate(run.states) if st[1] >= goal)
        last = run.states[end]                                 # the round starts with every ball home:
        run.states = run.states[:end + 1] + [(last[0] + (q + 1) * STEP, *last[1:]) for q in range(EXTRA)]
        run.events = [e for e in run.events if e[0] <= end]    # it holds still under the banner
        run.end = end
        run.ev(end, "spawn", 0.5, 0.4, 0.9, 1.4)
    run.win = win
    over_t = run.end * STEP
    n_balls = max(len(s[4]) for s in run.states)
    bump = Bouncer()

    def rows_of(s):
        t, turn, blocks, picks, B, lx, phase, aim, shift_t, pops, nb = s
        xs, ys = np.zeros(n_balls), np.full(n_balls, -500.0)
        al = np.zeros(n_balls)
        xs[: len(B)], ys[: len(B)] = B[:, 0], B[:, 1]
        al[: len(B)] = B[:, 2]
        if len(B) and t < over_t:
            xs[0], ys[0], al[0] = (B[0, 0], B[0, 1], 1.0) if B[0, 2] else (lx, ly - 70 * k, 1.0)
        return _pack([(xs, ys, br * 1.15, tcol[0], al, 0.0, sp.SLICE, sp.S_CONFIDENT)], ox, oy)

    def block_y(r, t, shift_t):
        return top + (r - (1 - min(1.0, (t - shift_t) / 0.25))) * bh

    def decor(ctx, s, lang, light, kk):
        t, turn, blocks, picks, B, lx, phase, aim, shift_t, pops, nb = s
        hi = max([v[1] for v in blocks.values()] + [1])
        text_rgb = style.rgb("text_color")
        close = any(r >= rows_max - 1 for r, _ in blocks)      # one step from the line: it pulses
        ctx.set_source_rgba(*BAD, 0.55 + (0.4 * math.sin(t * 12) ** 2 if close else 0.0))   # a block here ends it
        ctx.set_line_width(5 * kk)
        ctx.set_dash([16 * kk, 12 * kk])
        yl = oy + top + rows_max * bh
        ctx.move_to(ox, yl)
        ctx.line_to(ox + aw, yl)
        ctx.stroke()
        ctx.set_dash([])
        for (r, c), (hp, mx, hitt) in blocks.items():
            y = block_y(r, t, shift_t)
            cr, cg, cb = pal[tcol[1 + min(2, int(3 * mx / (hi + 1)))]] if len(tcol) > 3 else pal[tcol[-1]]
            fl = math.exp(-max(0.0, t - hitt) * 12)
            shake = 3 * kk * fl * math.sin(t * 90)
            _panel(ctx, ox + c * bw + 6 * kk + shake, oy + y + 4 * kk, bw - 12 * kk, bh - 16 * kk, 16 * kk,
                   _lift((cr, cg, cb), 0.5 * fl), 1.0, kk, depth=7)
            _label(ctx, int(hp), ox + (c + 0.5) * bw + shake, oy + y + bh / 2 - 6 * kk, min(58 * kk, bh * 0.5), style,
                   scale=1 + 0.25 * fl)
        for (r, c) in picks:
            y = block_y(r, t, shift_t)
            sp.draw(ctx, sp.PROP, sp.P_COIN, ox + (c + 0.5) * bw, oy + y + bh / 2, 58 * kk * (1 + 0.08 * math.sin(t * 8)),
                    angle=0.15 * math.sin(t * 3 + c))
            _label(ctx, "+1", ox + (c + 0.5) * bw, oy + y + bh / 2, 30 * kk, style, fill=GOLD)
        for (pt, r, c, mx) in pops:
            u = (t - pt) / 0.4
            if 0 <= u < 1:
                y = block_y(r, t, shift_t) + bh / 2
                sz = (bw - 8 * kk) * (1 + 0.5 * u)
                ctx.set_source_rgba(*text_rgb, 0.5 * (1 - u))
                ctx.rectangle(ox + (c + 0.5) * bw - sz / 2, oy + y - sz * 0.36, sz, sz * 0.72)
                ctx.fill()
        pose = sp.H_SHOOT if t < over_t else (sp.H_VICTORY if win else sp.H_SHOCKED)   # the launcher
        sp.draw(ctx, sp.HERO, pose, ox + lx, oy + ly + 52 * kk, 150 * kk, anchor="bottom")
        if phase == "aim" and t < over_t:                      # dotted aim line
            ctx.set_source_rgba(*text_rgb, 0.5)
            for i in range(1, 9):
                d = i * 60 * kk
                ctx.arc(ox + lx + math.cos(aim) * d, oy + ly + math.sin(aim) * d, 5 * kk, 0, TAU)
                ctx.fill()

    def hud(ctx, s, lang, light, kk):
        t, turn, blocks, picks, B, lx, phase, aim, shift_t, pops, nb = s
        _label(ctx, _tx("round_of", lang, n=turn, m=goal), ox + aw / 2, oy - 50 * kk, 54 * kk, style, 0.95,
               scale=bump("turn", turn, t), fill=GOLD if turn >= goal - 1 else WHITE)
        if t < over_t:
            _label(ctx, f"x{nb}", ox + lx, oy + ly + 44 * kk, 34 * kk, style)
        else:
            _banner(ctx, style, _tx("survived" if win else "one_short", lang), width, oy + ah * 0.42, kk,
                    t - over_t)

    return _timeline("bricks", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "bricks_rounds", "rounds": int(out), "goal": int(goal)}, lanes=6)
