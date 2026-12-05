"""Daily counting series, "Desafio da contagem #N" (Dec 2026): okra tokens burst out of a
spout into a jar, bounce around and knock into each other; the viewer counts and comments a
number. The answer is never shown: people compare their numbers in the comments instead.

The pieces are the game's okra tokens (Dec 2 2026; engine/assets/okra_tokens, sprite kind
TOKEN): a green okra pod on a round colored token. Each disc is drawn just inside its physics
circle, so neighbours touch but never cover each other once they settle.

Challenging from episode #1 (the creator, Dec 2 2026: counting 18 slow tokens one at a time
"não tem graça nenhuma"):
- the spout fires BURSTS of 2-5 tokens at once (more later), fanned out, so several are in
  the air together;
- they bounce (restitution BOUNCE): off the floor, the walls and each other, for a while,
  before the pile settles; no note per token, so nobody counts by ear;
- tokens can't leave the jar, so the count is exactly what fell in (meta "count", for us).
Difficulty grows with the episode number (level()): more tokens, bigger bursts, less time
between them; from #8 on, every third episode is a twist: count only the GOLDEN ones (a
metallic gold coin, never the flat yellow token; the decoys are green, pink, purple and
turquoise only). After the last burst has calmed down: "Quantos caíram? Comenta seu número!"
stays up to the end card, and under it every token that counts pops with a ring and a "blim",
row by row (the creator loves that finale), but no number and no result are ever shown. The
end card (generate.py) invites people back with a phrase that changes every episode, never
an episode number ("#2" read as noise to viewers).
"""
from __future__ import annotations

import math

import numpy as np

from .. import gametext, sprites as sp
from ..styles import Style
from .arcade import EXTRA, GOLD, HOLD, STEP, WHITE, Run, _geometry, _glass, _label, _pack, _presenter, _timeline
from ..hooks import series_cta
from .base import Timeline

KEY = "contagem"   # the series' rule name (engine/mechanics/__init__.py: SERIES)
TAU = 2 * math.pi
# what each episode counts, in turn (Dec 2 2026: "seria divertido contar mocassins, contar jilós,
# contar maxixes"): the okra tokens, then only the maxixes among them, the okra life cycle, only
# the moccasins, only the jilós, only the flowers, only the Quiabos in sunglasses, only the golden.
# "all" variants count every piece; the others hide the targets among decoys that are never the same piece
CYCLE = ("classic", "maxixe", "life", "mocassim", "jilo", "flor", "oculos", "gold")
ONLY_SHARE = 0.40  # an "only the X" episode: this share of the pieces counts (Dec 4 2026: was 0.45)
# "only" episodes (Dec 4 2026, every comment got it right): part of the decoys come in the colours
# closest to the target's own disc, so the colour alone never gives it away and you have to look
# at the piece (never the same piece: a pink okra next to the pink flower, purple and turquoise
# okras next to the blue Jiló...). Their share grows with the episode (level()["near"]). The
# moccasins also only come in the decoys' own colours. The golden twist keeps its decoys.
LOOKALIKE = {"maxixe": (sp.T_PINK, sp.T_ORANGE), "jilo": (sp.T_PURPLE, sp.T_TURQUOISE),
             "flor": (sp.T_PINK,), "oculos": (sp.T_TURQUOISE, sp.T_LIFE[5])}
T_TASK = 2.8       # "CONTE OS QUIABOS!" pops in (render.HOOK_SHRINK: the title card is up by 2.8 s)
T_POUR = 3.0       # first burst
T_CALM = 2.6       # last burst -> the pile has (almost) stopped bouncing: the ask appears
T_PRE = 1.6        # the ask alone on screen, then the counting starts under it
T_GAP = 0.4        # counting done -> end card
POP, POP_T = 0.18, 0.30   # a counted token grows up to 18% and settles back in 0.3 s
RING_IN = 0.16     # its ring closes in from wider than the token in 0.16 s, then stays
MIN_GAP = 0.55     # bursts never closer than this (a burst must read as one)
COLORS = 4         # a regular episode uses 4 of the 6 token colours
DECOYS = (sp.T_GREEN, sp.T_PINK, sp.T_PURPLE, sp.T_TURQUOISE)   # golden twist: nothing yellow or orange
BOUNCE = 0.8       # restitution token-token and floor: several visible bounces, then the pile settles
WALL = 0.88        # the walls are bouncier: tokens ricochet across the jar
ITERS, PUSH = 3, 0.8   # overlap passes per half step (more passes: a stiffer, less overlapping pile)
SOUND_GAP = 0.07   # impact notes never closer than this (and never one per token)

# per variant: the task while they fall, and the ask once they have landed (pt-BR series; es/en
# kept for the classic one only, the rest fall back to Portuguese)
TASK = {
    "classic": {"pt": "CONTE OS QUIABOS!", "es": "¡CUENTA LOS QUIMBOMBÓS!", "en": "COUNT THE OKRAS!"},
    "maxixe": {"pt": "CONTE SÓ OS MAXIXES!"},
    "life": {"pt": "CONTE TODAS AS FICHAS!"},
    "mocassim": {"pt": "CONTE SÓ OS MOCASSINS!"},
    "jilo": {"pt": "CONTE SÓ OS JILÓS!"},
    "flor": {"pt": "CONTE SÓ AS FLORES!"},
    "oculos": {"pt": "CONTE OS QUIABOS DE ÓCULOS!"},
    "gold": {"pt": "CONTE SÓ OS DOURADOS!", "es": "¡CUENTA SOLO LOS DORADOS!", "en": "COUNT ONLY THE GOLDEN ONES!"},
}
ASK = {
    "classic": {"pt": "Quantos caíram?", "es": "¿Cuántos cayeron?", "en": "How many fell in?"},
    "maxixe": {"pt": "Quantos maxixes?"},
    "life": {"pt": "Quantas fichas caíram?"},
    "mocassim": {"pt": "Quantos mocassins?"},
    "jilo": {"pt": "Quantos jilós?"},
    "flor": {"pt": "Quantas flores?"},
    "oculos": {"pt": "Quantos de óculos?"},
    "gold": {"pt": "Quantos dourados?", "es": "¿Cuántos dorados?", "en": "How many golden?"},
}
COMMENT = {"pt": "Comenta seu número!", "es": "¡Comenta tu número!", "en": "Comment your number!"}


def _t(table: dict, variant: str, lang: str) -> str:
    return table[variant].get(lang, table[variant]["pt"])


def variant_of(episode: int) -> str:
    """What episode N counts (CYCLE, in turn)."""
    return CYCLE[(max(1, int(episode)) - 1) % len(CYCLE)]


def level(episode: int) -> dict:
    """What episode N asks: its `variant` (what to count), `target` pieces that count, `decoys`
    that don't, bursts of 2..`burst` pieces every ~`gap` seconds, and the share of decoys that
    look closer to the target (`near`, LOOKALIKE).
    Dec 4 2026, every comment got it right: one clear step harder (was 30 pieces + 0.8 a day up to
    56, bursts of 2-4 growing to 6, a burst every 1.25 s down to 0.8 s): 38 pieces + 0.6 a day, still
    up to 56 (more squeezes the pile), bursts of 2-5 growing to 7, a burst every 1.05 s down to 0.8 s
    (a burst still reads as one)."""
    n = max(1, int(episode))
    e = n - 1
    variant = variant_of(n)
    count = min(56, 38 + int(e * 0.6))
    burst = min(7, 5 + e // 12)
    gap = max(0.8, 1.05 - 0.01 * e)
    near = min(0.6, 0.35 + 0.01 * e)
    if variant in ("classic", "life"):
        target, decoys = count, 0
    else:
        target = max(12, round(count * ONLY_SHARE))
        decoys = count - target
    return {"episode": n, "variant": variant, "golden": variant == "gold", "target": target, "decoys": decoys,
            "total": target + decoys, "burst": burst, "gap": gap, "near": near}


def burst_sizes(lv: dict, rng) -> list[int]:
    """How many tokens each burst fires (2..burst), adding up to the episode's total."""
    sizes, left = [], lv["total"]
    while left > 0:
        s = int(rng.integers(2, lv["burst"] + 1))
        if left - s == 1:                      # never a lonely token at the end
            s += 1
        sizes.append(min(s, left))
        left -= sizes[-1]
    return sizes


def count_time(target: int) -> float:
    """Seconds the closing count takes (one blim per token, speeding up; no number on screen)."""
    return float(np.clip(0.22 * target, 3.5, 7.5))


def _fixed(lv: dict) -> float:
    return T_POUR + T_CALM + T_PRE + count_time(lv["target"]) + T_GAP + HOLD


def natural_duration(episode: int) -> float:
    """Video seconds episode N needs at its own tempo (the planner clamps it to duration_range)."""
    lv = level(episode)
    bursts = math.ceil(lv["total"] / ((2 + lv["burst"]) / 2))
    return round(_fixed(lv) + (bursts - 1) * lv["gap"], 1)


def burst_schedule(lv: dict, sizes: list[int], duration: float, rng) -> np.ndarray:
    """When each burst fires. A longer video spreads the bursts a little (never more than 1.5x)
    and keeps the ask up longer; a shorter one tightens them (never under MIN_GAP)."""
    m = len(sizes)
    if m < 2:
        return np.array([T_POUR])
    avail = duration - _fixed(lv)
    stretch = float(np.clip(avail / ((m - 1) * lv["gap"]), MIN_GAP / lv["gap"], 1.5))
    gaps = np.full(m - 1, lv["gap"] * stretch)
    jit = rng.uniform(-0.18, 0.18, m - 1) * gaps
    gaps = np.maximum(gaps + (jit - jit.mean()), MIN_GAP)
    return T_POUR + np.concatenate([[0.0], np.cumsum(gaps)])


def pick_tokens(lv: dict, rng) -> tuple[np.ndarray, np.ndarray]:
    """Which token each of the episode's pieces is (sprite TOKEN pose), and which ones count.
    classic: 4 of the 6 okra token colours, all count. life: the okra life cycle, all count.
    The "only" variants hide `target` pieces among decoys that are never the same piece: maxixes,
    jilós or moccasins among okra tokens; flowers or the Quiabo in sunglasses among the other
    life-cycle tokens; golden coins among decoys that can never pass for gold. A share
    lv["near"] of the decoys wears the colours closest to the target's (LOOKALIKE)."""
    total, target, v = lv["total"], lv["target"], lv["variant"]
    counts = np.ones(total, bool)
    okra = rng.permutation(sp.T_GOLD)[:COLORS]               # poses 0..5: the coloured okra tokens
    if v == "classic":
        return rng.choice(okra, total).astype(int), counts
    if v == "life":
        return rng.choice(np.array(sp.T_LIFE), total).astype(int), counts
    counts[:] = False
    counts[rng.choice(total, target, replace=False)] = True
    n = int(counts.sum())
    if v == "gold":
        decoy, hit = rng.choice(DECOYS, total), np.full(n, sp.T_GOLD)
    elif v in ("maxixe", "jilo", "mocassim"):
        decoy = rng.choice(okra, total)
        hit = {"maxixe": np.full(n, sp.T_MAXIXE), "jilo": np.full(n, sp.T_JILO),
               # a moccasin on one of the decoys' own colours: the disc never gives it away
               "mocassim": np.array(sp.T_MOC)[rng.choice(okra, n)]}[v]
    else:                                                    # flor, oculos: among the life cycle
        others = [t for t in sp.T_LIFE if t != sp.T_LIFE[3]]
        decoy = rng.choice(np.array(others), total)
        hit = np.full(n, sp.T_LIFE[3]) if v == "flor" else rng.choice(np.array([sp.T_MINI, sp.T_MOCASSIM]), n)
    if v in LOOKALIKE:                                       # look-alike colours, never the same piece
        near = rng.random(total) < lv.get("near", 0.0)
        decoy = np.where(near, rng.choice(np.array(LOOKALIKE[v]), total), decoy)
    tok = decoy.copy()
    tok[counts] = hit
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
    ctx.set_source_rgba(0.13, 0.06, 0.17, 0.6 * a)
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
    golden, total, target, variant = lv["golden"], lv["total"], lv["target"], lv["variant"]
    only = variant not in ("classic", "life")               # targets hidden among decoys
    srng = np.random.default_rng([int(rng.integers(2**31)), 92])
    tok, counts = pick_tokens(lv, srng)
    is_gold = counts if golden else np.zeros(total, bool)
    is_target = counts if only else np.ones(total, bool)
    shown = list(dict.fromkeys(tok[counts].tolist()))[:2]   # the target's look(s), shown beside the task
    col = (len(style.palette_rgb()) + tok).astype(float)    # the tokens' own colours (meta extra_colors)

    jx0, jx1 = aw * 0.12, aw * 0.88                         # a wide jar: room to bounce around
    jy0, jy1 = ah * 0.27, ah - 24 * k
    spout_y = jy0 - 70 * k
    grav = 2600 * k
    r0 = float(np.clip(44 - 0.25 * (total - 30), 34, 44))
    across = (jx1 - jx0) / (2 * r0 * k)                    # how many tokens fit side by side on the floor
    if across % 1 > 0.45:
        # almost one more: a falling token wedges into the floor row and squeezes it against a wall
        # (visible discs overlapping, Dec 4 2026); a touch bigger instead, so the row fits with room
        r0 = (jx1 - jx0) / (2 * (math.floor(across) + 0.25) * k)
    rr_all = (r0 + srng.uniform(-1.5, 1.5, total)) * k
    vmax = 2600 * k                                          # nothing ever flies off the screen
    sph = float(srng.uniform(0, TAU))

    def spout_x(t):
        return aw / 2 + (jx1 - jx0) * 0.33 * math.sin(sph + t * 1.1)

    sizes = burst_sizes(lv, srng)
    fire = burst_schedule(lv, sizes, duration, srng)
    t_last = float(fire[-1])
    t_ask = t_last + T_CALM
    c0 = t_ask + T_PRE                                       # the closing count starts under the ask
    end_t = duration - HOLD                                  # exact tempo: the story ends HOLD before the video
    ct = float(np.clip(end_t - T_GAP - c0, 1.5, count_time(target)))

    run = Run()
    run.win = True
    run.end = int(round(end_t / STEP))
    pos, vel, rr = np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0)
    queue = []                                               # (time, token index, x, y, vx, vy)
    di = 0
    for b, (tb, s) in enumerate(zip(fire, sizes)):
        sx = spout_x(tb)
        fan = np.linspace(-1, 1, s) if s > 1 else np.zeros(1)
        for j in range(s):
            # a fan out of the spout: some go up and arc over, some shoot sideways, all at once
            queue.append((tb + j * 0.035, di, sx + fan[j] * 30 * k, spout_y - srng.uniform(0, 20) * k,
                          (fan[j] * 520 + srng.normal(0, 90)) * k, -srng.uniform(300, 900) * k))
            di += 1
        run.ev(int(round(tb / STEP)), "spawn", sx / aw, 0.15, 0.5, 0.9)
    queue.sort()
    order = [q[1] for q in queue]                            # state row -> token index
    count_t = np.full(total, np.inf)                         # when each token is counted (by token index)
    counted_yet = False
    qi, step, last_sound = 0, 0, -1.0
    dt = STEP / 2
    while step <= run.end + EXTRA:
        t = step * STEP
        while qi < len(queue) and queue[qi][0] <= t + 1e-9:
            _, i, x, y, vx, vy = queue[qi]
            pos = np.vstack([pos, [x, y]])
            vel = np.vstack([vel, [vx, vy]])
            rr = np.append(rr, rr_all[i])
            qi += 1
        hit = 0.0
        hit_x = 0.5
        # the last burst has had its bounces: the pile calms down and freezes, ready to be counted
        settle = t >= t_ask - 0.8
        bounce = 0.0 if settle else BOUNCE
        for _ in range(2):
            vel[:, 1] += grav * dt * (0.15 if settle else 1.0)   # settled: barely any weight, so the pile loosens
            pos = pos + vel * dt
            if len(pos) > 1:                                 # token-token: bounce off each other
                d = pos[:, None, :] - pos[None, :, :]
                dist = np.sqrt((d ** 2).sum(-1)) + 1e-9
                ov = np.maximum(rr[:, None] + rr[None, :] - dist, 0)
                np.fill_diagonal(ov, 0)
                nrm = d / dist[:, :, None]
                vn = ((vel[:, None, :] - vel[None, :, :]) * nrm).sum(-1)
                imp = np.where((ov > 0) & (vn < 0), -(1 + bounce) * vn / 2, 0.0)
                vel = vel + (imp[:, :, None] * nrm).sum(1)
                if imp.max() * dt > 0:
                    a, b2 = np.unravel_index(int(imp.argmax()), imp.shape)
                    if imp[a, b2] > hit:
                        hit, hit_x = float(imp[a, b2]), float(pos[a, 0] / aw)
                for _it in range(ITERS * (3 if settle else 1)):   # then push apart what still overlaps
                    d = pos[:, None, :] - pos[None, :, :]
                    dist = np.sqrt((d ** 2).sum(-1)) + 1e-9
                    ov = np.maximum(rr[:, None] + rr[None, :] - dist, 0)
                    np.fill_diagonal(ov, 0)
                    pos = pos + ((ov * 0.5 / dist)[:, :, None] * d).sum(1) * PUSH
            # walls (nothing ever leaves the jar) and floor
            lo, hi = jx0 + rr, jx1 - rr
            left, right = pos[:, 0] < lo, pos[:, 0] > hi
            pos[:, 0] = np.clip(pos[:, 0], lo, hi)
            vel[left, 0] = np.abs(vel[left, 0]) * WALL
            vel[right, 0] = -np.abs(vel[right, 0]) * WALL
            floor = pos[:, 1] > jy1 - rr
            if floor.any():
                fall = np.where(floor, vel[:, 1], 0.0)
                if fall.max() > hit:
                    hit, hit_x = float(fall.max()), float(pos[int(fall.argmax()), 0] / aw)
            pos[:, 1] = np.minimum(pos[:, 1], jy1 - rr)
            vel[floor, 1] = -np.abs(vel[floor, 1]) * bounce
            vel[floor, 0] *= 0.94                            # floor friction
            # tiny bounces die out, so the pile comes to rest instead of jittering
            slow = np.hypot(vel[:, 0], vel[:, 1]) < 45 * k
            vel[slow] *= 0.85
            vel *= 0.8 if settle else 0.9993
            sp_ = np.hypot(vel[:, 0], vel[:, 1])
            fast = sp_ > vmax
            vel[fast] *= (vmax / sp_[fast])[:, None]
        # a soft marimba note on the strongest impact, never one per token
        if hit > 380 * k and t - last_sound > SOUND_GAP and t < t_ask + 1.0:
            run.ev(step, "lane", hit_x, 0.3, int(srng.integers(0, 6)), float(np.clip(hit / (1800 * k), 0.15, 0.5)))
            last_sound = t
        if t >= c0 and not counted_yet:
            # the satisfying finale: every token that counts pops with a ring and a "blim", row by
            # row from the bottom, faster and faster. No number on screen and no result: the
            # comments decide
            counted_yet = True
            rows = np.flatnonzero(counts[np.array(order)])
            seq = rows[reading_order(pos[rows], rr[rows])]
            sched = c0 + ct * (np.arange(1, len(seq) + 1) / max(1, len(seq))) ** 0.8
            note_t = -10.0
            for j, (row, ts) in enumerate(zip(seq, sched)):
                count_t[order[row]] = ts
                if ts - note_t > 0.045 or j == len(sched) - 1:
                    run.ev(int(round(ts / STEP)), "lane", float(pos[row, 0] / aw), 0.5, min(5, 6 * j // len(sched)), 0.4)
                    note_t = ts
        run.states.append((t, pos.astype(np.float32), 0))
        step += 1

    sparkle = srng.uniform(0, TAU, total)
    # the presenter stands by the jar's left wall (feet at 74% of the arena): a tall pile
    # there must never hide behind him, so he steps up onto it
    near = pos[:, 0] < jx0 + 3 * rr.max()
    pile_top = float((pos[near, 1] - rr[near]).min()) if near.any() else ah
    lift = max(0.0, ah * 0.74 - (pile_top - 12 * k))

    def rows_of(s):
        t, P, _ = s
        m = len(P)
        xs, ys = np.zeros(total), np.full(total, -500.0)
        idx = np.array(order[:m], int)
        xs[idx], ys[idx] = P[:, 0], P[:, 1]
        al = np.zeros(total)
        al[idx] = 1.0
        if only:                                            # the counting starts: the decoys step back
            dim = float(np.clip((t - (c0 - 0.4)) / 0.4, 0, 1))
            al = al * np.where(is_target, 1.0, 1.0 - 0.6 * dim)
        since = t - count_t                                 # -inf: not counted yet
        fl = 0.6 * np.clip(1 - since / POP_T, 0, 1) * (since >= 0)     # counted: a white flash and a pop
        return _pack([(xs, ys, rr_all * pop_scale(since), col, al, fl, sp.TOKEN, tok)], ox, oy)

    def decor(ctx, s, lang, light, kk):
        t = s[0]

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
        a = 1.0 - float(np.clip((t - t_last - 0.4) / 0.5, 0, 1))    # the spout leaves after the last burst
        if a > 0.01:
            # it kicks back a little on every burst
            kick = max([0.0] + [math.exp(-(t - tb) * 14) for tb in fire if 0 <= t - tb < 0.4])
            sx, by = ox + spout_x(t), oy + spout_y - 26 * kk - 14 * kk * kick
            ctx.move_to(sx - 60 * kk, by - 44 * kk)
            ctx.line_to(sx + 60 * kk, by - 44 * kk)
            ctx.line_to(sx + 34 * kk, by)
            ctx.line_to(sx - 34 * kk, by)
            ctx.close_path()
            ctx.set_source_rgba(*style.rgb("accent"), 0.9 * a)
            ctx.fill_preserve()
            ctx.set_source_rgba(0.13, 0.06, 0.17, 0.85 * a)
            ctx.set_line_width(6 * kk)
            ctx.stroke()

    def hud(ctx, s, lang, light, kk):
        t, P, _ = s
        for row, i in enumerate(order[:len(P)]):            # counted ones keep a bright ring
            if count_t[i] <= t:
                since = t - count_t[i]
                _ring(ctx, ox + P[row, 0], oy + P[row, 1], rr_all[i] * float(pop_scale(since)), since, kk)
        if golden:
            for row, i in enumerate(order[:len(P)]):
                if not is_gold[i]:
                    continue
                r = rr_all[i]
                tw = 0.55 + 0.45 * math.sin(t * 7 + sparkle[i])
                _twinkle(ctx, ox + P[row, 0] + r * 0.62, oy + P[row, 1] - r * 0.62, r * 0.5 * (0.6 + 0.4 * tw),
                         0.95 * tw)
        y = oy + spout_y - 112 * kk
        if T_TASK <= t < t_ask:                              # the task, once the title card is up
            text = _t(TASK, variant, lang)
            u = min(1.0, (t - T_TASK) / 0.2) * (1.0 - float(np.clip((t - t_ask + 0.3) / 0.3, 0, 1)))
            pop = 1 + 0.25 * math.exp(-(t - T_TASK) * 8) + 0.03 * math.sin(t * 5)
            _label(ctx, text, ox + aw / 2, y, gametext.fit(ctx, text, 70 * kk, aw * (0.70 if only else 0.94)),
                   style, u, scale=pop, fill=GOLD if only else WHITE)
            if only:
                # the piece that counts, on both sides of the task (Dec 4 2026: "nobody knows that red
                # ball is the maxixe"): it pops in with the task and stays while they fall
                for side, pose in ((-1, shown[0]), (1, shown[-1])):
                    sp.draw(ctx, sp.TOKEN, pose, ox + aw / 2 + side * aw * 0.42, y, 112 * kk * pop,
                            alpha=u, angle=0.14 * side * math.sin(t * 4.5))
        from ..render import draw_hook_card                   # local import: avoids a cycle
        if t_ask <= t < end_t + 0.3:                         # the ask, over the closing count; no answer, ever
            a = min(1.0, (t - t_ask) / 0.25) * (1.0 - float(np.clip((t - end_t) / 0.3, 0, 1)))
            pop = 1.0 + 0.15 * max(0.0, 1.0 - (t - t_ask) / 0.3) + 0.02 * math.sin(t * 4)
            ask = _t(ASK, variant, lang) + "\n" + COMMENT.get(lang, COMMENT["pt"])
            draw_hook_card(ctx, ask, style, width, height, a, big=True, scale=0.82 * pop, y_frac=0.37)
        if t >= end_t:
            # the end: the Quiabo points to his right, and the invitation stands right where he
            # points (where the answer used to be); it changes every episode, never a number
            u = min(1.0, (t - end_t) / 0.3)
            hand_y = oy - lift + ah * 0.74 - 0.52 * 330 * kk
            ctx.save()
            ctx.translate(width * 0.12, 0)
            draw_hook_card(ctx, series_cta(lang, lv["episode"]), style, width, height, u, big=True,
                           scale=0.62 * (1.0 + 0.15 * (1.0 - u)), y_frac=hand_y / height)
            ctx.restore()
        _presenter(ctx, t, end_t, "show", ox, oy - lift, aw, ah, kk, think_from=t_ask)

    return _timeline(KEY, style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "count_series", "episode": lv["episode"], "variant": variant, "golden": golden,
                      "count": int(target),
                      "tokens": int(total), "bursts": len(sizes), "max_burst": int(max(sizes)),
                      "ask_at": round(t_ask, 2), "count_at": round(c0, 2), "answer_shown": False,
                      # thumbnail mid-pour: a full jar on the cover would let people count it paused
                      "cover_at": round(T_POUR + 0.45 * (t_last - T_POUR), 2),
                      "hook_banner": True, "extra_colors": [list(c) for c in sp.TOKEN_RGB]}, lanes=6)
