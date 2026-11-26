"""Five more color battles with okra slices (all moving objects render as slices).

- territory: every slice paints the floor cells it crosses with its team color
             (colors can be stolen); when time is up, the biggest area wins.
- royale:    the round arena shrinks; when enemies collide one of them (fair coin)
             loses a bite and gets smaller; after the last bite it pops; the last
             team standing wins. Speed stays high: the fit uses the number of bites.
- race:      one big slice per team falls through a peg board (plinko); crossing
             the bottom line completes a lap and it drops in again from the top;
             the first to finish all laps wins. Gravity stays high: the fit uses laps.
- zone:      a glowing zone in the middle; the team with the most slices inside
             fills its control bar; the first to fill it wins.
- waves:     every team starts at a corner; waves spread from dot to dot claiming
             them; when every dot is taken, the team with the most wins.

Shared: teams are palette colors with distinct names, a legend at the top names
them in the video's language (shares/control shown as bars, never numbers), a
winner banner, and the end time is fitted by simulation without vetoing the rule.
"""
from __future__ import annotations

import heapq
import math

import cairo
import numpy as np

from .. import gametext
from ..styles import Style
from .base import ALPHA, COLOR, FLASH, N_COLS, R, X, Y, Event, Timeline, safe_arena
from .battle import COLOR_NAMES, WINS, color_bucket

TAU = 2 * math.pi
FINALE = 2.4           # winner banner time before the end (rule time; plays ~1.7x faster)


# ------------------------------------------------------------------ shared
def pick_teams(style: Style, rng, options=(2, 3, 3, 4)):
    pal = style.palette_rgb()
    by_name: dict[str, int] = {}
    for i, c in enumerate(pal):
        by_name.setdefault(color_bucket(c), i)
    choices = list(by_name.items())
    n = max(2, int(min(len(choices), rng.choice(options))))
    picked = [choices[i] for i in rng.permutation(len(choices))[:n]]
    return [ci for _, ci in picked], [nm for nm, _ in picked]


def _font(lang, style):
    return "Malgun Gothic" if lang == "ko" else style.font


def draw_legend(ctx, style, lang, names, colors, width, y, kk, alive=None, shares=None, meters=None):
    """Team chips (color dot + localized name). Optional: struck-through eliminated
    teams, a stacked share bar, or one control bar per team. No numbers."""
    text_rgb = style.rgb("text_color")
    labels = [COLOR_NAMES[nm][lang] for nm in names]
    size = 44 * kk
    ctx.select_font_face(_font(lang, style), cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    widths = [gametext.width(ctx, lb, size) + 56 * kk for lb in labels]
    gap = 24 * kk
    total = sum(widths) + gap * (len(labels) - 1)
    scale = min(1.0, 0.92 * width / total)
    if scale < 1:
        size *= scale
        ctx.set_font_size(size)
        widths = [w * scale for w in widths]
        gap *= scale
        total = sum(widths) + gap * (len(labels) - 1)
    x = (width - total) / 2
    for i, lb in enumerate(labels):
        on = alive is None or bool(alive[i])
        cr, cg, cb = colors[i]
        a = 1.0 if on else 0.28
        ctx.set_source_rgba(cr, cg, cb, a)
        ctx.arc(x + 15 * kk * scale, y - size * 0.34, 14 * kk * scale, 0, TAU)
        ctx.fill()
        ctx.move_to(x + 40 * kk * scale, y)
        ctx.set_source_rgba(*text_rgb, a)
        gametext.path(ctx, lb, *ctx.get_current_point(), size)
        ctx.fill()
        if not on:
            ctx.set_source_rgba(*text_rgb, 0.6)
            ctx.set_line_width(3 * kk)
            ctx.move_to(x, y - size * 0.32)
            ctx.line_to(x + widths[i] - 12 * kk, y - size * 0.32)
            ctx.stroke()
        if meters is not None:                                 # control bar under each chip
            bw, bh = widths[i] - 16 * kk, 9 * kk
            ctx.set_source_rgba(*text_rgb, 0.15)
            ctx.rectangle(x, y + 14 * kk, bw, bh)
            ctx.fill()
            ctx.set_source_rgba(cr, cg, cb, 0.95)
            ctx.rectangle(x, y + 14 * kk, bw * max(0.0, min(1.0, meters[i])), bh)
            ctx.fill()
        x += widths[i] + gap
    if shares is not None:                                     # stacked share bar
        bw, bh = width * 0.72, 12 * kk
        bx, by = (width - bw) / 2, y + 18 * kk
        ctx.set_source_rgba(*text_rgb, 0.15)
        ctx.rectangle(bx, by, bw, bh)
        ctx.fill()
        for i, s in enumerate(shares):
            if s <= 0:
                continue
            ctx.set_source_rgba(*colors[i], 0.95)
            ctx.rectangle(bx, by, bw * s, bh)
            ctx.fill()
            bx += bw * s


def draw_banner(ctx, style, lang, name, width, y, kk, alpha):
    """Winner banner: game font, lands with a springy bounce (alpha ramps over 0.35 s)."""
    text = WINS[lang].format(c=COLOR_NAMES[name][lang])
    since = alpha * 0.35
    size = gametext.fit(ctx, text, 104 * kk, 0.86 * width)
    pop = 1 + 0.35 * math.exp(-since * 9) * math.cos(since * 22)
    gametext.draw(ctx, text, width / 2, y, size, (1.0, 0.86, 0.22), (0.16, 0.05, 0.18), alpha, scale=pop,
                  outline_w=0.2, angle=-0.04)


def _walls(pos, vel, r, aw, ah):
    for axis, lim in ((0, aw), (1, ah)):
        lo = pos[:, axis] < r
        hi = pos[:, axis] > lim - r
        pos[lo, axis] = r
        vel[lo, axis] = np.abs(vel[lo, axis])
        pos[hi, axis] = lim - r
        vel[hi, axis] = -np.abs(vel[hi, axis])
        if axis == 0:
            hits = lo | hi
        else:
            hits = hits | lo | hi
    return hits


def _collide(pos, vel, r, active=None):
    """Equal-mass elastic collisions; returns the (i, j) pairs that bounced."""
    d = pos[:, None, :] - pos[None, :, :]
    rr = np.broadcast_to(np.asarray(r, float), (len(pos),))
    rsum = rr[:, None] + rr[None, :]
    close = (d ** 2).sum(-1) < rsum ** 2
    if active is not None:
        close &= active[:, None] & active[None, :]
    pairs = []
    for i, j in zip(*np.nonzero(np.triu(close, 1))):
        dv = pos[i] - pos[j]
        dd = math.hypot(*dv) or 1e-6
        nrm = dv / dd
        rel = float((vel[i] - vel[j]) @ nrm)
        if rel >= 0:
            continue
        vel[i] -= rel * nrm
        vel[j] += rel * nrm
        overlap = rsum[i, j] - dd
        pos[i] += nrm * overlap / 2
        pos[j] -= nrm * overlap / 2
        pairs.append((int(i), int(j)))
    return pairs


def _spread(n, aw, ah, r, rng):
    pts = []
    for _ in range(n):
        cand = np.column_stack([rng.uniform(r, aw - r, 24), rng.uniform(r, ah - r, 24)])
        if pts:
            dmin = np.min(np.linalg.norm(cand[:, None] - np.array(pts)[None], axis=2), axis=1)
            pts.append(cand[int(np.argmax(dmin))])
        else:
            pts.append(cand[0])
    return np.array(pts)


def _rows(p, rad, colors, alpha, flash, ax0, ay0):
    out = np.zeros((len(p), N_COLS), np.float32)
    out[:, X] = p[:, 0] + ax0
    out[:, Y] = p[:, 1] + ay0
    out[:, R] = rad
    out[:, COLOR] = colors
    out[:, ALPHA] = alpha
    out[:, FLASH] = flash
    return out


def _faces(frames, fps, end_t, win_color):
    """Slices react to the result: after the whistle the winners smile, the others fume."""
    from .. import sprites as sp
    from .base import EXPR, KIND, N_EXT
    out = []
    for f, rows in enumerate(frames):
        ext = np.zeros((len(rows), N_EXT), np.float32)
        ext[:, :rows.shape[1]] = rows
        ext[:, KIND] = sp.SLICE
        ext[:, EXPR] = -1
        if end_t is not None and f / fps >= end_t and len(rows):
            mine = np.rint(rows[:, COLOR]) == win_color
            ext[:, EXPR] = np.where(mine, sp.S_HAPPY, np.where(np.arange(len(rows)) % 2, sp.S_ANGRY, sp.S_SCARED))
        out.append(ext)
    return out


def _finish(width, height, fps, duration, frames, events, intensity, meta, arena, decor, state,
            end_t=None, win_color=None):
    if win_color is not None:
        frames = _faces(frames, fps, end_t, win_color)
    events.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))
    events.sort(key=lambda e: e.t)
    tl = Timeline(width, height, fps, duration, frames, [0] * len(frames), events, intensity,
                  meta={**meta, "harmony": "static", "pop_label": ""}, arena=arena, decor=decor)
    tl.meta["_decor_state"] = state
    return tl


# --------------------------------------------------------------- territory
def simulate_territory(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    aw, ah = ax1 - ax0, ay1 - ay0
    tcol, tname = pick_teams(style, rng)
    nt = len(tcol)
    per = int(rng.choice([3, 4, 5]))
    cell = 36 * k
    cols, rows_ = int(aw // cell), int(ah // cell)
    cw, chh = aw / cols, ah / rows_
    r = 22 * k
    n = nt * per
    team = np.repeat(np.arange(nt), per)
    pos = _spread(n, aw, ah, r, rng)
    ang = rng.uniform(0, TAU, n)
    spd = style.speed[0] * k * rng.uniform(0.9, 1.25, n)
    vel = np.column_stack([np.cos(ang), np.sin(ang)]) * spd[:, None]
    grid = np.full(cols * rows_, -1, np.int8)
    end_t = duration - FINALE - 0.6
    nf = int(round(duration * fps))
    pal = style.palette_rgb()
    frames, grids, shares, events = [], [], [], []
    last_note = np.full(n, -1.0)
    for f in range(nf):
        t = f / fps
        for _ in range(2):                                   # never freezes, even after the whistle
            pos += vel / fps / 2
            hits = _walls(pos, vel, r, aw, ah)
            if t < end_t:
                for i in np.nonzero(hits)[0]:
                    if t - last_note[i] > 0.25:
                        events.append(Event(t, "lane", pos[i, 0] / aw, pos[i, 1] / ah, int(team[i]), 0.7))
                        last_note[i] = t
                ci = np.clip((pos[:, 0] // cw).astype(int), 0, cols - 1)
                cj = np.clip((pos[:, 1] // chh).astype(int), 0, rows_ - 1)
                grid[cj * cols + ci] = team                      # the rule: paint what you cross
        grids.append(grid.copy())
        cnt = np.bincount(grid[grid >= 0], minlength=nt) / grid.size
        shares.append(cnt)
        frames.append(_rows(pos, np.full(n, r), [tcol[x] for x in team], 1.0, 0.0, ax0, ay0))
    winner = int(np.argmax(shares[min(len(shares) - 1, int(end_t * fps))]))
    state = {"lang": "pt"}
    colors = [pal[c] for c in tcol]

    def decor(ctx, f, t, light, kk):
        g = grids[f]
        a = 0.5 if light else 0.42
        for idx in np.nonzero(g >= 0)[0]:
            cr, cg, cb = colors[int(g[idx])]
            ctx.set_source_rgba(cr, cg, cb, a)
            ctx.rectangle(ax0 + (idx % cols) * cw + 1, ay0 + (idx // cols) * chh + 1, cw - 2, chh - 2)
            ctx.fill()
        draw_legend(ctx, style, state["lang"], tname, colors, width, ay0 - 80 * kk, kk, shares=shares[f])
        if t >= end_t:
            draw_banner(ctx, style, state["lang"], tname[winner], width, ay0 + ah * 0.42, kk,
                        min(1.0, (t - end_t) / 0.35))

    intensity = np.array([s.sum() for s in shares], np.float32)
    events.append(Event(end_t, "spawn", 0.5, 0.5, 0.9, 1.4))
    return _finish(width, height, fps, duration, frames, events, intensity,
                   {"mechanic": "territory", "lanes": nt, "rule": "paint_territory",
                    "teams": [COLOR_NAMES[x]["en"] for x in tname], "winner": COLOR_NAMES[tname[winner]]["en"]},
                   (ax0, ay0, ax1, ay1), decor, state, end_t=end_t, win_color=tcol[winner])


# ------------------------------------------------------------------ royale
def _royale_size(hp, bites, r):
    return r * (0.5 + 0.5 * hp / bites)


def _royale_run(seed_seq, scale, bites, *, nt, per, aw, ah, r, v0, fps, duration, end_target, record):
    rng = np.random.default_rng(seed_seq)
    n = nt * per
    cx, cy = aw / 2, ah / 2
    R0 = min(aw, ah) / 2 - 10
    Rmin = r * 4.0
    team = np.repeat(np.arange(nt), per)[rng.permutation(n)]
    a = rng.uniform(0, TAU, n)
    rad = np.sqrt(rng.uniform(0.05, 0.8, n)) * (R0 - r)
    pos = np.column_stack([cx + rad * np.cos(a), cy + rad * np.sin(a)])
    ang = rng.uniform(0, TAU, n)
    speed = v0 * scale
    vel = np.column_stack([np.cos(ang), np.sin(ang)]) * speed
    hp = np.full(n, bites)
    alive = np.ones(n, bool)
    teams_alive = np.ones(nt, bool)
    flash = np.zeros(n)
    popped_at = np.full(n, np.inf)
    last_wall = np.full(n, -1.0)
    events, frames = [], []
    end_t = None
    nf = int(round(duration * fps))
    sub = 3
    for f in range(nf):
        t = f / fps
        if not record and t > end_target + 6:
            break
        ring = R0 - (R0 - Rmin) * min(1.0, t / max(1.0, end_target))
        if end_t is None:
            for _ in range(sub):
                size = _royale_size(hp, bites, r)
                pos[alive] += vel[alive] / fps / sub
                d = pos - [cx, cy]
                dist = np.hypot(d[:, 0], d[:, 1])
                out = alive & (dist + size > ring)
                for i in np.nonzero(out)[0]:                    # bounce off the shrinking ring
                    nrm = d[i] / (dist[i] or 1)
                    vn = float(vel[i] @ nrm)
                    if vn > 0:
                        vel[i] -= 2 * vn * nrm
                        if t - last_wall[i] > 0.3:
                            events.append(Event(t, "lane", pos[i, 0] / aw, pos[i, 1] / ah, int(team[i]), 0.45))
                            last_wall[i] = t
                    pos[i] = [cx, cy] + nrm * (ring - size[i] - 0.5)
                for i, j in _collide(pos, vel, size, alive):
                    if team[i] == team[j]:
                        continue
                    lose = j if rng.random() < 0.5 else i       # the rule: enemies collide -> one loses a bite
                    hp[lose] -= 1
                    flash[i if lose == j else j] = 1.0
                    if hp[lose] > 0:
                        events.append(Event(t, "bounce", pos[lose, 0] / aw, pos[lose, 1] / ah, 0.5, 0.8))
                        continue
                    alive[lose] = False                          # last bite -> pop
                    popped_at[lose] = t
                    events.append(Event(t, "pop", pos[lose, 0] / aw, pos[lose, 1] / ah, 0.6, 1.0))
                    for kk_ in range(nt):
                        if teams_alive[kk_] and not np.any(alive & (team == kk_)):
                            teams_alive[kk_] = False
                    if teams_alive.sum() == 1:
                        end_t = t
                        break
                # everyone keeps full speed (collisions only change direction)
                sp = np.hypot(vel[:, 0], vel[:, 1])
                vel *= (speed / np.maximum(sp, 1e-6))[:, None]
                if end_t is not None:
                    break
        if record:
            frames.append((pos.copy(), alive.copy(), popped_at.copy(), flash.copy(), ring,
                           teams_alive.copy(), _royale_size(hp, bites, r)))
        flash *= 0.85
    winner = int(team[alive][0]) if alive.any() else 0
    return end_t, events, frames, team, winner


def simulate_royale(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    aw, ah = ax1 - ax0, ay1 - ay0
    tcol, tname = pick_teams(style, rng)
    nt = len(tcol)
    per = int(rng.choice([5, 6, 7])) if nt <= 3 else int(rng.choice([4, 5]))
    r = 26 * k
    v0 = max(style.speed[1], 480) * k                          # fast and lively
    end_target = duration - FINALE - 2.5
    best = None
    for _attempt in range(4):
        seed_seq = [int(rng.integers(2**31)), 21]
        for bites in range(1, 13):
            lo, hi = 1.0, 1.6                                  # speed stays inside a fast window
            for _ in range(6):
                mid = (lo + hi) / 2
                et, *_ = _royale_run(seed_seq, mid, bites, nt=nt, per=per, aw=aw, ah=ah, r=r, v0=v0, fps=fps,
                                     duration=duration, end_target=end_target, record=False)
                if et is not None and et > 8:
                    miss = abs(et - end_target)
                    if best is None or miss < best[0]:
                        best = (miss, seed_seq, mid, bites)
                if et is None or et > end_target:
                    lo = mid                                   # too long -> faster (more hits)
                else:
                    hi = mid                                   # too early -> calmer (still fast)
            if best and best[0] < 2.0:
                break
            et_fast, *_ = _royale_run(seed_seq, 1.6, bites, nt=nt, per=per, aw=aw, ah=ah, r=r, v0=v0, fps=fps,
                                      duration=duration, end_target=end_target, record=False)
            if et_fast is None or et_fast > end_target + 4:     # more bites would only be longer
                break
        if best and best[0] < 2.0:
            break
    if best is None:
        raise RuntimeError("royale: could not fit")
    _, seed_seq, scale, bites = best
    end_t, events, raw, team, winner = _royale_run(seed_seq, scale, bites, nt=nt, per=per, aw=aw, ah=ah, r=r,
                                                   v0=v0, fps=fps, duration=duration,
                                                   end_target=end_target, record=True)
    pal = style.palette_rgb()
    colors = [pal[c] for c in tcol]
    frames = []
    for (pos, alive, popped, flash, ring, ta, size) in raw:
        t = len(frames) / fps
        since = t - popped
        alpha = np.where(alive, 1.0, np.clip(1 - since / 0.25, 0, 1))
        rad = np.where(alive, size, size * (1 + 1.2 * np.clip(since / 0.25, 0, 1)))
        frames.append(_rows(pos, rad, [tcol[x] for x in team], alpha, flash, ax0, ay0))
    state = {"lang": "pt"}
    text_rgb = style.rgb("text_color")

    def decor(ctx, f, t, light, kk):
        ring = raw[f][4]
        ta = raw[f][5]
        ctx.set_source_rgba(*text_rgb, 0.55)
        ctx.set_line_width(5 * kk)
        ctx.arc(ax0 + aw / 2, ay0 + ah / 2, ring, 0, TAU)
        ctx.stroke()
        draw_legend(ctx, style, state["lang"], tname, colors, width, ay0 - 70 * kk, kk, alive=ta)
        if end_t is not None and t >= end_t:
            draw_banner(ctx, style, state["lang"], tname[winner], width, ay0 + ah * 0.18, kk,
                        min(1.0, (t - end_t) / 0.35))

    intensity = np.array([1 - fr[1].mean() for fr in raw], np.float32)
    return _finish(width, height, fps, duration, frames, events, intensity,
                   {"mechanic": "royale", "lanes": nt, "rule": "battle_royale_bites",
                    "teams": [COLOR_NAMES[x]["en"] for x in tname], "winner": COLOR_NAMES[tname[winner]]["en"],
                    "bites": int(bites), "speed": round(float(v0 * scale / k)),
                    "end_t": round(end_t or -1, 2)},
                   (ax0, ay0, ax1, ay1), decor, state)


# -------------------------------------------------------------------- race
def _race_run(seed_seq, g, *, nt, aw, ah, r, pegs, peg_r, fps, duration, finish, laps, record):
    """Plinko laps. laps=None: run the whole video and return every lap time (for fitting)."""
    rng = np.random.default_rng(seed_seq)
    pos = np.column_stack([np.linspace(aw * 0.2, aw * 0.8, nt) + rng.normal(0, 8, nt), np.full(nt, r + 10)])
    pos = pos[rng.permutation(nt)]
    vel = np.column_stack([rng.normal(0, 120, nt), np.zeros(nt)])
    lap = np.zeros(nt, int)
    lap_times = [[] for _ in range(nt)]
    flash = np.zeros(nt)
    vmax = 1500 * aw / 960
    events, frames = [], []
    last = np.full(nt, -1.0)
    win_t, winner = None, None
    nf = int(round(duration * fps))
    sub = 5
    for f in range(nf):
        t = f / fps
        for _ in range(sub):                                 # never freezes: the losers keep bouncing
            dt = 1 / fps / sub
            moving = np.ones(nt, bool)
            if winner is not None:
                moving[winner] = False                       # the winner rests on the line
            vel[~moving] = 0
            vel[moving, 1] += g * dt
            sp = np.hypot(vel[:, 0], vel[:, 1])
            vel *= np.minimum(1.0, vmax / np.maximum(sp, 1e-6))[:, None]
            pos += vel * dt
            _walls(pos, vel, r, aw, ah * 4)
            for i in range(nt):
                if not moving[i]:
                    continue
                d = pegs - pos[i]
                dist = np.hypot(d[:, 0], d[:, 1])
                for h in np.nonzero(dist < r + peg_r)[0]:
                    nrm = -d[h] / (dist[h] or 1)
                    vn = float(vel[i] @ nrm)
                    if vn < 0:
                        vel[i] -= 1.6 * vn * nrm              # bouncy pegs
                        vel[i, 0] += rng.normal(0, 60)
                        pos[i] = pegs[h] + nrm * (r + peg_r + 0.5)
                        if win_t is None and t - last[i] > 0.12:
                            events.append(Event(t, "lane", pos[i, 0] / aw, min(1, pos[i, 1] / ah), i, 0.55))
                            last[i] = t
                if pos[i, 1] >= finish:
                    if win_t is not None:                     # race over: bounce on the floor
                        pos[i, 1] = finish
                        vel[i, 1] = -abs(vel[i, 1]) * 0.75
                        continue
                    lap[i] += 1                               # the rule: crossing the line = one lap
                    lap_times[i].append(t)
                    flash[i] = 1.0
                    events.append(Event(t, "spawn", pos[i, 0] / aw, 1.0, 0.9, 1.1))
                    if laps is not None and lap[i] >= laps:
                        win_t, winner = t, i
                        pos[i, 1] = finish
                        continue
                    pos[i] = [rng.uniform(r, aw - r), r + 6]  # drops in again from the top
                    vel[i] = [rng.normal(0, 120), 0.0]
            others = np.ones(nt, bool) if winner is None else moving
            _collide(pos, vel, r, others)
        if record:
            prog = (lap + np.clip(pos[:, 1] / finish, 0, 1)) / max(1, laps or 1)
            frames.append((pos.copy(), flash.copy(), prog))
        flash *= 0.85
    return win_t, winner, events, frames, lap_times


def simulate_race(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    aw, ah = ax1 - ax0, ay1 - ay0
    tcol, tname = pick_teams(style, rng, options=(3, 4, 4, 5))
    nt = len(tcol)
    r = 36 * k                     # big enough to read the faces
    peg_r = 9 * k
    finish = ah - 40 * k
    pegs = []
    rows_, spacing = 11, (finish - 180 * k) / 11
    for j in range(rows_):
        y = 170 * k + j * spacing
        off = (j % 2) * 0.5
        for i in range(-1, 9):
            x = (i + off + 0.5) * aw / 7
            if 0 < x < aw:
                pegs.append((x, y))
    pegs = np.array(pegs)
    target = duration - FINALE - 1.0
    best = None
    for _ in range(6):
        seed_seq = [int(rng.integers(2**31)), 31]
        g = float(rng.uniform(1300, 1900)) * k                 # real gravity: fast drops
        _, _, _, _, lt = _race_run(seed_seq, g, nt=nt, aw=aw, ah=ah, r=r, pegs=pegs, peg_r=peg_r, fps=fps,
                                   duration=duration, finish=finish, laps=None, record=False)
        for laps in range(2, 40):
            done = [ts[laps - 1] for ts in lt if len(ts) >= laps]
            if not done:
                break
            ft = min(done)
            others = sorted(ts[laps - 1] if len(ts) >= laps else duration for ts in lt)
            close = others[1] - others[0] if len(others) > 1 else 0
            miss = abs(ft - target) + (0.0 if close < 4 else 0.5 * (close - 4))   # prefer a tight finish
            if best is None or miss < best[0]:
                best = (miss, seed_seq, g, laps)
        if best and best[0] < 1.5:
            break
    if best is None:
        raise RuntimeError("race: could not fit")
    _, seed_seq, g, laps = best
    first_t, first, events, raw, _ = _race_run(seed_seq, g, nt=nt, aw=aw, ah=ah, r=r, pegs=pegs, peg_r=peg_r,
                                               fps=fps, duration=duration, finish=finish, laps=laps, record=True)
    if first is None:
        raise RuntimeError("race: no winner")
    pal = style.palette_rgb()
    colors = [pal[c] for c in tcol]
    frames = [_rows(p, np.full(nt, r), tcol, 1.0, fl, ax0, ay0) for (p, fl, _) in raw]
    state = {"lang": "pt"}
    text_rgb = style.rgb("text_color")
    acc = style.rgb("accent")

    def decor(ctx, f, t, light, kk):
        ctx.set_source_rgba(*text_rgb, 0.45)
        for (px, py) in pegs:
            ctx.arc(ax0 + px, ay0 + py, peg_r, 0, TAU)
            ctx.fill()
        ctx.set_source_rgba(*acc, 0.9)                         # finish line
        ctx.set_line_width(6 * kk)
        ctx.set_dash([18 * kk, 12 * kk])
        ctx.move_to(ax0, ay0 + finish + r)
        ctx.line_to(ax1, ay0 + finish + r)
        ctx.stroke()
        ctx.set_dash([])
        draw_legend(ctx, style, state["lang"], tname, colors, width, ay0 - 80 * kk, kk, meters=raw[f][2])
        if t >= first_t:
            draw_banner(ctx, style, state["lang"], tname[first], width, ay0 + ah * 0.08, kk,
                        min(1.0, (t - first_t) / 0.35))

    intensity = np.array([float(fr[2].max()) for fr in raw], np.float32)
    return _finish(width, height, fps, duration, frames, events, intensity,
                   {"mechanic": "race", "lanes": nt, "rule": "plinko_laps", "laps": int(laps),
                    "gravity": round(g / k), "teams": [COLOR_NAMES[x]["en"] for x in tname],
                    "winner": COLOR_NAMES[tname[first]]["en"], "end_t": round(first_t, 2)},
                   (ax0, ay0, ax1, ay1), decor, state, end_t=first_t, win_color=tcol[first])


# -------------------------------------------------------------------- zone
def simulate_zone(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    aw, ah = ax1 - ax0, ay1 - ay0
    tcol, tname = pick_teams(style, rng, options=(3, 3, 4))
    nt = len(tcol)
    per = int(rng.choice([5, 6, 7]))
    r = 22 * k
    n = nt * per
    team = np.repeat(np.arange(nt), per)[rng.permutation(n)]
    pos = _spread(n, aw, ah, r, rng)
    ang = rng.uniform(0, TAU, n)
    vel = np.column_stack([np.cos(ang), np.sin(ang)]) * style.speed[0] * k * rng.uniform(0.9, 1.2, n)[:, None]
    zc = np.array([aw / 2, ah / 2])
    zr = aw * 0.24
    end_t = duration - FINALE - 0.6
    nf = int(round(duration * fps))
    meters = np.zeros(nt)
    raw, meter_hist, owner_hist, events = [], [], [], []
    owner = -1
    for f in range(nf):
        t = f / fps
        for _ in range(2):                                   # keeps moving under the banner
            pos += vel / fps / 2
            _walls(pos, vel, r, aw, ah)
            _collide(pos, vel, r)
        if t < end_t:
            inside = np.hypot(*(pos - zc).T) < zr
            cnt = np.bincount(team[inside], minlength=nt)
            top = np.argsort(cnt)[::-1]
            new_owner = int(top[0]) if cnt[top[0]] > cnt[top[1]] else -1     # strict majority only
            if new_owner != owner and new_owner >= 0:
                events.append(Event(t, "lane", 0.5, 0.5, new_owner, 1.0))
            owner = new_owner
            if owner >= 0:
                meters[owner] += 1 / fps
        raw.append(pos.copy())
        meter_hist.append(meters.copy())
        owner_hist.append(owner)
    # fit without vetoing anything: the goal is whatever the leader has at the end
    goal = max(1e-6, meter_hist[min(nf - 1, int(end_t * fps))].max())
    winner = int(np.argmax(meter_hist[min(nf - 1, int(end_t * fps))]))
    pal = style.palette_rgb()
    colors = [pal[c] for c in tcol]
    frames = [_rows(p, np.full(n, r), [tcol[x] for x in team], 1.0, 0.0, ax0, ay0) for p in raw]
    state = {"lang": "pt"}
    text_rgb = style.rgb("text_color")

    def decor(ctx, f, t, light, kk):
        o = owner_hist[f] if t < end_t else winner          # after the whistle the zone is the winner's
        col = colors[o] if o >= 0 else text_rgb
        ctx.set_source_rgba(*col, 0.14 if o >= 0 else 0.05)
        ctx.arc(ax0 + zc[0], ay0 + zc[1], zr, 0, TAU)
        ctx.fill()
        ctx.set_source_rgba(*col, 0.85 if o >= 0 else 0.35)
        ctx.set_line_width(5 * kk)
        ctx.arc(ax0 + zc[0], ay0 + zc[1], zr, 0, TAU)
        ctx.stroke()
        draw_legend(ctx, style, state["lang"], tname, colors, width, ay0 - 92 * kk, kk,
                    meters=meter_hist[f] / goal)
        if t >= end_t:
            draw_banner(ctx, style, state["lang"], tname[winner], width, ay0 + ah * 0.12, kk,
                        min(1.0, (t - end_t) / 0.35))

    intensity = np.array([m.max() / goal for m in meter_hist], np.float32)
    events.append(Event(end_t, "spawn", 0.5, 0.5, 0.9, 1.4))
    return _finish(width, height, fps, duration, frames, events, np.clip(intensity, 0, 1),
                   {"mechanic": "zone", "lanes": nt, "rule": "king_of_the_hill",
                    "teams": [COLOR_NAMES[x]["en"] for x in tname], "winner": COLOR_NAMES[tname[winner]]["en"]},
                   (ax0, ay0, ax1, ay1), decor, state, end_t=end_t, win_color=tcol[winner])


# ------------------------------------------------------------------- waves
def simulate_waves(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    aw, ah = ax1 - ax0, ay1 - ay0
    tcol, tname = pick_teams(style, rng, options=(2, 3, 4, 4))
    nt = len(tcol)
    n = int(np.clip(round(duration * rng.uniform(1.6, 2.1) / 10) * 10, 90, 180))
    pts = _spread(n, aw, ah, 26 * k, rng)
    dist = np.linalg.norm(pts[:, None] - pts[None], axis=2)
    corners = [(0.06, 0.05), (0.94, 0.95), (0.94, 0.05), (0.06, 0.95)]
    starts = [int(np.argmin(np.linalg.norm(pts - [aw * cx, ah * cy], axis=1))) for cx, cy in corners[:nt]]
    # reach: smallest radius that connects everything (MST bottleneck), as in the chain reaction
    in_tree = np.zeros(n, bool)
    best_d = np.full(n, np.inf)
    best_d[starts[0]] = 0
    bottleneck = 0.0
    for _ in range(n):
        i = int(np.argmin(np.where(in_tree, np.inf, best_d)))
        in_tree[i] = True
        bottleneck = max(bottleneck, best_d[i])
        best_d = np.minimum(best_d, np.where(in_tree, np.inf, dist[i]))
    reach = max(bottleneck * 1.03, float(np.median(np.sort(dist, axis=1)[:, 1])) * 1.6)
    grow, t0 = 1.0, 2.0
    t_last = duration - FINALE - 0.6

    def spread(fuse):
        claim = np.full(n, np.inf)
        owner = np.full(n, -1)
        heap = []
        for tm, s in enumerate(starts):
            claim[s] = t0
            owner[s] = tm
            heapq.heappush(heap, (t0, s, tm))
        while heap:
            c, i, tm = heapq.heappop(heap)
            if c > claim[i] or owner[i] != tm:
                continue
            for j in np.nonzero(dist[i] <= reach)[0]:
                cj = c + fuse + grow * dist[i, j] / reach
                if cj < claim[j]:
                    claim[j] = cj
                    owner[j] = tm
                    heapq.heappush(heap, (cj, int(j), tm))
        return claim, owner

    lo, hi = 0.0, 20.0
    for _ in range(36):
        mid = (lo + hi) / 2
        if spread(mid)[0].max() < t_last:
            lo = mid
        else:
            hi = mid
    claim, owner = spread(lo)
    winner = int(np.argmax(np.bincount(owner, minlength=nt)))
    pal = style.palette_rgb()
    colors = [pal[c] for c in tcol]
    neutral = style.rgb("text_color")
    events = [Event(float(claim[i]), "lane", pts[i, 0] / aw, pts[i, 1] / ah, int(owner[i]), 0.8)
              for i in np.argsort(claim)]
    nf = int(round(duration * fps))
    frames, shares = [], []
    order = np.sort(claim)
    for f in range(nf):
        t = f / fps
        got = claim <= t
        col = [tcol[owner[i]] for i in range(n)]
        alpha = np.where(got, 1.0, 0.0)        # unclaimed = neutral dot only (never hint the future owner)
        fl = np.where(got & (t - claim < 0.3), 1 - (t - claim) / 0.3, 0)
        rad = np.where(got, 15 * k, 9 * k)
        frames.append(_rows(pts, rad, col, alpha, fl, ax0, ay0))
        shares.append(np.bincount(owner[got], minlength=nt) / n if got.any() else np.zeros(nt))
    end_t = float(order[-1])
    state = {"lang": "pt"}

    def decor(ctx, f, t, light, kk):
        # unclaimed dots read as neutral: draw a pale dot under the faded slices
        got = claim <= t
        ctx.set_source_rgba(*neutral, 0.18)
        for i in np.nonzero(~got)[0]:
            ctx.arc(ax0 + pts[i, 0], ay0 + pts[i, 1], 6 * kk, 0, TAU)
            ctx.fill()
        draw_legend(ctx, style, state["lang"], tname, colors, width, ay0 - 80 * kk, kk, shares=shares[f])
        if t >= end_t:
            draw_banner(ctx, style, state["lang"], tname[winner], width, ay0 + ah * 0.42, kk,
                        min(1.0, (t - end_t) / 0.35))

    intensity = np.array([s.sum() for s in shares], np.float32)
    return _finish(width, height, fps, duration, frames, events, intensity,
                   {"mechanic": "waves", "lanes": nt, "rule": "color_waves",
                    "teams": [COLOR_NAMES[x]["en"] for x in tname], "winner": COLOR_NAMES[tname[winner]]["en"],
                    "end_t": round(end_t, 2)},
                   (ax0, ay0, ax1, ay1), decor, state, end_t=end_t, win_color=tcol[winner])
