"""Daily counting series, "Desafio da contagem #N" (Dec 2026): okra tokens pour into a jar
one at a time, the viewer counts and comments a number, then every token is counted out loud.

The pieces are the game's okra tokens (Dec 2 2026; engine/assets/okra_tokens, sprite kind
TOKEN): a green okra pod on a round colored token. They replaced the okra slices, which read
as colored starfish. Each disc is drawn just inside its physics circle, so neighbours touch
but never cover each other. The count goes row by row from the bottom (reading_order); a
counted token pops and keeps a bright ring (the slices smiled).

Unlike the old "guess" (dozens of slices in clumps: a guess, not a count), this is a count
you can actually win:
- the pour only starts once the title card has moved up (render: hook banner), one token at
  a time, never two together (MIN_GAP), each with its own note: count by eye or by ear;
- the playback is exact (generate.py skips pacing.py's speed ramp for the series), so the
  episode alone decides the tempo, and tokens can't leave the jar: the final count is
  exactly what fell in.
Difficulty grows slowly with the episode number (level()): more tokens and a faster pour;
from #8 on, every third episode is a twist: count only the GOLDEN ones (a metallic gold coin
with a raised ring and a sparkle, never the flat yellow token; the decoys are green, pink,
purple and turquoise only, and they are dimmed when the counting starts).
Before the answer: "Comenta seu número antes da resposta!" with a 3-2-1. At the end the
result, then the end card (generate.py) with the teaser "Amanhã: #N+1".
"""
from __future__ import annotations

import math

import numpy as np

from .. import gametext, sprites as sp
from ..styles import Style
from .arcade import (EXTRA, GOLD, HOLD, INK, STEP, WHITE, Bouncer, Run, _banner, _geometry, _glass, _label, _pack,
                     _presenter, _timeline)
from .base import Timeline

KEY = "contagem"   # the series' rule name (engine/mechanics/__init__.py: SERIES)
TAU = 2 * math.pi
TWIST_FROM, TWIST_EVERY = 8, 3   # golden twist on #8, #11, #14, ...
T_TASK = 2.8       # "CONTE OS QUIABOS!" pops in (render.HOOK_SHRINK: the title card is up by 2.8 s)
T_POUR = 3.0       # first token
RAMP = 1.35        # the pour speeds up: the last gap is the first one / RAMP
MIN_GAP = 0.36     # never more than ~2.8 tokens a second: each one stays countable
T_SETTLE = 1.0     # last token out of the spout -> it has landed: the ask appears
T_ASK = 3.8        # "comment your number before the answer" + 3-2-1, then the counting
T_GAP = 0.15       # counting done -> result banner
COLORS = 4         # a regular episode uses 4 of the 6 token colours
DECOYS = (sp.T_GREEN, sp.T_PINK, sp.T_PURPLE, sp.T_TURQUOISE)   # golden twist: nothing yellow or orange
POP, POP_T = 0.18, 0.30   # a counted token grows up to 18% and settles back in 0.3 s
RING_IN = 0.16     # its ring closes in from wider than the token in 0.16 s, then stays

TEXT = {
    "count_all": {"pt": "CONTE OS QUIABOS!", "es": "¡CUENTA LOS QUIMBOMBÓS!", "en": "COUNT THE OKRAS!"},
    "count_gold": {"pt": "CONTE SÓ OS DOURADOS!", "es": "¡CUENTA SOLO LOS DORADOS!",
                   "en": "COUNT ONLY THE GOLDEN ONES!"},
    "ask": {"pt": "Comenta seu número\nantes da resposta!", "es": "¡Comenta tu número\nantes de la respuesta!",
            "en": "Comment your number\nbefore the answer!"},
    "result_all": {"pt": "{n} QUIABOS!", "es": "¡{n} QUIMBOMBÓS!", "en": "{n} OKRAS!"},
    "result_gold": {"pt": "{n} DOURADOS!", "es": "¡{n} DORADOS!", "en": "{n} GOLDEN!"},
}


def _t(key: str, lang: str, **kw) -> str:
    return TEXT[key].get(lang, TEXT[key]["pt"]).format(**kw)


def level(episode: int) -> dict:
    """What episode N asks: `target` tokens to count (all of them, or only the golden ones),
    `decoys` that don't count, `rate` = tokens a second at the end of the pour."""
    n = max(1, int(episode))
    e = n - 1
    golden = n >= TWIST_FROM and (n - TWIST_FROM) % TWIST_EVERY == 0
    count = min(40, 18 + int(e * 0.6))
    rate = min(2.4, 1.25 + 0.03 * e)
    if golden:
        target = max(10, round(count * 0.6))
        decoys = round(target * min(1.5, 0.9 + 0.02 * (n - TWIST_FROM)))
    else:
        target, decoys = count, 0
    return {"episode": n, "golden": golden, "target": target, "decoys": decoys,
            "total": target + decoys, "rate": rate}


def count_time(target: int) -> float:
    """Seconds the counting-out-loud takes."""
    return float(np.clip(0.22 * target, 3.5, 7.5))


def _gaps(total: int, rate: float, stretch: float = 1.0) -> np.ndarray:
    """Seconds between tokens: from RAMP/rate down to 1/rate (the pour speeds up)."""
    if total < 2:
        return np.zeros(0)
    return np.maximum(np.linspace(RAMP / rate, 1.0 / rate, total - 1) * stretch, MIN_GAP)


def _fixed(lv: dict) -> float:
    return T_POUR + T_SETTLE + T_ASK + count_time(lv["target"]) + T_GAP + HOLD


def natural_duration(episode: int) -> float:
    """Video seconds episode N needs at its own tempo (the planner clamps it to duration_range)."""
    lv = level(episode)
    return _fixed(lv) + float(_gaps(lv["total"], lv["rate"]).sum())


def pour_schedule(lv: dict, duration: float, rng) -> np.ndarray:
    """When each token leaves the spout. A video longer than the episode needs pours a bit
    slower (early episodes: easier), never two tokens closer than MIN_GAP."""
    nat = _gaps(lv["total"], lv["rate"])
    avail = duration - _fixed(lv)
    gaps = _gaps(lv["total"], lv["rate"], avail / nat.sum() if nat.sum() > 0 else 1.0)
    jit = rng.uniform(-0.12, 0.12, len(gaps)) * gaps
    gaps = np.maximum(gaps + (jit - jit.mean()), MIN_GAP)          # a human touch, same total
    return T_POUR + np.concatenate([[0.0], np.cumsum(gaps)])


def pick_tokens(lv: dict, rng) -> tuple[np.ndarray, np.ndarray]:
    """Which token each of the episode's pieces is (sprite TOKEN pose), and which ones count.
    Regular episode: 4 of the 6 colours, every piece counts. Golden twist: `target` golden
    coins among decoys that can never pass for gold (green, pink, purple, turquoise)."""
    total, target = lv["total"], lv["target"]
    counts = np.ones(total, bool)
    if lv["golden"]:
        counts[:] = False
        counts[rng.choice(total, target, replace=False)] = True
        tok = np.where(counts, sp.T_GOLD, rng.choice(DECOYS, total))
    else:
        tok = rng.choice(rng.permutation(sp.T_GOLD)[:COLORS], total)    # poses 0..5: the coloured tokens
    return tok.astype(int), counts


def reading_order(p: np.ndarray, r: np.ndarray) -> np.ndarray:
    """Order to count the pile in: row by row from the bottom, alternating left->right and
    right->left, so the ring moves on like an eye reading the jar and never jumps around.
    p: (n, 2) positions (y down), r: radii. Returns indices into p."""
    rows, cur, y0 = [], [], 0.0
    tol = 0.9 * float(np.median(r)) if len(r) else 1.0     # rows of touching tokens are ~1.7 r apart
    for i in np.argsort(-p[:, 1], kind="stable"):
        if cur and p[i, 1] < y0 - tol:
            rows.append(cur)
            cur = []
        if not cur:
            y0 = p[i, 1]
        cur.append(int(i))
    if cur:
        rows.append(cur)
    return np.array([i for j, row in enumerate(rows) for i in sorted(row, key=lambda i: p[i, 0], reverse=bool(j % 2))],
                    int)


def pop_scale(since) -> np.ndarray:
    """Size of a token `since` seconds after it was counted (negative: not yet): a quick pop."""
    u = np.clip(np.asarray(since, float) / POP_T, 0, 1)
    return 1 + POP * np.sin(np.pi * u)


def _ring(ctx, x, y, r, since, kk):
    """Bright rim of a counted token: closes in from wider than the token, then stays on its
    edge (inside the gap to the neighbours), with a dark halo so it shows on any colour."""
    if since < 0:
        return
    u = min(1.0, since / RING_IN)
    rad = r * (0.93 + 0.5 * (1 - u) ** 2)
    a = min(1.0, since / 0.06)
    w = r * 0.15
    ctx.new_path()
    ctx.arc(x, y, rad, 0, TAU)
    ctx.set_source_rgba(*INK, 0.6 * a)
    ctx.set_line_width(w + 4 * kk)
    ctx.stroke_preserve()
    ctx.set_source_rgba(1, 1, 1, 0.95 * a)
    ctx.set_line_width(w)
    ctx.stroke()


def _twinkle(ctx, x, y, size, alpha):
    """Four-point sparkle: marks the golden tokens."""
    if alpha <= 0.02 or size < 2:
        return
    s, w = size, size * 0.24
    ctx.move_to(x, y - s)
    for dx, dy, ex, ey in ((w, -w, s, 0), (w, w, 0, s), (-w, w, -s, 0), (-w, -w, 0, -s)):
        ctx.line_to(x + dx, y + dy)
        ctx.line_to(x + ex, y + ey)
    ctx.close_path()
    ctx.set_source_rgba(1, 1, 1, alpha)
    ctx.fill()


def simulate_series(style: Style, rng, *, width, height, fps, duration, episode: int = 1) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    lv = level(episode)
    golden, total, target = lv["golden"], lv["total"], lv["target"]
    srng = np.random.default_rng([int(rng.integers(2**31)), 91])
    tok, counts = pick_tokens(lv, srng)
    is_gold = counts if golden else np.zeros(total, bool)
    col = (len(style.palette_rgb()) + tok).astype(float)    # the tokens' own colours (meta extra_colors)

    jx0, jx1 = aw * 0.17, aw * 0.83                         # narrower than "guess": a taller pile
    jy0, jy1 = ah * 0.27, ah - 24 * k
    spout_y = jy0 - 70 * k
    grav = 2600 * k
    # big tokens, easy to tell apart on a phone; a bit smaller when many have to fit
    rr_all = (float(np.clip(46 - 0.25 * (total - 18), 36, 46)) + srng.uniform(-1.5, 1.5, total)) * k
    sph = float(srng.uniform(0, TAU))

    def spout_x(t):
        return aw / 2 + (jx1 - jx0) * 0.4 * math.sin(sph + t * 1.3)

    drops = pour_schedule(lv, duration, srng)
    t_last = float(drops[-1])
    t_ask = t_last + T_SETTLE
    c0 = t_ask + T_ASK
    ct = count_time(target)

    run = Run()
    run.win = True
    pos, prev, rr = np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0)
    count_t = np.full(total, np.inf)
    di, step = 0, 0
    for j in range(3):                                      # 3-2-1 ticks
        run.ev(int(round((t_ask + 0.8 + j) / STEP)), "lane", 0.5, 0.5, 2, 0.5)
    while True:
        t = step * STEP
        while di < total and drops[di] <= t + 1e-9:
            sx = spout_x(drops[di])
            pos = np.vstack([pos, [sx, spout_y]])
            prev = np.vstack([prev, [sx + srng.normal(0, 1.5 * k), spout_y - 3 * k]])
            rr = np.append(rr, rr_all[di])
            # one note per token (golden ones ring higher): you can count by ear too
            run.ev(step, "lane", sx / aw, 0.2, (4 + di % 2) if is_gold[di] else di % 3, 0.35)
            di += 1
        for _ in range(2):                                  # same jar physics as "guess"
            vel = (pos - prev) * 0.99
            prev = pos.copy()
            pos = pos + vel
            pos[:, 1] += grav * (STEP / 2) ** 2
            for _it in range(3):
                if len(pos) > 1:
                    d = pos[:, None, :] - pos[None, :, :]
                    dist = np.sqrt((d ** 2).sum(-1)) + 1e-9
                    ov = np.maximum(rr[:, None] + rr[None, :] - dist, 0)
                    np.fill_diagonal(ov, 0)
                    pos = pos + ((ov * 0.5 / dist)[:, :, None] * d).sum(1) * 0.7
                pos[:, 0] = np.clip(pos[:, 0], jx0 + rr, jx1 - rr)       # nothing ever leaves the jar
                floor = pos[:, 1] > jy1 - rr
                pos[:, 1] = np.minimum(pos[:, 1], jy1 - rr)
                prev[floor, 0] += (pos[floor, 0] - prev[floor, 0]) * 0.2
        if t >= c0 and run.end is None:
            idx = np.flatnonzero(counts)
            order = idx[reading_order(pos[idx], rr[idx])]                  # bottom row first, snaking up
            sched = c0 + ct * (np.arange(1, len(order) + 1) / len(order)) ** 0.8   # speeds up
            count_t[order] = sched
            note_t = -10.0
            for i, ts in enumerate(sched):
                if ts - note_t > 0.045 or i == len(sched) - 1:
                    run.ev(int(round(ts / STEP)), "lane", 0.5, 0.5, min(5, 6 * i // len(sched)), 0.4)
                    note_t = ts
            run.end = int(round((sched[-1] + T_GAP) / STEP))
            run.ev(run.end, "spawn", 0.5, 0.4, 0.9, 1.4)
        run.states.append((t, pos.astype(np.float32), int((count_t <= t).sum())))
        step += 1
        if run.end is not None and step > run.end + EXTRA:
            break

    over_t = run.end * STEP
    bump = Bouncer()
    sparkle = srng.uniform(0, TAU, total)
    # the presenter stands by the jar's left wall (feet at 74% of the arena): a tall pile
    # there must never hide behind him, so he steps up onto it
    near = pos[:, 0] < jx0 + 3 * rr.max()
    pile_top = float((pos[near, 1] - rr[near]).min()) if near.any() else ah
    lift = max(0.0, ah * 0.74 - (pile_top - 12 * k))

    def rows_of(s):
        t, P, counted = s
        m = len(P)
        xs, ys = np.zeros(total), np.full(total, -500.0)
        xs[:m], ys[:m] = P[:, 0], P[:, 1]
        al = (np.arange(total) < m).astype(float)
        if golden:                                          # the counting starts: the rest step back
            dim = float(np.clip((t - (c0 - 0.4)) / 0.4, 0, 1))
            al = al * np.where(is_gold, 1.0, 1.0 - 0.6 * dim)
        since = t - count_t                                 # -inf: not counted yet
        fl = 0.6 * np.clip(1 - since / POP_T, 0, 1) * (since >= 0)     # counted: a white flash and a pop
        return _pack([(xs, ys, rr_all * pop_scale(since), col, al, fl, sp.TOKEN, tok)], ox, oy)

    def decor(ctx, s, lang, light, kk):
        t = s[0]

        def jar():                                          # the same jar as "guess"
            ctx.move_to(ox + jx0 - 8 * kk, oy + jy0 - 20 * kk)
            ctx.line_to(ox + jx0 - 8 * kk, oy + jy1 - 30 * kk)
            ctx.curve_to(ox + jx0 - 8 * kk, oy + jy1 + 8 * kk, ox + jx0 + 20 * kk, oy + jy1 + 8 * kk,
                         ox + jx0 + 40 * kk, oy + jy1 + 8 * kk)
            ctx.line_to(ox + jx1 - 40 * kk, oy + jy1 + 8 * kk)
            ctx.curve_to(ox + jx1 - 20 * kk, oy + jy1 + 8 * kk, ox + jx1 + 8 * kk, oy + jy1 + 8 * kk,
                         ox + jx1 + 8 * kk, oy + jy1 - 30 * kk)
            ctx.line_to(ox + jx1 + 8 * kk, oy + jy0 - 20 * kk)

        _glass(ctx, jar, kk)
        a = 1.0 - float(np.clip((t - t_last - 0.4) / 0.5, 0, 1))    # the spout leaves after the pour
        if a > 0.01:
            sx, by = ox + spout_x(t), oy + spout_y - 26 * kk
            ctx.move_to(sx - 52 * kk, by - 44 * kk)
            ctx.line_to(sx + 52 * kk, by - 44 * kk)
            ctx.line_to(sx + 26 * kk, by)
            ctx.line_to(sx - 26 * kk, by)
            ctx.close_path()
            ctx.set_source_rgba(*style.rgb("accent"), 0.9 * a)
            ctx.fill_preserve()
            ctx.set_source_rgba(0.13, 0.06, 0.17, 0.85 * a)
            ctx.set_line_width(6 * kk)
            ctx.stroke()

    def hud(ctx, s, lang, light, kk):
        t, P, counted = s
        for i in np.flatnonzero(count_t[:len(P)] <= t):     # counted ones keep a bright ring
            since = t - count_t[i]
            _ring(ctx, ox + P[i, 0], oy + P[i, 1], rr_all[i] * float(pop_scale(since)), since, kk)
        if golden:
            for i in np.flatnonzero(is_gold[:len(P)]):
                r = rr_all[i]
                tw = 0.55 + 0.45 * math.sin(t * 7 + sparkle[i])
                _twinkle(ctx, ox + P[i, 0] + r * 0.62, oy + P[i, 1] - r * 0.62, r * 0.5 * (0.6 + 0.4 * tw),
                         0.95 * tw)
        y = oy + spout_y - 112 * kk
        if t < c0 or (counted == 0 and t < over_t):
            if t >= T_TASK:                                  # the task, once the title card is up
                text = _t("count_gold" if golden else "count_all", lang)
                u = min(1.0, (t - T_TASK) / 0.2)
                _label(ctx, text, ox + aw / 2, y, gametext.fit(ctx, text, 70 * kk, aw * 0.94), style, u,
                       scale=1 + 0.25 * math.exp(-(t - T_TASK) * 8) + 0.03 * math.sin(t * 5),
                       fill=GOLD if golden else WHITE)
        elif t < over_t:
            _label(ctx, counted, ox + aw / 2, y, 120 * kk, style, scale=bump("n", counted, t),
                   fill=GOLD if golden else WHITE)
        else:
            _banner(ctx, style, _t("result_gold" if golden else "result_all", lang, n=target), width, y, kk,
                    t - over_t)
        if t_ask <= t < c0 + 0.3:                            # the comment ask, BEFORE the answer
            from ..render import draw_hook_card               # local import: avoids a cycle
            a = min(1.0, (t - t_ask) / 0.25) * (1.0 - float(np.clip((t - c0) / 0.3, 0, 1)))
            pop = 1.0 + 0.15 * max(0.0, 1.0 - (t - t_ask) / 0.3)
            draw_hook_card(ctx, _t("ask", lang), style, width, height, a, big=True, scale=0.82 * pop, y_frac=0.37)
            if t_ask + 0.8 <= t < c0:
                since = (t - t_ask - 0.8) % 1.0
                _label(ctx, str(3 - int((t - t_ask - 0.8) // 1.0)), width / 2, oy + ah * 0.495, 160 * kk, style,
                       a, scale=1 + 0.4 * math.exp(-since * 8), fill=GOLD)
        _presenter(ctx, t, over_t, "show", ox, oy - lift, aw, ah, kk, think_from=t_ask)

    return _timeline(KEY, style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "count_series", "episode": lv["episode"], "golden": golden, "count": int(target),
                      "tokens": int(total), "pour_rate": round(lv["rate"], 2), "ask_at": round(t_ask, 2),
                      "count_at": round(c0, 2), "answer_at": round(over_t, 2),
                      # thumbnail mid-pour: a full jar on the cover would let people count it paused
                      "cover_at": round(T_POUR + 0.45 * (t_last - T_POUR), 2),
                      "hook_banner": True, "extra_colors": [list(c) for c in sp.TOKEN_RGB]}, lanes=6)
