"""Arcade, part 2: five more "what happens next?" formats (Nov 2026). Same contract
as arcade.py (story simulated at a fixed step, fitted so the outcome lands a few
seconds before the end, numbers on screen on purpose).

- tower:   the Quiabo Mocassim climbs a tower floor by floor, absorbing a weaker enemy on
           each floor (his number adds up). Not a clean climb: mystery crates (x2 or ÷2),
           Maxixe ambushes and stumbles cost him points; at the top, a blow-for-blow duel
           with the boss where whoever wins falls behind first (comeback or heartbreak).
- ballrun: waves of little slices fall through moving x2 / x3 / ÷2 gates past a saw
           into a moving cup: does the cup reach its goal?
- elim:    numbered slices bounce inside a ring with a growing red arc; touching it
           eliminates you: which number is the last one standing?
- sort:    a ball-sort puzzle solved move by move: does it finish within the limit?
- guess:   slices pour into a jar, then every one is counted out loud: how many?
"""
from __future__ import annotations

import bisect
import math

import numpy as np

from ..styles import Style
from .. import sprites as sp
from .arcade import (BAD, EXTRA, GOLD, GOOD, HOLD, INK, MAX_SPEED, MIN_SPEED, STEP, TEXT, WHITE, WIN_P, Bouncer, Run,
                     _alert, _banner, _geometry, _glass, _label, _lift, _pack, _panel, _presenter, _rounded, _spread,
                     _timeline, _tx)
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
T_MOVE, T_FIGHT, T_HURT, T_START = 0.7, 1.0, 1.6, 0.6
T_FACE, T_BLOW, N_BLOWS = 0.9, 0.85, 8          # boss duel: face-off, then blow for blow (the playback
                                                # runs ~1.6x by then: ~0.5 s a blow on screen)
T_DUEL = T_FACE + N_BLOWS * T_BLOW
HIT_AT = 0.32                                   # share of a setback / blow where the hit lands
CAM_UP = 0.3                                    # the boss arena sits a little lower on screen
REVEAL = 0.35                                   # share of the fight when a mystery crate opens


def _tower_plan(rng, floors):
    """Rooms per floor, the hero's pick and his number before / after. Not a clean climb:
    a mystery crate he gambles on (x2 or ÷2), and planned setbacks (a Maxixe ambush or a
    stumble) that cost him points, so the climb has frustration and comebacks.
    Floor = (rooms, pick, h before, h after the room, setback or None, h after the setback)."""
    h = int(rng.integers(3, 9))
    h0 = h
    n_hurt = int(np.clip(floors // 6 + rng.integers(0, 2), 2, 5))      # about one every 5-6 floors
    hurt_at = set(_spread(rng, 2, floors, n_hurt, gap=3))
    plan = []
    for i in range(floors):
        rooms = []
        good = int(rng.integers(3))
        mj = (good + 1 + int(rng.integers(2))) % 3 if i >= 1 and rng.random() < 0.2 else -1   # mystery crate
        for j in range(3):
            if j == good:
                rooms.append(("e", max(1, int(round(h * rng.uniform(0.12, 0.35))))))
            elif j == mj:
                rooms.append(("?", "x" if rng.random() < 0.5 else "/"))
            else:
                r = rng.random()
                if r < 0.10 and h < 150:
                    rooms.append(("x", 2))
                elif r < 0.32:
                    rooms.append(("e", max(1, int(round(h * rng.uniform(0.04, 0.2))))))
                else:
                    rooms.append(("e", int(round(h * rng.uniform(1.15, 2.4))) + 1))   # too strong: skip it
        gain = [h if kd == "x" else (v if kd == "e" and v < h else -1) for kd, v in rooms]
        ok = [j for j in range(3) if gain[j] > 0]
        if mj >= 0 and i not in hurt_at and rng.random() < 0.6:
            pick = mj                                                  # he gambles on the crate
        else:
            pick = int(np.argmax(gain)) if rng.random() < 0.85 else int(rng.choice(ok))
        kd, v = rooms[pick]
        if kd == "?":
            new = h * 2 if v == "x" else max(1, h // 2)
        else:
            new = h * 2 if kd == "x" else h + v
        hurt, after = None, new
        if i in hurt_at:
            loss = max(1, int(round(new * rng.uniform(0.22, 0.38))))
            hurt = ("ambush" if rng.random() < 0.55 else "trip", loss)
            after = new - loss
        plan.append((rooms, pick, h, new, hurt, after))
        h = after
    return h0, plan, h


def _duel_plan(rng, H, B, win):
    """Blow for blow, the winner lands the last one. The winner's blows grow and the loser's
    shrink, so whoever wins falls behind first: a comeback, or hope and then heartbreak.
    The winner is left with a sliver: a close fight. -> [(hero attacks, hero hp, boss hp)]"""
    r = float(rng.uniform(0.04, 0.13))
    att = [((N_BLOWS - 1 - i) % 2 == 0) == win for i in range(N_BLOWS)]
    n_h = sum(att)

    def split(total, m, rising):
        w = np.sort(rng.uniform(0.4, 1.6, m)) * np.linspace(0.6, 1.4, m)
        w = w if rising else w[::-1]
        return np.diff(np.concatenate([[0.0], np.round(np.cumsum(total * w / w.sum()))]))

    out = []
    for _ in range(40):
        to_boss = split(B if win else B - max(1, round(B * r)), n_h, win)
        to_hero = split(H - max(1, round(H * r)) if win else H, N_BLOWS - n_h, not win)
        hh, bb, ih, ib, behind, out = H, B, 0, 0, False, []
        for i, a in enumerate(att):
            if a:
                bb -= to_boss[ih]
                ih += 1
            else:
                hh -= to_hero[ib]
                ib += 1
            out.append((a, int(hh), int(bb)))
            if i < N_BLOWS - 1 and (hh / H < bb / B) == win:
                behind = True
        if behind and min(min(o[1], o[2]) for o in out[:-1]) > 0:
            break
    return out


def simulate_tower(style: Style, rng, *, width, height, fps, duration) -> Timeline:
    k, ox, oy, aw, ah = _geometry(width, height)
    tcol, _ = pick_teams(style, rng, options=(3,))
    c_hero, c_en, c_boss = tcol[0], tcol[1], tcol[-1]
    end_t = duration - HOLD
    per = T_MOVE + T_FIGHT
    budget = end_t - T_START - T_MOVE - T_FACE - (N_BLOWS - 1 + HIT_AT) * T_BLOW
    floors = max(6, int(budget / (per + T_HURT / 5.5)))
    prng = np.random.default_rng([int(rng.integers(2**31)), 61])
    h0, plan, hf = _tower_plan(prng, floors)
    win = rng.random() < WIN_P
    boss = max(2, int(round(hf * rng.uniform(0.95, 1.15))))       # about his size: anyone's fight
    duel = _duel_plan(prng, hf, boss, win)
    tw = aw * 0.92
    tx0 = (aw - tw) / 2
    rw = tw / 3
    fh = 250 * k
    segs = []                                                     # (start, floor, phase, length)
    t = T_START
    for i, fl in enumerate(plan):
        segs += [(t, i + 1, "move", T_MOVE), (t + T_MOVE, i + 1, "fight", T_FIGHT)]
        t += per
        if fl[4]:
            segs.append((t, i + 1, "hurt", T_HURT))
            t += T_HURT
    seg_t = [s_[0] for s_ in segs]
    s_boss = t
    t_duel = s_boss + T_MOVE
    t_end = t_duel + T_FACE + (N_BLOWS - 1 + HIT_AT) * T_BLOW     # the last blow lands
    hx_duel, bx_duel = aw * 0.27, aw * 0.70
    run = Run()
    run.win = win
    _states(run, int(round(t_end / STEP)))
    fly = np.random.default_rng([int(prng.integers(2**31)), 7])
    fly_v = np.column_stack([fly.uniform(150, 420, 5) * np.where(np.arange(5) % 2, -1, 1),
                             -fly.uniform(520, 820, 5)]) * k       # bits that fly off when he trips

    def room_x(j):
        return tx0 + (j + 0.5) * rw

    def enemy_r(v):
        return float(np.clip(42 * k + 9 * k * math.log10(v + 1), 42 * k, 70 * k))

    def hero_r(h):
        return float(np.clip(68 * k + 8 * k * math.log10(max(1.0, h) + 1), 68 * k, 92 * k))

    boss_r = 170 * k

    def hero_place(hfl, cam, h, arc):
        """Hero centre y and size. Stepping into the boss arena he grows (a fight at eye level)
        and stands on its floor."""
        w = min(1.0, max(0.0, hfl - floors))
        hr = hero_r(hf if w > 0 else h) * (1 + 0.75 * w)
        floor = sy(floors + 1, cam) + fh * 0.40
        return (sy(hfl, cam) + fh * 0.12) * (1 - w) + (floor - hr * 1.05) * w - arc, hr

    def duel_state(td):
        """Hero hp, boss hp, current blow (-1 in the face-off), progress within the blow."""
        q = int((td - T_FACE) // T_BLOW) if td >= T_FACE else -1
        hh, bb = float(hf), float(boss)
        for i in range(min(max(q, 0), N_BLOWS)):
            hh, bb = float(duel[i][1]), float(duel[i][2])
        u = 0.0
        if 0 <= q < N_BLOWS:
            u = (td - T_FACE - q * T_BLOW) / T_BLOW
            _, h1, b1 = duel[q]
            e = _ease((u - HIT_AT) / 0.25)
            hh, bb = hh + (h1 - hh) * e, bb + (b1 - bb) * e
        return hh, bb, q, u

    def scene(t):
        """Where everything is at story time t."""
        if t < T_START:
            f, phase, u = 0, "idle", 0.0
        elif t < s_boss:
            s0, f, phase, dur = segs[bisect.bisect_right(seg_t, t) - 1]
            u = min(1.0, (t - s0) / dur)
        elif t < t_duel:
            f, phase, u = floors + 1, "move", (t - s_boss) / T_MOVE
        else:
            f, phase, u = floors + 1, "duel", t - t_duel           # duel: u = seconds into it
        cam = f - 1 + _ease(u) if phase == "move" else float(f)
        if f > floors:
            cam = floors + (1 + CAM_UP) * (_ease(u) if phase == "move" else 1.0)
        prev_x = aw / 2 if f <= 1 else room_x(plan[f - 2][1])
        cur_x = hx_duel if f > floors else (aw / 2 if f == 0 else room_x(plan[f - 1][1]))
        bv = float(boss)
        if f == 0:
            h = float(h0)
        elif f <= floors:
            rooms, pick, hb, new, hurt, after = plan[f - 1]
            if phase == "move":
                h = float(hb)
            elif phase == "fight":
                q = u if rooms[pick][0] != "?" else (u - REVEAL) / (1 - REVEAL)
                h = hb + (new - hb) * _ease(q)
            else:
                h = new + (after - new) * _ease((u - HIT_AT) / 0.3)
        else:
            h = float(hf)
            if phase == "duel":
                h, bv, _, _ = duel_state(u)
        if phase == "move":
            hx = prev_x + (cur_x - prev_x) * _ease(u)
            hfl = f - 1 + _ease(u)
            arc = math.sin(math.pi * u) * 70 * k
        else:
            hx, hfl, arc = cur_x, float(f), 0.0
        return f, phase, u, cam, hx, hfl, arc, h, bv

    def sy(fl, cam):
        return ah * 0.70 - (fl - cam) * fh

    def lunge(u, dist):
        """Attack offset within a blow: dash in, hit, step back."""
        if u < HIT_AT:
            return dist * _ease(u / HIT_AT)
        return dist * (1 - _ease((u - HIT_AT) / 0.45))

    def ambusher(t, f, u, hx):
        """The Maxixe that jumps him, steals the points and runs off laughing: x, y offset, alpha."""
        side = -1 if hx < aw / 2 else 1
        x0, xa = (aw / 2 + side * (aw / 2 + 110 * k)), hx + side * 75 * k
        if u < HIT_AT:
            q = u / HIT_AT
            return x0 + (xa - x0) * _ease(q), -math.sin(math.pi * q) * 110 * k, 1.0
        if u < 0.55:
            return xa + side * 30 * k * _ease((u - HIT_AT) / 0.2), 0.0, 1.0
        q = (u - 0.55) / 0.45
        return xa + side * 30 * k + (x0 - xa) * _ease(q), -abs(math.sin(q * 9)) * 18 * k, 1.0

    def duel_moves(td):
        """Attack offsets in the duel: hero dx, hero dy (a hop), boss dx."""
        _, _, q, bu = duel_state(td)
        if not 0 <= q < N_BLOWS:
            return 0.0, 0.0, 0.0
        if duel[q][0]:
            hop = math.sin(math.pi * bu / HIT_AT) * 60 * k if bu < HIT_AT else 0.0
            return lunge(bu, bx_duel - hx_duel - 250 * k), -hop, 0.0
        return 0.0, 0.0, -lunge(bu, 110 * k)

    n_en = floors * 3
    bump = Bouncer()

    def rows_of(t):
        f, phase, u, cam, hx, hfl, arc, h, bv = scene(t)
        xs, ys, rs, al = np.zeros(n_en), np.full(n_en, -500.0), np.zeros(n_en), np.zeros(n_en)
        fl = np.zeros(n_en)
        pose = np.full(n_en, float(sp.X_WALK))
        for i, (rooms, pick, hb, ha, hurt, after) in enumerate(plan):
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
                    if i + 1 < f or phase in ("fight", "hurt") and i + 1 == f:
                        p = 1.0 if i + 1 < f or phase == "hurt" else u
                        rs[q] = r * (1 - 0.35 * p)
                        al[q] = 0.0 if p >= 1 else 1.0 - 0.3 * p
                        fl[q] = 0.6 * p
                        pose[q] = sp.X_HIT if p < 0.7 else sp.X_KO
        over = t >= t_end
        hy, hr = hero_place(hfl, cam, h, arc)
        boss_y = sy(floors + 1, cam) + fh * 0.40 - boss_r
        hpose = {"idle": sp.H_PEACE, "move": sp.H_JUMP, "fight": sp.H_ANGRY, "hurt": sp.H_ANGRY,
                 "duel": sp.H_ANGRY}[phase]
        hflash = 0.4 if phase == "fight" and u < 0.3 else 0.0
        bpose, bflash, bx = (sp.B_ROAR if phase == "duel" else sp.B_IDLE), 0.0, bx_duel
        amb = ([-500.0], 0.0, 50 * k, 0.0, sp.X_RAGE)                # x, y, r, alpha, pose
        bits = (np.full(5, -500.0), np.full(5, -500.0), 0.0)
        if 1 <= f <= floors:
            rooms, pick, hb, new, hurt, after = plan[f - 1]
            if phase == "fight" and rooms[pick][0] == "?" and rooms[pick][1] == "/" and u >= REVEAL:
                hpose, hflash = sp.H_SHOCKED, 0.6 * math.exp(-(u - REVEAL) * 8)
            if phase == "hurt":
                kind, loss = hurt
                hpose = sp.H_SHOCKED if u < HIT_AT else (sp.H_HIT if u < 0.78 else sp.H_ANGRY)
                if u >= HIT_AT:
                    hflash = 0.8 * math.exp(-(u - HIT_AT) * 10)
                if kind == "ambush":
                    ax, ay, aa = ambusher(t, f, u, hx)
                    amb = ([ax], hy + ay, enemy_r(loss) * 1.1, aa, sp.X_RAGE if u < HIT_AT else sp.X_LAUGH)
                elif u >= HIT_AT:
                    tau = (u - HIT_AT) * T_HURT
                    bits = (hx + fly_v[:, 0] * tau, hy - hr * 0.3 + fly_v[:, 1] * tau + 0.5 * 1900 * k * tau ** 2,
                            max(0.0, 1 - tau / (T_HURT * (1 - HIT_AT))))
        lock = 0
        if phase == "duel":
            hh, bb, q, bu = duel_state(u)
            lock = sp.LOCK                                       # he keeps facing the boss
            dx, dy, bdx = duel_moves(u)
            hx, hy, bx = hx + dx, hy + dy, bx + bdx
            if 0 <= q < N_BLOWS:
                if duel[q][0]:
                    hpose = sp.H_JUMP if bu < HIT_AT + 0.2 else sp.H_ANGRY
                    if bu >= HIT_AT:
                        bpose = sp.B_HURT if bu < HIT_AT + 0.45 else sp.B_ROAR
                        bflash = 0.8 * math.exp(-(bu - HIT_AT) * 10)
                else:
                    bpose = sp.B_ROAR
                    if bu >= HIT_AT:
                        hpose = sp.H_HIT if bu < HIT_AT + 0.45 else sp.H_ANGRY
                        hflash = 0.8 * math.exp(-(bu - HIT_AT) * 10)
        if over:
            since = t - t_end
            if win:
                hpose, bpose = sp.H_VICTORY, sp.B_DEFEATED
            else:
                hpose, bpose = (sp.H_HIT if since < 0.9 else sp.H_SAD), sp.B_IDLE   # arms crossed, smug
        parts = [(xs, ys, rs, c_en, al, fl, sp.MAXIXE, pose),
                 ([bx], boss_y, boss_r, c_boss, max(0.0, 1 - (t - t_end - 1.6) / 0.6) if over and win else 1.0,
                  bflash, sp.BOSS, bpose),
                 ([hx], hy, hr * 1.05, c_hero, 1.0, hflash, sp.HERO, hpose + lock),
                 (amb[0], amb[1], amb[2], c_en, amb[3], 0.0, sp.MAXIXE, amb[4]),
                 (bits[0], bits[1], 20 * k, c_hero, bits[2], 0.0, sp.SLICE, sp.S_SCARED)]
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

    def opened(fl_, j, f, phase, u):
        """Has the hero already opened the crate in this room?"""
        rooms, pick = plan[fl_ - 1][:2]
        if j != pick:
            return False
        at = REVEAL if rooms[j][0] == "?" else 0.5
        return fl_ < f or (fl_ == f and (phase == "hurt" or (phase == "fight" and u > at)))

    def decor(ctx, t, lang, light, kk):
        f, phase, u, cam, *_ = scene(t)
        for fl_ in range(max(0, int(cam) - 3), min(floors + 1, int(cam) + 4) + 1):
            y = sy(fl_, cam)
            top = oy + y - fh * 0.42
            if fl_ == 0:
                _panel(ctx, ox + tx0, oy + y + fh * 0.42, tw, 22 * kk, 10 * kk, (0.45, 0.3, 0.55), 1.0, kk, depth=6)
                continue
            if fl_ == floors + 1:                          # the boss arena: two floors tall
                room(ctx, ox + tx0, oy + y + fh * 0.46 - 1.95 * fh, tw, 1.95 * fh, kk, BAD)
                continue
            rooms = plan[fl_ - 1][0]
            for j, (kind, v) in enumerate(rooms):
                room(ctx, ox + tx0 + j * rw + 6 * kk, top, rw - 12 * kk, fh * 0.88, kk)
                if kind in ("x", "?") and not opened(fl_, j, f, phase, u):
                    sp.draw(ctx, sp.PROP, sp.P_CRATE, ox + room_x(j), oy + y + 24 * kk, 118 * kk,
                            angle=0.05 * math.sin(t * 3 + j) + (0.08 * math.sin(t * 17) if kind == "?" else 0.0))

    def hp_bar(ctx, x, y, frac, color, kk):
        bw_, bh_ = 230 * kk, 28 * kk
        _rounded(ctx, x - bw_ / 2, y, bw_, bh_, bh_ / 2)
        ctx.set_source_rgba(0.1, 0.05, 0.12, 0.85)
        ctx.fill()
        if frac > 0:
            _rounded(ctx, x - bw_ / 2 + 4 * kk, y + 4 * kk, (bw_ - 8 * kk) * frac, bh_ - 8 * kk, (bh_ - 8 * kk) / 2)
            ctx.set_source_rgb(*color)
            ctx.fill()

    def hud(ctx, t, lang, light, kk):
        f, phase, u, cam, hx, hfl, arc, h, bv = scene(t)
        for i in range(max(0, int(cam) - 3), min(floors, int(cam) + 4)):
            rooms, pick = plan[i][:2]
            y = sy(i + 1, cam)
            for j, (kind, v) in enumerate(rooms):
                if j == pick and (i + 1 < f or (i + 1 == f and (phase == "hurt" or phase == "fight" and u >= 1))):
                    continue
                if kind == "?":
                    if opened(i + 1, j, f, phase, u):
                        good = v == "x"
                        _label(ctx, "x2" if good else "÷2", ox + room_x(j), oy + y - fh * 0.27, 64 * kk, style,
                               fill=GOLD if good else BAD, scale=1 + 0.5 * math.exp(-(u - REVEAL) * 8))
                    else:
                        _label(ctx, "?", ox + room_x(j), oy + y + 24 * kk, 64 * kk, style, fill=GOLD)
                elif kind == "x":
                    _label(ctx, "x2", ox + room_x(j), oy + y + 24 * kk, 54 * kk, style, fill=GOLD)
                else:
                    shown = v
                    if j == pick and i + 1 == f and phase == "fight":
                        shown = max(0, round(v * (1 - _ease(u))))
                    r = enemy_r(v) * 1.1
                    _label(ctx, shown, ox + room_x(j), oy + y + fh * 0.12 + r * 0.45, r * 0.85, style,
                           fill=BAD if v >= h else WHITE)
        hv = int(round(h))                                     # his number, printed on the T-shirt
        hy, hr = hero_place(hfl, cam, h, arc)
        hr *= 1.05
        if phase == "duel":
            dx, dy, _ = duel_moves(u)
            hx, hy = hx + dx, hy + dy
        _label(ctx, hv, ox + hx, oy + hy + hr * 0.2, min(hr * 0.5, hr * 1.7 / max(2, len(str(hv)))), style,
               scale=bump("hero", hv, t), fill=GOLD)
        if 1 <= f <= floors:                                   # the setback, spelled out
            rooms, pick, hb, new, hurt, after = plan[f - 1]
            since, word, lost = None, None, 0
            if phase == "hurt" and u >= HIT_AT:
                since, word, lost = (u - HIT_AT) * T_HURT, hurt[0], new - after
            elif phase == "fight" and rooms[pick][0] == "?" and u >= REVEAL:
                since = (u - REVEAL) * T_FIGHT
                word, lost = ("lucky", 0) if rooms[pick][1] == "x" else ("trap", hb - new)
            if since is not None:
                _alert(ctx, style, _tx(word, lang), since, ox + aw / 2, oy + hy - hr - 190 * kk, aw * 0.92, kk,
                       good=word == "lucky")
                if lost and since < 0.9:
                    _label(ctx, f"-{lost}", ox + hx + 70 * kk, oy + hy - hr - 30 * kk - 110 * kk * since, 76 * kk,
                           style, 1 - since / 0.9, fill=BAD)
            if phase == "hurt" and hurt[0] == "ambush" and u >= 0.5:      # the thief runs off with them
                ax, ay, _ = ambusher(t, f, u, hx)
                _label(ctx, f"+{hurt[1]}", ox + ax, oy + hy + ay - enemy_r(hurt[1]) * 1.3, 52 * kk, style, fill=BAD)
            if phase == "hurt" and hurt[0] == "trip" and HIT_AT <= u < 0.9:
                sp.draw(ctx, sp.PROP, sp.P_DIZZY, ox + hx, oy + hy - hr * 1.05, 110 * kk, angle=0.3 * math.sin(t * 8))
        by = sy(floors + 1, cam)
        boss_dead = t >= t_end and win
        if -fh < by < ah + fh and not boss_dead:
            bx = bx_duel + (duel_moves(u)[2] if phase == "duel" else 0.0)
            top_b = oy + by + fh * 0.40 - 2 * boss_r                # top of his crown
            _label(ctx, int(round(bv)), ox + bx, top_b - 66 * kk, 72 * kk, style, fill=BAD,
                   scale=bump("boss", int(round(bv)), t))
            if phase == "duel":
                hp_bar(ctx, ox + bx, top_b - 30 * kk, max(0.0, bv / boss), BAD, kk)
        if phase == "duel":
            hp_bar(ctx, ox + hx, oy + hy - hr - 40 * kk, max(0.0, h / hf), GOOD, kk)
            hh, bb, q, bu = duel_state(u)
            if 0 <= q < N_BLOWS and bu >= HIT_AT:              # damage numbers fly off the one hit
                since = (bu - HIT_AT) * T_BLOW
                prev = (hf, boss) if q == 0 else duel[q - 1][1:]
                if duel[q][0]:                                 # beside the one who took it
                    dmg, x, y = prev[1] - duel[q][2], ox + bx_duel + boss_r * 1.15, oy + by + fh * 0.40 - boss_r * 1.3
                else:
                    dmg, x, y = prev[0] - duel[q][1], ox + hx_duel - hr * 1.2, oy + hy - hr * 0.2
                if dmg > 0 and since < 0.6:
                    _label(ctx, f"-{dmg}", x, y - 120 * kk * since, 76 * kk, style, 1 - since / 0.6,
                           fill=BAD, scale=1 + 0.4 * math.exp(-since * 10))
        if s_boss <= t < t_duel + T_FACE:
            since = t - s_boss
            _label(ctx, _tx("boss", lang), ox + aw / 2, oy + ah * 0.40, 120 * kk, style,
                   0.6 + 0.4 * math.sin(since * 14), scale=1 + 0.3 * math.exp(-since * 6), fill=BAD)
        _label(ctx, _tx("floor", lang, n=min(f, floors + 1)), ox + aw / 2, oy - 50 * kk, 58 * kk, style,
               scale=bump("floor", f, t), fill=GOLD)
        if t >= t_end:
            _banner(ctx, style, _tx("win" if win else "close", lang), width, oy + ah * 0.30, kk, t - t_end)

    def at(s):
        return int(round(s / STEP))

    for (s0, f, phase, dur) in segs:                          # sounds
        rooms, pick, hb, new, hurt, after = plan[f - 1]
        x = room_x(pick) / aw
        if phase == "move":
            run.ev(at(s0), "bounce", 0.5, 0.7, 0.5, 0.6)
        elif phase == "fight":
            kind = rooms[pick][0]
            if kind == "?":
                good = rooms[pick][1] == "x"
                run.ev(at(s0 + REVEAL * dur), "spawn" if good else "pop", x, 0.7, 0.9 if good else 0.4, 1.1)
                if not good:
                    run.ev(at(s0 + REVEAL * dur), "lane", x, 0.7, 0, 0.7)
                for q in range(4):
                    run.ev(at(s0 + (REVEAL + q * 0.12) * dur), "lane", x, 0.7, (q + 2) if good else (3 - q), 0.4)
            else:
                for q in range(6):
                    run.ev(at(s0 + q * dur / 6), "lane", x, 0.7, q, 0.4)
                run.ev(at(s0 + dur - 0.05), "spawn" if kind == "x" else "pop", x, 0.7, 0.7, 0.8)
        else:
            run.ev(at(s0 + HIT_AT * dur), "pop", x, 0.7, 0.4, 1.0)            # the hit: shake
            run.ev(at(s0 + HIT_AT * dur), "lane", x, 0.7, 0, 0.7)
            for q in range(4):
                run.ev(at(s0 + (HIT_AT + 0.06 + q * 0.06) * dur), "lane", x, 0.7, 3 - q, 0.4)
    run.ev(at(s_boss), "implode", 0.5, 0.2, 0.5, 1.0)
    for q, (hero_hits, hh, bb) in enumerate(duel):
        s_hit = t_duel + T_FACE + (q + HIT_AT) * T_BLOW
        last = q == N_BLOWS - 1
        x = (bx_duel if hero_hits else hx_duel) / aw
        left = (bb / boss) if hero_hits else (hh / hf)
        run.ev(at(s_hit), "pop", x, 0.65, 0.5, 1.4 if last else 0.9)
        run.ev(at(s_hit), "lane", x, 0.65, int(5 * (1 - left)), 0.5)
        run.ev(at(s_hit - HIT_AT * T_BLOW), "bounce", x, 0.65, 0.5, 0.4)
    run.ev(run.end, "spawn", 0.5, 0.5, 0.9, 1.4)
    n_set = sum(1 for p in plan if p[4]) + sum(1 for p in plan if p[0][p[1]] == ("?", "/"))
    return _timeline("tower", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "tower_absorb", "floors": floors, "boss": int(boss), "hero": int(hf),
                      "setbacks": n_set}, lanes=6)


# ------------------------------------------------------------------ ballrun
R_WAVE, R_CAP = 2.6, 650


def _play_ballrun(seed, k, aw, ah, waves):
    rng = np.random.default_rng(seed)
    run = Run()
    grav = 1100 * k
    br = 15 * k
    bad = int(rng.integers(1, 3))             # always one ÷2 gate, never the first: let the crowd grow first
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
    win = c > 4 and rng.random() < WIN_P
    goal = (max(2, min(c - 1, int(c * rng.uniform(0.92, 0.98)))) if win     # fills it with a handful to spare
            else int(math.ceil(c * rng.uniform(1.02, 1.07))) + 1)           # a handful short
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

    def apply_moves(tb, mvs):
        st = [list(x) for x in tb]
        for i, j in mvs:
            st[j].append(st[i].pop())
        return st

    def legal(st):
        out = []
        for i, a in enumerate(st):
            if not a or (len(a) == cap and len(set(a)) == 1):
                continue
            for j, b in enumerate(st):
                if i != j and len(b) < cap and (not b or b[-1] == a[-1]) and (b or len(set(a)) > 1):
                    out.append((i, j))
        return out

    mistakes: set = set()                                      # wrong moves: frustration, then recovery
    for _ in range(int(rng.integers(1, 3))):
        for _try in range(10):
            q = int(rng.integers(2, max(3, int(len(sol) * 0.6))))
            if any(abs(q - x) < 3 for x in mistakes):
                continue
            st = apply_moves(tubes, sol[:q])
            opts = [mv for mv in legal(st) if mv != sol[q]]
            if not opts:
                continue
            bad = opts[int(rng.integers(len(opts)))]
            rest = _solve_sort(apply_moves(st, [bad]), cap)
            if rest is None or len(rest) < len(sol) - q or q + 1 + len(rest) > (end_t - 1.5) / 0.4:
                continue
            sol = sol[:q] + [bad] + rest
            mistakes = {x for x in mistakes if x < q} | {q}
            break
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
    win = rng.random() < WIN_P
    limit = m + int(rng.integers(0, 3)) if win else max(5, m - int(rng.integers(1, 3)))   # tight either way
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
            ok = q not in mistakes
            ex[cur[mv[0]][-1]] = sp.S_SCARED if u < 0.65 or not ok else sp.S_HAPPY     # whee (or oops)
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
        done = [x for x in mistakes if 1.0 + (x + 1) * mt <= t]
        if done:
            _alert(ctx, style, _tx("oops", lang), t - 1.0 - (max(done) + 1) * mt, ox + aw / 2,
                   oy + bottom - th - 320 * kk, aw * 0.9, kk)
        if t >= t_end:
            _banner(ctx, style, _tx("solved" if win else "over", lang), width, oy + ah * 0.18, kk, t - t_end)
            _presenter(ctx, t, t_end, "win" if win else "lose", ox, oy, aw, ah, kk)

    for q, (i, j) in enumerate(sol):                          # lift tick, drop note, finished tube chord
        t0 = 1.0 + q * mt
        run.ev(int(t0 / STEP), "bounce", (i + 0.5) / nt, 0.5, 0.5, 0.4)
        run.ev(int((t0 + 0.98 * mt) / STEP), "lane", (j + 0.5) / nt, 0.6, colors[snaps[q][i][-1]] % 6, 0.45)
        if done_at.get(j) == q:
            run.ev(int((t0 + mt) / STEP), "spawn", (j + 0.5) / nt, 0.6, 0.9, 1.1)
        if q in mistakes:
            run.ev(int((t0 + mt) / STEP), "pop", (j + 0.5) / nt, 0.6, 0.4, 0.75)
            run.ev(int((t0 + mt) / STEP), "lane", (j + 0.5) / nt, 0.6, 0, 0.6)
        if q == limit and not win:
            run.ev(int((t0 + mt) / STEP), "pop", 0.5, 0.3, 0.5, 1.0)
    run.ev(run.end, "spawn", 0.5, 0.4, 0.9, 1.4)
    return _timeline("sort", style, width, height, fps, duration, run, rows_of, decor, hud,
                     {"rule": "ball_sort", "colors": nc, "moves": m, "limit": int(limit),
                      "mistakes": len(mistakes)}, lanes=6)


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
