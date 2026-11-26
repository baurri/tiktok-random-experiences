"""Arcade, part 2: five more "what happens next?" formats (Nov 2026). Same contract
as arcade.py (story simulated at a fixed step, fitted so the outcome lands a few
seconds before the end, numbers on screen on purpose).

- tower:   a hero slice climbs a tower floor by floor, absorbing a weaker enemy on
           each floor (its number adds up); a boss waits at the top: who is bigger?
- ballrun: waves of little slices fall through moving x2 / x3 / ÷2 gates past a saw
           into a moving cup: does the cup reach its goal?
- elim:    numbered slices bounce inside a ring with a growing red arc; touching it
           eliminates you: which number is the last one standing?
- sort:    a ball-sort puzzle solved move by move: does it finish within the limit?
- guess:   slices pour into a jar, then every one is counted out loud: how many?
"""
from __future__ import annotations

import math

import numpy as np

from ..styles import Style
from .. import sprites as sp
from .arcade import (BAD, EXTRA, GOLD, GOOD, HOLD, INK, MAX_SPEED, MIN_SPEED, STEP, TEXT, WHITE, Bouncer, Run,
                     _banner, _geometry, _glass, _label, _lift, _pack, _panel, _presenter, _rounded, _timeline, _tx)
from .base import Timeline
from .battles import _collide, pick_teams

TAU = 2 * math.pi

TEXT.update({
    "floor": {"pt": "ANDAR {n}", "en": "FLOOR {n}", "es": "PISO {n}", "ko": "{n}층"},
    "full": {"pt": "ENCHEU!", "en": "FILLED IT!", "es": "¡SE LLENÓ!", "ko": "가득!"},
    "short": {"pt": "FALTARAM {n}!", "en": "{n} SHORT!", "es": "¡FALTARON {n}!", "ko": "{n}개 부족!"},
    "alive": {"pt": "RESTAM {n}", "en": "{n} LEFT", "es": "QUEDAN {n}", "ko": "{n}개 남음"},
    "number": {"pt": "Nº {n} VENCEU!", "en": "#{n} WINS!", "es": "¡Nº {n} GANÓ!", "ko": "{n}번 승리!"},
    "moves": {"pt": "JOGADAS {n}/{m}", "en": "MOVES {n}/{m}", "es": "JUGADAS {n}/{m}", "ko": "이동 {n}/{m}"},
    "solved": {"pt": "RESOLVIDO!", "en": "SOLVED!", "es": "¡RESUELTO!", "ko": "완료!"},
    "over": {"pt": "PASSOU DO LIMITE!", "en": "OVER THE LIMIT!", "es": "¡PASÓ DEL LÍMITE!", "ko": "제한 초과!"},
    "count": {"pt": "{n} QUIABOS!", "en": "{n} OKRAS!", "es": "¡{n} QUIMBOMBÓS!", "ko": "오크라 {n}개!"},
    "how_many": {"pt": "QUANTOS?", "en": "HOW MANY?", "es": "¿CUÁNTOS?", "ko": "몇 개?"},
})


def _ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def _states(run, end_step):
    """Stories computed from time alone: the state is just the time."""
    run.states = [i * STEP for i in range(end_step + EXTRA + 1)]
    run.end = end_step


# -------------------------------------------------------------------- tower
T_MOVE, T_FIGHT, T_DUEL, T_START = 0.7, 1.0, 3.5, 0.6


def _tower_plan(rng, floors):
    h = int(rng.integers(3, 9))
    h0 = h
    plan = []
    for _ in range(floors):
        rooms = []
        good = int(rng.integers(3))
        for j in range(3):
            if j == good:
                rooms.append(("e", max(1, int(round(h * rng.uniform(0.12, 0.35))))))
                continue
            r = rng.random()
            if r < 0.10 and h < 150:
                rooms.append(("x", 2))
            elif r < 0.32:
                rooms.append(("e", max(1, int(round(h * rng.uniform(0.04, 0.2))))))
            else:
                rooms.append(("e", int(round(h * rng.uniform(1.15, 2.4))) + 1))   # too strong: skip it
        gain = [h if kd == "x" else (v if v < h else -1) for kd, v in rooms]
        ok = [j for j in range(3) if gain[j] > 0]
        pick = int(np.argmax(gain)) if rng.random() < 0.85 else int(rng.choice(ok))
        new = h * 2 if rooms[pick][0] == "x" else h + rooms[pick][1]
        plan.append((rooms, pick, h, new))
        h = new
    return h0, plan, h


def simulate_tower(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    tcol, _ = pick_teams(style, rng, options=(3,))
    c_hero, c_en, c_boss = tcol[0], tcol[1], tcol[-1]
    end_t = duration - HOLD
    per = T_MOVE + T_FIGHT
    floors = max(6, int((end_t - T_START - T_MOVE - T_DUEL) / per))
    h0, plan, hf = _tower_plan(np.random.default_rng([int(rng.integers(2**31)), 61]), floors)
    win = rng.random() < 0.6
    boss = (max(1, int(hf * rng.uniform(0.86, 0.95))) if win
            else int(math.ceil(hf * rng.uniform(1.05, 1.14))) + 1)
    tw = aw * 0.92
    tx0 = (aw - tw) / 2
    rw = tw / 3
    fh = 250 * k
    s_boss = T_START + floors * per
    t_duel = s_boss + T_MOVE
    t_end = t_duel + T_DUEL
    run = Run()
    run.win = win
    _states(run, int(round(t_end / STEP)))

    def room_x(j):
        return tx0 + (j + 0.5) * rw

    def enemy_r(v):
        return float(np.clip(42 * k + 9 * k * math.log10(v + 1), 42 * k, 70 * k))

    def hero_r(h):
        return float(np.clip(62 * k + 8 * k * math.log10(h + 1), 62 * k, 88 * k))

    def scene(t):
        """Where everything is at story time t."""
        if t < T_START:
            f, phase, u = 0, "idle", 0.0
        elif t < s_boss:
            i = int((t - T_START) // per)
            f = i + 1
            tt = t - T_START - i * per
            phase, u = ("move", tt / T_MOVE) if tt < T_MOVE else ("fight", (tt - T_MOVE) / T_FIGHT)
        elif t < t_duel:
            f, phase, u = floors + 1, "move", (t - s_boss) / T_MOVE
        else:
            f, phase, u = floors + 1, "duel", min(1.0, (t - t_duel) / T_DUEL)
        cam = f - 1 + _ease(u) if phase == "move" else float(f)
        prev_x = aw / 2 if f <= 1 else room_x(plan[f - 2][1])
        cur_x = aw / 2 if f in (0, floors + 1) else room_x(plan[f - 1][1])
        if f > floors:
            cur_x = aw * 0.3
        if f == 0:
            h = h0
        elif f <= floors:
            _, pick, hb, ha = plan[f - 1]
            h = hb if phase == "move" else hb + (ha - hb) * _ease(u)
        else:
            h = hf
        bv = boss
        if phase == "duel":
            d = min(hf, boss) * _ease(u * 1.05)
            h, bv = hf - d, boss - d
        if phase == "move":
            hx = prev_x + (cur_x - prev_x) * _ease(u)
            hfl = f - 1 + _ease(u)
            arc = math.sin(math.pi * u) * 70 * k
        else:
            hx, hfl, arc = cur_x, float(f), 0.0
        return f, phase, u, cam, hx, hfl, arc, h, bv

    def sy(fl, cam):
        return ah * 0.70 - (fl - cam) * fh

    n_en = floors * 3

    bump = Bouncer()

    def rows_of(t):
        f, phase, u, cam, hx, hfl, arc, h, bv = scene(t)
        xs, ys, rs, al = np.zeros(n_en), np.full(n_en, -500.0), np.zeros(n_en), np.zeros(n_en)
        fl = np.zeros(n_en)
        pose = np.full(n_en, float(sp.X_WALK))
        for i, (rooms, pick, hb, ha) in enumerate(plan):
            y = sy(i + 1, cam)
            if not -fh < y < ah + fh:
                continue
            for j, (kind, v) in enumerate(rooms):
                if kind != "e":
                    continue
                q = i * 3 + j
                r = enemy_r(v) * 1.1
                xs[q], ys[q], rs[q], al[q] = room_x(j), y + fh * 0.12, r, 1.0
                pose[q] = sp.X_LAUGH if v >= h else sp.X_WALK      # too strong for him: it laughs
                if j == pick and i + 1 <= f:
                    if i + 1 < f or phase in ("fight", "duel") and i + 1 == f:
                        done = i + 1 < f or (phase == "fight" and u >= 1)
                        p = 1.0 if i + 1 < f else u
                        rs[q] = r * (1 - 0.35 * p)
                        al[q] = 0.0 if done else 1.0 - 0.3 * p
                        fl[q] = 0.6 * p
                        pose[q] = sp.X_HIT if p < 0.7 else sp.X_KO
        hr = hero_r(h)
        over = t >= t_end
        boss_dead = phase == "duel" and win and u > 0.97
        hpose = {"idle": sp.H_PEACE, "move": sp.H_JUMP, "fight": sp.H_ANGRY, "duel": sp.H_ANGRY}[phase]
        if over:
            hpose = sp.H_VICTORY if win else sp.H_HIT
        bpose = sp.B_ROAR if phase == "duel" else sp.B_IDLE
        if boss_dead:
            bpose = sp.B_DEFEATED
        boss_y = sy(floors + 1, cam) + fh * 0.12 - 40 * k
        parts = [(xs, ys, rs, c_en, al, fl, sp.MAXIXE, pose),
                 ([aw * 0.68], boss_y, 128 * k, c_boss, 1.0, 0.4 * u if phase == "duel" and u < 0.97 else 0.0,
                  sp.BOSS, bpose),
                 ([hx], sy(hfl, cam) + fh * 0.12 - arc, hr * 1.05, c_hero, 1.0,
                  0.4 if phase == "fight" and u < 0.3 else 0.0, sp.HERO, hpose)]
        return _pack(parts, ox, oy)

    def room(ctx, x, y, w, h_, kk, tint=None):
        _rounded(ctx, x, y, w, h_, 20 * kk)
        ctx.set_source_rgba(*(tint or (0.08, 0.04, 0.12)), 0.42 if tint is None else 0.22)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 0.9)
        ctx.set_line_width(7 * kk)
        ctx.stroke_preserve()
        ctx.set_source_rgba(1, 1, 1, 0.22)
        ctx.set_line_width(2.5 * kk)
        ctx.stroke()

    def decor(ctx, t, lang, light, kk):
        f, phase, u, cam, *_ = scene(t)
        for fl_ in range(max(0, int(cam) - 3), min(floors + 1, int(cam) + 4) + 1):
            y = sy(fl_, cam)
            top = oy + y - fh * 0.42
            if fl_ == 0:
                _panel(ctx, ox + tx0, oy + y + fh * 0.42, tw, 22 * kk, 10 * kk, (0.45, 0.3, 0.55), 1.0, kk, depth=6)
                continue
            if fl_ == floors + 1:
                room(ctx, ox + tx0, top, tw, fh * 0.88, kk, BAD)
                continue
            rooms, pick, hb, ha = plan[fl_ - 1]
            for j, (kind, v) in enumerate(rooms):
                room(ctx, ox + tx0 + j * rw + 6 * kk, top, rw - 12 * kk, fh * 0.88, kk)
                if kind == "x" and not (j == pick and (fl_ < f or (fl_ == f and phase == "fight" and u > 0.5))):
                    sp.draw(ctx, sp.PROP, sp.P_CRATE, ox + room_x(j), oy + y + 24 * kk, 118 * kk,
                            angle=0.05 * math.sin(t * 3 + j))

    def hud(ctx, t, lang, light, kk):
        f, phase, u, cam, hx, hfl, arc, h, bv = scene(t)
        for i in range(max(0, int(cam) - 3), min(floors, int(cam) + 4)):
            rooms, pick, hb, ha = plan[i]
            y = sy(i + 1, cam)
            for j, (kind, v) in enumerate(rooms):
                if j == pick and (i + 1 < f or (i + 1 == f and phase == "fight" and u >= 1)):
                    continue
                shown = v
                if j == pick and i + 1 == f and phase == "fight":
                    shown = max(0, round(v * (1 - _ease(u)))) if kind == "e" else v
                if kind == "x":
                    _label(ctx, "x2", ox + room_x(j), oy + y + 24 * kk, 54 * kk, style, fill=GOLD)
                else:
                    r = enemy_r(v) * 1.1
                    _label(ctx, shown, ox + room_x(j), oy + y + fh * 0.12 + r * 0.45, r * 0.85, style,
                           fill=BAD if v >= h else WHITE)
        hv = int(round(h))                                     # his number, printed on the T-shirt
        hr = hero_r(h) * 1.05
        _label(ctx, hv, ox + hx, oy + sy(hfl, cam) + fh * 0.12 - arc + hr * 0.2,
               min(hr * 0.5, hr * 1.7 / max(2, len(str(hv)))), style, scale=bump("hero", hv, t), fill=GOLD)
        by = sy(floors + 1, cam)
        if -fh < by < ah + fh and not (phase == "duel" and win and u > 0.97):
            _label(ctx, int(round(bv)), ox + aw * 0.68, oy + by + fh * 0.12 - 40 * k - 128 * k - 26 * kk, 72 * kk,
                   style, fill=BAD, scale=bump("boss", int(bv) // 10, t))
        _label(ctx, _tx("floor", lang, n=min(f, floors + 1)), ox + aw / 2, oy - 50 * kk, 58 * kk, style,
               scale=bump("floor", f, t), fill=GOLD)
        if t >= t_end:
            _banner(ctx, style, _tx("win" if win else "close", lang), width, oy + ah * 0.30, kk, t - t_end)

    for i in range(floors):                                   # sounds: land, count up, absorb
        s = T_START + i * per
        run.ev(int(s / STEP), "bounce", 0.5, 0.7, 0.5, 0.6)
        for q in range(6):
            run.ev(int((s + T_MOVE + q * T_FIGHT / 6) / STEP), "lane", room_x(plan[i][1]) / aw, 0.7, q, 0.4)
        run.ev(int((s + per - 0.05) / STEP), "spawn" if plan[i][0][plan[i][1]][0] == "x" else "pop",
               room_x(plan[i][1]) / aw, 0.7, 0.7, 0.8)
    run.ev(int(s_boss / STEP), "implode", 0.5, 0.2, 0.5, 1.0)
    for q in range(int(T_DUEL / 0.12)):
        run.ev(int((t_duel + q * 0.12) / STEP), "lane", 0.5, 0.6, min(5, q * 6 // int(T_DUEL / 0.12)), 0.45)
    run.ev(run.end, "pop", 0.68 if win else 0.3, 0.6, 0.6, 1.3)
    run.ev(run.end, "spawn", 0.5, 0.5, 0.9, 1.4)
    return _timeline("tower", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "tower_absorb", "floors": floors, "boss": int(boss), "hero": int(hf)}, lanes=6)


# ------------------------------------------------------------------ ballrun
R_WAVE, R_CAP = 2.6, 650


def _play_ballrun(seed, k, aw, ah, waves):
    rng = np.random.default_rng(seed)
    run = Run()
    grav = 1100 * k
    br = 15 * k
    bad = int(rng.integers(1, 3)) if rng.random() < 0.5 else -1   # never the first gate: let the crowd grow first
    gates = []
    for i, yf in enumerate((0.24, 0.42, 0.62)):
        op = ("/", 2) if i == bad else ("x", int(rng.choice([2, 2, 3])))
        gates.append({"y": ah * yf, "w": aw * float(rng.uniform(0.46, 0.62)), "ph": float(rng.uniform(0, TAU)),
                      "sp": float(rng.uniform(0.5, 0.9)), "op": op})
    saw = {"y": ah * 0.52, "ph": float(rng.uniform(0, TAU)), "sp": float(rng.uniform(0.7, 1.1)), "r": 46 * k}
    cup_y, cup_w = ah - 130 * k, 300 * k
    cup_ph, src_ph = float(rng.uniform(0, TAU)), float(rng.uniform(0, TAU))
    run.info.update(gates=gates, saw=saw, cup_y=cup_y, cup_w=cup_w, br=br)

    def gx(g, t):
        return aw / 2 + (aw - g["w"]) / 2 * 0.95 * math.sin(g["ph"] + t * g["sp"])

    def sawx(t):
        return aw / 2 + aw * 0.4 * math.sin(saw["ph"] + t * saw["sp"])

    def cupx(t):
        return aw / 2 + (aw - cup_w) / 2 * 0.9 * math.sin(cup_ph + t * 0.55)

    def srcx(t):
        return gx(gates[0], t - 0.25) + aw * 0.08 * math.sin(src_ph + t * 2.1)   # aims at the first gate, not always on time

    run.info.update(gx=gx, sawx=sawx, cupx=cupx, srcx=srcx)
    rel = sorted(0.3 + w * R_WAVE + q * 0.1 for w in range(waves) for q in range(int(rng.integers(6, 11))))
    B = np.zeros((0, 5))                      # x, y, vx, vy, previous y
    U = np.zeros(0, int)                      # gates already crossed (bits)
    count = 0
    landed, killed = [], []
    note_t = pop_t = -10.0
    ri = 0
    step = 0
    while True:
        t = step * STEP
        live = run.end is None
        while ri < len(rel) and rel[ri] <= t:
            B = np.vstack([B, [srcx(t) + rng.normal(0, 6 * k), 30 * k, rng.normal(0, 40 * k), 0.0, 30 * k]])
            U = np.append(U, 0)
            ri += 1
        B[:, 4] = B[:, 1]
        B[:, 3] += grav * STEP
        B[:, 0] += B[:, 2] * STEP
        B[:, 1] += B[:, 3] * STEP
        lo, hi = B[:, 0] < br, B[:, 0] > aw - br
        B[lo, 0], B[hi, 0] = br, aw - br
        B[lo | hi, 2] *= -1
        for gi, g in enumerate(gates):
            bit = 1 << gi
            x0 = gx(g, t)
            cross = (B[:, 4] < g["y"]) & (B[:, 1] >= g["y"]) & (np.abs(B[:, 0] - x0) < g["w"] / 2) & ((U & bit) == 0)
            if not cross.any():
                continue
            U[cross] |= bit
            idx = np.nonzero(cross)[0]
            kind, m = g["op"]
            if kind == "x":
                room = max(0, R_CAP - len(B))
                src = idx[: room // (m - 1)] if m > 1 else idx[:0]
                new = np.repeat(B[src], m - 1, axis=0)
                if len(new):
                    off = np.tile(np.arange(1, m) * 2.4 * br, len(src)) * np.where(rng.random(len(new)) < 0.5, -1, 1)
                    new[:, 0] += off
                    new[:, 2] += rng.normal(0, 90 * k, len(new))
                    B = np.vstack([B, new])
                    U = np.append(U, np.repeat(U[src], m - 1))
                if t - note_t > 0.06:
                    run.ev(step, "lane", x0 / aw, g["y"] / ah, min(5, 2 * gi + 1), 0.45)
                    note_t = t
            else:
                gone = idx[::2]
                killed += [(t, *B[i, :2]) for i in gone[:20]]
                keep = np.ones(len(B), bool)
                keep[gone] = False
                B, U = B[keep], U[keep]
                if t - pop_t > 0.07:
                    run.ev(step, "pop", x0 / aw, g["y"] / ah, 0.5, 0.6)
                    pop_t = t
        if len(B):
            hit = np.hypot(B[:, 0] - sawx(t), B[:, 1] - saw["y"]) < saw["r"] + br
            if hit.any():
                killed += [(t, *B[i, :2]) for i in np.nonzero(hit)[0][:20]]
                B, U = B[~hit], U[~hit]
                if t - pop_t > 0.07:
                    run.ev(step, "pop", sawx(t) / aw, saw["y"] / ah, 0.5, 0.7)
                    pop_t = t
        if len(B):
            cx = cupx(t)
            # just dropped through the cup's mouth
            into = (B[:, 1] >= cup_y) & (B[:, 1] < cup_y + 45 * k) & (np.abs(B[:, 0] - cx) < cup_w / 2 - br) \
                & (B[:, 3] > 0)
            if into.any():
                count += int(into.sum())
                landed.append((t, float(cx)))
                B, U = B[~into], U[~into]
                if t - note_t > 0.05:
                    run.ev(step, "lane", cx / aw, 0.95, 5, 0.4)
                    note_t = t
            out = B[:, 1] > ah + 40 * k
            B, U = B[~out], U[~out]
        landed = [x for x in landed if t - x[0] < 0.35]
        killed = [x for x in killed if t - x[0] < 0.3]
        if live and ri == len(rel) and not len(B):
            run.end = step
            run.info["count"] = count
        run.states.append((t, B[:, :2].astype(np.float32), np.array([bin(u).count("1") for u in U], np.int8),
                           count, list(landed), list(killed)))
        step += 1
        if run.end is not None and step > run.end + EXTRA:
            return run
        if step * STEP > 240:
            raise RuntimeError("ballrun: no outcome")


def simulate_ballrun(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    tcol, _ = pick_teams(style, rng, options=(4,))
    end_t = duration - HOLD
    waves = max(5, int((end_t - 3.0) / R_WAVE))
    run = _play_ballrun([int(rng.integers(2**31)), 67], k, aw, ah, waves)
    c = run.info["count"]
    win = c > 4 and rng.random() < 0.6
    goal = max(2, int(c * rng.uniform(0.88, 0.96))) if win else int(math.ceil(c * rng.uniform(1.04, 1.12))) + 1
    run.win = win
    info = run.info
    gates, saw, cup_y, cup_w, br = info["gates"], info["saw"], info["cup_y"], info["cup_w"], info["br"]
    gx, sawx, cupx, srcx = info["gx"], info["sawx"], info["cupx"], info["srcx"]
    over_t = run.end * STEP

    bump = Bouncer()

    def rows_of(s):
        t, P, lv, count, landed, killed = s
        over = t >= over_t
        hpose = (sp.H_VICTORY if win else sp.H_SAD) if over else sp.H_SKATE
        parts = [([srcx(t)], 50 * k, 84 * k, tcol[0], 1.0, 0.0, sp.HERO, hpose),      # skates along, dropping them
                 ([sawx(t)], saw["y"], saw["r"] * 1.25, tcol[-1], 1.0, 0.0, sp.MAXIXE, sp.X_RAGE)]
        if len(P):
            parts.append((P[:, 0], P[:, 1], br, [tcol[min(int(v), len(tcol) - 1)] for v in lv], 1.0, 0.0,
                          sp.SLICE, np.where(lv > 0, sp.S_HAPPY, sp.S_SCARED)))
        return _pack(parts, ox, oy)

    def decor(ctx, s, lang, light, kk):
        t, P, lv, count, landed, killed = s
        text_rgb = style.rgb("text_color")
        for g in gates:
            x0 = gx(g, t)
            col = GOOD if g["op"][0] == "x" else BAD
            _panel(ctx, ox + x0 - g["w"] / 2, oy + g["y"] - 38 * kk, g["w"], 76 * kk, 22 * kk, col, 0.9, kk)
            _label(ctx, ("x" if g["op"][0] == "x" else "÷") + str(g["op"][1]), ox + x0, oy + g["y"], 62 * kk, style)
        cx = cupx(t)
        fill = min(1.0, count / max(1, goal))
        h = 150 * kk
        col = GOOD if count >= goal else (0.35, 0.75, 1.0)
        top_ = oy + cup_y + h * (1 - fill) - 10 * kk                     # liquid level with a shine
        ctx.move_to(ox + cx - cup_w / 2 + 8 * kk + 10 * kk * (1 - fill), top_)
        ctx.line_to(ox + cx + cup_w / 2 - 8 * kk - 10 * kk * (1 - fill), top_)
        ctx.line_to(ox + cx + cup_w / 2 - 18 * kk, oy + cup_y + h - 14 * kk)
        ctx.line_to(ox + cx - cup_w / 2 + 18 * kk, oy + cup_y + h - 14 * kk)
        ctx.close_path()
        ctx.set_source_rgba(*col, 0.55)
        ctx.fill()

        def cup():
            ctx.move_to(ox + cx - cup_w / 2, oy + cup_y - 10 * kk)
            ctx.line_to(ox + cx - cup_w / 2 + 12 * kk, oy + cup_y + h - 10 * kk)
            ctx.line_to(ox + cx + cup_w / 2 - 12 * kk, oy + cup_y + h - 10 * kk)
            ctx.line_to(ox + cx + cup_w / 2, oy + cup_y - 10 * kk)

        _glass(ctx, cup, kk)
        for (lt, lx) in landed:
            u = (t - lt) / 0.35
            ctx.set_source_rgba(*GOOD, 0.6 * (1 - u))
            ctx.arc(ox + lx, oy + cup_y, 30 * kk + 60 * kk * u, math.pi, TAU)
            ctx.fill()
        for (kt, kx, ky) in killed:
            u = (t - kt) / 0.3
            ctx.set_source_rgba(*BAD, 0.7 * (1 - u))
            ctx.arc(ox + kx, oy + ky, br * (1 + 2 * u), 0, TAU)
            ctx.fill()

    def hud(ctx, s, lang, light, kk):
        t, P, lv, count, landed, killed = s
        _label(ctx, f"{count}/{goal}", ox + cupx(t), oy + cup_y - 70 * kk, 62 * kk, style,
               scale=bump("count", count // 3, t), fill=GOLD if count >= goal else WHITE)
        if t >= over_t:
            text = _tx("full", lang) if win else _tx("short", lang, n=goal - count)
            _banner(ctx, style, text, width, oy + ah * 0.36, kk, t - over_t)

    return _timeline("ballrun", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "ball_multiplier", "waves": waves, "goal": int(goal), "count": int(c)}, lanes=6)


# --------------------------------------------------------------------- elim
def _play_elim(seed, k, aw, ah, n, grow, max_t, record):
    rng = np.random.default_rng(seed)
    run = Run()
    cx, cy = aw / 2, ah * 0.52
    R = min(aw, ah) / 2 - 24 * k
    r = 52 * k if n <= 16 else 46 * k             # big enough to read every number
    pos = []
    while len(pos) < n:
        a, d = rng.uniform(0, TAU), math.sqrt(rng.uniform(0, 1)) * (R - r - 4)
        p = (cx + d * math.cos(a), cy + d * math.sin(a))
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > (2.2 * r) ** 2 for q in pos):
            pos.append(p)
    pos = np.array(pos)
    speed = 430 * k
    ang = rng.uniform(0, TAU, n)
    vel = np.column_stack([np.cos(ang), np.sin(ang)]) * speed
    alive = np.ones(n, bool)
    popt = np.full(n, np.inf)
    a = float(rng.uniform(0, TAU))
    w = float(rng.choice([-1, 1]) * rng.uniform(0.7, 1.1))
    flip = float(rng.uniform(4, 8))
    note_t = -10.0
    run.info.update(c=(cx, cy), R=R, r=r)
    step = 0
    while True:
        t = step * STEP
        hw = min(2.6, 0.18 + grow * t)
        a += w * STEP
        if t > flip:
            w = -w * float(rng.uniform(0.9, 1.2))
            flip += float(rng.uniform(4, 8))
        if run.end is None:
            for _ in range(2):
                pos[alive] += vel[alive] * STEP / 2
                _collide(pos, vel, r, alive)
                d = pos - [cx, cy]
                dist = np.hypot(d[:, 0], d[:, 1])
                for i in np.nonzero(alive & (dist > R - r))[0]:
                    th = math.atan2(d[i, 1], d[i, 0])
                    diff = (th - a + math.pi) % TAU - math.pi
                    if abs(diff) < hw:                         # touched the red arc: out
                        alive[i] = False
                        popt[i] = t
                        run.ev(step, "pop", pos[i, 0] / aw, pos[i, 1] / ah, 0.6, 0.9)
                        if alive.sum() == 1:
                            run.end = step
                            run.info["winner"] = int(np.nonzero(alive)[0][0])
                        continue
                    nrm = d[i] / dist[i]
                    vn = float(vel[i] @ nrm)
                    if vn > 0:
                        vel[i] -= 2 * vn * nrm
                        if t - note_t > 0.1:
                            run.ev(step, "lane", pos[i, 0] / aw, pos[i, 1] / ah, i % 6, 0.35)
                            note_t = t
                    pos[i] = [cx, cy] + nrm * (R - r - 0.5)
                spd = np.hypot(vel[:, 0], vel[:, 1])
                vel *= (speed / np.maximum(spd, 1e-6))[:, None]
                if run.end is not None:
                    break
        if record:
            run.states.append((t, pos.astype(np.float32), alive.copy(), popt.copy(), a, hw))
        step += 1
        if run.end is not None and (not record or step > run.end + EXTRA):
            return run
        if t > max_t:
            return run


def simulate_elim(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    tcol, _ = pick_teams(style, rng, options=(4,))
    end_t = duration - HOLD
    n = int(rng.integers(12, 19))
    seed = [int(rng.integers(2**31)), 71]
    lo, hi, best = 0.002, 0.15, None
    for _ in range(10):
        mid = math.sqrt(lo * hi)
        r_ = _play_elim(seed, k, aw, ah, n, mid, end_t * MAX_SPEED, False)
        if r_.end is None:
            lo = mid
            continue
        spd = r_.end * STEP / end_t
        if best is None or abs(math.log(spd / 1.1)) < abs(math.log(best[1] / 1.1)):
            best = (mid, spd)
        if spd > 1.1:
            lo = mid
        else:
            hi = mid
        if abs(math.log(spd / 1.1)) < 0.08:
            break
    if best is None or not MIN_SPEED <= best[1] <= MAX_SPEED:
        raise RuntimeError("elim: could not fit")
    run = _play_elim(seed, k, aw, ah, n, best[0], end_t * MAX_SPEED + 5, True)
    run.win = True
    (cx, cy), R, r = run.info["c"], run.info["R"], run.info["r"]
    winner = run.info["winner"]
    cols = [tcol[i % len(tcol)] for i in range(n)]
    over_t = run.end * STEP

    bump = Bouncer()

    def rows_of(s):
        t, P, alive, popt, a, hw = s
        since = np.clip((t - popt) / 0.3, 0, 1)
        d = P - [cx, cy]
        ang = (np.arctan2(d[:, 1], d[:, 0]) - a + math.pi) % TAU - math.pi
        danger = alive & (np.abs(ang) < hw + 0.45) & (np.hypot(d[:, 0], d[:, 1]) > R - r * 3)
        ex = np.where(~alive, sp.S_KO, np.where(danger, sp.S_SCARED, -1.0))
        if t >= over_t:
            ex = np.where(alive, sp.S_HAPPY, ex)
        return _pack([(P[:, 0], P[:, 1], r * (1 - 0.3 * since), cols, 1 - since, 0.0, sp.SLICE, ex)], ox, oy)

    def decor(ctx, s, lang, light, kk):
        t, P, alive, popt, a, hw = s
        ctx.new_path()                                       # the ring: dark rim with a light edge
        ctx.arc(ox + cx, oy + cy, R + 6 * kk, 0, TAU)
        ctx.set_source_rgba(*((1, 1, 1, 0.45) if light else (0.08, 0.04, 0.12, 0.35)))
        ctx.fill()
        ctx.arc(ox + cx, oy + cy, R + 8 * kk, 0, TAU)
        ctx.set_source_rgba(*INK, 0.95)
        ctx.set_line_width(16 * kk)
        ctx.stroke()
        ctx.arc(ox + cx, oy + cy, R + 8 * kk, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, 0.35)
        ctx.set_line_width(4 * kk)
        ctx.stroke()
        pulse = 0.5 + 0.5 * math.sin(t * 9)
        ctx.arc(ox + cx, oy + cy, R + 8 * kk, a - hw, a + hw)    # the red danger arc, glowing
        ctx.set_source_rgba(*BAD, 0.35 + 0.25 * pulse)
        ctx.set_line_width(34 * kk)
        ctx.stroke()
        ctx.arc(ox + cx, oy + cy, R + 8 * kk, a - hw, a + hw)
        ctx.set_source_rgba(*_lift(BAD, 0.3), 1.0)
        ctx.set_line_width(14 * kk)
        ctx.stroke()

    def hud(ctx, s, lang, light, kk):
        t, P, alive, popt, a, hw = s
        for i in np.nonzero(alive)[0]:                           # the number on the slice's chin
            _label(ctx, i + 1, ox + P[i, 0], oy + P[i, 1] + r * 0.55, r * 0.62, style, fill=GOLD)
        n_alive = int(alive.sum())
        _label(ctx, _tx("alive", lang, n=n_alive), ox + aw / 2, oy + cy - R - 64 * kk, 60 * kk, style,
               scale=bump("alive", n_alive, t))
        if t >= over_t:
            _banner(ctx, style, _tx("number", lang, n=winner + 1), width, oy + cy - R * 0.45, kk, t - over_t)
            _presenter(ctx, t, over_t, "show", ox, oy, aw, ah, kk)

    return _timeline("elim", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "red_arc_elimination", "players": n, "winner": winner + 1}, lanes=6)


# --------------------------------------------------------------------- sort
CAPT = 4


def _solve_sort(tubes, cap=CAPT, limit=60000):
    def done(s):
        return all(not t or (len(t) == cap and len(set(t)) == 1) for t in s)

    def moves(s):
        out = []
        for i, a in enumerate(s):
            if not a or (len(a) == cap and len(set(a)) == 1):
                continue
            for j, b in enumerate(s):
                if i == j or len(b) >= cap or (b and b[-1] != a[-1]) or (not b and len(set(a)) == 1):
                    continue
                run_len = 1
                while run_len < len(a) and a[-1 - run_len] == a[-1]:
                    run_len += 1
                out.append(((3 if b else 0) + len(b) - (1 if run_len < len(a) else 0), i, j))
        out.sort(reverse=True)
        return [(i, j) for _, i, j in out]

    def apply(s, i, j):
        lst = [list(t) for t in s]
        lst[j].append(lst[i].pop())
        return tuple(tuple(t) for t in lst)

    start = tuple(tuple(t) for t in tubes)
    seen = {tuple(sorted(start))}
    stack, path = [(start, iter(moves(start)))], []
    while stack:
        s, it = stack[-1]
        if done(s):
            return path
        for i, j in it:
            ns = apply(s, i, j)
            key = tuple(sorted(ns))
            if key in seen:
                continue
            seen.add(key)
            path.append((i, j))
            stack.append((ns, iter(moves(ns))))
            break
        else:
            stack.pop()
            if path:
                path.pop()
        if len(seen) > limit:
            return None
    return None


def simulate_sort(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    tcol, _ = pick_teams(style, rng, options=(6,))
    nc = int(np.clip(len(tcol), 3, 6))
    pal_n = len(style.palette_rgb())
    while len(tcol) < nc:                                      # two-color palettes: borrow any other entry
        tcol.append(next(i for i in range(pal_n) if i not in tcol) if pal_n > len(tcol) else tcol[0])
    end_t = duration - HOLD
    sol = tubes = None
    cap = CAPT if nc >= 5 else 5                               # few colors: taller tubes, more moves
    for _ in range(60):
        balls = rng.permutation(np.repeat(np.arange(nc), cap))
        tubes = [list(balls[i * cap:(i + 1) * cap]) for i in range(nc)] + [[], []]
        if any(len(set(t)) == 1 and len(t) == cap for t in tubes):
            continue
        sol = _solve_sort(tubes, cap)
        if sol and (end_t - 1.5) / 1.9 <= len(sol) <= (end_t - 1.5) / 0.4:
            break
        sol = None
    if sol is None:
        raise RuntimeError("sort: no puzzle fits")
    m = len(sol)
    mt = (end_t - 1.5) / m                                     # seconds per move (story time)
    nt = nc + 2
    spc = aw / nt
    tw = min(spc * 0.8, 112 * k)
    br = min(tw * 0.42, 42 * k)
    bottom = ah * 0.70
    th = cap * 2.1 * br + 24 * k
    lift = bottom - th - 70 * k
    # ball ids per tube after every move
    ids, colors, nid = [], [], 0
    for tb in tubes:
        ids.append([])
        for c in tb:
            ids[-1].append(nid)
            colors.append(int(c))
            nid += 1
    snaps, done_at = [[list(x) for x in ids]], {}
    for q, (i, j) in enumerate(sol):
        cur = [list(x) for x in snaps[-1]]
        cur[j].append(cur[i].pop())
        snaps.append(cur)
        if len(cur[j]) == cap and len({colors[b] for b in cur[j]}) == 1:
            done_at.setdefault(j, q)
    win = rng.random() < 0.6
    limit = m + int(rng.integers(1, 6)) if win else max(5, m - int(rng.integers(1, 5)))
    t_end = 1.0 + m * mt
    bump = Bouncer()
    run = Run()
    run.win = win
    _states(run, int(round(t_end / STEP)))

    def slot(tb, h):
        return (tb + 0.5) * spc, bottom - 12 * k - br - h * 2.1 * br

    def scene(t):
        q = int(max(0.0, t - 1.0) // mt)
        if t < 1.0 or q >= m:
            return min(q, m) if t >= 1.0 else 0, None, 0.0
        return q, sol[q], (t - 1.0 - q * mt) / mt

    def rows_of(t):
        q, mv, u = scene(t)
        xs, ys = np.zeros(nid), np.zeros(nid)
        fl = np.zeros(nid)
        cur = snaps[q]
        for tb, stack in enumerate(cur):
            for h, b in enumerate(stack):
                xs[b], ys[b] = slot(tb, h)
        if mv is not None:
            i, j = mv
            b = cur[i][-1]
            x0, y0 = slot(i, len(cur[i]) - 1)
            x1, y1 = slot(j, len(cur[j]))
            if u < 0.3:
                xs[b], ys[b] = x0, y0 + (lift - y0) * _ease(u / 0.3)
            elif u < 0.65:
                xs[b], ys[b] = x0 + (x1 - x0) * _ease((u - 0.3) / 0.35), lift
            else:
                xs[b], ys[b] = x1, lift + (y1 - lift) * _ease((u - 0.65) / 0.35)
            fl[b] = 0.3
        ex = np.full(nid, -1.0)
        if mv is not None:
            ex[cur[mv[0]][-1]] = sp.S_SCARED if u < 0.65 else sp.S_HAPPY     # whee
        for tb, qd in done_at.items():
            if qd < q:
                for b in cur[tb]:
                    fl[b] = max(fl[b], 0.6 * math.exp(-(t - 1.0 - (qd + 1) * mt) * 3))
                    ex[b] = sp.S_HAPPY                               # a finished tube is a happy tube
        return _pack([(xs, ys, br, [tcol[c] for c in colors], 1.0, fl, sp.SLICE, ex)], ox, oy)

    def decor(ctx, t, lang, light, kk):
        q, mv, u = scene(t)
        for tb in range(nt):
            x = ox + (tb + 0.5) * spc
            full = tb in done_at and done_at[tb] < q

            def tube():
                ctx.move_to(x - tw / 2, oy + bottom - th)
                ctx.line_to(x - tw / 2, oy + bottom - tw / 2)
                ctx.arc_negative(x, oy + bottom - tw / 2, tw / 2, math.pi, 0)
                ctx.line_to(x + tw / 2, oy + bottom - th)

            _glass(ctx, tube, kk, tint=GOOD if full else (1, 1, 1))
            _panel(ctx, x - tw / 2 - 10 * kk, oy + bottom - th - 16 * kk, tw + 20 * kk, 20 * kk, 8 * kk,
                   GOOD if full else (0.55, 0.45, 0.65), 1.0, kk, gloss=False, depth=4)

    def hud(ctx, t, lang, light, kk):
        q, mv, u = scene(t)
        over = q > limit
        _label(ctx, _tx("moves", lang, n=q, m=limit), ox + aw / 2, oy + bottom - th - 210 * kk, 66 * kk, style,
               0.6 + 0.4 * math.sin(t * 12) ** 2 if over else 1.0, scale=bump("moves", q, t),
               fill=BAD if over else WHITE)
        if t >= t_end:
            _banner(ctx, style, _tx("solved" if win else "over", lang), width, oy + ah * 0.18, kk, t - t_end)
            _presenter(ctx, t, t_end, "win" if win else "lose", ox, oy, aw, ah, kk)

    for q, (i, j) in enumerate(sol):                          # lift tick, drop note, finished tube chord
        t0 = 1.0 + q * mt
        run.ev(int(t0 / STEP), "bounce", (i + 0.5) / nt, 0.5, 0.5, 0.4)
        run.ev(int((t0 + 0.98 * mt) / STEP), "lane", (j + 0.5) / nt, 0.6, colors[snaps[q][i][-1]] % 6, 0.45)
        if done_at.get(j) == q:
            run.ev(int((t0 + mt) / STEP), "spawn", (j + 0.5) / nt, 0.6, 0.9, 1.1)
        if q == limit and not win:
            run.ev(int((t0 + mt) / STEP), "pop", 0.5, 0.3, 0.5, 1.0)
    run.ev(run.end, "spawn", 0.5, 0.4, 0.9, 1.4)
    return _timeline("sort", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "ball_sort", "colors": nc, "moves": m, "limit": int(limit)}, lanes=6)


# -------------------------------------------------------------------- guess
G_COUNT, G_SETTLE = 8.0, 1.6


def _play_guess(seed, k, aw, ah, pour, rate, tcol):
    rng = np.random.default_rng(seed)
    run = Run()
    jx0, jx1 = aw * 0.12, aw * 0.88
    jy0, jy1 = ah * 0.24, ah - 24 * k
    spout_y = jy0 - 70 * k
    grav = 2600 * k
    n = int(pour * rate)
    drops = np.sort(rng.uniform(0.3, pour, n))
    rr_all = rng.uniform(20, 31, n) * k
    col_all = rng.choice(tcol, n)
    pos = np.zeros((0, 2))
    prev = np.zeros((0, 2))
    rr = np.zeros(0)
    di = 0
    c0 = pour + G_SETTLE
    order = None
    count_t = np.full(n, np.inf)
    sph = float(rng.uniform(0, TAU))
    run.info.update(jar=(jx0, jy0, jx1, jy1), spout_y=spout_y, n=n, rr=rr_all, col=col_all, c0=c0)
    note_t = -10.0
    step = 0
    while True:
        t = step * STEP
        sx = aw / 2 + (jx1 - jx0) * 0.4 * math.sin(sph + t * 1.3)
        while di < n and drops[di] <= t:
            pos = np.vstack([pos, [sx, spout_y]])
            prev = np.vstack([prev, [sx + rng.normal(0, 1.5 * k), spout_y - 3 * k]])
            rr = np.append(rr, rr_all[di])
            di += 1
            if rng.random() < 0.5:
                run.ev(step, "bounce", sx / aw, 0.2, 0.5, 0.3)
        for _ in range(2):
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
                pos[:, 0] = np.clip(pos[:, 0], jx0 + rr, jx1 - rr)
                floor = pos[:, 1] > jy1 - rr
                pos[:, 1] = np.minimum(pos[:, 1], jy1 - rr)
                prev[floor, 0] += (pos[floor, 0] - prev[floor, 0]) * 0.2
        if t >= c0 and order is None:
            order = np.argsort(-pos[:, 1], kind="stable")       # bottom first
            sched = c0 + G_COUNT * (np.arange(1, n + 1) / n) ** 0.75   # speeds up
            count_t[order] = sched
            for i, ts in enumerate(sched):
                if ts - note_t > 0.045 or i == n - 1:
                    run.ev(int(round(ts / STEP)), "lane", 0.5, 0.5, min(5, 6 * i // n), 0.4)
                    note_t = ts
            run.end = int(round(sched[-1] / STEP)) + 6
            run.ev(run.end, "spawn", 0.5, 0.4, 0.9, 1.4)
        run.states.append((t, pos.astype(np.float32), int((count_t <= t).sum())))
        step += 1
        if run.end is not None and step > run.end + EXTRA:
            run.info["count_t"] = count_t
            return run


def simulate_guess(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    tcol, _ = pick_teams(style, rng, options=(4,))
    end_t = duration - HOLD
    pour = max(8.0, end_t - G_SETTLE - G_COUNT - 0.4)
    rate = float(rng.uniform(2.2, 3.0))
    run = _play_guess([int(rng.integers(2**31)), 73], k, aw, ah, pour, rate, tcol)
    run.win = True
    info = run.info
    jx0, jy0, jx1, jy1 = info["jar"]
    n, rr_all, col_all, c0, count_t = info["n"], info["rr"], info["col"], info["c0"], info["count_t"]
    spout_y = info["spout_y"]
    over_t = run.end * STEP
    bump = Bouncer()

    def rows_of(s):
        t, P, counted = s
        m = len(P)
        xs, ys = np.zeros(n), np.full(n, -500.0)
        xs[:m], ys[:m] = P[:, 0], P[:, 1]
        al = (np.arange(n) < m).astype(float)
        fl = np.clip(1 - (t - count_t) / 0.35, 0, 1) * (count_t <= t)
        ex = np.where(count_t <= t, sp.S_HAPPY, -1.0)          # counted ones smile
        return _pack([(xs, ys, rr_all, col_all, al, fl, sp.SLICE, ex)], ox, oy)

    def decor(ctx, s, lang, light, kk):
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

    def hud(ctx, s, lang, light, kk):
        t, P, counted = s
        y = oy + spout_y - 90 * kk
        if t < c0:
            _label(ctx, _tx("how_many", lang), ox + aw / 2, y, 76 * kk, style, 1.0,
                   scale=1 + 0.06 * math.sin(t * 5), fill=GOLD)
        elif t < over_t:
            _label(ctx, counted, ox + aw / 2, y, 120 * kk, style, scale=bump("n", counted, t))
        else:
            _banner(ctx, style, _tx("count", lang, n=n), width, y, kk, t - over_t)
        _presenter(ctx, t, over_t, "show", ox, oy, aw, ah, kk, think_from=c0)

    return _timeline("guess", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "count_the_jar", "count": int(n)}, lanes=6)
