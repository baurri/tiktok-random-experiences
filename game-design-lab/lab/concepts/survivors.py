"""CONCEITO A — Quiabo Survivors (referências: Vampire Survivors, Survivor.io, Brotato).

One finger = floating joystick. The Quiabo Mocassim moves; every attack is automatic.
Maxixes come in growing hordes, drop XP slices; each level offers 3 upgrades.
The run ends with the Jiló Rei and a result screen.

Experimental names (prototype only, not canon): Blaster de Brinquedo (the toy blaster
the hero already carries in the sprite pack), Órbita de Fatias, Onda Anos 90,
Mocassim Veloz, Boné da Sorte, Coração de Quiabo, Ímã de Moedas, Blaster Turbo
(evolution), Maxixe Furioso (fast) and Maxixão (big) enemy variants.
"""
from __future__ import annotations

import math

import numpy as np

from engine import sprites as sp

from .. import hud
from ..director import Game as BaseGame, approach, clamp, fmt_int, fmt_time
from ..gfx import (BAD, GOLD, GOOD, H, INK, OKRA, ORANGE, PINK, PURPLE, TAU, TEAL, W, WHITE, YELLOW, Canvas,
                   TiledFloor, blur_region, spring)

PARAMS = {
    "seed": 11,
    "world": [2800, 4000],
    "player_speed": 330.0,
    "player_hp": 100.0,
    "spawn_base": 1.5,          # enemies per second at 0:00
    "spawn_growth": 0.085,      # + per second of game time
    "spawn_max": 30.0,
    "max_alive": 340,
    "hp_growth": 66.0,          # enemy hp x2 every N seconds
    "xp_base": 3,               # xp for level 2; then + xp_step*(L-1) + xp_quad*(L-1)^2
    "xp_step": 4,
    "xp_quad": 0.35,
    "opening_pack": 7,          # maxixes already walking in at 0:00 (action from the first second)
    "boss_hp": 2050.0,
    "boss_at_video": 37.0,      # (script) the warning appears ~here
}
AUDIO = {"bpm": 132.0, "music_level": 0.85}

# enemy columns
EX, EY, EKX, EKY, EHP, EMAX, ESPD, ER, ETYP, EHIT, EPH, EORB, EPUL, EID, EMINI = range(15)
NE = 15
# projectile columns
PX, PY, PVX, PVY, PDMG, PPIERCE, PLIFE, PSIZE, PKIND, PLAST, PSPIN = range(11)
NP = 11
# ground items
GX, GY, GVAL, GKIND, GMAG, GVX, GVY, GAGE = range(8)
NG = 8

MAXIXE, FAST, BIG = 0, 1, 2
E_STATS = {  # hp, speed, radius, height, contact damage, xp
    MAXIXE: (10, 112, 40, 100, 6, 1),
    FAST: (7, 185, 34, 88, 4, 1),
    BIG: (70, 82, 64, 170, 12, 5),
}


def _orbit_icon(cv, x, y, size, a):
    cv.ring(x, y, size * 0.36, (1, 1, 1), 0.5 * a, 5)
    for i in range(3):
        ang = i * TAU / 3 - 0.5
        cv.sprite(sp.SLICE, sp.S_CONFIDENT, x + math.cos(ang) * size * 0.36, y + math.sin(ang) * size * 0.36,
                  size * 0.36, alpha=a, rgb=YELLOW)
    cv.sprite(sp.HERO, sp.H_PEACE, x, y, size * 0.5, alpha=a)


def _pulse_icon(cv, x, y, size, a):
    cv.ring(x, y, size * 0.42, TEAL, a, 9)
    cv.sprite(sp.PROP, sp.P_IMPACT, x, y, size * 0.7, alpha=a)


def _turbo_icon(cv, x, y, size, a):
    for i in range(8):
        ang = i * TAU / 8
        cv.sprite(sp.SLICE, sp.S_ANGRY, x + math.cos(ang) * size * 0.38, y + math.sin(ang) * size * 0.38,
                  size * 0.24, alpha=a, rgb=ORANGE)
    cv.sprite(sp.HERO, sp.H_SHOOT, x, y, size * 0.62, alpha=a)


UPGRADES = {
    "blaster": {"title": "Blaster de Brinquedo", "max": 5, "icon": (sp.HERO, sp.H_SHOOT),
                "desc": ["Atira fatias no Maxixe mais perto", "+1 fatia por disparo", "Dispara 30% mais rápido",
                         "Fatias atravessam 2 inimigos", "+1 fatia por disparo"]},
    "orbit": {"title": "Órbita de Fatias", "max": 5, "icon": _orbit_icon,
              "desc": ["2 fatias giram em volta de você", "+1 fatia em órbita", "+1 fatia, giro mais rápido",
                       "+1 fatia, mais dano", "+1 fatia, raio maior"]},
    "pulse": {"title": "Onda Anos 90", "max": 5, "icon": _pulse_icon,
              "desc": ["Onda de choque empurra a horda", "Onda maior", "Onda mais frequente", "Mais dano",
                       "Onda gigante"]},
    "minis": {"title": "Mini Quiabos", "max": 3, "icon": (sp.MINI, sp.M_CHEER),
              "desc": ["Um Mini Quiabo luta ao seu lado", "+1 Mini Quiabo", "+1 Mini Quiabo"]},
    "speed": {"title": "Mocassim Veloz", "max": 3, "icon": (sp.HERO, sp.H_RUN),
              "desc": ["+12% de velocidade", "+12% de velocidade", "+12% de velocidade"]},
    "luck": {"title": "Boné da Sorte", "max": 3, "icon": (sp.PROP, sp.P_CROWN),
             "desc": ["+8% de chance de crítico", "+8% de crítico", "+8% de crítico"]},
    "heart": {"title": "Coração de Quiabo", "max": 3, "icon": (sp.PROP, sp.P_HEART),
              "desc": ["+25 de vida e cura total", "+25 de vida, regenera", "+25 de vida, regenera mais"]},
    "magnet": {"title": "Ímã de Moedas", "max": 3, "icon": (sp.PROP, sp.P_COIN),
               "desc": ["Pega itens de mais longe", "Alcance maior", "Alcance enorme"]},
    "turbo": {"title": "BLASTER TURBO", "max": 1, "icon": _turbo_icon,
              "desc": ["Blaster Nv5 + Mocassim Veloz:"], "desc2": "rajada de fatias em 8 direções!"},
}
HIDDEN_PRIORITY = ["blaster", "speed", "orbit", "blaster", "pulse", "blaster", "heart", "orbit", "minis", "pulse",
                   "orbit", "magnet", "pulse", "minis", "luck", "orbit", "heart", "pulse", "minis", "luck",
                   "heart", "magnet", "luck", "speed", "speed", "magnet"]


class Game(BaseGame):
    def __init__(self, params):
        super().__init__(params)
        p = self.p
        self.ww, self.wh = p["world"]
        self.floor = None
        self.px, self.py = self.ww / 2, self.wh / 2
        self.pvx = self.pvy = 0.0
        self.face = 1
        self.hp = self.max_hp = p["player_hp"]
        self.inv = 0.0
        self.hurt_t = -9.0
        self.cam_x, self.cam_y = self.px - W / 2, self.py - H / 2
        self.E = np.zeros((0, NE))
        self.P = np.zeros((0, NP))
        self.G = np.zeros((0, NG))
        self.dying: list[list] = []
        self.next_id = 0
        self.spawn_acc = 0.0
        self.levels = {k: 0 for k in UPGRADES}
        self.levels["blaster"] = 1
        self.level = 1
        self.xp = 0.0
        self.kills = 0
        self.coins = 0
        self.fire_cd = 0.4
        self.turbo_cd = 0.0
        self.turbo_rot = 0.0
        self.orbit_ang = 0.0
        self.pulse_cd = 1.0
        self.pulse_id = 0
        self.pulse_wave = None            # (t0, rmax)
        self.minis: list[dict] = []
        self.joy = np.array([0.0, -1.0])
        self.wander = float(self.rng.uniform(0, TAU))
        self.finger = hud.Finger()
        self.anchor = (W / 2, H - 300)
        self.menu = None
        self.offer_plan: list[tuple[list[str], int]] = []
        self.hold_evolution = True
        self.bounce = {}
        self.boss = None
        self.boss_warn_t = None
        self.boss_dead_t = None
        self.chain = None
        self.result_t = None
        self.milestones = [100, 250, 500, 1000, 1500]
        self.banner = None
        self.xp_flash = -9.0
        self.level_t = -9.0
        self.slowmo = 0.0
        self.no_spawn = False
        self.stats = {"damage": 0.0}
        self.hidden_i = 0
        self.home = (self.px, self.py)
        self.menu_block = 0.0
        self.auto_level = False
        for i in range(self.p["opening_pack"]):
            a = -math.pi / 2 + (i - 3) * 0.33
            self.spawn(MAXIXE, self.px + math.cos(a) * 560, self.py - 80 + math.sin(a) * 700)

    # ---------------------------------------------------------------- helpers
    def need(self):
        L = self.level - 1
        return int(self.p["xp_base"] + self.p["xp_step"] * L + self.p["xp_quad"] * L * L)

    def crit_chance(self):
        return 0.06 + 0.08 * self.levels["luck"]

    def speed(self):
        return self.p["player_speed"] * (1 + 0.12 * self.levels["speed"])

    def magnet_r(self):
        return 230 * (1 + 0.6 * self.levels["magnet"])

    def spawn(self, typ, x, y, puff=False):
        hp0, spd, r, h, dmg, xp = E_STATS[typ]
        hp = hp0 * 2 ** (self.clock / self.p["hp_growth"])
        row = np.zeros(NE)
        row[[EX, EY, EHP, EMAX, ESPD, ER, ETYP, EHIT, EPH, EORB, EPUL, EID, EMINI]] = \
            [x, y, hp, hp, spd * self.rng.uniform(0.9, 1.1), r, typ, -9, self.rng.random(), -9, -1, self.next_id, -9]
        self.next_id += 1
        self.E = np.vstack([self.E, row[None]])
        if puff and not self.silent:
            self.fx.stamps.puff(x, y, 110)

    def horde_wall(self, rows, cols):
        """A wall of Maxixes marching in from the top of the screen."""
        for r in range(rows):
            for c in range(cols):
                x = self.px + (c - (cols - 1) / 2) * 92 + self.rng.normal(0, 10)
                y = self.py - 1050 - r * 95
                typ = BIG if (r == rows - 1 and c % 3 == 1) else MAXIXE
                self.spawn(typ, x, y)

    def spawn_ring(self, n, radius, typ=MAXIXE):
        for i in range(n):
            a = i * TAU / n
            x = self.px + math.cos(a) * radius
            y = self.py + math.sin(a) * radius * 1.25
            self.spawn(typ, x, y, puff=True)

    def offer(self):
        if self.offer_plan:
            keys, pick = self.offer_plan.pop(0)
            return keys, pick
        elig = [k for k, u in UPGRADES.items() if self.levels[k] < u["max"] and k != "turbo"]
        if self.can_evolve() and not self.hold_evolution:
            elig.append("turbo")
        if self.silent:                       # unseen: the AI follows its build plan, in order
            want = None
            while self.hidden_i < len(HIDDEN_PRIORITY):
                k = HIDDEN_PRIORITY[self.hidden_i]
                self.hidden_i += 1
                if k in elig:
                    want = k
                    break
            if "turbo" in elig:
                want = "turbo"
            return [want or elig[0]], 0
        keys = list(self.rng.choice(elig, size=min(3, len(elig)), replace=False))
        pick = min(range(len(keys)), key=lambda i: HIDDEN_PRIORITY.index(keys[i])
                   if keys[i] in HIDDEN_PRIORITY else 99)
        return keys, pick

    def can_evolve(self):
        return self.levels["blaster"] >= 5 and self.levels["speed"] >= 1 and self.levels["turbo"] == 0

    def card(self, key):
        u = UPGRADES[key]
        lv = self.levels[key]
        c = {"title": u["title"], "desc": u["desc"][min(lv, len(u["desc"]) - 1)], "icon": u["icon"]}
        if key == "turbo":
            c.update(rarity="evolução", tag="EVOLUÇÃO", desc2=u["desc2"])
        elif lv == 0:
            c.update(rarity="raro" if key in ("orbit", "pulse", "minis") else "comum", tag="NOVO")
        else:
            c.update(rarity="épico" if lv >= 3 else "raro" if key in ("orbit", "pulse", "minis", "blaster")
                     else "comum", stars=(lv + 1, u["max"]))
        return c

    def apply(self, key):
        self.levels[key] += 1
        if key == "heart":
            self.max_hp += 25
            self.hp = self.max_hp
        if key == "minis":
            self.minis.append({"x": self.px, "y": self.py + 60, "state": "follow", "tgt": -1, "cd": 0.3,
                               "slot": len(self.minis)})
        if key == "turbo":
            self.turbo_cd = 0.1
            if not self.silent:
                self.fx.flash.hit(0.8, GOLD)
                self.fx.rings.add(self.px, self.py, 40, 700, GOLD, 0.6, 22)
                self.fx.shake.add(0.5)
                self.banner = ("BLASTER TURBO!", self.real, GOLD)
                self.sound("unlock", 0.9)
                self.d.mark("evolution")

    def level_up(self):
        self.xp -= self.need()
        self.level += 1
        self.level_t = self.real
        if not self.offer_plan and all(self.levels[k] >= u["max"] for k, u in UPGRADES.items() if k != "turbo"):
            self.coins += 25                  # build complete: level-ups pay out without a menu
            self.hp = min(self.max_hp, self.hp + 20)
            if not self.silent:
                self.fx.float.add(self.px, self.py - 230, "+25 MOEDAS", GOLD, 48, life=1.0)
                self.fx.rings.add(self.px, self.py, 30, 300, GOLD, 0.45, 12)
                self.sound("coin", 0.6)
            return
        keys, pick = self.offer()
        if self.silent or self.auto_level:
            self.apply(keys[pick])
            if not self.silent:                # final scene: quick level-ups, no menu (see report)
                self.fx.float.add(self.px, self.py - 240, f"NÍVEL {self.level}!", (0.4, 0.85, 1.0), 50, life=1.0)
                self.fx.rings.add(self.px, self.py - 60, 30, 320, (0.4, 0.85, 1.0), 0.45, 12)
                self.sound("levelup", 0.45)
            return
        self.menu = {"keys": keys, "pick": pick, "t0": self.real, "chosen": None, "tc": 0.0,
                     "cards": [self.card(k) for k in keys]}
        self.paused = True
        self.sound("levelup", 0.9)
        self.d.log.muffle.append((self.d.vt, self.d.vt + 1.9))
        self.fx.rings.add(self.px, self.py, 30, 360, GOLD, 0.5, 16)

    # ------------------------------------------------------------------- AI
    def think(self, dt):
        """Simulated thumb: flee nearby threats, drift toward XP, circle the horde."""
        E = self.E
        desire = np.zeros(2)
        if len(E):
            dx, dy = self.px - E[:, EX], self.py - E[:, EY]
            d = np.hypot(dx, dy) + 1e-3
            w = np.clip(1 - d / 430, 0, 1) ** 2 * (1 + (E[:, ETYP] == BIG) * 1.5)
            desire += np.array([(dx / d * w).sum(), (dy / d * w).sum()]) * 1.6
        if self.boss is not None and not self.boss.get("dead"):
            b = self.boss
            dx, dy = self.px - b["x"], self.py - b["y"]
            d = math.hypot(dx, dy) + 1e-3
            if b["state"] in ("tele", "charge"):           # sidestep the charge line
                lx, ly = b["dir"]
                side = (dx * -ly + dy * lx)
                desire += np.array([-ly, lx]) * (1 if side >= 0 else -1) * 3.2
            elif b["state"] != "enter":                      # kite: keep ~420 px from the boss
                desire += np.array([dx, dy]) / d * clamp((420 - d) / 220, -1.0, 2.0)
        if len(self.G):
            gd = np.hypot(self.G[:, GX] - self.px, self.G[:, GY] - self.py)
            j = int(np.argmin(gd))
            if gd[j] < 650:
                v = np.array([self.G[j, GX] - self.px, self.G[j, GY] - self.py]) / (gd[j] + 1e-3)
                calm = 1.0 / (1.0 + np.linalg.norm(desire))
                desire += v * 1.1 * calm
        self.wander += dt * 0.55
        desire += np.array([math.cos(self.wander), math.sin(self.wander)]) * 0.35
        hx, hy = self.home
        dh = math.hypot(hx - self.px, hy - self.py)
        if dh > 380:                                         # stay around "home": kite in circles
            desire += np.array([hx - self.px, hy - self.py]) / dh * min(1.6, (dh - 380) / 300)
        self.home = (hx + (self.px - hx) * 0.08 * dt, hy + (self.py - hy) * 0.08 * dt)
        n = np.linalg.norm(desire)
        target = desire / n if n > 1e-6 else self.joy
        # a thumb turns smoothly: limit the turn rate of the stick
        a0 = math.atan2(self.joy[1], self.joy[0])
        a1 = math.atan2(target[1], target[0])
        da = (a1 - a0 + math.pi) % TAU - math.pi
        a = a0 + clamp(da, -7.0 * dt, 7.0 * dt)
        mag = clamp(n * 1.4, 0.55, 1.0)
        self.joy = np.array([math.cos(a), math.sin(a)]) * mag

    # --------------------------------------------------------------- update
    def update(self, dt):
        if self.result_t is not None:
            return
        self.think(dt)
        spd = self.speed()
        self.pvx, self.pvy = self.joy * spd
        self.px += self.pvx * dt
        self.py += self.pvy * dt
        if abs(self.pvx) > 20:
            self.face = 1 if self.pvx > 0 else -1
        self.inv = max(0.0, self.inv - dt)
        if self.levels["heart"] >= 2:
            self.hp = min(self.max_hp, self.hp + dt * 0.6 * (self.levels["heart"] - 1))
        self.spawning(dt)
        self.move_enemies(dt)
        self.weapons(dt)
        self.move_projectiles(dt)
        self.contact(dt)
        self.reap()
        self.items(dt)
        self.boss_update(dt)
        self.chain_update(dt)
        for dd in self.dying:
            dd[4] += dt
            dd[0] += dd[2] * dt
            dd[1] += dd[3] * dt
            dd[3] += 1400 * dt
        self.dying = [dd for dd in self.dying if dd[4] < 0.45][-80:]
        tx, ty = self.cam_target()
        self.cam_x = approach(self.cam_x, tx, 5.0, dt)
        self.cam_y = approach(self.cam_y, ty, 5.0, dt)
        if self.xp >= self.need() and self.menu is None and self.real >= self.menu_block:
            self.level_up()

    def spawning(self, dt):
        if self.no_spawn:
            return
        t = self.clock
        rate = min(self.p["spawn_max"], self.p["spawn_base"] + self.p["spawn_growth"] * t)
        if self.boss is not None:
            rate *= 0.45
        self.spawn_acc += rate * dt
        while self.spawn_acc >= 1:
            self.spawn_acc -= 1
            if len(self.E) >= self.p["max_alive"]:
                continue
            r = self.rng.random()
            typ = MAXIXE
            if t > 40 and r < 0.22:
                typ = FAST
            elif t > 85 and r < 0.31:
                typ = BIG
            a = self.rng.uniform(0, TAU)
            self.spawn(typ, self.px + math.cos(a) * 640, self.py - 80 + math.sin(a) * 1060)

    def move_enemies(self, dt):
        E = self.E
        if not len(E):
            return
        dx, dy = self.px - E[:, EX], self.py - E[:, EY]
        d = np.hypot(dx, dy) + 1e-3
        vx = dx / d * E[:, ESPD] + E[:, EKX]
        vy = dy / d * E[:, ESPD] + E[:, EKY]
        n = len(E)
        if n > 1:                                            # soft separation: a horde, not a blob
            sx = E[:, EX][:, None] - E[:, EX][None, :]
            sy = E[:, EY][:, None] - E[:, EY][None, :]
            dd = sx * sx + sy * sy
            rr = (E[:, ER][:, None] + E[:, ER][None, :]) * 0.85
            m = (dd < rr * rr) & (dd > 1e-6)
            if m.any():
                dist = np.sqrt(np.where(m, dd, 1.0))
                push = np.where(m, (rr - dist) / dist, 0.0)
                vx += (sx * push).sum(1) * 7.0
                vy += (sy * push).sum(1) * 7.0
        E[:, EX] += vx * dt
        E[:, EY] += vy * dt
        far = np.nonzero(np.hypot(self.px - E[:, EX], self.py - E[:, EY]) > 1500)[0]
        for i in far:
            a = self.rng.uniform(0, TAU)
            if abs(self.pvx) + abs(self.pvy) > 10:
                a = math.atan2(self.pvy, self.pvx) + self.rng.uniform(-1.0, 1.0)
            E[i, EX] = self.px + math.cos(a) * 660
            E[i, EY] = self.py - 80 + math.sin(a) * 1080
        decay = math.exp(-dt * 7)
        E[:, EKX] *= decay
        E[:, EKY] *= decay

    def hit_enemies(self, idx, dmg, kx=None, ky=None, knock=0.0, source="blaster"):
        """Damage enemies `idx` (array). Returns killed mask over idx."""
        if len(idx) == 0:
            return
        E = self.E
        crit = self.rng.random(len(idx)) < self.crit_chance()
        dm = np.where(crit, dmg * 2.2, dmg) * self.rng.uniform(0.9, 1.1, len(idx))
        E[idx, EHP] -= dm
        E[idx, EHIT] = self.clock
        self.stats["damage"] += float(dm.sum())
        if knock and kx is not None:
            nrm = np.hypot(kx, ky) + 1e-3
            E[idx, EKX] += kx / nrm * knock * (E[idx, ETYP] != BIG)
            E[idx, EKY] += ky / nrm * knock * (E[idx, ETYP] != BIG)
        if self.silent:
            return
        busy = len(self.E) > 90
        for j, i in enumerate(idx):
            if (crit[j] and (not busy or self.rng.random() < 0.5)) or not busy or self.rng.random() < 0.15:
                self.fx.float.add(E[i, EX] + self.rng.uniform(-14, 14), E[i, EY] - E[i, ER] - 30,
                                  int(round(dm[j])), GOLD if crit[j] else WHITE, 46 if crit[j] else 34,
                                  life=0.6, rise=70)
        self.sound("hit", 0.35, float(E[idx[0], EX] - self.cam_x), semis=float(self.rng.uniform(-2, 2)))

    def weapons(self, dt):
        E = self.E
        lv = self.levels
        # --- blaster / turbo
        if lv["turbo"]:
            self.turbo_cd -= dt
            self.turbo_rot += dt * 1.7
            if self.turbo_cd <= 0:
                self.turbo_cd = 0.42
                for i in range(8):
                    a = self.turbo_rot + i * TAU / 8
                    self.fire(a, 14.0, 3, 1150, 46, 1)
                self.sound("laser", 0.4)
        self.fire_cd -= dt
        b = self.boss
        boss_ok = b is not None and not b.get("dead") and b["state"] != "enter"
        if self.fire_cd <= 0 and (len(E) or boss_ok):
            if len(E):
                dx, dy = E[:, EX] - self.px, E[:, EY] - self.py
                d = np.hypot(dx, dy)
            else:
                dx = dy = d = np.array([1e9])
            j = int(np.argmin(d))
            if boss_ok:
                bdx, bdy = b["x"] - self.px, b["y"] - 170 - self.py
                bd = math.hypot(bdx, bdy)
                if bd < 820 and (bd < d[j] + 260 or self.rng.random() < 0.6):
                    dx, dy, d = np.array([bdx]), np.array([bdy]), np.array([bd])
                    j = 0
            if d[j] < 760 or (boss_ok and d[j] < 820):
                L = lv["blaster"]
                count = 1 + (L >= 2) + (L >= 5) + (1 if lv["turbo"] else 0)
                rate = 1.3 if L >= 3 else 1.0
                self.fire_cd = 0.62 / rate / (1.25 if lv["turbo"] else 1)
                base = math.atan2(dy[j], dx[j])
                for c in range(count):
                    a = base + (c - (count - 1) / 2) * 0.13
                    self.fire(a, 10.0 + 2 * (L >= 4), 2 if L >= 4 else 1, 1080, 36, 0)
                self.sound("shoot", 0.35)
                self.shoot_t = self.clock
            else:
                self.fire_cd = 0.1
        # --- orbit
        no = lv["orbit"]
        if no:
            n = no + 1
            rad = 165 + 12 * no
            self.orbit_ang += dt * (3.0 + 0.4 * (no >= 3))
            if len(E):
                for i in range(n):
                    a = self.orbit_ang + i * TAU / n
                    ox, oy = self.px + math.cos(a) * rad, self.py - 50 + math.sin(a) * rad
                    d = np.hypot(E[:, EX] - ox, E[:, EY] - oy)
                    hit = np.nonzero((d < E[:, ER] + 30) & (self.clock - E[:, EORB] > 0.4))[0]
                    if len(hit):
                        E[hit, EORB] = self.clock
                        self.hit_enemies(hit, 7 + 2.5 * no, E[hit, EX] - self.px, E[hit, EY] - self.py, 260)
                        if not self.silent:
                            self.fx.stamps.impact(ox, oy, 90, 0.16)
        # --- pulse
        npl = lv["pulse"]
        if npl:
            self.pulse_cd -= dt
            if self.pulse_cd <= 0:
                self.pulse_cd = 3.0 - 0.25 * npl
                self.pulse_id += 1
                rmax = 280 + 35 * npl
                self.pulse_wave = (self.clock, rmax, self.px, self.py)
                if not self.silent:
                    self.fx.rings.add(self.px, self.py, 50, rmax, TEAL, 0.35, 26, fill=0.10)
                    self.fx.rings.add(self.px, self.py, 30, rmax * 0.8, PINK, 0.30, 12)
                    self.sound("boom_small", 0.45)
                    self.fx.shake.add(0.12)
            if self.pulse_wave and len(E):
                t0, rmax, cx, cy = self.pulse_wave
                u = (self.clock - t0) / 0.35
                if u <= 1:
                    r = 50 + (rmax - 50) * (1 - (1 - u) ** 3)
                    d = np.hypot(E[:, EX] - self.px, E[:, EY] - self.py)
                    hit = np.nonzero((d < r + E[:, ER]) & (E[:, EPUL] != self.pulse_id))[0]
                    if len(hit):
                        E[hit, EPUL] = self.pulse_id
                        self.hit_enemies(hit, 10 + 4 * npl, E[hit, EX] - self.px, E[hit, EY] - self.py, 420)
                else:
                    self.pulse_wave = None
        # --- mini okras
        for k, m in enumerate(self.minis):
            m["cd"] -= dt
            slot_a = k * TAU / max(1, len(self.minis)) + self.clock * 0.6
            hx, hy = self.px + math.cos(slot_a) * 110, self.py + 30 + math.sin(slot_a) * 70
            if m["state"] == "follow":
                m["x"] = approach(m["x"], hx, 8, dt)
                m["y"] = approach(m["y"], hy, 8, dt)
                if m["cd"] <= 0 and len(E):
                    d = np.hypot(E[:, EX] - m["x"], E[:, EY] - m["y"])
                    j = int(np.argmin(d))
                    if d[j] < 420:
                        m["state"], m["tgt"] = "dash", int(E[j, EID])
            elif m["state"] == "dash":
                ids = np.nonzero(E[:, EID] == m["tgt"])[0] if len(E) else []
                if len(ids) == 0:
                    m["state"] = "follow"
                    continue
                j = ids[0]
                dx, dy = E[j, EX] - m["x"], E[j, EY] - m["y"]
                d = math.hypot(dx, dy) + 1e-3
                step = 720 * dt
                m["x"] += dx / d * min(step, d)
                m["y"] += dy / d * min(step, d)
                if d < E[j, ER] + 26:
                    self.hit_enemies(np.array([j]), 14.0, np.array([dx]), np.array([dy]), 380)
                    if not self.silent:
                        self.fx.stamps.impact(m["x"], m["y"], 100, 0.18)
                    m["state"], m["cd"] = "follow", 0.55
        # --- boss takes damage from everything near it (blaster handled in projectiles)

    def fire(self, a, dmg, pierce, speed, size, kind):
        row = np.zeros(NP)
        row[[PX, PY, PVX, PVY, PDMG, PPIERCE, PLIFE, PSIZE, PKIND, PLAST, PSPIN]] = \
            [self.px + math.cos(a) * 30, self.py - 60 + math.sin(a) * 30, math.cos(a) * speed,
             math.sin(a) * speed, dmg, pierce, 0.9, size, kind, -1, self.rng.uniform(-14, 14)]
        self.P = np.vstack([self.P, row[None]])

    def move_projectiles(self, dt):
        P = self.P
        if not len(P):
            return
        P[:, PX] += P[:, PVX] * dt
        P[:, PY] += P[:, PVY] * dt
        P[:, PLIFE] -= dt
        E = self.E
        if len(E):
            dx = P[:, PX][:, None] - E[:, EX][None, :]
            dy = P[:, PY][:, None] - (E[:, EY] - E[:, ER] * 0.6)[None, :]
            close = dx * dx + dy * dy < (E[:, ER][None, :] + P[:, PSIZE][:, None] * 0.4) ** 2
            close &= P[:, PLAST][:, None] != E[:, EID][None, :]
            hitp = np.nonzero(close.any(1))[0]
            for pi in hitp:
                ej = int(np.argmax(close[pi]))
                self.hit_enemies(np.array([ej]), P[pi, PDMG], np.array([P[pi, PVX]]), np.array([P[pi, PVY]]), 150)
                P[pi, PLAST] = E[ej, EID]
                P[pi, PPIERCE] -= 1
                if P[pi, PPIERCE] <= 0:
                    P[pi, PLIFE] = 0
        b = self.boss
        if b is not None and not b.get("dead") and b["state"] != "enter":
            d = np.hypot(P[:, PX] - b["x"], P[:, PY] - (b["y"] - 170))
            hit = np.nonzero((d < 185) & (P[:, PLIFE] > 0))[0]
            for pi in hit:
                self.hurt_boss(P[pi, PDMG], P[pi, PX], P[pi, PY])
                P[pi, PLIFE] = 0
        self.P = P[P[:, PLIFE] > 0]

    def hurt_boss(self, dmg, x, y):
        b = self.boss
        crit = self.rng.random() < self.crit_chance()
        dm = dmg * (2.2 if crit else 1.0)
        b["hp"] -= dm
        b["hit_t"] = self.clock
        self.stats["damage"] += dm
        if not self.silent and (crit or self.rng.random() < 0.5):
            self.fx.float.add(x + self.rng.uniform(-30, 30), y - 40, int(dm), GOLD if crit else WHITE,
                              56 if crit else 40, life=0.6, rise=90)
            self.sound("hit", 0.3, semis=-3)
        if b["hp"] <= 0 and not b.get("dead"):
            self.kill_boss()

    def contact(self, dt):
        E = self.E
        if self.inv > 0:
            return
        hitter = None
        if len(E):
            d = np.hypot(E[:, EX] - self.px, E[:, EY] - self.py)
            close = np.nonzero(d < E[:, ER] + 34)[0]
            if len(close):
                hitter = close[0]
                dmg = E_STATS[int(E[hitter, ETYP])][4]
                E[close, EKX] += (E[close, EX] - self.px) * 6
                E[close, EKY] += (E[close, EY] - self.py) * 6
        b = self.boss
        if b is not None and not b.get("dead") and b["state"] != "enter":
            if math.hypot(b["x"] - self.px, b["y"] - 60 - self.py) < 118:
                hitter, dmg = "boss", (18 if b["state"] == "charge" else 10)
        if hitter is None:
            return
        self.hp -= dmg
        self.inv = 0.7
        self.hurt_t = self.clock
        if not self.silent:
            self.fx.shake.add(0.3)
            self.fx.flash.hit(0.25, BAD)
            self.fx.float.add(self.px, self.py - 200, f"-{dmg}", BAD, 50, life=0.7)
            self.sound("hurt", 0.6)
        if self.hp <= 0:
            self.hp = 1                       # prototype: the scripted run never ends early
            self.stats["near_death"] = self.stats.get("near_death", 0) + 1

    def reap(self):
        E = self.E
        if not len(E):
            return
        dead = E[:, EHP] <= 0
        if not dead.any():
            return
        for i in np.nonzero(dead)[0]:
            typ = int(E[i, ETYP])
            x, y = E[i, EX], E[i, EY]
            self.kills += 1
            xp = E_STATS[typ][5]
            self.drop(x, y, 1 if typ == BIG else 0, xp)
            r = self.rng.random()
            if r < 0.06:
                self.drop(x + 20, y, 2, 1)
            elif r < 0.068:
                self.drop(x - 20, y, 3, 1)
            if not self.silent:
                big = typ == BIG
                self.fx.kill_burst(x, y - 40, [OKRA, (0.2, 0.5, 0.15), YELLOW], big)
                self.dying.append([x, y, float(E[i, EKX]) * 0.3 + self.rng.uniform(-90, 90),
                                   -420 - self.rng.uniform(0, 200), 0.0, typ, 1 if self.rng.random() < 0.5 else -1])
                self.sound("pop", 0.5 if big else 0.32, x - self.cam_x, semis=float(self.rng.uniform(-3, 3)))
                if big:
                    self.fx.shake.add(0.15)
                if self.milestones and self.kills >= self.milestones[0]:
                    self.banner = (f"{self.milestones.pop(0)} MAXIXES!", self.real, GOLD)
                    self.sound("chest", 0.5)
            elif self.milestones and self.kills >= self.milestones[0]:
                self.milestones.pop(0)
        self.E = E[~dead]

    def drop(self, x, y, kind, val):
        a = self.rng.uniform(0, TAU)
        row = np.array([x, y - 20, val, kind, 0, math.cos(a) * 120, math.sin(a) * 120 - 160, 0.0])
        self.G = np.vstack([self.G, row[None]])

    def items(self, dt):
        G = self.G
        if not len(G):
            return
        G[:, GAGE] += dt
        G[:, GX] += G[:, GVX] * dt
        G[:, GY] += G[:, GVY] * dt
        G[:, GVX] *= math.exp(-dt * 6)
        G[:, GVY] *= math.exp(-dt * 6)
        dx, dy = self.px - G[:, GX], (self.py - 70) - G[:, GY]
        d = np.hypot(dx, dy) + 1e-3
        G[:, GMAG] = np.where(d < self.magnet_r(), 1, G[:, GMAG])
        pull = (G[:, GMAG] > 0) & (G[:, GAGE] > 0.25)
        sp_ = 900 + 600 * G[:, GMAG]
        G[pull, GX] += (dx / d * sp_)[pull] * dt
        G[pull, GY] += (dy / d * sp_)[pull] * dt
        got = pull & (d < 48)
        for i in np.nonzero(got)[0]:
            kind = int(G[i, GKIND])
            if kind in (0, 1):
                self.xp += G[i, GVAL]
                self.xp_flash = self.real
                self.gem_chain = getattr(self, "gem_chain", 0) + 1 if self.clock - getattr(self, "gem_t", -9) < 0.6 \
                    else 0
                self.gem_t = self.clock
                self.sound("gem", 0.32, semis=[0, 2, 4, 7, 9, 12, 14, 16][self.gem_chain % 8])
            elif kind == 2:
                self.coins += int(G[i, GVAL])
                self.sound("coin", 0.4)
            elif kind == 3:
                self.hp = min(self.max_hp, self.hp + 30)
                if not self.silent:
                    self.fx.float.add(self.px, self.py - 210, "+30", GOOD, 50)
                self.sound("select", 0.4)
        self.G = G[~got]
        if len(self.G) > 150:                                # oldest far gems fade (performance, like VS)
            self.G = self.G[-150:]

    # ----------------------------------------------------------------- boss
    def start_boss(self):
        self.boss_warn_t = self.real
        self.sound("alarm", 0.8)
        self.d.mark("boss_warning")
        self.d.log.sections.append((self.d.vt + 0.4, "cyberpunk"))

    def boss_update(self, dt):
        if self.boss_warn_t is not None and self.boss is None and self.real - self.boss_warn_t > 2.3:
            self.boss = {"x": self.px, "y": self.py - 820, "hp": self.p["boss_hp"], "max": self.p["boss_hp"],
                         "ghost": self.p["boss_hp"], "state": "enter", "t": 0.0, "dir": (0.0, 1.0), "hit_t": -9,
                         "cycle": 0}
            self.sound("roar", 0.9)
            self.fx.shake.add(0.5)
        b = self.boss
        if b is None or b.get("dead"):
            if b is not None:
                b["t"] += dt
            return
        b["t"] += dt
        b["ghost"] = max(b["hp"], b["ghost"] - b["max"] * 0.25 * dt)
        st = b["state"]
        dx, dy = self.px - b["x"], self.py - b["y"]
        d = math.hypot(dx, dy) + 1e-3
        if st == "enter":
            b["y"] += 260 * dt
            if b["t"] > 1.6:
                b["state"], b["t"] = "chase", 0.0
        elif st == "chase":
            b["x"] += dx / d * 95 * dt
            b["y"] += dy / d * 95 * dt
            if b["t"] > 2.6:
                b["cycle"] += 1
                if b["cycle"] % 3 == 2:
                    b["state"], b["t"] = "summon", 0.0
                    self.sound("roar", 0.7)
                else:
                    b["state"], b["t"] = "tele", 0.0
                    b["dir"] = (dx / d, dy / d)
                    self.sound("roar", 0.6)
                    self.fx.shake.add(0.25)
        elif st == "tele":
            if b["t"] > 0.85:
                b["state"], b["t"] = "charge", 0.0
                self.sound("dash", 0.8)
        elif st == "charge":
            b["x"] += b["dir"][0] * 980 * dt
            b["y"] += b["dir"][1] * 980 * dt
            if not self.silent and self.rng.random() < 0.5:
                self.fx.stamps.puff(b["x"] - b["dir"][0] * 80, b["y"], 90, 0.3)
            if b["t"] > 0.75:
                b["state"], b["t"] = "recover", 0.0
                self.fx.shake.add(0.35)
                self.sound("thud", 0.8)
        elif st == "recover":
            if b["t"] > 0.7:
                b["state"], b["t"] = "chase", 0.0
        elif st == "summon":
            if b["t"] > 0.7 and not b.get("summoned"):
                b["summoned"] = True
                self.spawn_ring(10, 470)
                self.fx.shake.add(0.3)
            if b["t"] > 1.3:
                b["state"], b["t"], b["summoned"] = "chase", 0.0, False
        # orbit / pulse / minis also hurt the boss
        if self.levels["orbit"]:
            n = self.levels["orbit"] + 1
            rad = 165 + 12 * self.levels["orbit"]
            for i in range(n):
                a = self.orbit_ang + i * TAU / n
                ox, oy = self.px + math.cos(a) * rad, self.py - 50 + math.sin(a) * rad
                if math.hypot(ox - b["x"], oy - (b["y"] - 150)) < 160 and self.clock - b.get("orb_t", -9) > 0.25:
                    b["orb_t"] = self.clock
                    self.hurt_boss(7 + 2.5 * self.levels["orbit"], ox, oy)
                    if not self.silent:
                        self.fx.stamps.impact(ox, oy, 100, 0.16)
        if self.pulse_wave and b.get("pulse") != self.pulse_id:
            t0, rmax, cx, cy = self.pulse_wave
            if math.hypot(b["x"] - self.px, b["y"] - self.py) < rmax + 100:
                b["pulse"] = self.pulse_id
                self.hurt_boss(10 + 4 * self.levels["pulse"], b["x"], b["y"] - 200)

    def kill_boss(self):
        b = self.boss
        b["dead"] = True
        b["t"] = 0.0
        self.boss_dead_t = self.real
        self.kills += 1
        self.fx.hitstop(0.32)
        self.fx.flash.hit(0.9)
        self.fx.shake.add(0.9)
        self.fx.rings.add(b["x"], b["y"] - 150, 60, 900, GOLD, 0.7, 30)
        self.fx.parts.burst(self.rng, b["x"], b["y"] - 150, 60, [GOLD, YELLOW, PINK, TEAL, WHITE],
                            speed=(400, 1300), life=(0.6, 1.3), size=(8, 15), up=300)
        for i in range(36):
            self.drop(b["x"] + self.rng.uniform(-60, 60), b["y"] - 100, 2, 5)
            self.G[-1, GVX] = self.rng.uniform(-700, 700)
            self.G[-1, GVY] = self.rng.uniform(-900, -200)
        self.sound("boom", 1.0)
        self.sound("roar", 0.5)
        self.d.mark("boss_defeated")
        self.chain = {"t0": self.clock, "x": b["x"], "y": b["y"] - 100}
        self.no_spawn = True

    def chain_update(self, dt):
        """After the boss falls every Maxixe on the field pops in a wave from his body."""
        if not self.chain or not len(self.E):
            return
        r = (self.clock - self.chain["t0"]) * 1500
        d = np.hypot(self.E[:, EX] - self.chain["x"], self.E[:, EY] - self.chain["y"])
        hit = d < r
        if hit.any():
            self.E[hit, EHP] = -1
            self.chain_n = getattr(self, "chain_n", 0) + int(hit.sum())
            self.sound("pop", 0.5, semis=min(12, self.chain_n * 0.25))

    # ---------------------------------------------------------------- menus
    def ui(self, dt):
        f = self.finger
        f.update(dt)
        m = self.menu
        if m is not None:
            since = self.real - m["t0"]
            cx, cy = hud.card_center(m["pick"])
            if m["chosen"] is None:
                if since < 0.15:
                    f.point(self.anchor[0], self.anchor[1], down=False)
                    m["glide"] = hud.Glide(self.anchor[0], self.anchor[1])
                elif since < 1.25:
                    g = m["glide"]
                    if g.arrived and since > 0.55 and (g.tx, g.ty) != (cx + 120, cy + 30):
                        g.to(cx + 120, cy + 30, 1700)
                    g.update(dt)
                    f.point(g.x, g.y, down=False)
                else:
                    f.point(cx + 120, cy + 30, down=True)
                    f.tap()
                    m["chosen"] = m["pick"]
                    m["tc"] = self.real
                    self.sound("tap", 0.6)
                    self.sound("select", 0.7)
            else:
                if self.real - m["tc"] > 0.12:
                    f.point(f.x, f.y, down=False)
                if self.real - m["tc"] > 0.72:
                    self.apply(m["keys"][m["chosen"]])
                    self.menu = None
                    self.paused = False
                    self.sound("whoosh", 0.4)
            return
        if self.result_t is not None:
            return
        f.stick(self.anchor[0], self.anchor[1], self.joy[0], self.joy[1])

    def after_skip(self):
        self.menu_block = self.real + 1.3
        self.home = (self.px, self.py)
        self.fx = type(self.fx)(self.rng)
        self.dying.clear()
        self.cam_x, self.cam_y = self.cam_target()

    def show_result(self):
        self.result_t = self.real
        self.paused = True
        self.finger.visible = False
        self.sound("win", 0.9)
        self.d.mark("result")

    def summary(self):
        return {"kills": self.kills, "level": self.level, "coins": self.coins, "levels": dict(self.levels),
                "clock": round(self.clock, 1), "damage": round(self.stats["damage"]),
                "near_death": self.stats.get("near_death", 0)}

    def intensity(self):
        if self.result_t is not None:
            return 0.3
        base = min(1.0, 0.25 + len(self.E) / 160)
        if self.boss is not None and not self.boss.get("dead"):
            base = 1.0
        return base

    # ----------------------------------------------------------------- draw
    def cam_target(self):
        fx, fy = self.px + self.pvx * 0.22, self.py - 90 + self.pvy * 0.22
        b = self.boss
        if b is not None and not (b.get("dead") and b["t"] > 2.0):     # frame the boss too
            dx, dy = b["x"] - self.px, (b["y"] - 180) - self.py
            fx += clamp(dx * 0.45, -300, 300)
            fy += clamp(dy * 0.45, -560, 560)
        return fx - W / 2, fy - H / 2

    def render(self, cv: Canvas):
        if self.floor is None:
            self.floor = TiledFloor(1620, 2160, cv.k, self.p["seed"], alpha=0.26)
        sx, sy = self.fx.shake.offset()
        ox, oy, ix, iy = self.floor.offset(self.cam_x - sx, self.cam_y - sy)
        k = cv.k
        cv.begin(self.floor.big, ox=ox, oy=oy)
        ctx = cv.ctx
        ctx.save()
        ctx.translate(-ix / k, -iy / k)
        self.draw_world(cv)
        ctx.restore()
        self.draw_hud(cv)

    def draw_world(self, cv: Canvas):
        t = self.clock
        ctx = cv.ctx
        x0, y0 = self.cam_x - 200, self.cam_y - 200
        x1, y1 = self.cam_x + W + 200, self.cam_y + H + 260
        # ground items
        G = self.G
        for i in range(len(G)):
            x, y = G[i, GX], G[i, GY]
            if not (x0 < x < x1 and y0 < y < y1):
                continue
            kind = int(G[i, GKIND])
            bob = math.sin(t * 5 + i) * 5
            if kind == 0:
                cv.sprite(sp.SLICE, sp.S_HAPPY, x, y + bob, 30, rgb=TEAL)
            elif kind == 1:
                cv.sprite(sp.SLICE, sp.S_CONFIDENT, x, y + bob, 44, rgb=(0.65, 0.35, 1.0))
            elif kind == 2:
                cv.sprite(sp.PROP, sp.P_COIN, x, y + bob, 38, angle=math.sin(t * 6 + i) * 0.3)
            else:
                cv.sprite(sp.PROP, sp.P_HEART, x, y + bob, 46)
        # pulse wave floor mark
        b = self.boss
        if b is not None and not b.get("dead") and b["state"] == "tele":
            u = b["t"] / 0.85
            ln = 1500
            ctx.save()
            ctx.translate(b["x"], b["y"] - 60)
            ctx.rotate(math.atan2(b["dir"][1], b["dir"][0]))
            ctx.rectangle(0, -110, ln, 220)
            ctx.set_source_rgba(1, 0.15, 0.2, 0.12 + 0.18 * u + 0.1 * math.sin(self.real * 30))
            ctx.fill()
            ctx.rectangle(0, -110, ln * u, 220)
            ctx.set_source_rgba(1, 0.2, 0.25, 0.22)
            ctx.fill()
            ctx.restore()
        # characters sorted by feet y
        E = self.E
        actors = []
        if len(E):
            vis = (E[:, EX] > x0) & (E[:, EX] < x1) & (E[:, EY] > y0) & (E[:, EY] < y1)
            for i in np.nonzero(vis)[0]:
                actors.append((E[i, EY], 0, i))
        actors.append((self.py, 1, 0))
        for k_, m in enumerate(self.minis):
            actors.append((m["y"], 2, k_))
        if b is not None:
            actors.append((b["y"], 3, 0))
        actors.sort(key=lambda a: a[0])
        for _, kind, i in actors:
            if kind == 0:
                self.draw_enemy(cv, i)
            elif kind == 1:
                self.draw_player(cv)
            elif kind == 2:
                m = self.minis[i]
                cv.shadow(m["x"], m["y"], 26, alpha=0.3)
                pose = sp.M_FRONT if m["state"] == "follow" else sp.M_BACK
                cv.sprite(sp.MINI, pose, m["x"], m["y"], 74, anchor="bottom", t=t, phase=i * 0.3,
                          angle=0.15 * math.sin(t * 12 + i) if m["state"] == "dash" else 0.0)
            else:
                self.draw_boss(cv)
        # KO'd maxixes flying off
        for x, y, vx, vy, age, typ, flip in self.dying:
            h = E_STATS[typ][3]
            cv.sprite(sp.MAXIXE, sp.X_KO, x, y, h, anchor="bottom", alpha=1 - age / 0.45, angle=age * 8 * flip,
                      flip=flip < 0)
        # projectiles
        P = self.P
        for i in range(len(P)):
            x, y = P[i, PX], P[i, PY]
            if not (x0 < x < x1 and y0 < y < y1):
                continue
            if P[i, PKIND] == 1:
                ctx.set_line_cap(1)
                ctx.move_to(x, y)
                ctx.line_to(x - P[i, PVX] * 0.05, y - P[i, PVY] * 0.05)
                ctx.set_source_rgba(1, 0.8, 0.25, 0.7)
                ctx.set_line_width(24)
                ctx.stroke()
                cv.sprite(sp.SLICE, sp.S_ANGRY, x, y, P[i, PSIZE] * 1.15, rgb=ORANGE, angle=t * P[i, PSPIN])
            else:
                cv.sprite(sp.SLICE, sp.S_CONFIDENT, x, y, P[i, PSIZE], rgb=YELLOW, angle=t * P[i, PSPIN])
        # orbit
        no = self.levels["orbit"]
        if no:
            n = no + 1
            rad = 165 + 12 * no
            for i in range(n):
                a = self.orbit_ang + i * TAU / n
                ox, oy = self.px + math.cos(a) * rad, self.py - 50 + math.sin(a) * rad
                ctx.arc(ox, oy, 38, 0, TAU)
                ctx.set_source_rgba(1, 0.95, 0.5, 0.18)
                ctx.fill()
                cv.sprite(sp.SLICE, sp.S_ANGRY, ox, oy, 62, rgb=YELLOW, angle=a * 2)
        self.fx.draw_world(cv)
        self.fx.draw_floaters(cv)

    def draw_enemy(self, cv, i):
        E = self.E
        x, y, typ = E[i, EX], E[i, EY], int(E[i, ETYP])
        h = E_STATS[typ][3]
        fl = max(0.0, 1 - (self.clock - E[i, EHIT]) / 0.12)
        cv.shadow(x, y, h * 0.34, alpha=0.28)
        flip = (self.px - x) < 0
        if typ == FAST:
            cv.sprite(sp.MAXIXE, sp.X_RAGE, x, y - abs(math.sin(self.clock * 14 + E[i, EPH] * 6)) * 10, h,
                      anchor="bottom", flash=fl, flip=flip, angle=0.12 * math.sin(self.clock * 14 + E[i, EPH] * 6))
        else:
            cv.sprite(sp.MAXIXE, sp.X_WALK, x, y, h, anchor="bottom", flash=fl, t=self.clock, phase=E[i, EPH],
                      flip=flip, angle=sp.wobble(self.clock, E[i, EPH], 0.06))
        if typ == BIG and E[i, EHP] < E[i, EMAX]:
            cv.bar(x - 50, y - h - 26, 100, 12, E[i, EHP] / E[i, EMAX], BAD)

    def draw_player(self, cv):
        x, y = self.px, self.py
        t = self.clock
        moving = math.hypot(self.pvx, self.pvy) > 30
        cv.shadow(x, y, 56, alpha=0.4)
        ctx = cv.ctx                                  # highlight ring: the hero never gets lost in the horde
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(1, 0.38)
        ctx.arc(0, 0, 70, 0, TAU)
        ctx.set_source_rgba(1, 0.9, 0.3, 0.16)
        ctx.fill_preserve()
        ctx.set_source_rgba(1, 0.92, 0.35, 0.75)
        ctx.set_line_width(6)
        ctx.stroke()
        ctx.restore()
        blink = self.inv > 0 and int(self.real * 20) % 2 == 0
        hurt = self.clock - self.hurt_t < 0.25
        pose = sp.H_HIT if hurt else (sp.H_RUN if moving else sp.H_PEACE)
        bob = abs(math.sin(t * 11)) * 10 if moving else 0
        if self.levels["turbo"]:                      # evolved: a golden aura
            g_a = 0.22 + 0.08 * math.sin(self.real * 8)
            cv.disc(x, y - 90, 110, GOLD, g_a * 0.5)
        cv.sprite(sp.HERO, pose, x, y - bob, 178, anchor="bottom", flip=self.face < 0,
                  angle=0.05 * math.sin(t * 11) if moving else 0.0, alpha=0.45 if blink else 1.0,
                  sx=1 + 0.04 * math.sin(t * 22) if moving else 1.0)
        cv.bar(x - 62, y + 18, 124, 16, self.hp / self.max_hp, GOOD if self.hp > self.max_hp * 0.35 else BAD)

    def draw_boss(self, cv):
        b = self.boss
        x, y = b["x"], b["y"]
        st = b["state"]
        if b.get("dead"):
            u = min(1.0, b["t"] / 0.4)
            cv.shadow(x, y, 160, alpha=0.4)
            cv.sprite(sp.BOSS, sp.B_DEFEATED, x, y, 220 * (1.1 - 0.1 * u), anchor="bottom",
                      alpha=max(0.0, 1 - max(0.0, b["t"] - 2.5)))
            return
        fl = max(0.0, 1 - (self.clock - b["hit_t"]) / 0.1)
        pose = {"tele": sp.B_ROAR, "summon": sp.B_ROAR, "charge": sp.B_ROAR, "recover": sp.B_HURT}.get(st, sp.B_IDLE)
        if self.clock - b["hit_t"] < 0.08 and b["hp"] < b["max"] * 0.3:
            pose = sp.B_HURT
        shake = math.sin(self.real * 50) * 6 if st == "tele" else 0
        cv.shadow(x, y, 150, alpha=0.45)
        sq = 1 + 0.04 * math.sin(self.clock * 4)
        cv.sprite(sp.BOSS, pose, x + shake, y, 400, anchor="bottom", flash=fl * 0.7, sy=sq, sx=2 - sq,
                  angle=0.1 * b["dir"][0] if st == "charge" else 0.0)

    def draw_hud(self, cv: Canvas):
        ctx = cv.ctx
        t = self.real
        # XP bar across the top
        need = self.need()
        flash = max(0.0, 1 - (t - self.xp_flash) / 0.15)
        cv.bar(150, 52, 880, 40, self.xp / need, (0.2, 0.75, 1.0), back=(0.06, 0.08, 0.2))
        if flash > 0:
            cv.rounded(150, 52, 880 * min(1.0, self.xp / need), 40, 20)
            ctx.set_source_rgba(1, 1, 1, 0.35 * flash)
            ctx.fill()
        hud.level_badge(cv, 92, 72, self.level, 1.0 + 0.25 * math.exp(-(t - self.level_t) * 6))
        cv.text(fmt_time(self.clock), W / 2, 158, 66)
        hud.stat_chip(cv, 40, 128, hud.kills_icon, fmt_int(self.kills), w=230)
        hud.stat_chip(cv, W - 270, 128, hud.coin_icon, fmt_int(self.coins), w=230)
        # weapon slots
        x = 44
        for key in ("blaster", "orbit", "pulse", "minis", "speed", "luck", "heart", "magnet"):
            lv = self.levels[key]
            if key == "blaster" and self.levels["turbo"]:
                key, lv = "turbo", 1
            if not lv:
                continue
            cv.panel(x, 224, 82, 82, 20, (0.12, 0.07, 0.22), 0.9, gloss=False, depth=3, rim_w=3)
            hud.icon(cv, UPGRADES[key]["icon"], x + 41, 262, 70)
            if key != "turbo":
                cv.text(str(lv), x + 70, 296, 26, fill=GOLD)
            x += 92
        b = self.boss
        if b is not None and not b.get("dead"):
            a = min(1.0, b["t"] / 0.5) if b["state"] == "enter" else 1.0
            hud.boss_bar(cv, "JILÓ REI", b["hp"] / b["max"], b["ghost"] / b["max"], y=360, alpha=a)
        if self.boss_warn_t is not None:
            hud.warning(cv, t - self.boss_warn_t, "CHEFÃO!", "O Jiló Rei chegou", dur=2.5)
        if self.banner:
            text, t0, col = self.banner
            hud.popup_banner(cv, text, t - t0, y=H * 0.30, color=col, size=96)
        if self.menu is None and self.result_t is None:
            self.finger.draw(cv)
        m = self.menu
        if m is not None:
            since = t - m["t0"]
            blur_region(cv, 10, 0.5 + 0.5 * max(0.0, 1 - since / 0.2))
            hud.upgrade_cards(cv, m["cards"], since, m["chosen"], t - m["tc"] if m["chosen"] is not None else 0,
                              title="SUBIU DE NÍVEL!", subtitle=f"Nível {self.level} · escolha 1", y0=640)
            self.finger.draw(cv)
        if self.result_t is not None:
            self.draw_result(cv, t - self.result_t)

    def draw_result(self, cv, since):
        blur_region(cv, 12, 0.45)
        rows = [(hud.clock_icon, "Tempo sobrevivido", fmt_time(self.clock)),
                (hud.kills_icon, "Maxixes derrotados", fmt_int(self.kills)),
                ((sp.BOSS, sp.B_DEFEATED), "Chefão", "Jiló Rei", GOLD),
                (hud.coin_icon, "Moedas ganhas", f"+{fmt_int(self.coins)}", GOLD),
                ((sp.HERO, sp.H_VICTORY), "Nível alcançado", str(self.level))]

        def footer(yb):
            u = since - 1.7
            if u > 0:
                a = min(1.0, u / 0.3)
                # permanent progression teaser: a character unlocked
                cv.panel(W / 2 - 430, yb + 40, 860, 190, 36, (0.30, 0.12, 0.45), a, depth=8)
                cv.sprite(sp.MINI, sp.M_CHEER, W / 2 - 330, yb + 135, 150 * (0.8 + 0.2 * spring(u / 0.6)), alpha=a)
                cv.text("DESBLOQUEADO!", W / 2 + 70, yb + 100, 52, fill=GOLD, alpha=a)
                cv.text("Mini Quiabo jogável", W / 2 + 70, yb + 165, 40, alpha=a)
            u2 = since - 2.6
            if u2 > 0:
                a = min(1.0, u2 / 0.3)
                press = 1.0 if 4.1 < since < 4.3 else 0.0
                hud.button(cv, W / 2, yb + 350, 640, 140, "JOGAR DE NOVO", GOOD, a, press)
                hud.button(cv, W / 2, yb + 520, 520, 110, "x2 MOEDAS", (0.95, 0.6, 0.15), a * 0.95,
                           sub="assistir anúncio opcional", size=44)
                if 3.5 < since:
                    self.finger.visible = True
                    gx = W / 2 + 120
                    self.finger.point(gx, yb + 360, down=4.1 < since < 4.3)
                    if 4.1 < since < 4.1 + 1 / 30 + 0.02 and not getattr(self, "_tapped", False):
                        self._tapped = True
                        self.finger.tap()
                        self.sound("tap", 0.6)
                    self.finger.draw(cv)

        hud.result_panel(cv, since, "SOBREVIVEU!", rows, GOLD, y=420, footer=footer)


def script(d, g: Game):
    """The recorded session (seconds are video seconds unless noted)."""
    g.offer_plan = [(["heart", "blaster", "speed"], 1),          # Nv2: +1 fatia no blaster
                    (["magnet", "orbit", "pulse"], 1)]           # Nv3: Órbita de Fatias (NOVO)
    d.mark("start")
    d.play(13.0)
    d.skip(100.0, "+1:40")                                       # the run continues unseen
    g.hold_evolution = True
    need = g.need()
    g.xp = max(g.xp, need * 0.62)                                # next level-up lands in view
    g.offer_plan = [(["minis", "turbo", "heart"], 1)] if g.can_evolve() else []
    d.mark("mid_game")
    d.play(14.5)
    d.skip(95.0, "+1:35")
    g.hold_evolution = False
    g.auto_level = True
    d.mark("late_game")
    g.horde_wall(5, 11)
    d.play(3.2)
    g.spawn_ring(26, 540)
    d.play(3.0)
    g.start_boss()
    d.play_until(lambda: g.boss_dead_t is not None, 30.0)
    d.play(2.6)
    g.show_result()
    d.play(5.6)


def probe(g: Game) -> str:
    b = g.boss
    bs = f" boss {b['state']} {b['hp']:.0f}" if b else ""
    return (f"clock {fmt_time(g.clock)} lv {g.level} xp {g.xp:.0f}/{g.need()} hp {g.hp:.0f}/{g.max_hp:.0f} "
            f"alive {len(g.E)} kills {g.kills} gems {len(g.G)} {''.join(f'{k[0]}{v}' for k, v in g.levels.items() if v)}"
            f"{bs}")
