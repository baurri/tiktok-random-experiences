"""Mechanic: "color battle".

2-4 color teams of okra slices bounce around the arena. Rule
shown to the viewer: when two characters of DIFFERENT teams collide, one of
them (fair coin flip) joins the other's team and takes its color. Always.
The battle ends when a single team is left; a banner names the winner, then
everything spirals into the center (the next loop starts with fresh teams).

A legend at the top names each team by its color (in the video's language)
and greys out teams as they are eliminated. No numbers on screen.

Pacing never touches the rule: the global speed is tuned by search on the
deterministic simulation so the last conversion lands a few seconds before
the end, leaving time for the winner banner and the finale.
"""
from __future__ import annotations

import colorsys
import math

import cairo
import numpy as np

from .. import gametext
from ..styles import Style
from .base import ALPHA, COLOR, FLASH, N_COLS, R, X, Y, Event, Timeline, safe_arena

TAU = 2 * math.pi
CELEBRATE = 3.0
IMPLODE = 2.6

COLOR_NAMES = {   # hue buckets -> name per language
    "white": {"pt": "Branco", "en": "White", "es": "Blanco", "ko": "흰색"},
    "red": {"pt": "Vermelho", "en": "Red", "es": "Rojo", "ko": "빨강"},
    "orange": {"pt": "Laranja", "en": "Orange", "es": "Naranja", "ko": "주황"},
    "yellow": {"pt": "Amarelo", "en": "Yellow", "es": "Amarillo", "ko": "노랑"},
    "green": {"pt": "Verde", "en": "Green", "es": "Verde", "ko": "초록"},
    "cyan": {"pt": "Ciano", "en": "Cyan", "es": "Cian", "ko": "청록"},
    "blue": {"pt": "Azul", "en": "Blue", "es": "Azul", "ko": "파랑"},
    "purple": {"pt": "Roxo", "en": "Purple", "es": "Morado", "ko": "보라"},
    "pink": {"pt": "Rosa", "en": "Pink", "es": "Rosa", "ko": "분홍"},
}
WINS = {"pt": "{c} venceu!", "en": "{c} wins!", "es": "¡Gana {c}!", "ko": "{c} 승리!"}


def color_bucket(rgb: tuple[float, float, float]) -> str:
    h, l, s = colorsys.rgb_to_hls(*rgb)
    if s < 0.18 or l > 0.9:
        return "white"
    deg = h * 360
    for limit, name in ((15, "red"), (40, "orange"), (70, "yellow"), (160, "green"),
                        (200, "cyan"), (250, "blue"), (290, "purple"), (345, "pink")):
        if deg < limit:
            return name
    return "red"


def _run(seed_seq, speed_scale, *, n_teams, per_team, aw, ah, r, v0, fps, duration, end_target,
         record):
    rng = np.random.default_rng(seed_seq)
    n = n_teams * per_team
    team = np.repeat(np.arange(n_teams), per_team)
    # spread out with no overlaps, so the battle starts balanced (no burst of instant conversions)
    pts = []
    for _ in range(n):
        cand = np.column_stack([rng.uniform(r, aw - r, 24), rng.uniform(r, ah - r, 24)])
        if pts:
            d = np.min(np.linalg.norm(cand[:, None] - np.array(pts)[None], axis=2), axis=1)
            pts.append(cand[int(np.argmax(d))])
        else:
            pts.append(cand[0])
    pos = np.array(pts)
    team = team[rng.permutation(n)]                    # teams mixed across the arena
    ang = rng.uniform(0, TAU, n)
    spd = v0 * speed_scale * rng.uniform(0.85, 1.15, n)
    vel = np.column_stack([np.cos(ang), np.sin(ang)]) * spd[:, None]
    flash = np.zeros(n)
    n_frames = int(round(duration * fps))
    substeps = 2
    dt = 1.0 / fps / substeps
    stop = end_target + 2.0                    # sims that run longer than this are "too slow"
    events, frames, teams_alive = [], [], []
    end_t = None
    alive = np.ones(n_teams, bool)
    for f in range(n_frames):
        t = f / fps
        if not record and t > stop:
            break
        if end_t is None:
            for _ in range(substeps):
                ts = t
                pos += vel * dt
                for axis, lim in ((0, aw), (1, ah)):          # walls
                    lo = pos[:, axis] < r
                    hi = pos[:, axis] > lim - r
                    pos[lo, axis] = r
                    vel[lo, axis] = np.abs(vel[lo, axis])
                    pos[hi, axis] = lim - r
                    vel[hi, axis] = -np.abs(vel[hi, axis])
                d = pos[:, None, :] - pos[None, :, :]
                dist2 = (d ** 2).sum(-1)
                ii, jj = np.nonzero(np.triu(dist2 < (2 * r) ** 2, 1))
                for i, j in zip(ii, jj):
                    dv = pos[i] - pos[j]
                    dd = math.hypot(*dv) or 1e-6
                    nrm = dv / dd
                    rel = float((vel[i] - vel[j]) @ nrm)
                    if rel >= 0:                              # already separating
                        continue
                    vel[i] -= rel * nrm                       # equal-mass elastic bounce
                    vel[j] += rel * nrm
                    overlap = 2 * r - dd
                    pos[i] += nrm * overlap / 2
                    pos[j] -= nrm * overlap / 2
                    if team[i] != team[j]:                    # the rule: one joins the other
                        win, lose = (i, j) if rng.random() < 0.5 else (j, i)
                        team[lose] = team[win]
                        flash[lose] = 1.0
                        mid = (pos[i] + pos[j]) / 2
                        events.append(Event(ts, "lane", mid[0] / aw, mid[1] / ah, int(team[win]), 1.0))
                        counts = np.bincount(team, minlength=n_teams)
                        for k in range(n_teams):
                            if alive[k] and counts[k] == 0:
                                alive[k] = False
                                events.append(Event(ts, "eliminated", 0.5, 0.5, k, 1.0))
                        if alive.sum() == 1:
                            end_t = ts
                            break
                if end_t is not None:
                    break
        else:
            pos += vel / fps                                  # keep floating while celebrating
            for axis, lim in ((0, aw), (1, ah)):
                lo = pos[:, axis] < r
                hi = pos[:, axis] > lim - r
                vel[lo, axis] = np.abs(vel[lo, axis])
                vel[hi, axis] = -np.abs(vel[hi, axis])
                pos[:, axis] = np.clip(pos[:, axis], r, lim - r)
        if record:
            frames.append((pos.copy(), team.copy(), flash.copy()))
            teams_alive.append(alive.copy())
        flash *= 0.85
    return end_t, events, frames, teams_alive


def simulate(style: Style, rng: np.random.Generator, *, width: int, height: int,
             fps: int, duration: float) -> Timeline:
    k = width / 1080
    ax0, ay0, ax1, ay1 = safe_arena(width, height)
    aw, ah = ax1 - ax0, ay1 - ay0
    pal = style.palette_rgb()
    # teams = palette colors with distinct names (so the legend never shows "Blue vs Blue")
    by_name: dict[str, int] = {}
    for i, c in enumerate(pal):
        by_name.setdefault(color_bucket(c), i)
    choices = list(by_name.items())
    n_teams = int(min(len(choices), rng.choice([2, 3, 3, 4])))
    n_teams = max(2, n_teams)
    picked = [choices[i] for i in rng.permutation(len(choices))[:n_teams]]
    team_colors = [ci for _, ci in picked]
    team_names = [name for name, _ in picked]
    per_team = int(rng.choice([8, 10, 12])) if n_teams <= 3 else int(rng.choice([7, 8, 9]))
    r = 24 * k
    v0 = style.speed[0] * k
    end_target = duration - CELEBRATE - IMPLODE - rng.uniform(0.6, 1.2)

    best = None
    for attempt in range(5):
        seed_seq = [int(rng.integers(2**31)), 11]
        lo, hi = 0.25, 4.0
        for _ in range(12):
            mid = math.sqrt(lo * hi)
            end_t, *_ = _run(seed_seq, mid, n_teams=n_teams, per_team=per_team, aw=aw, ah=ah, r=r,
                             v0=v0, fps=fps, duration=duration, end_target=end_target, record=False)
            if end_t is not None and end_t > 6.0:
                miss = abs(end_t - end_target)
                if best is None or miss < best[0]:
                    best = (miss, seed_seq, mid)
            if end_t is None or end_t > end_target:
                lo = mid
            else:
                hi = mid
        if best and best[0] < 2.5:
            break
    if best is None:
        raise RuntimeError("battle: could not fit the battle into this duration")
    _, seed_seq, scale = best
    end_t, events, raw, teams_alive = _run(seed_seq, scale, n_teams=n_teams, per_team=per_team, aw=aw,
                                           ah=ah, r=r, v0=v0, fps=fps, duration=duration,
                                           end_target=end_target, record=True)
    winner = int(raw[-1][1][0])
    implode_start = duration - IMPLODE
    events.append(Event(implode_start, "implode", 0.5, 0.5, 0.5, 1.0))
    events.append(Event(duration, "end", 0.5, 0.5, 0.5, 1.0))
    events.sort(key=lambda e: e.t)

    cx, cy = aw / 2, ah / 2
    n_frames = len(raw)
    frames, counts = [], []
    intensity = np.zeros(n_frames, np.float32)
    snap = None
    total = n_teams * per_team
    for f, (pos, team, flash) in enumerate(raw):
        t = f / fps
        p = pos.copy()
        rad = np.full(len(p), r)
        if t < 0.4:                                            # pop in
            rad *= 1 - (1 - t / 0.4) ** 3
        if t >= implode_start:
            if snap is None:
                snap = pos.copy()
            u = (t - implode_start) / IMPLODE
            e = u ** 2.2
            th = 2 * math.pi * 1.3 * e
            c, s = math.cos(th), math.sin(th)
            dx, dy = snap[:, 0] - cx, snap[:, 1] - cy
            p[:, 0] = cx + (dx * c - dy * s) * (1 - e)
            p[:, 1] = cy + (dx * s + dy * c) * (1 - e)
            rad *= 1 - e
        out = np.zeros((len(p), N_COLS), np.float32)
        out[:, X] = p[:, 0] + ax0
        out[:, Y] = p[:, 1] + ay0
        out[:, R] = rad
        out[:, COLOR] = [team_colors[int(tm)] for tm in team]
        out[:, ALPHA] = 1.0
        out[:, FLASH] = flash
        frames.append(out)
        counts.append(0)
        biggest = np.bincount(team, minlength=n_teams).max()
        intensity[f] = biggest / total

    text_rgb = style.rgb("text_color")
    state = {"lang": "pt"}

    def decor(ctx: cairo.Context, f: int, t: float, light: bool, kk: float) -> None:
        from ..render import _text_centered                    # local import: avoids a cycle
        lang = state.get("lang", "pt")
        alive = teams_alive[min(f, len(teams_alive) - 1)]
        # legend: one chip per team, centered above the arena
        names = [COLOR_NAMES[nm][lang] for nm in team_names]
        size = 46 * kk
        ctx.select_font_face("Malgun Gothic" if lang == "ko" else style.font, cairo.FONT_SLANT_NORMAL,
                             cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(size)
        widths = [gametext.width(ctx, nm, size) + 56 * kk for nm in names]
        gap = 26 * kk
        x = (width - (sum(widths) + gap * (len(names) - 1))) / 2
        y = ay0 - 62 * kk
        for i, nm in enumerate(names):
            on = bool(alive[i])
            cr, cg, cb = pal[team_colors[i]]
            a = 1.0 if on else 0.28
            ctx.set_source_rgba(cr, cg, cb, a)
            ctx.arc(x + 17 * kk, y - size * 0.34, 15 * kk, 0, TAU)
            ctx.fill()
            ctx.move_to(x + 42 * kk, y)
            ctx.set_source_rgba(*text_rgb, a)
            gametext.path(ctx, nm, *ctx.get_current_point(), size)
            ctx.fill()
            if not on:                                         # eliminated: struck through
                ctx.set_source_rgba(*text_rgb, 0.6)
                ctx.set_line_width(3 * kk)
                ctx.move_to(x, y - size * 0.32)
                ctx.line_to(x + widths[i] - 12 * kk, y - size * 0.32)
                ctx.stroke()
            x += widths[i] + gap
        # winner banner
        if end_t is not None and end_t <= t < implode_start + 0.6:
            u = min(1.0, (t - end_t) / 0.35)
            fade = 1.0 if t < implode_start else max(0.0, 1 - (t - implode_start) / 0.6)
            text = WINS[lang].format(c=COLOR_NAMES[team_names[winner]][lang])
            _text_centered(ctx, text, width / 2, ay0 + ah * 0.42, 96 * kk * (0.8 + 0.2 * u), style,
                           u * fade)

    tl = Timeline(width, height, fps, duration, frames, counts, events, intensity,
                  meta={"mechanic": "battle", "lanes": n_teams, "harmony": "static", "rule": "color_battle",
                        "teams": [COLOR_NAMES[nm]["en"] for nm in team_names],
                        "winner": COLOR_NAMES[team_names[winner]]["en"], "end_t": round(end_t or -1, 2),
                        "pop_label": ""},
                  arena=(ax0, ay0, ax1, ay1), decor=decor)
    tl.meta["_decor_state"] = state                            # generate() sets the language here
    return tl
