"""CONCEITO F — Quiabo Chaos: "a galera é a sua vida e a sua arma" (híbrido).

Core mechanic (one clear verb: HERD): one finger moves the Quiabo Mocassim in an open
arena; a physical swarm of Mini Quiabos follows him and crushes Maxixes on contact.
There is no gun: the crowd IS the weapon and the health bar.

Supporting systems (taken selectively from the other concepts):
- multiplier portals on the floor duplicate the crowd UNIT BY UNIT as it runs through
  (Army) -> steering the whole blob through the ring is the skill;
- level-ups with 3 cards (Survivors) change how the swarm behaves, not a gun stat:
  exploding minis -> chain reactions -> the TORNADO evolution;
- physics and collisions (Arena): pushes, knockbacks, cascades of explosions;
- hazards cost units, the boss is climbed by the crowd and shakes it off.

Experimental names: Galera, Mini Quiabo Explosivo, Reação em Cadeia, Tornado de Quiabos,
Recrutador, Abraço Coletivo, Rolo de Espinhos, Portal x2/x3.
"""
from __future__ import annotations

import math

import cairo
import numpy as np
from scipy.ndimage import gaussian_filter

from engine import sprites as sp

from .. import hud
from ..director import Game as BaseGame, approach, clamp, fmt_int, fmt_time
from ..gfx import (BAD, GOLD, GOOD, H, INK, OKRA, ORANGE, PINK, PURPLE, TAU, TEAL, W, WHITE, YELLOW, Canvas,
                   TiledFloor, blur_region, lift, panel, rounded, shade, spring)

PARAMS = {
    "seed": 13,
    "speed": 340.0,             # leader px/s
    "start_minis": 3,
    "cap": 950,                 # performance cap for the prototype
    "mini_dps": 9.0,
    "bite_rate": 0.9,           # minis lost per second per enemy in contact
    "spawn_base": 1.2,
    "spawn_growth": 0.07,
    "hp_growth": 80.0,
    "boss_hp": 7800.0,
    "xp_base": 7, "xp_step": 16, "xp_quad": 0.7,
}
AUDIO = {"bpm": 136.0, "music_level": 0.85}

# minis
MX, MY, MVX, MVY, MPH, MPORT, MAGE, MST, MAA, MAR, MHP = range(11)
NM = 11
FOLLOW, ATTACH, FLY = 0, 1, 2
# enemies
EX, EY, EHP, EMAX, ESPD, ER, ETYP, EHIT, EPH, EID, EKX, EKY, EBOOM = range(13)
NE = 13
E_STATS = {0: (14, 120, 40, 86), 1: (90, 85, 62, 150)}   # hp, speed, radius, height

UPGRADES = {
    "boom": {"title": "Mini Quiabo Explosivo", "max": 2,
             "desc": ["Quem cai em combate explode", "Maxixes atingidos também explodem"],
             "icon": (sp.PROP, sp.P_IMPACT)},
    "recruit": {"title": "Recrutador", "max": 3, "desc": ["+1 Mini a cada 6 Maxixes", "+1 Mini a cada 4 Maxixes",
                                                          "+1 Mini a cada 3 Maxixes"],
                "icon": (sp.MINI, sp.M_CHEER)},
    "speed": {"title": "Mocassim Veloz", "max": 3, "desc": ["Galera 12% mais rápida"] * 3,
              "icon": (sp.HERO, sp.H_RUN)},
    "hug": {"title": "Abraço Coletivo", "max": 2, "desc": ["Minis aguentam 2 mordidas", "Minis aguentam 3 mordidas"],
            "icon": (sp.PROP, sp.P_HEART)},
    "power": {"title": "Mocassim de Ferro", "max": 3, "desc": ["+30% de dano da galera"] * 3,
              "icon": (sp.PROP, sp.P_CROWN)},
    "tornado": {"title": "TORNADO DE QUIABOS", "max": 1, "desc": ["A galera gira em volta de você"],
                "desc2": "e tritura tudo no caminho!", "icon": None},
}


def _tornado_icon(cv, x, y, size, a):
    for i in range(10):
        ang = i * TAU / 10
        rr = size * (0.30 + 0.08 * (i % 2))
        cv.sprite(sp.MINI, sp.M_FALL, x + math.cos(ang) * rr, y + math.sin(ang) * rr * 0.8, size * 0.24, alpha=a,
                  angle=ang + 1.6)
    cv.sprite(sp.HERO, sp.H_VICTORY, x, y, size * 0.5, alpha=a)


UPGRADES["tornado"]["icon"] = _tornado_icon
HIDDEN_PLAN = ["recruit", "speed", "power", "boom", "hug", "recruit", "power", "speed", "recruit", "hug", "power",
               "speed"]


class Game(BaseGame):
    def __init__(self, params):
        super().__init__(params)
        p = self.p
        self.lx, self.ly = 0.0, 0.0
        self.lvx = self.lvy = 0.0
        self.face = 1
        self.joy = np.array([0.0, -1.0])
        self.cam_x, self.cam_y = self.lx - W / 2, self.ly - H / 2
        self.M = np.zeros((0, NM))
        self.E = np.zeros((0, NE))
        self.next_id = 0
        self.levels = {k: 0 for k in UPGRADES}
        self.max_crowd = 0
        self.count_bounce = -9.0
        self.add_minis(p["start_minis"], self.lx, self.ly + 80, pop=False)
        self.portals: list[dict] = []
        self.hazards: list[dict] = []
        self.booms: list[list] = []        # pending explosions: t, x, y, r, dmg, chain
        self.flying: list[list] = []       # fallen minis / maxixes flying off (visual)
        self.levels = {k: 0 for k in UPGRADES}
        self.level, self.xp = 1, 0.0
        self.kills = 0
        self.recruit_acc = 0
        self.max_crowd = len(self.M)
        self.chain_now = 0
        self.chain_best = 0
        self.chain_t = -9.0
        self.spawn_acc = 0.0
        self.finger = hud.Finger()
        self.anchor = (W / 2, H - 290)
        self.menu = None
        self.offer_plan = []
        self.hidden_i = 0
        self.auto_level = False
        self.boss = None
        self.boss_warn_t = None
        self.result_t = None
        self.banner = None
        self.floor = None
        self.wander = 0.0
        self.waypoint = None
        self.count_bounce = -9.0
        self.level_t = -9.0
        self.lost_pop = None
        self.portal_id = 0
        self.no_spawn = False

    # ------------------------------------------------------------- helpers
    def need(self):
        L = self.level - 1
        return int(self.p["xp_base"] + self.p["xp_step"] * L + self.p["xp_quad"] * L * L)

    def crowd(self):
        return len(self.M)

    def add_minis(self, n, x, y, pop=True, spread=40.0):
        n = int(min(n, self.p["cap"] - len(self.M)))
        if n <= 0:
            return
        new = np.zeros((n, NM))
        new[:, MX] = x + self.rng.normal(0, spread, n)
        new[:, MY] = y + self.rng.normal(0, spread, n)
        new[:, MPH] = self.rng.random(n)
        new[:, MPORT] = -1
        new[:, MHP] = 1 + self.levels["hug"]
        self.M = np.vstack([self.M, new])
        self.max_crowd = max(self.max_crowd, len(self.M))
        self.count_bounce = self.real
        if pop and not self.silent:
            self.fx.stamps.puff(x, y, 80, 0.3)

    def spawn_enemy(self, typ, x, y):
        hp0, spd, r, h = E_STATS[typ]
        hp = hp0 * 2 ** (self.clock / self.p["hp_growth"])
        row = np.zeros(NE)
        row[[EX, EY, EHP, EMAX, ESPD, ER, ETYP, EHIT, EPH, EID]] = \
            [x, y, hp, hp, spd * self.rng.uniform(0.9, 1.1), r, typ, -9, self.rng.random(), self.next_id]
        self.next_id += 1
        self.E = np.vstack([self.E, row[None]])

    def horde(self, n, radius=900, big=0.08):
        for i in range(n):
            a = self.rng.uniform(0, TAU)
            self.spawn_enemy(1 if self.rng.random() < big else 0, self.lx + math.cos(a) * radius * 0.7,
                             self.ly + math.sin(a) * radius * 1.15)

    def wall(self, rows, cols, dist=1100):
        for r in range(rows):
            for c in range(cols):
                self.spawn_enemy(1 if (r == rows - 1 and c % 4 == 1) else 0,
                                 self.lx + (c - (cols - 1) / 2) * 88 + self.rng.normal(0, 8),
                                 self.ly - dist - r * 90)

    def add_portal(self, dx, dy, mult, cap=None, life=9.0, add=0):
        self.portal_id += 1
        self.portals.append({"x": self.lx + dx, "y": self.ly + dy, "mult": mult, "r": 165, "t0": self.real,
                             "life": life, "cap": add or cap or 9999, "made": 0, "id": self.portal_id, "add": add})

    def add_hazard(self, dy, life=10.0):
        self.hazards.append({"x": self.lx, "y": self.ly + dy, "ph": 0.0, "t0": self.real, "life": life, "lost": 0})

    # ------------------------------------------------------------- AI
    def think(self, dt):
        desire = np.zeros(2)
        # 1) a live portal: drive the crowd straight through its middle
        tgt = None
        live = [p for p in self.portals if self.real - p["t0"] < p["life"] and p["made"] < p["cap"]]
        if live:
            pt = min(live, key=lambda p: math.hypot(p["x"] - self.lx, p["y"] - self.ly))
            # aim past the portal so the whole blob crosses it
            dx, dy = pt["x"] - self.lx, pt["y"] - self.ly
            d = math.hypot(dx, dy) + 1e-3
            over = 260 if d < 200 else 0
            tgt = (pt["x"] + dx / d * over, pt["y"] + dy / d * over)
        # 2) boss: circle around him so the crowd wraps him
        elif self.boss is not None and not self.boss.get("dead"):
            b = self.boss
            self.wander += dt * 0.9
            tgt = (b["x"] + math.cos(self.wander) * 420, b["y"] - 120 + math.sin(self.wander) * 420)
        # 3) otherwise: plough into the densest group of Maxixes (the crowd is the weapon)
        elif len(self.E):
            dx, dy = self.E[:, EX] - self.lx, self.E[:, EY] - self.ly
            d = np.hypot(dx, dy)
            near = d < 900
            if near.any():
                w = 1 / (1 + d[near] / 250)
                tgt = (float((self.E[near, EX] * w).sum() / w.sum()), float((self.E[near, EY] * w).sum() / w.sum()))
        if tgt is not None:
            v = np.array([tgt[0] - self.lx, tgt[1] - self.ly])
            n = np.linalg.norm(v)
            if n > 1:
                desire += v / n
        # small crowds avoid touching big groups with the leader himself
        if len(self.E) and self.crowd() < 25:
            dx, dy = self.lx - self.E[:, EX], self.ly - self.E[:, EY]
            d = np.hypot(dx, dy) + 1e-3
            w = np.clip(1 - d / 300, 0, 1) ** 2
            desire += np.array([(dx / d * w).sum(), (dy / d * w).sum()]) * 1.2
        for hz in self.hazards:                       # dodge the spike roller
            bx = hz["x"] + 420 * math.sin(hz["ph"])
            if abs(self.ly - hz["y"]) < 300 and abs(self.lx - bx) < 300:
                desire += np.array([1.0 if self.lx > bx else -1.0, 0.0]) * 1.5
        self.wander += dt * 0.4
        desire += np.array([math.cos(self.wander * 1.3), math.sin(self.wander)]) * 0.25
        n = np.linalg.norm(desire)
        target = desire / n if n > 1e-6 else self.joy
        a0 = math.atan2(self.joy[1], self.joy[0])
        a1 = math.atan2(target[1], target[0])
        da = (a1 - a0 + math.pi) % TAU - math.pi
        a = a0 + clamp(da, -6.0 * dt, 6.0 * dt)
        mag = clamp(n * 1.3, 0.5, 1.0)
        self.joy = np.array([math.cos(a), math.sin(a)]) * mag

    # ------------------------------------------------------------- update
    def update(self, dt):
        if self.result_t is not None:
            return
        self.think(dt)
        spd = self.p["speed"] * (1 + 0.12 * self.levels["speed"])
        self.lvx, self.lvy = self.joy * spd
        self.lx += self.lvx * dt
        self.ly += self.lvy * dt
        if abs(self.lvx) > 20:
            self.face = 1 if self.lvx > 0 else -1
        self.spawning(dt)
        self.swarm(dt)
        self.enemies(dt)
        self.combat(dt)
        self.portals_update()
        self.hazards_update(dt)
        self.explosions()
        self.boss_update(dt)
        for f in self.flying:
            f[4] += dt
            f[0] += f[2] * dt
            f[1] += f[3] * dt
            f[3] += 1500 * dt
        self.flying = [f for f in self.flying if f[4] < 0.55][-150:]
        if self.real - self.chain_t > 0.6 and self.chain_now:
            if self.chain_now >= 12 and not self.silent:
                self.banner = (f"REAÇÃO EM CADEIA x{self.chain_now}!", self.real, ORANGE)
                self.sound("chest", 0.6)
                self.d.mark("chain")
            self.chain_best = max(self.chain_best, self.chain_now)
            self.chain_now = 0
        fx, fy = self.lx + self.lvx * 0.2, self.ly - 60 + self.lvy * 0.2
        b = self.boss
        if b is not None and not (b.get("dead") and self.real - b["dead_t"] > 1.5):   # frame the boss too
            fx += clamp((b["x"] - self.lx) * 0.5, -320, 320)
            fy += clamp((b["y"] - 200 - self.ly) * 0.5, -560, 560)
        self.cam_x = approach(self.cam_x, fx - W / 2, 4.0, dt)
        self.cam_y = approach(self.cam_y, fy - H / 2, 4.0, dt)
        if self.xp >= self.need() and self.menu is None:
            self.level_up()

    def spawning(self, dt):
        if self.no_spawn:
            return
        rate = min(26.0, self.p["spawn_base"] + self.p["spawn_growth"] * self.clock)
        rate *= 0.4 if self.boss is not None else 1.0
        self.spawn_acc += rate * dt
        while self.spawn_acc >= 1:
            self.spawn_acc -= 1
            if len(self.E) >= 380:
                continue
            a = self.rng.uniform(0, TAU)
            self.spawn_enemy(1 if (self.clock > 60 and self.rng.random() < 0.07) else 0,
                             self.lx + math.cos(a) * 680, self.ly - 60 + math.sin(a) * 1100)

    def swarm(self, dt):
        M = self.M
        n = len(M)
        if not n:
            return
        fol = M[:, MST] == FOLLOW
        idx = np.nonzero(fol)[0]
        m = len(idx)
        if m:
            i = np.arange(m)
            if self.levels["tornado"]:
                band = (i % 6)
                rad = 150 + 9 * math.sqrt(m) * 0.9 + band * 26
                ang = i * 2.39996 * 0.05 + i * TAU / max(1, m) * 3 + self.clock * (3.2 - band * 0.25)
                tx = self.lx + np.cos(ang) * rad
                ty = self.ly - 40 + np.sin(ang) * rad * 0.8
                gain, vmax = 9.0, 1500.0
            else:
                rad = 19.0 * np.sqrt(i + 1.5)
                ang = i * 2.39996
                # the blob trails the leader a bit (it follows, it isn't glued)
                tx = self.lx - self.lvx * 0.12 + np.cos(ang) * rad
                ty = self.ly + 30 - self.lvy * 0.12 + np.sin(ang) * rad * 0.8
                gain, vmax = 5.0, 640.0
            dvx = (tx - M[idx, MX]) * gain
            dvy = (ty - M[idx, MY]) * gain
            sp_ = np.hypot(dvx, dvy) + 1e-6
            k = np.minimum(1.0, vmax / sp_)
            dvx *= k
            dvy *= k
            a = 1 - math.exp(-dt * 10)
            M[idx, MVX] += (dvx - M[idx, MVX]) * a
            M[idx, MVY] += (dvy - M[idx, MVY]) * a
        # crowd pressure: push down the density gradient (a crowd, not a stack)
        if n > 8:
            cell = 34.0
            x0, y0 = M[:, MX].min() - cell * 2, M[:, MY].min() - cell * 2
            gx = ((M[:, MX] - x0) / cell).astype(int)
            gy = ((M[:, MY] - y0) / cell).astype(int)
            gw, gh = gx.max() + 3, gy.max() + 3
            if gw * gh < 400000:
                grid = np.zeros((gh, gw))
                np.add.at(grid, (gy, gx), 1.0)
                grid = gaussian_filter(grid, 1.0)
                gyy, gxx = np.gradient(grid)
                push = 260.0
                M[:, MVX] -= gxx[gy, gx] * push * dt * 60 * 0.12
                M[:, MVY] -= gyy[gy, gx] * push * dt * 60 * 0.12
        fly = M[:, MST] == FLY
        if fly.any():
            M[fly, MVY] += 1500 * dt
            M[fly, MAGE] -= dt
            land = fly & (M[:, MAGE] <= 0)
            M[land, MST] = FOLLOW
        M[:, MX] += M[:, MVX] * dt
        M[:, MY] += M[:, MVY] * dt

    def enemies(self, dt):
        E = self.E
        if not len(E):
            return
        dx, dy = self.lx - E[:, EX], self.ly - E[:, EY]
        d = np.hypot(dx, dy) + 1e-3
        vx = dx / d * E[:, ESPD] + E[:, EKX]
        vy = dy / d * E[:, ESPD] + E[:, EKY]
        if len(E) > 1:
            sx = E[:, EX][:, None] - E[:, EX][None, :]
            sy = E[:, EY][:, None] - E[:, EY][None, :]
            dd = sx * sx + sy * sy
            rr = (E[:, ER][:, None] + E[:, ER][None, :]) * 0.8
            mm = (dd < rr * rr) & (dd > 1e-6)
            if mm.any():
                dist = np.sqrt(np.where(mm, dd, 1.0))
                pp = np.where(mm, (rr - dist) / dist, 0.0)
                vx += (sx * pp).sum(1) * 7
                vy += (sy * pp).sum(1) * 7
        E[:, EX] += vx * dt
        E[:, EY] += vy * dt
        E[:, EKX] *= math.exp(-dt * 6)
        E[:, EKY] *= math.exp(-dt * 6)
        far = np.nonzero(d > 1600)[0]
        for i in far:                                     # the horde never gets left behind
            a = math.atan2(self.lvy, self.lvx) + self.rng.uniform(-1, 1) if abs(self.lvx) + abs(self.lvy) > 5 \
                else self.rng.uniform(0, TAU)
            E[i, EX] = self.lx + math.cos(a) * 680
            E[i, EY] = self.ly + math.sin(a) * 1100

    def combat(self, dt):
        M, E = self.M, self.E
        if not len(M) or not len(E):
            self.reap()
            return
        fol = np.nonzero(M[:, MST] != FLY)[0]
        if not len(fol):
            return
        dx = M[fol, MX][:, None] - E[:, EX][None, :]
        dy = (M[fol, MY][:, None] - 15) - (E[:, EY] - E[:, ER] * 0.5)[None, :]
        d2 = dx * dx + dy * dy
        touch = d2 < ((E[:, ER] + 20) ** 2)[None, :]
        cnt = touch.sum(0)                                  # minis on each enemy
        if cnt.any():
            mult = (1 + 0.3 * self.levels["power"]) * (2.2 if self.levels["tornado"] else 1.0)
            dmg = cnt * self.p["mini_dps"] * mult * dt
            hitm = cnt > 0
            E[hitm, EHP] -= dmg[hitm]
            E[hitm, EHIT] = self.clock
            # push the enemy away from the crowd (physical crush)
            mx = (M[fol, MX][:, None] * touch).sum(0) / np.maximum(cnt, 1)
            my = (M[fol, MY][:, None] * touch).sum(0) / np.maximum(cnt, 1)
            kx, ky = E[:, EX] - mx, E[:, EY] - my
            kn = np.hypot(kx, ky) + 1e-3
            E[hitm, EKX] += (kx / kn * np.minimum(cnt, 12) * 40 * (E[:, ETYP] == 0))[hitm] * dt * 10
            E[hitm, EKY] += (ky / kn * np.minimum(cnt, 12) * 40 * (E[:, ETYP] == 0))[hitm] * dt * 10
            if not self.silent and self.rng.random() < 0.25:
                j = int(np.argmax(cnt))
                self.sound("clash", 0.3, float(E[j, EX] - self.cam_x))
            # enemies bite back
            bites = self.rng.random(len(E)) < self.p["bite_rate"] * dt * (1 + (E[:, ETYP] == 1))
            bites &= hitm
            if bites.any():
                victims = []
                for j in np.nonzero(bites)[0]:
                    c = np.nonzero(touch[:, j])[0]
                    if len(c):
                        victims.append(fol[c[int(self.rng.integers(len(c)))]])
                victims = np.unique(np.array(victims, int))
                if len(victims):
                    M[victims, MHP] -= 1
                    dead = victims[M[victims, MHP] <= 0]
                    if len(dead):
                        self.lose_minis(dead)
        self.reap()

    def lose_minis(self, idx, fling=False):
        M = self.M
        if self.levels["boom"]:
            for i in idx[:60]:
                self.booms.append([self.real + 0.05, M[i, MX], M[i, MY], 110, 25, False])
        if not self.silent:
            for i in idx[:30]:
                self.flying.append([M[i, MX], M[i, MY], self.rng.uniform(-260, 260), -480, 0.0, "mini"])
        self.M = np.delete(M, idx, axis=0)
        self.count_bounce = self.real

    def reap(self):
        E = self.E
        if not len(E):
            return
        dead = E[:, EHP] <= 0
        if not dead.any():
            return
        ids = np.nonzero(dead)[0]
        n = len(ids)
        self.kills += n
        self.xp += n * 1.0 + (E[ids, ETYP] == 1).sum() * 4
        rec = self.levels["recruit"]
        if rec:
            self.recruit_acc += n
            per = {1: 6, 2: 4, 3: 3}[rec]
            if self.recruit_acc >= per:
                k = self.recruit_acc // per
                self.recruit_acc -= k * per
                self.add_minis(k, E[ids[0], EX], E[ids[0], EY], pop=False, spread=20)
        for i in ids:
            if self.levels["boom"] >= 2 and E[i, EBOOM]:     # chain: blasted maxixes blast too
                self.booms.append([self.real + 0.07, E[i, EX], E[i, EY], 120, 30, True])
        if not self.silent:
            for i in ids[:25]:
                self.flying.append([E[i, EX], E[i, EY], self.rng.uniform(-200, 200), -520, 0.0,
                                    "big" if E[i, ETYP] == 1 else "maxixe"])
            for i in ids[:6]:
                self.fx.stamps.puff(E[i, EX], E[i, EY] - 40, 90, 0.35)
            self.sound("pop", 0.4, float(E[ids[0], EX] - self.cam_x), semis=float(self.rng.uniform(-3, 3)))
        self.E = E[~dead]

    def explosions(self):
        if not self.booms:
            return
        now = [b for b in self.booms if b[0] <= self.real]
        self.booms = [b for b in self.booms if b[0] > self.real]
        E = self.E
        for t, x, y, r, dmg, chain in now[:80]:
            if len(E):
                d = np.hypot(E[:, EX] - x, E[:, EY] - y)
                hit = d < r + E[:, ER]
                E[hit, EHP] -= dmg * (1 + 0.3 * self.levels["power"])
                E[hit, EBOOM] = 1
                E[hit, EHIT] = self.clock
                kx, ky = E[hit, EX] - x, E[hit, EY] - y
                kn = np.hypot(kx, ky) + 1e-3
                E[hit, EKX] += kx / kn * 500
                E[hit, EKY] += ky / kn * 500
            self.chain_now += 1
            self.chain_t = self.real
            if not self.silent:
                self.fx.rings.add(x, y, 20, r, ORANGE if chain else YELLOW, 0.28, 10, fill=0.12)
                if self.rng.random() < 0.5:
                    self.fx.stamps.impact(x, y, 130, 0.2)
                self.sound("boom_small", 0.35, x - self.cam_x, semis=float(self.rng.uniform(-2, 3)))
                self.fx.shake.add(0.03)
        self.reap()

    def portals_update(self):
        M = self.M
        for p in self.portals:
            if self.real - p["t0"] > p["life"] or p["made"] >= p["cap"] or not len(M):
                continue
            d = np.hypot(M[:, MX] - p["x"], M[:, MY] - p["y"])
            cross = np.nonzero((d < p["r"]) & (M[:, MPORT] != p["id"]) & (M[:, MST] == FOLLOW))[0]
            if not len(cross):
                continue
            if p.get("add"):
                room = int(min(p["add"] - p["made"], self.p["cap"] - len(M)))
            else:
                room = int(min(len(cross) * (p["mult"] - 1), p["cap"] - p["made"], self.p["cap"] - len(M)))
            M[cross, MPORT] = p["id"]
            if room <= 0:
                continue
            src = cross[np.arange(room) % len(cross)]
            new = M[src].copy()
            new[:, MX] += self.rng.normal(0, 18, room)
            new[:, MY] += self.rng.normal(0, 18, room)
            new[:, MPH] = self.rng.random(room)
            new[:, MPORT] = p["id"]
            new[:, MHP] = 1 + self.levels["hug"]
            self.M = M = np.vstack([M, new])
            p["made"] += room
            p["last"] = self.real
            self.max_crowd = max(self.max_crowd, len(M))
            self.count_bounce = self.real
            if not self.silent:
                for i in range(min(3, room)):
                    self.fx.stamps.puff(new[i, MX], new[i, MY], 70, 0.25)
                self.sound("gate_good" if p["made"] == room else "pop", 0.5,
                           semis=min(12, p["made"] / 20))
                if p["made"] == room:
                    self.d.mark(f"portal_+{p['add']}" if p.get("add") else f"portal_x{p['mult']}")

    def hazards_update(self, dt):
        for hz in self.hazards:
            if self.real - hz["t0"] > hz["life"]:
                continue
            hz["ph"] += dt * 1.6
            bx = hz["x"] + 420 * math.sin(hz["ph"])
            M = self.M
            if not len(M):
                continue
            hit = np.nonzero((np.abs(M[:, MY] - hz["y"]) < 34) & (np.abs(M[:, MX] - bx) < 170))[0]
            if len(hit):
                hz["lost"] += len(hit)
                hz["lost_t"] = self.real
                self.lose_minis(hit)
                self.sound("crunch", 0.5)
                if not self.silent and hz["lost"] > 20 and not hz.get("told"):
                    hz["told"] = True
                    self.d.mark("hazard")

    # ------------------------------------------------------------- level-ups
    def offer(self):
        if self.offer_plan:
            return self.offer_plan.pop(0)
        elig = [k for k, u in UPGRADES.items() if self.levels[k] < u["max"] and k != "tornado"]
        want = None
        while self.hidden_i < len(HIDDEN_PLAN):
            k = HIDDEN_PLAN[self.hidden_i]
            self.hidden_i += 1
            if k in elig:
                want = k
                break
        if want is None:
            want = elig[0] if elig else None
        if want is None:
            return None, 0
        if self.silent or self.auto_level:
            return [want], 0
        others = [k for k in elig if k != want]
        keys = [str(k) for k in self.rng.choice(others, size=min(2, len(others)), replace=False)]
        keys.insert(min(1, len(keys)), want)       # the plan's pick sits in the middle
        return keys, keys.index(want)

    def card(self, key):
        u = UPGRADES[key]
        lv = self.levels[key]
        c = {"title": u["title"], "desc": u["desc"][min(lv, len(u["desc"]) - 1)], "icon": u["icon"]}
        if key == "tornado":
            c.update(rarity="evolução", tag="EVOLUÇÃO", desc2=u["desc2"])
        elif lv == 0:
            c.update(rarity="épico" if key == "boom" else "raro", tag="NOVO")
        else:
            c.update(rarity="lendário" if key == "boom" else "raro", stars=(lv + 1, u["max"]))
        return c

    def apply(self, key):
        self.levels[key] += 1
        if key == "hug":
            self.M[:, MHP] = np.maximum(self.M[:, MHP], 1 + self.levels["hug"])
        if key == "tornado" and not self.silent:
            self.fx.flash.hit(0.8, GOLD)
            self.fx.rings.add(self.lx, self.ly, 40, 800, GOLD, 0.6, 24)
            self.fx.shake.add(0.5)
            self.banner = ("TORNADO DE QUIABOS!", self.real, GOLD)
            self.sound("unlock", 0.9)
            self.sound("whoosh", 0.8)
            self.d.mark("evolution")

    def level_up(self):
        self.xp -= self.need()
        self.level += 1
        self.level_t = self.real
        keys, pick = self.offer()
        if keys is None:
            return
        if self.silent or self.auto_level:
            self.apply(keys[pick])
            if not self.silent:
                self.fx.float.add(self.lx, self.ly - 240, f"NÍVEL {self.level}!", (0.4, 0.85, 1.0), 50)
                self.sound("levelup", 0.4)
            return
        self.menu = {"keys": keys, "pick": pick, "t0": self.real, "chosen": None, "tc": 0.0,
                     "cards": [self.card(k) for k in keys]}
        self.paused = True
        self.sound("levelup", 0.9)
        self.d.log.muffle.append((self.d.vt, self.d.vt + 1.9))

    def ui(self, dt):
        f = self.finger
        f.update(dt)
        m = self.menu
        if m is not None:
            since = self.real - m["t0"]
            cx, cy = hud.card_center(m["pick"], 660)
            if m["chosen"] is None:
                if "glide" not in m:
                    m["glide"] = hud.Glide(self.anchor[0], self.anchor[1])
                g = m["glide"]
                if since > 0.5 and (g.tx, g.ty) != (cx + 120, cy + 30):
                    g.to(cx + 120, cy + 30, 1700)
                g.update(dt)
                f.point(g.x, g.y, down=False)
                if since > 1.25:
                    f.point(cx + 120, cy + 30, down=True)
                    f.tap()
                    m["chosen"], m["tc"] = m["pick"], self.real
                    self.sound("tap", 0.6)
                    self.sound("select", 0.7)
            else:
                if self.real - m["tc"] > 0.12:
                    f.point(f.x, f.y, down=False)
                if self.real - m["tc"] > 0.72:
                    self.apply(m["keys"][m["chosen"]])
                    self.menu = None
                    self.paused = False
            return
        if self.result_t is None:
            f.stick(self.anchor[0], self.anchor[1], self.joy[0], self.joy[1])

    # ------------------------------------------------------------- boss
    def start_boss(self):
        self.boss_warn_t = self.real
        self.sound("alarm", 0.8)
        self.d.mark("boss_warning")
        self.d.log.sections.append((self.d.vt + 0.4, "cyberpunk"))

    def boss_update(self, dt):
        if self.boss_warn_t is not None and self.boss is None and self.real - self.boss_warn_t > 2.3:
            self.boss = {"x": self.lx, "y": self.ly - 760, "hp": self.p["boss_hp"], "max": self.p["boss_hp"],
                         "ghost": self.p["boss_hp"], "t": 0.0, "shake": 3.0, "hit_t": -9}
            self.sound("roar", 0.9)
            self.fx.shake.add(0.6)
        b = self.boss
        if b is None or b.get("dead"):
            return
        b["t"] += dt
        b["ghost"] = max(b["hp"], b["ghost"] - b["max"] * 0.25 * dt)
        dx, dy = self.lx - b["x"], self.ly - b["y"]
        d = math.hypot(dx, dy) + 1e-3
        if b["t"] > 1.2:
            b["x"] += dx / d * 70 * dt
            b["y"] += dy / d * 70 * dt
        else:
            b["y"] += 200 * dt
        M = self.M
        # minis touching the boss climb on him
        if len(M) and b["t"] > 1.2:
            d2 = np.hypot(M[:, MX] - b["x"], M[:, MY] - (b["y"] - 200))
            grab = np.nonzero((d2 < 260) & (M[:, MST] == FOLLOW))[0]
            grab = grab[: max(0, 420 - int((M[:, MST] == ATTACH).sum()))]
            if len(grab):
                M[grab, MST] = ATTACH
                M[grab, MAA] = self.rng.uniform(0, TAU, len(grab))
                M[grab, MAR] = self.rng.uniform(0.3, 1.0, len(grab))
        att = np.nonzero(M[:, MST] == ATTACH)[0] if len(M) else np.array([], int)
        if len(att):
            tx = b["x"] + np.cos(M[att, MAA]) * 190 * M[att, MAR]
            ty = b["y"] - 250 + np.sin(M[att, MAA]) * 230 * M[att, MAR]
            k = 1 - math.exp(-dt * 8)
            M[att, MX] += (tx - M[att, MX]) * k
            M[att, MY] += (ty - M[att, MY]) * k
            M[att, MVX] = M[att, MVY] = 0
            mult = (1 + 0.3 * self.levels["power"])
            b["hp"] -= len(att) * self.p["mini_dps"] * 0.25 * mult * dt
            b["hit_t"] = self.clock
            if not self.silent and self.rng.random() < 0.3:
                self.sound("hit", 0.25, semis=float(self.rng.uniform(-4, 4)))
        # tornado ring shreds the boss too
        if self.levels["tornado"] and len(M):
            fol = M[:, MST] == FOLLOW
            near = fol & (np.hypot(M[:, MX] - b["x"], M[:, MY] - (b["y"] - 150)) < 230)
            b["hp"] -= near.sum() * self.p["mini_dps"] * 0.5 * dt
        b["shake"] -= dt
        if b["shake"] <= 0 and b["hp"] > 0:
            b["shake"] = 2.6
            b["shake_t"] = self.real
            self.sound("roar", 0.8)
            self.fx.shake.add(0.5)
            self.fx.rings.add(b["x"], b["y"] - 100, 80, 560, WHITE, 0.4, 18)
            att = np.nonzero(M[:, MST] == ATTACH)[0] if len(M) else []
            if len(att):
                ang = M[att, MAA]
                M[att, MST] = FLY
                M[att, MVX] = np.cos(ang) * self.rng.uniform(500, 1100, len(att))
                M[att, MVY] = np.sin(ang) * 400 - self.rng.uniform(700, 1100, len(att))
                M[att, MAGE] = 0.75
                lost = att[self.rng.random(len(att)) < 0.08]
                if len(lost):
                    self.lose_minis(lost)
                if not self.silent:
                    self.banner = ("SACUDIU A GALERA!", self.real, WHITE)
                    self.d.mark("boss_shake")
        if b["hp"] <= 0:
            self.kill_boss()

    def kill_boss(self):
        b = self.boss
        b["dead"] = True
        b["dead_t"] = self.real
        self.kills += 1
        M = self.M
        M[M[:, MST] != FOLLOW, MST] = FOLLOW
        self.fx.hitstop(0.35)
        self.fx.flash.hit(0.9)
        self.fx.shake.add(0.9)
        self.fx.rings.add(b["x"], b["y"] - 150, 60, 1000, GOLD, 0.7, 30)
        self.fx.parts.burst(self.rng, b["x"], b["y"] - 150, 70, [GOLD, YELLOW, PINK, TEAL, WHITE], speed=(400, 1300),
                            life=(0.6, 1.3), size=(8, 15), up=300)
        self.sound("boom", 1.0)
        self.sound("roar", 0.5)
        self.d.mark("boss_defeated")
        self.no_spawn = True
        self.levels["boom"] = max(2, self.levels["boom"])
        # the mega chain: one blast at the boss, every Maxixe on screen goes off in a cascade
        self.booms.append([self.real + 0.1, b["x"], b["y"] - 100, 700, 9999, True])

    def after_skip(self):
        self.fx = type(self.fx)(self.rng)
        self.flying.clear()
        self.booms.clear()
        self.cam_x, self.cam_y = self.lx - W / 2, self.ly - 60 - H / 2

    def intensity(self):
        if self.result_t is not None:
            return 0.3
        if self.boss is not None and not self.boss.get("dead"):
            return 1.0
        return min(1.0, 0.3 + len(self.E) / 200 + self.crowd() / 1200)

    # ------------------------------------------------------------- draw
    def render(self, cv: Canvas):
        if self.floor is None:
            self.floor = TiledFloor(1620, 2160, cv.k, self.p["seed"] + 5, alpha=0.24, base=(0.10, 0.10, 0.22))
        sx, sy = self.fx.shake.offset()
        ox, oy, ix, iy = self.floor.offset(self.cam_x - sx, self.cam_y - sy)
        cv.begin(self.floor.big, ox=ox, oy=oy)
        ctx = cv.ctx
        k = cv.k
        ctx.save()
        ctx.translate(-ix / k, -iy / k)
        self.draw_world(cv)
        ctx.restore()
        self.draw_hud(cv)
        self.fx.flash.draw(cv)

    def draw_world(self, cv):
        ctx = cv.ctx
        t = self.clock
        x0, y0 = self.cam_x - 200, self.cam_y - 200
        x1, y1 = self.cam_x + W + 200, self.cam_y + H + 260
        for p in self.portals:
            age = self.real - p["t0"]
            if age > p["life"] + 0.4:
                continue
            a = min(1.0, age / 0.3) * min(1.0, max(0.0, p["life"] + 0.4 - age) / 0.4)
            if p["made"] >= p["cap"]:
                a *= max(0.0, 1 - (self.real - p.get("last", self.real)) / 0.5)
            if a <= 0:
                continue
            self.draw_portal(cv, p, a)
        for hz in self.hazards:
            if self.real - hz["t0"] > hz["life"]:
                continue
            bx = hz["x"] + 420 * math.sin(hz["ph"])
            self.draw_roller(cv, bx, hz["y"], hz["ph"])
        actors = []
        E = self.E
        if len(E):
            vis = np.nonzero((E[:, EX] > x0) & (E[:, EX] < x1) & (E[:, EY] > y0) & (E[:, EY] < y1))[0]
            for i in vis:
                actors.append((E[i, EY], 0, i))
        M = self.M
        if len(M):
            vis = np.nonzero((M[:, MX] > x0) & (M[:, MX] < x1) & (M[:, MY] > y0) & (M[:, MY] < y1))[0]
            for i in vis:
                key = M[i, MY] + (3000 if M[i, MST] == ATTACH else 0)
                actors.append((key, 1, i))
        actors.append((self.ly, 2, 0))
        if self.boss is not None:
            actors.append((self.boss["y"], 3, 0))
        actors.sort(key=lambda a: a[0])
        for _, kind, i in actors:
            if kind == 0:
                typ = int(E[i, ETYP])
                h = E_STATS[typ][3]
                fl = max(0.0, 1 - (self.clock - E[i, EHIT]) / 0.1)
                cv.sprite(sp.MAXIXE, sp.X_WALK, E[i, EX], E[i, EY], h, anchor="bottom", flash=fl * 0.7, t=t,
                          phase=E[i, EPH], flip=self.lx < E[i, EX])
            elif kind == 1:
                st = M[i, MST]
                if st == FLY:
                    cv.sprite(sp.MINI, sp.M_FALL, M[i, MX], M[i, MY], 56, angle=self.real * 9 + M[i, MPH] * 6)
                else:
                    moving = abs(M[i, MVX]) + abs(M[i, MVY]) > 60
                    pose = sp.M_BACK if M[i, MVY] < -20 else sp.M_FRONT
                    hop = abs(math.sin(t * 11 + M[i, MPH] * 6)) * 5 if moving else 0
                    cv.sprite(sp.MINI, pose, M[i, MX], M[i, MY] - hop, 54, anchor="bottom", t=t, phase=M[i, MPH],
                              angle=0.15 * math.sin(t * 10 + M[i, MPH] * 6) if st == ATTACH else 0.0,
                              flip=M[i, MVX] < 0)
            elif kind == 2:
                self.draw_leader(cv)
            else:
                self.draw_boss(cv)
        for x, y, vx, vy, age, who in self.flying:
            a = 1 - age / 0.55
            if who == "mini":
                cv.sprite(sp.MINI, sp.M_FALL, x, y, 54, alpha=a, angle=age * 9)
            else:
                cv.sprite(sp.MAXIXE, sp.X_KO, x, y, 86 if who == "maxixe" else 150, alpha=a, angle=age * 8)
        self.fx.draw_world(cv)
        self.fx.draw_floaters(cv)
        # crowd counter above the leader
        n = self.crowd()
        sc = 1 + 0.35 * math.exp(-(self.real - self.count_bounce) * 9)
        cv.panel(self.lx - 85, self.ly - 300, 170, 80, 34, (0.16, 0.55, 0.25), 0.92, depth=5, rim_w=4)
        cv.text(fmt_int(n), self.lx, self.ly - 260, 56, scale=sc)

    def draw_portal(self, cv, p, a):
        ctx = cv.ctx
        x, y, r = p["x"], p["y"], p["r"]
        col = GOOD if p.get("add") else (TEAL if p["mult"] == 2 else GOLD)
        pulse = 1 + 0.04 * math.sin(self.real * 6)
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(1, 0.55)
        g = cairo.RadialGradient(0, 0, r * 0.2, 0, 0, r)
        g.add_color_stop_rgba(0, *col, 0.05 * a)
        g.add_color_stop_rgba(0.8, *col, 0.30 * a)
        g.add_color_stop_rgba(1, *col, 0.0)
        ctx.arc(0, 0, r * pulse, 0, TAU)
        ctx.set_source(g)
        ctx.fill()
        ctx.arc(0, 0, r * pulse, 0, TAU)
        ctx.set_source_rgba(*lift(col, 0.3), 0.95 * a)
        ctx.set_line_width(12)
        ctx.stroke()
        for i in range(12):                                     # spinning chevrons
            ang = i * TAU / 12 + self.real * 2
            ctx.arc(math.cos(ang) * r * 0.82, math.sin(ang) * r * 0.82, 8, 0, TAU)
            ctx.set_source_rgba(1, 1, 1, 0.8 * a)
            ctx.fill()
        ctx.restore()
        cv.text(f"+{p['add']}" if p.get("add") else f"x{p['mult']}", x, y - r * 0.65 - 30, 90, fill=col, alpha=a)
        if p["made"] and not p.get("add"):
            cv.text(f"+{p['made']}", x, y + r * 0.55 + 30, 52, fill=GOOD, alpha=a)

    def draw_roller(self, cv, x, y, ph):
        ctx = cv.ctx
        ctx.save()
        ctx.translate(x, y)
        rounded(ctx, -190, -34, 380, 68, 34)
        ctx.set_source_rgba(0.55, 0.32, 0.18, 1)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 1)
        ctx.set_line_width(5)
        ctx.stroke()
        for i in range(13):
            sx = -180 + i * 30
            o = math.sin(ph * 8 + i) * 14
            for sgn in (-1, 1):
                ctx.move_to(sx - 12, sgn * 30)
                ctx.line_to(sx, sgn * (78 + o))
                ctx.line_to(sx + 12, sgn * 30)
        ctx.set_source_rgba(0.9, 0.9, 0.95, 1)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, 1)
        ctx.set_line_width(3)
        ctx.stroke()
        ctx.restore()

    def draw_leader(self, cv):
        x, y = self.lx, self.ly
        t = self.clock
        moving = math.hypot(self.lvx, self.lvy) > 30
        ctx = cv.ctx
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(1, 0.38)
        ctx.arc(0, 0, 72, 0, TAU)
        ctx.set_source_rgba(1, 0.9, 0.3, 0.16)
        ctx.fill_preserve()
        ctx.set_source_rgba(1, 0.92, 0.35, 0.75)
        ctx.set_line_width(6)
        ctx.stroke()
        ctx.restore()
        pose = sp.H_POINT if moving else sp.H_PEACE
        if self.levels["tornado"]:
            pose = sp.H_VICTORY
        cv.sprite(sp.HERO, pose, x, y - (abs(math.sin(t * 11)) * 8 if moving else 0), 180, anchor="bottom",
                  flip=self.face < 0)

    def draw_boss(self, cv):
        b = self.boss
        x, y = b["x"], b["y"]
        if b.get("dead"):
            cv.sprite(sp.BOSS, sp.B_DEFEATED, x, y, 280, anchor="bottom")
            return
        st = self.real - b.get("shake_t", -9)
        pose = sp.B_ROAR if st < 0.6 or b["shake"] < 0.5 else sp.B_IDLE
        if b["hp"] < b["max"] * 0.3 and st > 0.6:
            pose = sp.B_HURT
        wob = math.sin(self.real * 40) * 14 if st < 0.5 else 0
        cv.shadow(x, y, 200, alpha=0.45)
        cv.sprite(sp.BOSS, pose, x + wob, y, 520, anchor="bottom", angle=0.08 * math.sin(self.real * 30) if st < 0.5
                  else 0.0)

    def draw_hud(self, cv):
        t = self.real
        ctx = cv.ctx
        need = self.need()
        cv.bar(150, 52, 880, 40, self.xp / need, (0.2, 0.75, 1.0), back=(0.06, 0.08, 0.2))
        hud.level_badge(cv, 92, 72, self.level, 1.0 + 0.25 * math.exp(-(t - self.level_t) * 6))
        cv.text(fmt_time(self.clock), W / 2, 158, 66)
        hud.stat_chip(cv, 40, 128, hud.kills_icon, fmt_int(self.kills), w=230)
        hud.stat_chip(cv, W - 270, 128, (sp.MINI, sp.M_CHEER), fmt_int(self.crowd()), w=230,
                      text_scale=1 + 0.3 * math.exp(-(t - self.count_bounce) * 9))
        x = 44
        for key in ("boom", "recruit", "speed", "hug", "power", "tornado"):
            lv = self.levels[key]
            if not lv:
                continue
            cv.panel(x, 224, 82, 82, 20, (0.12, 0.07, 0.22), 0.9, gloss=False, depth=3, rim_w=3)
            hud.icon(cv, UPGRADES[key]["icon"], x + 41, 262, 70)
            if key != "tornado":
                cv.text(str(lv), x + 70, 296, 26, fill=GOLD)
            x += 92
        b = self.boss
        if b is not None and not b.get("dead"):
            hud.boss_bar(cv, "JILÓ REI GIGANTE", b["hp"] / b["max"], b["ghost"] / b["max"], y=360,
                         alpha=min(1.0, b["t"] / 0.5))
            att = int((self.M[:, MST] == ATTACH).sum()) if len(self.M) else 0
            if att:
                cv.text(f"{att} na cabeça do chefão!", W / 2, 455, 42, fill=GOOD)
        if self.boss_warn_t is not None:
            hud.warning(cv, t - self.boss_warn_t, "CHEFÃO!", "Jiló Rei Gigante", dur=2.5)
        if self.banner:
            text, t0, col = self.banner
            hud.popup_banner(cv, text, t - t0, y=H * 0.27, color=col, size=74)
        if self.menu is None and self.result_t is None:
            self.finger.draw(cv)
        m = self.menu
        if m is not None:
            since = t - m["t0"]
            blur_region(cv, 10, 0.5)
            hud.upgrade_cards(cv, m["cards"], since, m["chosen"], t - m["tc"] if m["chosen"] is not None else 0,
                              title="SUBIU DE NÍVEL!", subtitle=f"Nível {self.level} · a galera muda", y0=660)
            self.finger.draw(cv)
        if self.result_t is not None:
            self.draw_result(cv, t - self.result_t)

    def draw_result(self, cv, since):
        blur_region(cv, 12, 0.45)
        rows = [((sp.MINI, sp.M_CHEER), "Galera máxima", fmt_int(self.max_crowd), GOOD),
                (hud.kills_icon, "Maxixes esmagados", fmt_int(self.kills)),
                ((sp.PROP, sp.P_IMPACT), "Maior reação em cadeia", f"x{self.chain_best}", ORANGE),
                ((sp.BOSS, sp.B_DEFEATED), "Jiló Rei Gigante", "DERROTADO", GOLD),
                (hud.clock_icon, "Tempo", fmt_time(self.clock))]

        def footer(yb):
            u = since - 1.8
            if u > 0:
                a = min(1.0, u / 0.3)
                cv.panel(W / 2 - 430, yb + 40, 860, 180, 36, (0.30, 0.12, 0.45), a, depth=8)
                cv.text("REPLAY SALVO!", W / 2, yb + 95, 50, fill=GOLD, alpha=a)
                cv.text("Os 15 s mais caóticos, prontos para o TikTok", W / 2, yb + 160, 34, alpha=a, max_w=800)
            u2 = since - 2.6
            if u2 > 0:
                a = min(1.0, u2 / 0.3)
                hud.button(cv, W / 2 - 220, yb + 340, 400, 130, "COMPARTILHAR", (0.95, 0.35, 0.55), a, size=44)
                hud.button(cv, W / 2 + 220, yb + 340, 400, 130, "DE NOVO!", GOOD, a)

        hud.result_panel(cv, since, "CAOS TOTAL!", rows, GOLD, y=420, footer=footer)

    def summary(self):
        return {"max_crowd": self.max_crowd, "kills": self.kills, "chain_best": self.chain_best,
                "levels": dict(self.levels), "clock": round(self.clock, 1)}


def script(d, g: Game):
    d.mark("start")
    g.offer_plan = [(["speed", "boom", "recruit"], 1)]           # Nv2: Mini Quiabo Explosivo
    g.horde(8, 700)
    d.play(1.0)
    g.add_portal(0, -480, 1, add=12, life=7)                     # first portal, right ahead: +12
    d.play(4.4)
    g.add_portal(-240, -560, 2, cap=80, life=7)                  # x2: every mini that crosses
    d.play(4.6)
    g.add_portal(240, -600, 3, cap=200, life=8)                  # x3
    g.auto_level = True                         # one menu per scene keeps the video readable (see report)
    d.play(3.4)
    g.wall(4, 10, 1050)
    d.play(5.4)
    # ---- time cut: the same rules keep running unseen (portals every few seconds)
    g.silent = True
    t0 = g.real
    nxt = 0.0
    while g.real - t0 < 90:
        if g.real - t0 >= nxt:
            ang = g.rng.uniform(0, TAU)
            g.add_portal(math.cos(ang) * 600, math.sin(ang) * 700, 2, cap=38, life=8)
            nxt += 9.0
        g.tick(1 / 60)
    g.silent = False
    g.portals = []
    g.after_skip()
    d.cuts.append({"video_t": round(d.vt, 2), "skipped": 90, "label": "+1:30"})
    d.sound("whoosh", 0.9)
    d.cut_card = {"t0": d.vt, "label": "+1:30", "dur": 0.9}
    d.mark("late_game")
    g.auto_level = False
    g.xp = max(g.xp, g.need() * 0.9)
    g.offer_plan = [(["hug", "tornado", "power"], 1)]
    d.play(3.6)
    g.auto_level = True                         # final scene: level-ups resolve without menus (see report)
    g.wall(6, 12, 1000)
    g.horde(50, 950)
    d.play(3.6)
    g.add_hazard(-650, life=4.2)
    d.play(3.2)
    g.add_portal(0, -600, 2, cap=500, life=7)
    d.play(3.6)
    g.auto_level = True
    g.start_boss()
    d.play_until(lambda: g.boss is not None and g.boss.get("dead"), 22)
    d.play(2.8)
    g.result_t = g.real
    g.paused = True
    g.finger.visible = False
    g.sound("win", 0.9)
    d.mark("result")
    d.play(5.6)


def probe(g: Game) -> str:
    b = g.boss
    return (f"clock {fmt_time(g.clock)} lv {g.level} crowd {g.crowd()} enemies {len(g.E)} kills {g.kills} "
            f"chain {g.chain_best} {''.join(f'{k[0]}{v}' for k, v in g.levels.items() if v)}"
            + (f" boss {b['hp']:.0f}" if b else ""))
