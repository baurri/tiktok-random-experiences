"""CONCEITO C — Exército de Quiabos (referências: Mob Control, Count Masters).

One finger drags left/right; the army of Mini Quiabos runs up the road behind the
Quiabo Mocassim. Gates add / multiply / subtract / divide, cages free prisoners, a spike
roller costs units, enemy squads fight one for one. A second unit type (rolling okra
slices) bowls through enemies; a collective skill (Chuva de Fatias) softens the final
army; the Jiló Rei waits at his castle.

Experimental (prototype only): Fatias Roladoras (unit), Chuva de Fatias (skill),
Rolo de Espinhos (obstacle), Mini Quiabo Dourado (unlock teaser).
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from engine import sprites as sp

from .. import hud
from ..director import Game as BaseGame, approach, clamp, fmt_int
from ..gfx import (BAD, GOLD, GOOD, H, INK, OKRA, ORANGE, PINK, PURPLE, TAU, TEAL, W, WHITE, YELLOW, Canvas,
                   TiledFloor, blur_region, lift, panel, rounded, shade, spring)

PARAMS = {
    "seed": 21,
    "speed": 400.0,             # forward px/s
    "lateral": 950.0,           # max sideways px/s (a thumb drag)
    "start_units": 4,
    "road": [100, 980],
    "clash_rate": 0.42,         # kills per second per unit of the smaller side
    "clash_min": 22.0,
    "boss_hp": 2600.0,
}
AUDIO = {"bpm": 124.0, "music_level": 0.85}

MINI, ROLLER = 0, 1
UX, UY, UTYPE, USTATE, UVX, UVY, UT, UPH = range(8)
NU = 8
FORM, CHARGE, ATTACH = 0, 1, 3

# designed level (distance from start, in px up the road)
LEVEL = [
    {"d": 1000, "type": "gate", "ops": [("+", 10), ("x", 2)]},
    {"d": 1950, "type": "cage", "n": 8, "x": 0.72},
    {"d": 2800, "type": "gate", "ops": [("x", 3), ("-", 6)]},
    {"d": 3800, "type": "squad", "n": 26},
    {"d": 4800, "type": "gate", "ops": [("+", 22), ("R", 12)], "pick": 1},
    {"d": 5700, "type": "spikes"},
    {"d": 6600, "type": "gate", "ops": [("/", 2), ("x", 2)]},
    {"d": 7500, "type": "squad", "n": 40},
]
LEVEL2 = [            # after the time cut (relative to where the camera resumes)
    {"d": 700, "type": "gate", "ops": [("+", 60), ("x", 2)]},
    {"d": 1500, "type": "cage", "n": 25, "x": 0.3},
    {"d": 2300, "type": "gate", "ops": [("-", 40), ("+", 90)]},
    {"d": 3600, "type": "final", "n": 300, "big": 4},
]


def _apply(op, n):
    k, v = op
    return {"+": n + v, "x": n * v, "-": max(0, n - v), "/": n // v, "R": n}[k]


def _label(op):
    k, v = op
    return {"+": f"+{v}", "x": f"x{v}", "-": f"-{v}", "/": f"÷{v}", "R": f"+{v}"}[k]


class Game(BaseGame):
    def __init__(self, params):
        super().__init__(params)
        p = self.p
        self.ax, self.ay = W / 2, 0.0          # army anchor (world); forward = negative y
        self.target_x = W / 2
        self.cam_y = self.ay - 1380
        self.U = np.zeros((0, NU))
        self.recruited = 0
        self.count_bounce = -9.0
        self.dying: list[list] = []
        self.enemies: list[dict] = []
        self.items: list[dict] = []
        self.add_units(p["start_units"], self.ax, self.ay, MINI, pop=False)
        self.state = "run"
        self.clash = None
        self.kills = 0
        self.coins = 0
        self.charge = 0.0
        self.skill = None
        self.boss = None
        self.finger = hud.Finger()
        self.floor = None
        self.result_t = None
        self.victory_t = None
        self.count_bounce = -9.0
        self.banner = None
        self.load(LEVEL, 0.0)
        self.speed = p["speed"]
        self.dist = 0.0
        self.castle_y = None

    # ------------------------------------------------------------- level
    def load(self, level, base_y):
        for it in level:
            it = dict(it)
            it["y"] = base_y - it["d"]
            it["done"] = False
            if it["type"] == "gate":
                it["pick"] = it.get("pick")
            if it["type"] in ("squad", "final"):
                self.make_squad(it)
            if it["type"] == "spikes":
                it["phase"] = 0.0
            if it["type"] == "final":
                self.castle_y = it["y"] - 520
            self.items.append(it)

    def make_squad(self, it):
        n = it["n"]
        rng = self.rng
        pts = []
        i = 0
        cols = 13 if n > 60 else 7
        sp_ = 62 if n > 60 else 66
        while len(pts) < n:
            r, c = divmod(i, cols)
            x = W / 2 + (c - (cols - 1) / 2) * sp_ + rng.normal(0, 6) + (sp_ / 2 if r % 2 else 0)
            y = it["y"] - r * sp_ * 0.8 + rng.normal(0, 5)
            if 120 < x < 960:
                pts.append([x, y, 0.0, rng.random()])
            i += 1
        it["units"] = np.array(pts)
        it["big"] = it.get("big", 0)
        it["alive"] = n

    # ------------------------------------------------------------- units
    def count(self):
        return int((self.U[:, USTATE] != 2).sum()) if len(self.U) else 0

    def add_units(self, n, x, y, typ=MINI, pop=True):
        if n <= 0:
            return
        rng = self.rng
        new = np.zeros((n, NU))
        new[:, UX] = x + rng.normal(0, 40, n)
        new[:, UY] = y + rng.normal(0, 30, n)
        new[:, UTYPE] = typ
        new[:, UPH] = rng.random(n)
        self.U = np.vstack([self.U, new])
        self.recruited += n
        if pop and not self.silent:
            for _ in range(min(6, n)):
                self.fx.stamps.puff(x + rng.normal(0, 60), y + rng.normal(0, 40), 90, 0.35)
            self.fx.parts.burst(rng, x, y, min(30, 6 + n), [OKRA, GOLD, WHITE], speed=(200, 600), up=200)
        self.count_bounce = self.real

    def kill_units(self, idx, fly=True, toward=None):
        """Remove units idx (array of indices); they fall / fly off."""
        if len(idx) == 0:
            return
        U = self.U
        if not self.silent:
            for i in idx[:40]:
                vx = self.rng.uniform(-300, 300) if toward is None else toward[0] + self.rng.uniform(-150, 150)
                vy = -500 - self.rng.uniform(0, 300) if toward is None else toward[1]
                self.dying.append([U[i, UX], U[i, UY], vx, vy, 0.0, int(U[i, UTYPE]), "mini"])
        self.U = np.delete(U, idx, axis=0)
        self.count_bounce = self.real

    def formation(self, dt, follow=True):
        U = self.U
        n = len(U)
        if not n:
            return
        form = np.nonzero(U[:, USTATE] == FORM)[0]
        m = len(form)
        if m:
            i = np.arange(m)
            ga = 2.39996
            rad = 23.0 * np.sqrt(i + 0.6)
            sx = np.cos(i * ga) * rad
            sy = np.sin(i * ga) * rad * 0.72
            # the army flows a bit: wobble so it doesn't look like a stamp
            sx += np.sin(self.clock * 3 + U[form, UPH] * 6) * 4
            tx = self.ax + sx
            ty = self.ay + sy + 40
            k = 1 - math.exp(-dt * 9)
            U[form, UX] += (tx - U[form, UX]) * k
            U[form, UY] += (ty - U[form, UY]) * k
            U[form, UX] = np.clip(U[form, UX], self.p["road"][0] + 10, self.p["road"][1] - 10)

    def radius(self):
        return 23.0 * math.sqrt(max(1, self.count()) + 0.6)

    # ------------------------------------------------------------- AI
    def think(self, dt):
        """Pick the side of the next gate (best result), dodge the roller, center for fights."""
        target = W / 2
        ahead = [it for it in self.items if not it["done"] and it["y"] < self.ay + 50 and it["y"] > self.ay - 1300]
        if ahead:
            it = max(ahead, key=lambda it: it["y"])
            if it["type"] == "gate":
                if it["pick"] is None:
                    n = self.count()
                    vals = [(_apply(o, n) + (n * 0.6 if o[0] == "R" else 0)) for o in it["ops"]]
                    it["pick"] = int(np.argmax(vals))
                target = W * (0.29 if it["pick"] == 0 else 0.71)
            elif it["type"] == "cage":
                target = W * it["x"]
            elif it["type"] == "spikes":
                target = W / 2 + 230 * math.sin(it["phase"] + math.pi)       # stay away from the bar
        r = self.radius()
        target = clamp(target, self.p["road"][0] + min(r, 300) * 0.6, self.p["road"][1] - min(r, 300) * 0.6)
        lat = self.p["lateral"]
        want = approach(self.ax, target, 7.0, dt)             # a thumb eases in, never teleports
        self.ax += clamp(want - self.ax, -lat * dt, lat * dt)

    # ------------------------------------------------------------- update
    def update(self, dt):
        if self.result_t is not None:
            return
        if self.state == "run":
            self.think(dt)
            self.ay -= self.speed * dt
            self.dist += self.speed * dt
            self.formation(dt)
            self.check_items(dt)
        elif self.state == "clash":
            self.formation(dt)
            self.clash_update(dt)
        elif self.state == "boss":
            self.formation(dt)
            self.boss_update(dt)
        elif self.state == "victory":
            self.formation(dt)
        self.rollers(dt)
        self.skill_update(dt)
        for it in self.items:
            if it["type"] == "spikes":
                it["phase"] += dt * 2.2
        for dd in self.dying:
            dd[4] += dt
            dd[0] += dd[2] * dt
            dd[1] += dd[3] * dt
            dd[3] += 1500 * dt
        self.dying = [dd for dd in self.dying if dd[4] < 0.6][-160:]
        self.cam_y = approach(self.cam_y, self.cam_target(), 3.5, dt)

    def cam_target(self):
        """Normal run: army low on screen. A fight ahead: the army drops further so the
        enemy formation fits; the boss: frame him and the climbing army."""
        if self.boss is not None:
            return self.boss["y"] - 1020
        ahead = [it for it in self.items if it["type"] in ("squad", "final") and it["alive"] > 0
                 and self.ay - 1500 < it["y"] < self.ay + 100]
        if ahead or self.state == "clash":
            return self.ay - 1560
        return self.ay - 1330

    def check_items(self, dt):
        front = self.ay - self.radius() * 0.72
        for it in self.items:
            if it["done"]:
                continue
            typ = it["type"]
            if typ == "gate" and self.ay < it["y"]:
                it["done"] = True
                it["t"] = self.real
                self.pass_gate(it)
            elif typ == "cage" and self.ay < it["y"] + 40:
                it["done"] = True
                it["t"] = self.real
                if abs(self.ax - W * it["x"]) < self.radius() + 140:
                    self.add_units(it["n"], W * it["x"], it["y"], MINI)
                    self.sound("crate", 0.8)
                    self.sound("gate_good", 0.6)
                    self.fx.float.add(W * it["x"], it["y"] - 160, f"+{it['n']}", GOOD, 74)
            elif typ == "spikes":
                bx = W / 2 + 330 * math.sin(it["phase"])
                if abs(self.ay - it["y"]) < 70:
                    U = self.U
                    hit = np.nonzero((np.abs(U[:, UY] - it["y"]) < 34) & (np.abs(U[:, UX] - bx) < 120) &
                                     (U[:, USTATE] == FORM))[0]
                    if len(hit):
                        self.kill_units(hit)
                        self.sound("crunch", 0.6)
                        self.sound("hurt", 0.4)
                        self.fx.shake.add(0.08)
                        it["lost"] = it.get("lost", 0) + len(hit)
                        it["lost_t"] = self.real
                if self.ay < it["y"] - 200 and not it.get("reported"):
                    it["reported"] = True
                    it["done"] = True
                    if it.get("lost") and not self.silent:
                        self.fx.float.add(self.ax, self.ay - 260, f"-{it['lost']}", BAD, 80)
            elif typ in ("squad", "final") and front < it["y"] + 60:
                it["done"] = True
                self.start_clash(it)

    def pass_gate(self, it):
        op = it["ops"][it["pick"]]
        n = self.count()
        x = W * (0.29 if it["pick"] == 0 else 0.71)
        good = op[0] in "+xR"
        if op[0] == "R":
            self.add_units(op[1], x, it["y"], ROLLER)
            self.banner = ("FATIAS ROLADORAS!", self.real, GOLD)
            self.d and not self.silent and self.d.mark("unit_type")
        else:
            m = _apply(op, n)
            if m > n:
                self.add_units(m - n, x, it["y"], MINI)
            elif m < n:
                U = self.U
                order = np.argsort(-U[:, UY])                   # the back of the army is lost
                self.kill_units(order[: n - m])
        self.sound("gate_good" if good else "gate_bad", 0.9)
        if not self.silent:
            self.fx.float.add(x, it["y"] - 120, _label(op), GOOD if good else BAD, 90, life=0.9)
            self.fx.rings.add(x, it["y"], 40, 300, GOOD if good else BAD, 0.4, 14)
            if not good:
                self.fx.flash.hit(0.2, BAD)

    # ------------------------------------------------------------- fights
    def start_clash(self, it):
        self.state = "clash"
        self.clash = {"it": it, "t": 0.0, "acc": 0.0}
        self.sound("clash", 0.8)
        if not self.silent:
            self.d.mark("clash" if it["type"] == "squad" else "final_battle")
        # rolling slices leave the formation and bowl into the enemy
        U = self.U
        rol = np.nonzero((U[:, UTYPE] == ROLLER) & (U[:, USTATE] == FORM))[0]
        U[rol, USTATE] = CHARGE
        U[rol, UVY] = -1100 - self.rng.uniform(0, 300, len(rol))
        U[rol, UVX] = self.rng.uniform(-120, 120, len(rol))
        U[rol, UT] = 0

    def rollers(self, dt):
        U = self.U
        ch = np.nonzero(U[:, USTATE] == CHARGE)[0]
        if not len(ch):
            return
        U[ch, UX] += U[ch, UVX] * dt
        U[ch, UY] += U[ch, UVY] * dt
        U[ch, UT] += dt
        it = self.clash["it"] if self.clash else None
        done = []
        for i in ch:
            if it is not None and it["alive"] > 0:
                E = it["units"]
                alive = np.nonzero(E[:, 2] == 0)[0]
                if len(alive):
                    d = np.hypot(E[alive, 0] - U[i, UX], E[alive, 1] - U[i, UY])
                    hit = alive[d < 58]
                    if len(hit):
                        self.kill_enemies(it, hit[:2], (U[i, UVX] * 0.5, -400))
                        U[i, UT] += 0.12
                        self.sound("boing", 0.4, semis=float(self.rng.uniform(-3, 5)))
            if U[i, UT] > 1.1 or U[i, UX] < 90 or U[i, UX] > 990:
                done.append(i)
        if done:
            if not self.silent:
                for i in done:
                    self.fx.stamps.puff(U[i, UX], U[i, UY], 80, 0.3)
            self.U = np.delete(U, done, axis=0)

    def kill_enemies(self, it, idx, push=(0, -400)):
        E = it["units"]
        idx = [i for i in idx if E[i, 2] == 0]
        if not idx:
            return
        E[idx, 2] = self.real if self.real > 0 else 1e-3
        it["alive"] -= len(idx)
        self.kills += len(idx)
        self.charge = min(1.0, self.charge + len(idx) * 0.006)
        if not self.silent:
            for i in idx[:30]:
                self.dying.append([E[i, 0], E[i, 1], push[0] + self.rng.uniform(-200, 200),
                                   push[1] - self.rng.uniform(0, 300), 0.0, 0, "maxixe"])
            if self.rng.random() < 0.5:
                self.fx.stamps.puff(E[idx[0], 0], E[idx[0], 1], 90, 0.3)
            self.sound("pop", 0.35, semis=float(self.rng.uniform(-3, 3)))

    def clash_update(self, dt):
        c = self.clash
        it = c["it"]
        c["t"] += dt
        nA = self.count()
        nE = it["alive"]
        if nE <= 0 or nA <= 0:
            self.end_clash()
            return
        # keep the two crowds in contact: both close the gap left by the fallen
        E = it["units"]
        alive = E[:, 2] == 0
        efront = E[alive, 1].max()
        form = self.U[:, USTATE] == FORM
        front = self.U[form, UY].min() - 50 if form.any() else self.ay
        gap = front - efront
        if gap > 0:
            step = min(gap, 520 * dt)
            self.ay -= step * 0.5
            E[alive, 1] += step * 0.5
        rate = max(self.p["clash_min"], min(nA, nE) * self.p["clash_rate"])
        c["acc"] += rate * dt
        k = int(c["acc"])
        if k <= 0:
            return
        c["acc"] -= k
        k = min(k, nA, nE)
        # our front units dash in and trade one for one with the enemy front line
        U = self.U
        form = np.nonzero(U[:, USTATE] == FORM)[0]
        front = form[np.argsort(U[form, UY])[:k]]
        E = it["units"]
        alive = np.nonzero(E[:, 2] == 0)[0]
        efront = alive[np.argsort(-E[alive, 1])[:k]]
        self.kill_enemies(it, list(efront))
        self.kill_units(front, toward=(0, -350))
        self.sound("clash", 0.5)
        if not self.silent and self.rng.random() < 0.4:
            self.fx.stamps.impact((self.ax + W / 2) / 2 + self.rng.normal(0, 120), it["y"] + 40, 110, 0.18)
            self.fx.shake.add(0.05)

    def end_clash(self):
        it = self.clash["it"]
        won = it["alive"] <= 0
        self.clash = None
        if it["type"] == "final" and won:
            self.state = "boss"
            self.boss = {"x": W / 2, "y": self.castle_y + 260, "hp": self.p["boss_hp"], "max": self.p["boss_hp"],
                         "ghost": self.p["boss_hp"], "t": 0.0, "slam": 2.2, "hit_t": -9}
            self.sound("roar", 0.9)
            self.fx.shake.add(0.4)
            self.d.mark("boss")
            return
        self.state = "run"
        if not self.silent:
            self.fx.float.add(self.ax, self.ay - self.radius() - 150, "VENCEU!", GOLD, 70)
            self.sound("chest", 0.6)

    def boss_update(self, dt):
        b = self.boss
        b["t"] += dt
        b["ghost"] = max(b["hp"], b["ghost"] - b["max"] * 0.3 * dt)
        U = self.U
        # the army walks up to the boss and climbs it
        self.ay = approach(self.ay, b["y"] + 260, 2.0, dt)
        self.ax = approach(self.ax, W / 2, 3.0, dt)
        form = np.nonzero(U[:, USTATE] == FORM)[0]
        if len(form) and b["t"] > 0.5:
            go = form[: max(1, int(len(form) * min(1.0, dt * 2.5)) + 1)]
            U[go, USTATE] = ATTACH
            U[go, UT] = 0
            U[go, UVX] = self.rng.uniform(0, TAU, len(go))         # attach angle
            U[go, UVY] = self.rng.uniform(0.55, 1.0, len(go))      # attach radius
        att = np.nonzero(U[:, USTATE] == ATTACH)[0]
        if len(att):
            U[att, UT] += dt
            tx = b["x"] + np.cos(U[att, UVX]) * 150 * U[att, UVY]
            ty = b["y"] - 190 + np.sin(U[att, UVX]) * 170 * U[att, UVY]
            k = 1 - math.exp(-dt * 7)
            U[att, UX] += (tx - U[att, UX]) * k
            U[att, UY] += (ty - U[att, UY]) * k
            on = (U[att, UT] > 0.35).sum()
            dmg = on * 2.2 * dt
            b["hp"] -= dmg
            if on and self.rng.random() < 0.5:
                b["hit_t"] = self.clock
                self.sound("hit", 0.3, semis=float(self.rng.uniform(-4, 4)))
                if not self.silent and self.rng.random() < 0.3:
                    self.fx.float.add(b["x"] + self.rng.uniform(-150, 150), b["y"] - 330, f"-{int(dmg * 12)}",
                                      WHITE, 40, life=0.5)
        b["slam"] -= dt
        if b["slam"] <= 0 and b["hp"] > 0:
            b["slam"] = 2.0
            b["slam_t"] = self.real
            self.sound("roar", 0.7)
            self.sound("boom_small", 0.7)
            self.fx.shake.add(0.45)
            self.fx.rings.add(b["x"], b["y"] - 60, 60, 460, WHITE, 0.35, 16)
            att = np.nonzero(U[:, USTATE] == ATTACH)[0]
            off = att[self.rng.random(len(att)) < 0.22]
            if len(off):
                ang = U[off, UVX]
                vel = np.column_stack([np.cos(ang) * 700, np.sin(ang) * 400 - 600])
                for j, i in enumerate(off[:50]):
                    self.dying.append([U[i, UX], U[i, UY], vel[j, 0], vel[j, 1], 0.0, 0, "mini"])
                self.U = np.delete(U, off, axis=0)
                self.count_bounce = self.real
        if b["hp"] <= 0:
            self.win()

    def win(self):
        b = self.boss
        b["dead"] = True
        b["dead_t"] = self.real
        self.state = "victory"
        self.victory_t = self.real
        U = self.U
        U[:, USTATE] = FORM
        self.kills += 1
        self.fx.hitstop(0.3)
        self.fx.flash.hit(0.9)
        self.fx.shake.add(0.9)
        self.fx.rings.add(b["x"], b["y"] - 150, 60, 900, GOLD, 0.7, 30)
        self.fx.parts.burst(self.rng, b["x"], b["y"] - 150, 70, [GOLD, YELLOW, PINK, TEAL, WHITE],
                            speed=(400, 1300), life=(0.6, 1.3), size=(8, 15), up=300)
        self.sound("boom", 1.0)
        self.sound("win", 0.9)
        self.banner = ("VITÓRIA!", self.real, GOLD)
        self.d.mark("boss_defeated")

    # ------------------------------------------------------------- skill
    def use_skill(self):
        it = next((i for i in self.items if i["type"] == "final"), None)
        if it is None:
            return
        self.skill = {"t0": self.real, "it": it, "drops": [], "n": 34}
        self.charge = 0.0
        self.sound("tap", 0.7)
        self.sound("whoosh", 0.8)
        self.d.mark("skill")
        rng = self.rng
        E = it["units"]
        for i in range(34):
            x = rng.uniform(170, 910)
            y = it["y"] - rng.uniform(0, 520)
            self.skill["drops"].append([x, y, 0.15 + i * 0.035, False])

    def skill_update(self, dt):
        s = self.skill
        if not s:
            return
        el = self.real - s["t0"]
        it = s["it"]
        E = it["units"]
        for drop in s["drops"]:
            if not drop[3] and el > drop[2] + 0.45:
                drop[3] = True
                alive = np.nonzero(E[:, 2] == 0)[0]
                if len(alive):
                    d = np.hypot(E[alive, 0] - drop[0], E[alive, 1] - drop[1])
                    self.kill_enemies(it, list(alive[d < 95][:2]), (0, -600))
                self.fx.stamps.impact(drop[0], drop[1], 150, 0.22)
                self.fx.rings.add(drop[0], drop[1], 20, 130, YELLOW, 0.3, 8)
                self.sound("boom_small", 0.35)
                self.fx.shake.add(0.06)
        if el > 2.5:
            self.skill = None

    # ------------------------------------------------------------- finger
    def ui(self, dt):
        f = self.finger
        f.update(dt)
        if self.result_t is not None:
            return
        if getattr(self, "tap_skill", None):
            t0 = self.tap_skill
            el = self.real - t0
            bx, by = W - 180, H - 300
            if el < 0.45:
                u = el / 0.45
                f.point(f.x + (bx - f.x) * min(1.0, u * 1.5), f.y + (by - f.y) * min(1.0, u * 1.5), down=False)
            elif el < 0.55:
                if not getattr(self, "_skill_tapped", False):
                    self._skill_tapped = True
                    f.point(bx, by, down=True)
                    f.tap()
                    self.use_skill()
            elif el < 0.8:
                f.point(bx, by, down=False)
            else:
                self.tap_skill = None
            return
        if self.state in ("run", "clash"):
            fx_ = W / 2 + (self.ax - W / 2) * 0.9
            f.point(fx_, H - 230, down=True)

    def after_skip(self):
        self.fx = type(self.fx)(self.rng)
        self.dying.clear()
        self.cam_y = self.cam_target()

    def intensity(self):
        if self.state in ("clash", "boss"):
            return 1.0
        return min(1.0, 0.35 + self.count() / 300)

    # ------------------------------------------------------------- draw
    def render(self, cv: Canvas):
        if self.floor is None:
            self.floor = TiledFloor(1080, 2160, cv.k, self.p["seed"], alpha=0.3, base=(0.13, 0.07, 0.24))
        sx, sy = self.fx.shake.offset()
        ox, oy, ix, iy = self.floor.offset(sx * 0, self.cam_y - sy)
        cv.begin(self.floor.big, ox=0, oy=oy)
        ctx = cv.ctx
        k = cv.k
        ctx.save()
        ctx.translate(sx, -iy / k)
        self.draw_road(cv)
        self.draw_items(cv)
        self.draw_actors(cv)
        self.fx.draw_world(cv)
        self.draw_skill(cv)
        self.fx.draw_floaters(cv)
        self.draw_count(cv)
        ctx.restore()
        self.draw_hud(cv)
        self.fx.flash.draw(cv)

    def draw_road(self, cv):
        ctx = cv.ctx
        x0, x1 = self.p["road"]
        top, bot = self.cam_y - 100, self.cam_y + H + 100
        ctx.rectangle(x0 - 26, top, x1 - x0 + 52, bot - top)
        ctx.set_source_rgba(*INK, 0.9)
        ctx.fill()
        ctx.rectangle(x0, top, x1 - x0, bot - top)
        g = cairo.LinearGradient(x0, 0, x1, 0)
        g.add_color_stop_rgb(0, 0.30, 0.18, 0.46)
        g.add_color_stop_rgb(0.5, 0.36, 0.22, 0.54)
        g.add_color_stop_rgb(1, 0.30, 0.18, 0.46)
        ctx.set_source(g)
        ctx.fill()
        # tiles moving with the world
        step = 110
        y = math.floor(top / step) * step
        while y < bot:
            if int(y / step) % 2 == 0:
                ctx.rectangle(x0, y, x1 - x0, step)
            y += step
        ctx.set_source_rgba(1, 1, 1, 0.035)
        ctx.fill()
        # side rails with Memphis colors
        y = math.floor(top / 80) * 80
        i = 0
        while y < bot:
            col = (YELLOW, PINK, TEAL)[int(y / 80) % 3]
            for xr in (x0 - 18, x1 + 4):
                ctx.rectangle(xr, y, 14, 60)
            ctx.set_source_rgba(*col, 0.85)
            ctx.fill()
            y += 80
            i += 1
        # castle at the end
        if self.castle_y is not None and self.castle_y > top - 800:
            self.draw_castle(cv, self.castle_y)

    def draw_castle(self, cv, y):
        ctx = cv.ctx
        x0, x1 = 160, 920
        panel(ctx, x0, y - 420, x1 - x0, 420, 30, (0.42, 0.30, 0.55), 1.0, gloss=False, depth=16, rim_w=6)
        for i in range(7):
            cx = x0 + 20 + i * (x1 - x0 - 40) / 6
            panel(ctx, cx - 40, y - 500, 80, 100, 12, (0.48, 0.35, 0.62), 1.0, gloss=False, depth=8, rim_w=5)
        # gate
        open_u = 0.0
        if self.victory_t is not None:
            open_u = min(1.0, (self.real - self.victory_t) / 1.2)
        rounded(ctx, W / 2 - 150, y - 300, 300, 300, 140)
        ctx.set_source_rgba(0.08, 0.04, 0.12, 1)
        ctx.fill()
        ctx.save()
        ctx.rectangle(W / 2 - 150, y - 300 - 400 * open_u, 300, 300)
        ctx.clip()
        rounded(ctx, W / 2 - 150, y - 300 - 300 * open_u, 300, 300, 140)
        ctx.set_source_rgba(0.55, 0.35, 0.2, 1)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 1)
        ctx.set_line_width(5)
        ctx.stroke()
        ctx.restore()
        # flag
        fx = W / 2
        ctx.move_to(fx, y - 520)
        ctx.line_to(fx, y - 680)
        ctx.set_source_rgba(*INK, 1)
        ctx.set_line_width(8)
        ctx.stroke()
        wave = math.sin(self.real * 6) * 10
        ctx.move_to(fx, y - 680)
        ctx.curve_to(fx + 60, y - 690 + wave, fx + 100, y - 660 - wave, fx + 150, y - 670)
        ctx.line_to(fx + 150, y - 600)
        ctx.curve_to(fx + 100, y - 590 - wave, fx + 60, y - 620 + wave, fx, y - 610)
        ctx.close_path()
        ctx.set_source_rgba(*(GOOD if self.victory_t else BAD), 1)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 1)
        ctx.set_line_width(4)
        ctx.stroke()
        if self.victory_t:
            cv.sprite(sp.SLICE, sp.S_HAPPY, fx + 75, y - 640, 50)
        else:
            cv.sprite(sp.PROP, sp.P_CROWN, fx + 75, y - 642, 50)

    def draw_items(self, cv):
        ctx = cv.ctx
        t = self.real
        top, bot = self.cam_y - 300, self.cam_y + H + 200
        for it in self.items:
            y = it["y"]
            if not (top < y < bot):
                continue
            typ = it["type"]
            if typ == "gate":
                for side, op in enumerate(it["ops"]):
                    good = op[0] in "+xR"
                    col = (0.6, 0.35, 0.95) if op[0] == "R" else (GOOD if good else BAD)
                    x0 = 110 + side * 440
                    w, hh = 420, 128
                    done = it["done"]
                    a = 0.88
                    if done:
                        u = (t - it["t"]) / 0.4
                        a = 0.88 * max(0.0, 1 - u) if side == it["pick"] else 0.88 * max(0.0, 1 - u * 0.5)
                        if a <= 0:
                            continue
                    rounded(ctx, x0, y - hh / 2, w, hh, 26)
                    ctx.set_source_rgba(*col, 0.32 * a)
                    ctx.fill_preserve()
                    ctx.set_source_rgba(*lift(col, 0.3), a)
                    ctx.set_line_width(10)
                    ctx.stroke()
                    # glossy top band
                    rounded(ctx, x0 + 14, y - hh / 2 + 10, w - 28, 26, 13)
                    ctx.set_source_rgba(1, 1, 1, 0.22 * a)
                    ctx.fill()
                    if op[0] == "R":
                        cv.sprite(sp.SLICE, sp.S_CONFIDENT, x0 + 90, y, 86, rgb=YELLOW, alpha=a,
                                  angle=t * 3)
                        cv.text(_label(op), x0 + 220, y - 14, 70, alpha=a)
                        cv.text("FATIAS", x0 + 220, y + 40, 34, alpha=a, fill=GOLD)
                    else:
                        cv.text(_label(op), x0 + w / 2, y, 86, alpha=a)
            elif typ == "cage":
                cx = W * it["x"]
                if it["done"]:
                    u = (t - it["t"]) / 0.4
                    if u < 1:
                        cv.sprite(sp.PROP, sp.P_PUFF, cx, y - 60, 220 * (0.6 + u), alpha=1 - u)
                    continue
                for i in range(min(6, it["n"])):
                    cv.sprite(sp.MINI, sp.M_CHEER, cx - 75 + (i % 3) * 75, y - 30 - (i // 3) * 50, 66,
                              angle=0.15 * math.sin(t * 8 + i))
                ctx.set_source_rgba(0.75, 0.75, 0.82, 1)
                ctx.set_line_width(9)
                for i in range(7):
                    xx = cx - 130 + i * 43
                    ctx.move_to(xx, y - 170)
                    ctx.line_to(xx, y + 20)
                ctx.stroke()
                rounded(ctx, cx - 150, y - 190, 300, 30, 10)
                rounded(ctx, cx - 150, y + 10, 300, 30, 10)
                ctx.set_source_rgba(0.5, 0.5, 0.6, 1)
                ctx.fill_preserve()
                ctx.set_source_rgba(*INK, 1)
                ctx.set_line_width(4)
                ctx.stroke()
                cv.text("SOCORRO!", cx, y - 240, 46, fill=GOLD, angle=0.05 * math.sin(t * 5))
                cv.text(f"+{it['n']}", cx, y + 80, 52, fill=GOOD)
            elif typ == "spikes":
                bx = W / 2 + 330 * math.sin(it["phase"])
                self.draw_roller(cv, bx, y, it["phase"])
                if t - it.get("lost_t", -9) < 0.2:
                    pass
            elif typ in ("squad", "final"):
                pass

    def draw_roller(self, cv, x, y, ph):
        ctx = cv.ctx
        ctx.save()
        ctx.translate(x, y)
        rounded(ctx, -130, -30, 260, 60, 30)
        ctx.set_source_rgba(0.55, 0.32, 0.18, 1)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 1)
        ctx.set_line_width(5)
        ctx.stroke()
        for i in range(9):
            sx = -120 + i * 30
            o = math.sin(ph * 6 + i) * 14
            ctx.move_to(sx - 12, -26)
            ctx.line_to(sx, -70 - o)
            ctx.line_to(sx + 12, -26)
            ctx.move_to(sx - 12, 26)
            ctx.line_to(sx, 70 + o)
            ctx.line_to(sx + 12, 26)
        ctx.set_source_rgba(0.9, 0.9, 0.95, 1)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 1)
        ctx.set_line_width(3)
        ctx.stroke()
        ctx.restore()

    def draw_actors(self, cv):
        t = self.clock
        top, bot = self.cam_y - 200, self.cam_y + H + 200
        actors = []
        for it in self.items:
            if it["type"] in ("squad", "final") and top - 600 < it["y"] < bot:
                E = it["units"]
                for i in np.nonzero(E[:, 2] == 0)[0]:
                    actors.append((E[i, 1], 1, (it, i)))
        U = self.U
        for i in range(len(U)):
            if top < U[i, UY] < bot:
                key = U[i, UY] + (2000 if U[i, USTATE] == ATTACH else 0)   # climbing on top of the boss
                actors.append((key, 0, i))
        actors.append((self.ay + 60, 2, None))
        if self.boss is not None:
            actors.append((self.boss["y"], 3, None))
        actors.sort(key=lambda a: a[0])
        for y, kind, ref in actors:
            if kind == 0:
                i = ref
                x, y = U[i, UX], U[i, UY]
                if U[i, UTYPE] == ROLLER:
                    spin = t * (14 if U[i, USTATE] == CHARGE else 6) + U[i, UPH] * 6
                    cv.sprite(sp.SLICE, sp.S_ANGRY if U[i, USTATE] == CHARGE else sp.S_CONFIDENT, x, y - 26, 54,
                              rgb=YELLOW, angle=spin)
                else:
                    pose = sp.M_CHEER if self.state == "victory" else sp.M_BACK
                    hop = abs(math.sin(t * 10 + U[i, UPH] * 6)) * (14 if self.state == "victory" else 4)
                    cv.sprite(sp.MINI, pose, x, y - hop, 60, anchor="bottom", t=t, phase=U[i, UPH],
                              angle=0.12 * math.sin(t * 9 + U[i, UPH] * 6) if U[i, USTATE] == ATTACH else 0.0)
            elif kind == 1:
                it, i = ref
                E = it["units"]
                big = i < it.get("big", 0)
                h = 130 if big else 82
                cv.sprite(sp.MAXIXE, sp.X_RAGE if self.clash and self.clash["it"] is it else sp.X_WALK,
                          E[i, 0], E[i, 1], h, anchor="bottom", t=t, phase=E[i, 3])
            elif kind == 2:
                self.draw_leader(cv)
            else:
                self.draw_boss(cv)
        for x, y, vx, vy, age, typ, who in self.dying:
            a = 1 - age / 0.6
            if who == "mini":
                if typ == ROLLER:
                    cv.sprite(sp.SLICE, sp.S_KO, x, y, 50, rgb=YELLOW, alpha=a, angle=age * 10)
                else:
                    cv.sprite(sp.MINI, sp.M_FALL, x, y, 60, alpha=a, angle=age * 9)
            else:
                cv.sprite(sp.MAXIXE, sp.X_KO, x, y, 80, alpha=a, angle=age * 8)

    def draw_leader(self, cv):
        t = self.clock
        x, y = self.ax, self.ay + 60
        if self.state == "victory":
            cv.sprite(sp.HERO, sp.H_VICTORY, x, y - abs(math.sin(t * 8)) * 20, 170, anchor="bottom")
        elif self.state == "boss":
            cv.sprite(sp.HERO, sp.H_SHOOT, x, y, 170, anchor="bottom")
        else:
            cv.sprite(sp.HERO, sp.H_RUN, x, y - abs(math.sin(t * 11)) * 8, 165, anchor="bottom",
                      angle=0.05 * math.sin(t * 11))

    def draw_boss(self, cv):
        b = self.boss
        x, y = b["x"], b["y"]
        if b.get("dead"):
            u = min(1.0, (self.real - b["dead_t"]) / 0.5)
            cv.sprite(sp.BOSS, sp.B_DEFEATED, x, y, 260, anchor="bottom", alpha=1 - max(0.0, u - 0.99))
            return
        slam = self.real - b.get("slam_t", -9)
        pose = sp.B_ROAR if slam < 0.5 or b["slam"] < 0.4 else sp.B_IDLE
        if self.clock - b["hit_t"] < 0.06:
            pose = sp.B_HURT if b["hp"] < b["max"] * 0.35 else pose
        jump = max(0.0, math.sin(min(1.0, slam / 0.5) * math.pi)) * 50 if slam < 0.5 else 0
        cv.shadow(x, y, 170, alpha=0.45)
        cv.sprite(sp.BOSS, pose, x, y - jump, 440, anchor="bottom",
                  flash=0.5 if self.clock - b["hit_t"] < 0.05 else 0.0)

    def draw_count(self, cv):
        if self.state in ("boss", "victory") or self.result_t is not None:
            return
        n = self.count()
        r = self.radius()
        sc = 1 + 0.4 * math.exp(-(self.real - self.count_bounce) * 9)
        x, y = self.ax, self.ay - min(r, 330) * 0.72 - 120
        if self.state == "clash" or any(it["type"] in ("squad", "final") and it["alive"] > 0
                                        and self.ay - 900 < it["y"] < self.ay + 100 for it in self.items):
            y = min(self.ay + min(r, 330) * 0.72 + 150, self.cam_y + H - 340)
        cv.panel(x - 90, y - 46, 180, 92, 40, (0.16, 0.55, 0.25), 0.95, depth=6, rim_w=4)
        cv.text(fmt_int(n), x, y, 64, scale=sc)
        for it in self.items:
            if it["type"] in ("squad", "final") and it["alive"] > 0 and self.cam_y - 300 < it["y"] < self.cam_y + H:
                E = it["units"]
                alive = E[E[:, 2] == 0]
                ty = alive[:, 1].min() - 150 if len(alive) else it["y"] - 150
                cv.panel(W / 2 - 100, ty - 46, 200, 92, 40, (0.75, 0.18, 0.22), 0.95, depth=6, rim_w=4)
                cv.text(fmt_int(it["alive"]), W / 2, ty, 64)

    def draw_skill(self, cv):
        s = self.skill
        if not s:
            return
        el = self.real - s["t0"]
        for x, y, t0, landed in s["drops"]:
            u = (el - t0) / 0.45
            if 0 <= u < 1:
                yy = y - 900 * (1 - u) ** 1.5
                cv.ctx.move_to(x, yy - 80)
                cv.ctx.line_to(x, yy)
                cv.ctx.set_source_rgba(1, 0.9, 0.4, 0.5)
                cv.ctx.set_line_width(14)
                cv.ctx.stroke()
                cv.sprite(sp.SLICE, sp.S_ANGRY, x, yy, 70, rgb=YELLOW, angle=el * 12)

    def draw_hud(self, cv):
        t = self.real
        ctx = cv.ctx
        cv.panel(40, 50, W - 80, 104, 36, (0.13, 0.07, 0.22), 0.95, gloss=False, depth=6, rim_w=4)
        cv.text("FASE 12", 76, 102, 50, align="left", fill=GOLD)
        total = 7800 + 3900 + 1200
        prog = min(1.0, self.dist / total)
        cv.bar(330, 88, 420, 30, prog, GOOD)
        cv.sprite(sp.BOSS, sp.B_IDLE, 772, 98, 70)
        hud.coin_icon(cv, W - 190, 102, 58)
        cv.text(fmt_int(self.coins + self.kills), W - 154, 104, 44, align="left")
        # skill button
        bx, by = W - 180, H - 300
        ready = self.charge >= 1.0
        r = 92
        if ready:
            cv.disc(bx, by, r + 22 + 6 * math.sin(t * 7), GOLD, 0.25)
        ctx.arc(bx, by + 8, r, 0, TAU)
        ctx.set_source_rgba(*shade((0.95, 0.65, 0.15), 0.5), 1)
        ctx.fill()
        ctx.arc(bx, by, r, 0, TAU)
        ctx.set_source_rgba(*((0.95, 0.65, 0.15) if ready else (0.32, 0.28, 0.4)), 1)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 1)
        ctx.set_line_width(5)
        ctx.stroke()
        ctx.new_path()
        ctx.arc(bx, by, r - 10, -math.pi / 2, -math.pi / 2 + TAU * self.charge)
        ctx.set_source_rgba(1, 1, 1, 0.8)
        ctx.set_line_width(10)
        ctx.stroke()
        for i in range(3):
            cv.sprite(sp.SLICE, sp.S_ANGRY, bx - 30 + i * 30, by - 10 - (i % 2) * 16, 46, rgb=YELLOW)
        cv.text("CHUVA DE", bx, by + 36, 24)
        cv.text("FATIAS", bx, by + 60, 24)
        # swipe hint rail under the finger
        if self.state in ("run", "clash") and self.result_t is None:
            ctx.set_source_rgba(1, 1, 1, 0.10)
            rounded(ctx, 160, H - 252, W - 320, 44, 22)
            ctx.fill()
        if self.banner:
            text, t0, col = self.banner
            hud.popup_banner(cv, text, t - t0, y=H * 0.30, color=col, size=100)
        if self.boss is not None and not self.boss.get("dead"):
            b = self.boss
            hud.boss_bar(cv, "JILÓ REI", b["hp"] / b["max"], b["ghost"] / b["max"], y=240)
            att = int((self.U[:, USTATE] == ATTACH).sum())
            cv.text(f"{att} quiabos atacando!", W / 2, 340, 44, fill=GOOD)
        if self.result_t is None:
            self.finger.draw(cv)
        else:
            self.draw_result(cv, t - self.result_t)

    def draw_result(self, cv, since):
        blur_region(cv, 12, 0.5)
        rows = [((sp.MINI, sp.M_CHEER), "Exército final", fmt_int(self.count()), GOOD),
                ((sp.MINI, sp.M_FRONT), "Recrutados", fmt_int(self.recruited)),
                (hud.kills_icon, "Maxixes derrotados", fmt_int(self.kills)),
                ((sp.BOSS, sp.B_DEFEATED), "Jiló Rei", "DERROTADO", GOLD),
                (hud.coin_icon, "Moedas", f"+{fmt_int(self.coins + self.kills)}", GOLD)]

        def footer(yb):
            u = since - 1.8
            if u > 0:
                a = min(1.0, u / 0.3)
                cv.panel(W / 2 - 430, yb + 40, 860, 190, 36, (0.30, 0.12, 0.45), a, depth=8)
                cv.sprite(sp.MINI, sp.M_CHEER, W / 2 - 330, yb + 135, 140, alpha=a, rgb=GOLD)
                cv.text("NOVA UNIDADE!", W / 2 + 70, yb + 100, 50, fill=GOLD, alpha=a)
                cv.text("Mini Quiabo Dourado", W / 2 + 70, yb + 165, 40, alpha=a)
                hud.button(cv, W / 2, yb + 350, 600, 130, "PRÓXIMA FASE", GOOD, a)

        hud.result_panel(cv, since, "FASE CONCLUÍDA!", rows, GOLD, y=420, footer=footer)

    def summary(self):
        return {"units": self.count(), "recruited": self.recruited, "kills": self.kills}


def script(d, g: Game):
    d.mark("start")
    d.play(18.6)
    # the run continues unseen: more gates and squads, the same AI choosing
    g.silent = True
    g.load([{"d": 500, "type": "gate", "ops": [("+", 30), ("x", 2)]},
            {"d": 1500, "type": "squad", "n": 45},
            {"d": 2400, "type": "gate", "ops": [("x", 2), ("-", 20)]},
            {"d": 3300, "type": "squad", "n": 60}], g.ay)
    t0 = g.real
    while g.real - t0 < 30 or g.state != "run":
        g.tick(1 / 60)
        if g.real - t0 > 60:
            break
    g.silent = False
    g.after_skip()
    g.items = [it for it in g.items if not it["done"]]
    g.load(LEVEL2, g.ay)
    d.cuts.append({"video_t": round(d.vt, 2), "skipped": round(g.real - t0, 1), "label": "+0:30"})
    d.sound("whoosh", 0.9)
    d.cut_card = {"t0": d.vt, "label": "+0:30", "dur": 0.9}
    d.mark("late_run")
    g.charge = max(g.charge, 1.0)
    final = next(i for i in g.items if i["type"] == "final")
    d.play_until(lambda: final["y"] - g.ay > -1500, 20)
    g.tap_skill = g.real
    d.play_until(lambda: g.state == "boss", 20)
    d.log.sections.append((d.vt, "cyberpunk"))
    d.play_until(lambda: g.state == "victory", 14)
    d.play(2.2)
    g.result_t = g.real
    g.sound("win", 0.6)
    d.mark("result")
    d.play(5.0)


def probe(g: Game) -> str:
    return f"state {g.state} units {g.count()} dist {g.dist:.0f} kills {g.kills} charge {g.charge:.2f}" + (
        f" boss {g.boss['hp']:.0f}" if g.boss else "")
