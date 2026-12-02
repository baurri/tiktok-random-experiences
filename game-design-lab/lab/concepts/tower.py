"""CONCEITO B — Quiabo Tower: trace a rota (referências: puzzles de batalha numérica, torres, roguelites).

Each floor of the Jiló Rei's tower is a 3x4 grid of rooms. With ONE finger the player
draws the route from the entrance (bottom) to the stairs (top), through adjacent rooms,
never twice through the same room. Then the Quiabo walks it:
- Maxixe with a power number: if the hero is stronger he wins and absorbs that power;
- x2 / x3 crates multiply, +N coins add, spikes cost 30%, "?" rooms are a gamble.
Order matters (bonuses before the strong enemies, multipliers last), so every floor is a
small spatial puzzle, not a sum. Strategic layer: a skill charge saved across floors
(Baba de Quiabo halves one enemy) and a relic picked between floors.

Experimental (prototype only): Baba de Quiabo (okra slime, the vegetable's best-known
trait), relics Óculos Escuros / Mocassim de Ferro / Boné da Sorte, spike traps.
"""
from __future__ import annotations

import itertools
import math

import cairo
import numpy as np

from engine import sprites as sp

from .. import hud
from ..director import Game as BaseGame, approach
from ..director import fmt_int as _fmt_int
from ..gfx import (BAD, GOLD, GOOD, H, INK, OKRA, ORANGE, PINK, PURPLE, TAU, TEAL, W, WHITE, YELLOW, Canvas,
                   blur_region, brand_backdrop, ease_in_out, ease_out, lift, panel, rounded, shade, spring)

PARAMS = {
    "seed": 5,
    "hero_power": 10,
    "skill_charge": 6,          # fights needed to recharge Baba de Quiabo
    "trap_loss": 0.30,
    "cell_w": 300, "cell_h": 262, "gap": 18,
    "grid_top": 470,
    "floors_total": 10,
}
AUDIO = {"bpm": 118.0, "music_level": 0.8}

ROWS, COLS = 4, 3
START, END = (3, 1), (0, 1)

# hand-designed floors for the recorded session (row 0 = top). (kind, value)
#  E enemy  B big enemy  K boss  M multiplier  A add (coins)  T trap  Q mystery (hidden content)  . empty
FLOORS = {
    1: [[("E", 34), ("E", 52), ("A", 12)],
        [("M", 2), ("E", 16), ("T", 0)],
        [("E", 9), ("A", 6), ("E", 70)],
        [("A", 5), (".", 0), ("E", 14)]],
    2: [[("E", 230), ("E", 170), ("Q", ("M", 2))],
        [("A", 40), ("B", 430), ("E", 120)],
        [("E", 260), ("T", 0), ("M", 2)],
        [("E", 190), (".", 0), ("A", 25)]],
    8: [[("E", 900), ("B", 0), ("E", 1400)],
        [("Q", ("M", 3)), ("T", 0), ("E", 520)],
        [("E", 380), ("Q", ("T", 0)), ("A", 150)],
        [("E", 260), (".", 0), ("M", 2)]],
    10: [[("E", 2600), ("K", 0), ("E", 2900)],
         [("M", 2), ("E", 1700), ("A", 400)],
         [("E", 900), ("Q", ("M", 2)), ("T", 0)],
         [("A", 300), (".", 0), ("E", 1100)]],
}

# floors reached after a time cut are scaled to the hero's real power at that moment
# (designed for a hero of power REF); the guardian at the stairs is set just out of reach
# without the skill, so the saved Baba de Quiabo decides the floor.
FLOOR_REF = {8: 1000, 10: 2400}
GUARDIAN = {8: 1.35, 10: 1.5}


def round2(v):
    """Two significant digits: 1234 -> 1200 (numbers a player reads at a glance)."""
    if v < 100:
        return int(round(v))
    m = 10 ** (len(str(int(v))) - 2)
    return int(round(v / m) * m)


RELICS = {
    "glasses": {"title": "Óculos Escuros", "desc": "Revela o que há nas salas ?", "icon": None, "rarity": "raro"},
    "iron": {"title": "Mocassim de Ferro", "desc": "Ignora a 1ª armadilha de cada andar", "icon": (sp.HERO, sp.H_JUMP),
             "rarity": "raro"},
    "luck": {"title": "Boné da Sorte", "desc": "+50% nas moedas das salas", "icon": (sp.PROP, sp.P_CROWN),
             "rarity": "comum"},
}


def _glasses_icon(cv, x, y, size, a):
    ctx = cv.ctx
    s = size / 100
    for dx in (-24, 24):
        rounded(ctx, x + dx * s - 20 * s, y - 13 * s, 40 * s, 28 * s, 10 * s)
        ctx.set_source_rgba(0.05, 0.05, 0.08, a)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, a)
        ctx.set_line_width(4 * s)
        ctx.stroke()
        rounded(ctx, x + dx * s - 14 * s, y - 9 * s, 14 * s, 6 * s, 3 * s)
        ctx.set_source_rgba(1, 1, 1, 0.6 * a)
        ctx.fill()
    ctx.move_to(x - 6 * s, y - 4 * s)
    ctx.line_to(x + 6 * s, y - 4 * s)
    ctx.set_line_width(5 * s)
    ctx.set_source_rgba(0.05, 0.05, 0.08, a)
    ctx.stroke()


RELICS["glasses"]["icon"] = _glasses_icon


def _slime_icon(cv, x, y, size, a):
    ctx = cv.ctx
    s = size / 100
    g = (0.55, 0.9, 0.3)
    for dx, dy, r in ((0, 0, 30), (-24, 14, 16), (26, 16, 14), (6, -30, 10), (-10, 34, 9)):
        ctx.arc(x + dx * s, y + dy * s, r * s, 0, TAU)
        ctx.set_source_rgba(*g, 0.92 * a)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, a)
        ctx.set_line_width(3 * s)
        ctx.stroke()
        ctx.arc(x + dx * s - r * 0.35 * s, y + dy * s - r * 0.35 * s, r * 0.28 * s, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, 0.7 * a)
        ctx.fill()


def fmt_int(n):
    """Game-style numbers: 9.870 / 98,7K / 1,24M."""
    n = int(n)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M".replace(".", ",")
    if n >= 100_000:
        return f"{n / 1000:.0f}K"
    if n >= 10_000:
        return f"{n / 1000:.1f}K".replace(".", ",")
    return _fmt_int(n)


def neighbors(r, c):
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        rr, cc = r + dr, c + dc
        if 0 <= rr < ROWS and 0 <= cc < COLS:
            yield rr, cc


def all_paths():
    out = []

    def dfs(cell, seen, path):
        if cell == END:
            out.append(list(path))
            return
        for nb in neighbors(*cell):
            if nb not in seen:
                seen.add(nb)
                path.append(nb)
                dfs(nb, seen, path)
                path.pop()
                seen.discard(nb)

    dfs(START, {START}, [START])
    return out


PATHS = all_paths()


class Game(BaseGame):
    def __init__(self, params):
        super().__init__(params)
        p = self.p
        self.power = p["hero_power"]
        self.shown_power = float(self.power)
        self.coins = 0
        self.floor_no = 1
        self.relics: list[str] = []
        self.charge = 0                      # fights since the last skill use
        self.state = "intro"
        self.st_t = 0.0
        self.grid = None
        self.cam = 0.0                       # vertical scroll offset for floor transitions
        self.hero_rc = START
        self.hero_xy = self.cell_center(*START)
        self.path: list[tuple[int, int]] = []
        self.actions: list[dict] = []
        self.act = None
        self.finger = hud.Finger()
        self.finger.visible = False
        self.glide = hud.Glide(W / 2, H - 200)
        self.bounce_t = -9.0
        self.pop_label = None
        self.relic_menu = None
        self.result_t = None
        self.banner = None
        self.skill_fx = None
        self.floor_done = False
        self.tower_done = False
        self.duel = None
        self.load_floor(1)

    # ---------------------------------------------------------------- layout
    def cell_rect(self, r, c):
        p = self.p
        cw, ch, gap = p["cell_w"], p["cell_h"], p["gap"]
        x0 = (W - (COLS * cw + (COLS - 1) * gap)) / 2
        return x0 + c * (cw + gap), p["grid_top"] + r * (ch + gap) + self.cam, cw, ch

    def cell_center(self, r, c):
        x, y, w, h = self.cell_rect(r, c)
        return x + w / 2, y + h * 0.80

    # ------------------------------------------------------------- floors
    def load_floor(self, n, layout=None):
        self.floor_no = n
        lay = layout or FLOORS[n]
        if layout is None and n in FLOOR_REF:
            k = self.power / FLOOR_REF[n]

            def sc(cell):
                kind, v = cell
                if kind == "Q":
                    return kind, sc(v)
                return (kind, round2(v * k)) if kind in "EBKA" and v else (kind, v)
            lay = [[sc(cell) for cell in row] for row in lay]
        self.grid = [[{"k": k, "v": v, "done": False, "t": -9.0, "revealed": False} for (k, v) in row] for row in lay]
        if "glasses" in self.relics:
            for row in self.grid:
                for room in row:
                    room["revealed"] = True
        if layout is None and n in GUARDIAN:
            best_pre = 0
            for path in PATHS:
                ok, fp, _, _ = self.simulate(path[:-1], self.power, 0, True)
                if ok:
                    best_pre = max(best_pre, fp)
            self.grid[END[0]][END[1]]["v"] = round2(best_pre * GUARDIAN[n])
        self.hero_rc = START
        self.path = []
        self.finger.trail = []
        self.state, self.st_t = "intro", 0.0
        self.floor_done = False
        self.iron_used = False

    def room_value(self, room, know):
        """(kind, value) as the planner sees it (mystery rooms: only with the glasses)."""
        k, v = room["k"], room["v"]
        if k == "Q":
            return tuple(v) if (know or room["revealed"]) else ("Q", 0)
        return k, v

    def simulate(self, path, power, charge, know=True, iron=None):
        """Outcome of walking `path`: (ok, final power, skill cell, coins)."""
        p = power
        skill_ready = charge >= self.p["skill_charge"]
        skill_at = None
        iron = ("iron" in self.relics) if iron is None else iron
        coins = 0
        for (r, c) in path[1:]:
            k, v = self.room_value(self.grid[r][c], know)
            if k == "Q":                      # unknown: assume the worst (cautious player)
                k, v = "T", 0
            if k in ("E", "B", "K"):
                if p > v:
                    p += v
                elif skill_ready and skill_at is None and p > v // 2:
                    skill_at = (r, c)
                    p += v // 2
                else:
                    return False, p, None, coins
            elif k == "M":
                p *= v
            elif k == "A":
                p += v
                coins += v
            elif k == "T":
                if iron:
                    iron = False
                else:
                    p = int(p * (1 - self.p["trap_loss"]))
        return True, p, skill_at, coins

    def plan(self, silent_know=True):
        best = None
        know = "glasses" in self.relics
        for path in PATHS:
            ok, fp, skill_at, _ = self.simulate(path, self.power, self.charge, know)
            if not ok:
                continue
            # tie-break: keep the skill if the result is equal, fewer rooms
            score = fp - (1 if skill_at else 0) * 0.5 - len(path) * 0.01
            if best is None or score > best[0]:
                best = (score, path, skill_at, fp)
        return best

    # ------------------------------------------------------------- actions
    def build_actions(self, path, skill_at):
        acts = []
        for cell in path[1:]:
            acts.append({"a": "move", "cell": cell, "dur": 0.32})
            r, c = cell
            room = self.grid[r][c]
            k = room["k"]
            if k == "Q":
                acts.append({"a": "reveal", "cell": cell, "dur": 0.45})
                k = room["v"][0]
            if cell == skill_at:
                acts.append({"a": "skill", "cell": cell, "dur": 1.25})
            dur = {"E": 0.62, "B": 0.85, "K": 3.4, "M": 0.55, "A": 0.42, "T": 0.62, ".": 0.0}[k]
            if dur:
                acts.append({"a": "resolve", "cell": cell, "dur": dur})
        acts.append({"a": "exit", "dur": 1.1})
        return acts

    def start_action(self):
        self.act = self.actions.pop(0) if self.actions else None
        if self.act:
            self.act["t"] = 0.0
            self.act["applied"] = False
            if self.act["a"] == "move":
                self.act["from"] = self.hero_xy
                self.act["to"] = self.cell_center(*self.act["cell"])
                self.sound("tick", 0.6)

    def apply_room(self, cell):
        r, c = cell
        room = self.grid[r][c]
        k, v = room["k"], room["v"]
        if k == "Q":
            k, v = v
        x, y = self.cell_center(r, c)
        room["done"] = True
        room["t"] = self.real
        if k in ("E", "B", "K"):
            v_eff = v // 2 if room.get("slimed") else v
            self.power += v_eff
            self.charge += 1
            big = k != "E"
            self.fx.stamps.impact(x, y - 110, 230 if big else 170, 0.25)
            self.fx.kill_burst(x, y - 90, [OKRA, YELLOW, WHITE], big)
            self.fx.shake.add(0.35 if big else 0.18)
            self.fx.hitstop(0.08 if not big else 0.14)
            self.fx.float.add(x, y - 200, f"+{fmt_int(v_eff)}", GOOD, 64, life=0.9)
            self.sound("hit", 0.8)
            self.sound("pop", 0.6)
            self.sound("boom_small" if big else "crunch", 0.5)
        elif k == "M":
            self.power *= v
            self.fx.rings.add(x, y - 100, 40, 300, GOLD, 0.45, 16)
            self.fx.parts.burst(self.rng, x, y - 100, 26, [GOLD, YELLOW, WHITE], speed=(300, 800), up=200)
            self.fx.float.add(x, y - 210, f"x{v}!", GOLD, 84, life=1.0)
            self.sound("gate_good", 0.9)
            self.sound("crate", 0.6)
        elif k == "A":
            gain = int(v * (1.5 if "luck" in self.relics else 1))
            self.power += gain
            self.coins += gain
            self.fx.float.add(x, y - 200, f"+{fmt_int(gain)}", GOLD, 60, life=0.8)
            self.fx.parts.burst(self.rng, x, y - 90, 12, [GOLD, YELLOW], speed=(200, 500), up=250)
            self.sound("coin", 0.8)
        elif k == "T":
            if "iron" in self.relics and not self.iron_used:
                self.iron_used = True
                self.fx.float.add(x, y - 200, "BLOQUEADO!", TEAL, 56)
                self.sound("thud", 0.6)
            else:
                loss = int(self.power * self.p["trap_loss"])
                self.power -= loss
                self.fx.float.add(x, y - 200, "-30%", BAD, 70, life=0.9)
                self.fx.flash.hit(0.25, BAD)
                self.fx.shake.add(0.3)
                self.sound("hurt", 0.8)
                self.sound("crunch", 0.5)
                self.hurt_t = self.real
        self.bounce_t = self.real

    # ---------------------------------------------------------------- update
    def ui(self, dt):
        self.finger.update(dt)
        self.glide.update(dt)
        st = self.state
        self.st_t += dt
        t = self.st_t
        self.shown_power = approach(self.shown_power, self.power, 9.0, dt)
        if abs(self.shown_power - self.power) < 0.6:
            self.shown_power = float(self.power)
        if self.relic_menu is not None:
            self.relic_ui(dt)
            return
        if self.result_t is not None:
            return
        if st == "intro":
            if t > 0.75:
                best = self.plan()
                self.plan_best = best
                _, path, skill_at, fp = best
                self.path = path
                self.skill_at = skill_at
                self.state, self.st_t = "think", 0.0
                self.d.mark(f"floor_{self.floor_no}")
        elif st == "think":
            if t > 0.55:
                self.state, self.st_t = "draw", 0.0
                self.finger.visible = True
                self.finger.keep_trail = True
                self.finger.trail = []
                x, y = self.cell_center(*START)
                self.finger.point(x, y - 120, down=True)
                self.draw_i = 0
                self.sound("tap", 0.5)
        elif st == "draw":
            seg_t = 0.17
            pts = [self.cell_center(r, c) for r, c in self.path]
            pts = [(x, y - 120) for x, y in pts]
            u = t / seg_t
            i = int(u)
            if i >= len(pts) - 1:
                self.finger.point(*pts[-1], down=True)
                if t > seg_t * (len(pts) - 1) + 0.25:
                    self.finger.point(*pts[-1], down=False)
                    self.finger.keep_trail = False
                    self.state, self.st_t = "run", 0.0
                    self.actions = self.build_actions(self.path, self.skill_at)
                    self.start_action()
                    self.sound("go", 0.6)
            else:
                f = ease_in_out(u - i)
                x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f
                y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f
                self.finger.point(x, y, down=True)
                if i != self.draw_i:
                    self.draw_i = i
                    self.sound("tick", 0.8, semis=i)
        elif st == "run":
            self.finger.visible = self.act is not None and self.act["a"] == "skill"
            if self.fx.freeze > 0:
                return
            a = self.act
            if a is None:
                return
            a["t"] += dt
            u = min(1.0, a["t"] / a["dur"])
            if a["a"] == "move":
                e = ease_in_out(u)
                fx_, fy_ = a["from"]
                tx, ty = a["to"]
                self.hero_xy = (fx_ + (tx - fx_) * e, fy_ + (ty - fy_) * e - math.sin(u * math.pi) * 40)
                if u >= 1:
                    self.hero_rc = a["cell"]
            elif a["a"] == "reveal":
                r, c = a["cell"]
                if not self.grid[r][c]["revealed"] and u > 0.3:
                    self.grid[r][c]["revealed"] = True
                    self.sound("chest", 0.6)
            elif a["a"] == "skill":
                self.skill_ui(a, u)
            elif a["a"] == "resolve":
                r, c = a["cell"]
                room = self.grid[r][c]
                k = room["v"][0] if room["k"] == "Q" else room["k"]
                if k == "K":
                    self.boss_duel(a, u)
                elif not a["applied"] and u > (0.45 if k in "EB" else 0.2):
                    a["applied"] = True
                    self.apply_room(a["cell"])
            elif a["a"] == "exit":
                if not a["applied"]:
                    a["applied"] = True
                    self.sound("whoosh", 0.6)
                    self.d.mark(f"floor_{self.floor_no}_clear")
                tx, ty = self.cell_center(*END)
                self.hero_xy = (tx, ty - 200 * ease_in_out(min(1.0, u * 1.6)))
                if u >= 1:
                    self.floor_done = True
            if a["t"] >= a["dur"]:
                self.start_action()

    def skill_ui(self, a, u):
        """Finger taps the skill button, a blob of okra slime flies and glues the enemy."""
        r, c = a["cell"]
        bx, by = W / 2, H - 150
        ex, ey = self.cell_center(r, c)
        t = a["t"]
        if t < 0.35:
            self.glide.to(bx + 30, by + 10, 2200) if self.glide.arrived and (self.glide.tx, self.glide.ty) != (
                bx + 30, by + 10) else None
            self.finger.point(self.glide.x, self.glide.y, down=False)
        elif not a.get("tapped"):
            a["tapped"] = True
            self.finger.point(bx + 30, by + 10, down=True)
            self.finger.tap()
            self.sound("tap", 0.7)
            self.sound("slime", 0.9)
            self.charge = 0
            self.skill_fx = {"t0": self.real, "from": (bx, by - 40), "to": (ex, ey - 100)}
            self.d.mark("skill")
        elif t > 0.45:
            self.finger.point(self.finger.x, self.finger.y, down=False)
        if t > 0.8 and not self.grid[r][c].get("slimed"):
            self.grid[r][c]["slimed"] = True
            self.grid[r][c]["slime_t"] = self.real
            self.fx.parts.burst(self.rng, ex, ey - 100, 20, [(0.55, 0.9, 0.3), (0.35, 0.75, 0.2)], speed=(200, 600),
                                kind=2, size=(8, 16), up=100)
            self.sound("slime", 0.7)
            self.sound("thud", 0.5)

    def boss_duel(self, a, u):
        """Final duel: three blows each way, numbers trading, the slime decides it."""
        r, c = a["cell"]
        room = self.grid[r][c]
        t = a["t"]
        if self.duel is None:
            v = room["v"] // 2 if room.get("slimed") else room["v"]
            self.duel = {"boss": v, "boss0": v, "hits": 0, "hero0": self.power}
            self.sound("roar", 0.8)
        dd = self.duel
        x, y = self.cell_center(r, c)
        beats = [0.5, 1.05, 1.6, 2.15, 2.7]
        while dd["hits"] < len(beats) and t >= beats[dd["hits"]]:
            i = dd["hits"]
            dd["hits"] += 1
            if i % 2 == 0:                        # hero strikes
                dmg = dd["boss0"] // 3 + (dd["boss"] if i == 4 else 0)
                dd["boss"] = max(0, dd["boss"] - dmg)
                self.fx.stamps.impact(x + self.rng.uniform(-40, 40), y - 260, 260, 0.25)
                self.fx.float.add(x + 150, y - 300, f"-{fmt_int(min(dmg, dd['boss0']))}", WHITE, 66, vx=60)
                self.fx.shake.add(0.4)
                self.fx.hitstop(0.1)
                self.sound("hit", 1.0)
                self.sound("boom_small", 0.7)
                room["hurt_t"] = self.real
            else:                                 # the boss strikes back
                self.fx.stamps.impact(self.hero_xy[0], self.hero_xy[1] - 100, 200, 0.22)
                self.fx.float.add(self.hero_xy[0] - 170, self.hero_xy[1] - 120, "-15%", BAD, 60, vx=-60)
                self.power = int(self.power * 0.85)
                self.fx.shake.add(0.3)
                self.fx.flash.hit(0.2, BAD)
                self.sound("roar", 0.5)
                self.sound("hurt", 0.7)
                self.hurt_t = self.real
        if dd["hits"] >= 5 and not a["applied"]:
            a["applied"] = True
            room["done"] = True
            room["t"] = self.real
            self.power += dd["boss0"]
            self.fx.flash.hit(0.9)
            self.fx.shake.add(0.9)
            self.fx.hitstop(0.3)
            self.fx.rings.add(x, y - 200, 60, 900, GOLD, 0.7, 30)
            self.fx.parts.burst(self.rng, x, y - 200, 60, [GOLD, YELLOW, PINK, TEAL, WHITE], speed=(400, 1300),
                                life=(0.6, 1.3), size=(8, 15), up=300)
            self.fx.float.add(x, y + 120, f"+{fmt_int(dd['boss0'])}", GOOD, 80, life=1.2, rise=60)
            self.sound("boom", 1.0)
            self.sound("win", 0.8)
            self.banner = ("VITÓRIA!", self.real)
            self.d.mark("boss_defeated")
            self.tower_done = True

    # ------------------------------------------------------------- relics
    def open_relics(self, keys, pick):
        self.relic_menu = {"keys": keys, "pick": pick, "t0": self.real, "chosen": None, "tc": 0.0,
                           "cards": [dict(RELICS[k], tag="RELÍQUIA") for k in keys]}
        self.sound("chest", 0.8)
        self.d.log.muffle.append((self.d.vt, self.d.vt + 2.4))
        self.d.mark("relic")

    def relic_ui(self, dt):
        m = self.relic_menu
        since = self.real - m["t0"]
        cx, cy = hud.card_center(m["pick"], 700)
        f = self.finger
        f.visible = True
        if m["chosen"] is None:
            if since < 0.1:
                self.glide = hud.Glide(W / 2, H - 260)
            if since > 0.7 and self.glide.arrived and (self.glide.tx, self.glide.ty) != (cx + 140, cy + 30):
                self.glide.to(cx + 140, cy + 30, 1600)
            self.glide.update(dt)
            f.point(self.glide.x, self.glide.y, down=False)
            if since > 1.55:
                f.point(cx + 140, cy + 30, down=True)
                f.tap()
                m["chosen"], m["tc"] = m["pick"], self.real
                self.sound("tap", 0.6)
                self.sound("select", 0.8)
        else:
            if self.real - m["tc"] > 0.12:
                f.point(f.x, f.y, down=False)
            if self.real - m["tc"] > 0.8:
                key = m["keys"][m["chosen"]]
                self.relics.append(key)
                self.relic_menu = None
                f.visible = False
                self.relic_t = self.real

    # ------------------------------------------------------------- hidden floors
    def play_hidden_floor(self, n):
        """Unseen floors (time cut): a generated floor scaled to the hero, solved by the same planner."""
        rng = self.rng
        P = self.power
        lay = []
        for r in range(ROWS):
            row = []
            for c in range(COLS):
                roll = rng.random()
                if (r, c) == START:
                    row.append((".", 0))
                elif roll < 0.68:
                    row.append(("E", int(P * rng.uniform(0.03, 0.14))))
                elif roll < 0.88:
                    row.append(("A", int(P * rng.uniform(0.02, 0.08)) + 5))
                else:
                    row.append(("T", 0))
            lay.append(row)
        self.load_floor(n, lay)
        best = self.plan()
        if best is None:
            return
        _, path, skill_at, fp = best
        ok, fp, skill_at, coins = self.simulate(path, self.power, self.charge, True)
        fights = sum(1 for (r, c) in path[1:] if self.grid[r][c]["k"] in "EBK")
        self.power = fp
        self.coins += coins
        self.charge = (0 if skill_at else self.charge) + fights

    # ---------------------------------------------------------------- draw
    def intensity(self):
        if self.state == "run" and self.floor_no == 10:
            return 1.0
        return 0.45 + 0.05 * self.floor_no

    def render(self, cv: Canvas):
        bg = brand_backdrop("bg_noite", cv.k, 0.42)
        cv.begin(bg)
        ctx = cv.ctx
        sx, sy = self.fx.shake.offset()
        ctx.save()
        ctx.translate(sx, sy)
        self.draw_tower(cv)
        self.draw_rooms(cv)
        self.draw_path(cv)
        self.draw_hero(cv)
        self.fx.draw_world(cv)
        self.draw_slime_shot(cv)
        self.fx.draw_floaters(cv)
        ctx.restore()
        self.draw_hud(cv)
        self.fx.flash.draw(cv)

    def draw_tower(self, cv):
        ctx = cv.ctx
        p = self.p
        x0, y0, _, _ = self.cell_rect(0, 0)
        x2, y3, w, h = self.cell_rect(ROWS - 1, COLS - 1)
        left, right = x0 - 34, x2 + w + 34
        top, bottom = y0 - 70, y3 + h + 60
        # tower body
        panel(ctx, left, top, right - left, bottom - top, 40, (0.20, 0.10, 0.32), 1.0, gloss=False, depth=14, rim_w=6)
        # brick pattern on the frame
        ctx.save()
        rounded(ctx, left, top, right - left, bottom - top, 40)
        ctx.clip()
        ctx.set_source_rgba(1, 1, 1, 0.05)
        ctx.set_line_width(3)
        for yy in np.arange(top, bottom, 46):
            ctx.move_to(left, yy)
            ctx.line_to(right, yy)
            off = 0 if int((yy - top) / 46) % 2 == 0 else 46
            for xx in np.arange(left + off, right, 92):
                ctx.move_to(xx, yy)
                ctx.line_to(xx, yy + 46)
        ctx.stroke()
        ctx.restore()
        # stairs / exit above the top-middle room
        ex, ey, ew, eh = self.cell_rect(*END)
        sx = ex + ew / 2
        panel(ctx, sx - 90, top - 110, 180, 120, 26, (0.95, 0.75, 0.2), 1.0, depth=6)
        for i in range(4):
            ctx.rectangle(sx - 60 + i * 10, top - 92 + i * 20, 120 - i * 20, 14)
        ctx.set_source_rgba(*INK, 0.6)
        ctx.fill()
        cv.text("SAÍDA", sx, top - 136, 36, fill=GOLD)
        # entrance under the start room
        st_x, st_y, st_w, st_h = self.cell_rect(*START)
        cv.text("ENTRADA", st_x + st_w / 2, bottom + 4, 34, fill=(0.8, 0.8, 0.9))
        # the next floor peeking above (sense of climbing)
        ctx.set_source_rgba(1, 1, 1, 0.04)
        rounded(ctx, left + 40, top - 400, right - left - 80, 230, 30)
        ctx.fill()

    def draw_rooms(self, cv):
        ctx = cv.ctx
        t = self.real
        for r in range(ROWS):
            for c in range(COLS):
                x, y, w, h = self.cell_rect(r, c)
                room = self.grid[r][c]
                on_path = (r, c) in self.path and self.state in ("run", "draw")
                col = (0.13, 0.07, 0.22)
                if (r, c) == START:
                    col = (0.16, 0.10, 0.26)
                panel(ctx, x, y, w, h, 26, col, 1.0, gloss=False, depth=8, rim_w=5)
                if on_path and not room["done"]:
                    rounded(ctx, x + 6, y + 6, w - 12, h - 12, 22)
                    ctx.set_source_rgba(1, 1, 1, 0.06)
                    ctx.fill()
                self.draw_room_content(cv, r, c, room, x, y, w, h)

    def draw_room_content(self, cv, r, c, room, x, y, w, h):
        ctx = cv.ctx
        t = self.real
        k, v = room["k"], room["v"]
        cx, base = x + w / 2, y + h * 0.80
        if k == "Q":
            if not room["revealed"]:
                cv.sprite(sp.PROP, sp.P_CRATE, cx, base - 85, 140, angle=0.05 * math.sin(t * 3 + c))
                cv.text("?", cx, base - 88, 80, fill=WHITE)
                return
            k, v = v
            if room.get("shown_t") is None:
                room["shown_t"] = t
            if "glasses" in self.relics and not room["done"]:            # seen through the glasses
                rounded(ctx, x + 8, y + 8, w - 16, h - 16, 20)
                ctx.set_source_rgba(0.3, 0.9, 1.0, 0.10 + 0.05 * math.sin(t * 4))
                ctx.fill()
                _glasses_icon(cv, x + w - 44, y + 34, 52, 0.9)
        done = room["done"]
        since = t - room["t"]
        if k in ("E", "B", "K"):
            hgt = {"E": 128, "B": 190, "K": 330}[k]
            stronger = v >= self.power and not (room.get("slimed"))
            if done:
                if since < 0.5:
                    u = since / 0.5
                    cv.sprite(sp.BOSS if k == "K" else sp.MAXIXE, sp.B_DEFEATED if k == "K" else sp.X_KO,
                              cx + u * 120, base - u * 60 - 260 * u * (1 - u), hgt, anchor="bottom", alpha=1 - u,
                              angle=u * 4)
                if k == "K":
                    cv.sprite(sp.BOSS, sp.B_DEFEATED, cx, base + 6, 150, anchor="bottom")
                return
            if k == "K":
                hurt = t - room.get("hurt_t", -9) < 0.25
                pose = sp.B_HURT if hurt else (sp.B_ROAR if self.duel else sp.B_IDLE)
                cv.shadow(cx, base, 110, alpha=0.4)
                cv.sprite(sp.BOSS, pose, cx, base + 10, hgt, anchor="bottom", flash=0.8 if hurt else 0.0,
                          sy=1 + 0.03 * math.sin(t * 3))
                val = self.duel["boss"] if self.duel else (v // 2 if room.get("slimed") else v)
            else:
                pose = sp.X_LAUGH if stronger else sp.X_WALK
                cv.shadow(cx, base, hgt * 0.32, alpha=0.35)
                cv.sprite(sp.MAXIXE, pose, cx, base, hgt, anchor="bottom", t=t, phase=r * 0.3 + c * 0.17,
                          angle=sp.wobble(t, r * 0.3 + c, 0.05))
                val = v // 2 if room.get("slimed") else v
            if room.get("slimed"):
                self.draw_goo(cv, cx, base - hgt * 0.45, hgt, t - room["slime_t"])
            ly = base - hgt - 26 if k != "K" else y + 40
            col = BAD if (val >= self.power) else WHITE
            if room.get("slimed") and t - room["slime_t"] < 1.6:
                # old number struck out, the halved one pops in
                cv.text(fmt_int(v), cx, ly - 52, 40, fill=(0.75, 0.75, 0.8), alpha=0.9)
                ctx.move_to(cx - 60, ly - 52)
                ctx.line_to(cx + 60, ly - 52)
                ctx.set_source_rgba(*BAD, 0.9)
                ctx.set_line_width(6)
                ctx.stroke()
            cv.text(fmt_int(val), cx, ly, 64 if k != "K" else 80, fill=col)
        elif k == "M":
            if done and since > 0.4:
                return
            a = 1.0 if not done else 1 - since / 0.4
            cv.sprite(sp.PROP, sp.P_CRATE, cx, base - 85, 150 * (1 + (0.3 * since if done else 0)), alpha=a,
                      angle=0.04 * math.sin(t * 2.5 + c))
            cv.text(f"x{v}", cx, base - 90, 76, fill=GOLD, alpha=a)
        elif k == "A":
            if done and since > 0.35:
                return
            a = 1.0 if not done else 1 - since / 0.35
            for i in range(3):
                cv.sprite(sp.PROP, sp.P_COIN, cx - 40 + i * 40, base - 40 - (i % 2) * 22, 70, alpha=a)
            cv.text(f"+{fmt_int(v)}", cx, base - 130, 58, fill=GOLD, alpha=a, max_w=w - 24)
        elif k == "T":
            self.draw_spikes(cv, cx, base, done and since < 0.5, a=0.95)
            cv.text("-30%", cx, base - 150, 50, fill=BAD, alpha=0.9 if not done else 0.4)

    def draw_spikes(self, cv, cx, base, popping, a=1.0):
        ctx = cv.ctx
        up = 1.25 if popping else 1.0
        for i in range(5):
            x = cx - 100 + i * 50
            ctx.move_to(x - 22, base)
            ctx.line_to(x, base - 70 * up)
            ctx.line_to(x + 22, base)
            ctx.close_path()
        g = cairo.LinearGradient(0, base - 70, 0, base)
        g.add_color_stop_rgba(0, 0.95, 0.95, 1.0, a)
        g.add_color_stop_rgba(1, 0.45, 0.45, 0.55, a)
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, a)
        ctx.set_line_width(4)
        ctx.stroke()
        rounded(ctx, cx - 125, base - 6, 250, 22, 8)
        ctx.set_source_rgba(0.35, 0.3, 0.42, a)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, a)
        ctx.stroke()

    def draw_goo(self, cv, x, y, h, since):
        ctx = cv.ctx
        u = min(1.0, since / 0.25)
        rng = np.random.default_rng(int(x * 7 + y))
        for i in range(9):
            a = rng.uniform(0, TAU)
            d = rng.uniform(0.1, 0.42) * h
            r = rng.uniform(0.12, 0.22) * h * u
            yy = y + math.sin(a) * d * 0.8 + math.sin(since * 3 + i) * 3
            ctx.arc(x + math.cos(a) * d, yy, r, 0, TAU)
            ctx.set_source_rgba(0.55, 0.9, 0.3, 0.72)
            ctx.fill_preserve()
            ctx.set_source_rgba(0.15, 0.35, 0.1, 0.8)
            ctx.set_line_width(3)
            ctx.stroke()
        for i in range(4):                                          # drips
            xx = x + (i - 1.5) * h * 0.18
            ln = h * 0.25 * u * (0.6 + 0.4 * math.sin(i * 2.1 + since * 2))
            ctx.move_to(xx, y + h * 0.2)
            ctx.line_to(xx, y + h * 0.2 + ln)
            ctx.set_line_width(h * 0.06)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_source_rgba(0.55, 0.9, 0.3, 0.75)
            ctx.stroke()
        cv.sprite(sp.PROP, sp.P_DIZZY, x, y - h * 0.62, h * 0.4, angle=0.3 * math.sin(since * 6))

    def draw_path(self, cv):
        f = self.finger
        if self.state == "draw":
            return                                  # the finger draws its own trail
        if self.state != "run" or not self.path:
            return
        ctx = cv.ctx
        done_i = self.path.index(self.hero_rc) if self.hero_rc in self.path else 0
        pts = [self.cell_center(r, c) for r, c in self.path[done_i:]]
        pts = [(x, y - 120) for x, y in pts]
        if len(pts) < 2:
            return
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.set_source_rgba(1, 1, 1, 0.22)
        ctx.set_line_width(26)
        ctx.stroke_preserve()
        ctx.set_dash([2, 26], -self.real * 60)
        ctx.set_source_rgba(1, 1, 1, 0.85)
        ctx.set_line_width(12)
        ctx.stroke()
        ctx.set_dash([])

    def draw_hero(self, cv):
        x, y = self.hero_xy
        t = self.real
        a = self.act
        moving = a is not None and a["a"] in ("move", "exit")
        fighting = a is not None and a["a"] == "resolve" and self.state == "run"
        hurt = t - getattr(self, "hurt_t", -9) < 0.3
        if self.state == "think":
            pose = sp.H_THINK
        elif hurt:
            pose = sp.H_HIT
        elif moving:
            pose = sp.H_RUN
        elif fighting:
            pose = sp.H_ANGRY
        elif self.tower_done:
            pose = sp.H_VICTORY
        elif a is not None and a["a"] == "skill":
            pose = sp.H_POINT
        else:
            pose = sp.H_PEACE
        lunge = 0.0
        if fighting:
            u = a["t"] / a["dur"]
            lunge = math.sin(min(1.0, u / 0.5) * math.pi) * 60
        cv.shadow(x, y, 50, alpha=0.4)
        bob = abs(math.sin(t * 12)) * 8 if moving else 0
        cv.sprite(sp.HERO, pose, x + lunge * 0.3, y - bob - lunge * 0.4, 175, anchor="bottom",
                  angle=0.06 * math.sin(t * 12) if moving else 0.0)
        # power badge over the head
        sc = 1 + 0.35 * math.exp(-(t - self.bounce_t) * 8)
        cv.text(fmt_int(round(self.shown_power)), x, y - 205, 66, fill=GOLD, scale=sc)

    def draw_slime_shot(self, cv):
        s = self.skill_fx
        if not s:
            return
        u = (self.real - s["t0"]) / 0.45
        if u > 1:
            return
        (x0, y0), (x1, y1) = s["from"], s["to"]
        x = x0 + (x1 - x0) * u
        y = y0 + (y1 - y0) * u - math.sin(u * math.pi) * 260
        _slime_icon(cv, x, y, 90 * (0.8 + 0.4 * u), 1.0)

    def draw_hud(self, cv):
        ctx = cv.ctx
        t = self.real
        # floor progress
        cv.panel(40, 50, W - 80, 110, 36, (0.13, 0.07, 0.22), 0.95, gloss=False, depth=6, rim_w=4)
        cv.text(f"ANDAR {self.floor_no}/{self.p['floors_total']}", 80, 104, 52, align="left", fill=GOLD)
        bx, bw = 470, 330
        for i in range(self.p["floors_total"]):
            done = i < self.floor_no - 1 or (self.tower_done and i == self.floor_no - 1)
            cur = i == self.floor_no - 1
            col = GOOD if done else (GOLD if cur else (0.3, 0.25, 0.4))
            cv.disc(bx + i * bw / 9, 104, 15 if cur else 11, col)
            cv.ring(bx + i * bw / 9, 104, 15 if cur else 11, INK, 1, 3)
        hud.coin_icon(cv, W - 205, 104, 62)
        cv.text(fmt_int(self.coins), W - 165, 106, 46, align="left")
        # relics owned
        for i, key in enumerate(self.relics):
            cv.panel(50 + i * 100, 190, 84, 84, 20, (0.12, 0.07, 0.22), 0.9, gloss=False, depth=3, rim_w=3)
            hud.icon(cv, RELICS[key]["icon"], 92 + i * 100, 232, 70)
        if self.relics and t - getattr(self, "relic_t", -9) < 1.5:
            hud.popup_banner(cv, RELICS[self.relics[-1]]["title"] + "!", t - self.relic_t, y=330, size=70)
        # floor intro label
        if self.state == "intro" and self.result_t is None:
            hud.popup_banner(cv, f"ANDAR {self.floor_no}" + (" · CHEFÃO" if self.floor_no == 10 else ""),
                             self.st_t, y=H * 0.5, size=110, dur=0.9)
        # skill button
        ready = self.charge >= self.p["skill_charge"]
        bx, by = W / 2, H - 150
        press = 1.0 if (self.act and self.act["a"] == "skill" and 0.35 < self.act["t"] < 0.5) else 0.0
        frac = min(1.0, self.charge / self.p["skill_charge"])
        col = (0.35, 0.75, 0.25) if ready else (0.3, 0.3, 0.38)
        if ready:
            glow = 0.25 + 0.15 * math.sin(t * 6)
            cv.disc(bx, by + 4, 120, (0.6, 1.0, 0.4), glow * 0.5)
        d = 10 * (1 - press)
        panel(ctx, bx - 250, by - 60 + (10 - d), 500, 120, 44, col, 1.0, depth=d, rim_w=5)
        _slime_icon(cv, bx - 175, by + (10 - d), 90, 1.0)
        cv.text("BABA DE QUIABO", bx + 40, by - 14 + (10 - d), 40, max_w=330)
        cv.bar(bx - 110, by + 22 + (10 - d), 300, 20, frac, (0.6, 1.0, 0.35))
        if ready:
            cv.text("PRONTA!", bx + 40, by + 32 + (10 - d), 26, fill=GOLD)
        if self.banner:
            text, t0 = self.banner
            hud.popup_banner(cv, text, t - t0, y=H * 0.56, size=130)
        if self.relic_menu is not None:
            m = self.relic_menu
            since = t - m["t0"]
            blur_region(cv, 10, 0.55)
            hud.upgrade_cards(cv, m["cards"], since, m["chosen"], t - m["tc"] if m["chosen"] is not None else 0,
                              title="BAÚ DO ANDAR!", subtitle="Escolha 1 relíquia", y0=700)
        if self.finger.visible or self.finger.alpha > 0.05:
            self.finger.draw(cv)
        if self.result_t is not None:
            self.draw_result(cv, t - self.result_t)

    def draw_result(self, cv, since):
        blur_region(cv, 12, 0.5)
        rows = [((sp.BOSS, sp.B_DEFEATED), "Jiló Rei", "DERROTADO", GOLD),
                (hud.trophy_icon, "Andares", f"{self.floor_no}/{self.p['floors_total']}"),
                ((sp.HERO, sp.H_VICTORY), "Força final", fmt_int(self.power), GOLD),
                (hud.coin_icon, "Moedas", f"+{fmt_int(self.coins)}", GOLD)]

        def footer(yb):
            u = since - 1.5
            if u > 0:
                a = min(1.0, u / 0.3)
                for i in range(3):
                    uu = since - 1.5 - i * 0.25
                    if uu > 0:
                        hud.star(cv, W / 2 - 150 + i * 150, yb + 110, 60 * (0.6 + 0.4 * spring(uu / 0.5)), GOLD,
                                 min(1.0, uu / 0.2))
                cv.text("Rota perfeita em 3 andares", W / 2, yb + 210, 42, alpha=a)
            u2 = since - 2.4
            if u2 > 0:
                a = min(1.0, u2 / 0.3)
                cv.panel(W / 2 - 430, yb + 270, 860, 160, 36, (0.30, 0.12, 0.45), a, depth=8)
                cv.sprite(sp.HERO, sp.H_SKATE, W / 2 - 330, yb + 350, 140, alpha=a)
                cv.text("NOVA TORRE!", W / 2 + 70, yb + 320, 50, fill=GOLD, alpha=a)
                cv.text("Torre do Maxixe · 15 andares", W / 2 + 70, yb + 380, 36, alpha=a)
                hud.button(cv, W / 2, yb + 540, 600, 130, "PRÓXIMA TORRE", GOOD, a,
                           1.0 if 3.6 < since < 3.8 else 0.0)

        hud.result_panel(cv, since, "TORRE CONQUISTADA!", rows, GOLD, y=360, footer=footer)

    def summary(self):
        return {"power": self.power, "coins": self.coins, "floor": self.floor_no, "relics": self.relics}


def script(d, g: Game):
    d.play_until(lambda: g.floor_done, 14)            # floor 1
    g.load_floor(2)
    d.play_until(lambda: g.floor_done, 14)            # floor 2
    g.open_relics(["iron", "glasses", "luck"], 1)
    d.play_until(lambda: g.relic_menu is None, 4)
    d.play(0.5)
    # floors 3-7 are played unseen by the same planner on generated floors
    g.silent = True
    for n in range(3, 8):
        g.play_hidden_floor(n)
    g.silent = False
    g.charge = max(g.charge, g.p["skill_charge"])
    g.load_floor(8)
    d.cuts.append({"video_t": round(d.vt, 2), "skipped": "floors 3-7", "label": "+5 ANDARES"})
    d.sound("whoosh", 0.9)
    d.cut_card = {"t0": d.vt, "label": "+5 ANDARES", "dur": 1.0}
    d.play_until(lambda: g.floor_done, 16)            # floor 8: risk + skill
    g.silent = True
    g.play_hidden_floor(9)
    g.silent = False
    g.charge = max(g.charge, g.p["skill_charge"])
    g.load_floor(10)
    d.cut_card = {"t0": d.vt, "label": "+1 ANDAR", "dur": 0.9}
    d.sound("whoosh", 0.9)
    d.log.sections.append((d.vt, "cyberpunk"))
    d.play_until(lambda: g.tower_done, 22, after=1.6)
    g.result_t = g.real
    g.sound("win", 0.7)
    d.mark("result")
    d.play(5.6)


def probe(g: Game) -> str:
    return f"floor {g.floor_no} state {g.state} power {g.power} charge {g.charge} relics {g.relics}"
