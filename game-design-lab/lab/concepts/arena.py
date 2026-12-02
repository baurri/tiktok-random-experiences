"""CONCEITO D — Arena Quiabo (referências: batalhas com física, auto battlers, estilingue).

Built on the studio's okra-slice battles: every fighter is a physical disc that bounces,
collides and deals damage by impact speed. Before the fight the player picks 3 slices
with roles; during the fight they act on their own (seek the nearest enemy), and the
player intervenes with ONE finger: drag a slice back and release it (slingshot). Time
stops while aiming. Launched slices hit 3x harder, bank off walls and bumpers, and set
off chain reactions (the explosive slice blasts everything around).

Experimental (prototype only): roles Fatia Parruda (tank), Fatia Saltitante (ricochet),
Fatia Explosiva (bomb), Fatia Espinhenta, Fatia Curandeira; upgrades; league trophies.
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from engine import sprites as sp

from .. import hud
from ..director import Game as BaseGame, approach, clamp, fmt_int
from ..gfx import (BAD, GOLD, GOOD, H, INK, OKRA, ORANGE, PINK, PURPLE, TAU, TEAL, W, WHITE, YELLOW, Canvas,
                   blur_region, brand_backdrop, lift, memphis_floor, panel, rounded, shade, spring)

PARAMS = {
    "seed": 3,
    "arena": [70, 470, 1010, 1560],      # x0 y0 x1 y1
    "launch_speed": 2000.0,
    "drag": 0.9935,                       # velocity kept per step
    "launch_mult": 3.0,
    "boss_hp": 1400.0,
}
AUDIO = {"bpm": 128.0, "music_level": 0.8}

ROLES = {
    "tank": {"title": "Fatia Parruda", "desc": "Muita vida, empurra forte", "color": OKRA, "r": 70, "m": 3.0,
             "hp": 320, "atk": 1.1, "spd": 190, "rest": 0.8, "rarity": "raro"},
    "bounce": {"title": "Fatia Saltitante", "desc": "Rápida, ricocheteia sem parar", "color": TEAL, "r": 48,
               "m": 1.0, "hp": 150, "atk": 1.35, "spd": 330, "rest": 1.02, "rarity": "épico"},
    "bomb": {"title": "Fatia Explosiva", "desc": "Lançada, explode em área", "color": ORANGE, "r": 56, "m": 1.5,
             "hp": 170, "atk": 1.0, "spd": 240, "rest": 0.85, "rarity": "épico"},
    "spike": {"title": "Fatia Espinhenta", "desc": "Fere quem encosta", "color": PINK, "r": 52, "m": 1.4,
              "hp": 190, "atk": 1.0, "spd": 230, "rest": 0.85, "rarity": "raro"},
    "heal": {"title": "Fatia Curandeira", "desc": "Cura aliados ao tocar", "color": YELLOW, "r": 50, "m": 1.2,
             "hp": 160, "atk": 0.6, "spd": 250, "rest": 0.85, "rarity": "comum"},
}
ENEMY = {"maxixe": {"r": 52, "m": 1.4, "hp": 130, "atk": 0.9, "spd": 230, "rest": 0.85},
         "big": {"r": 74, "m": 3.0, "hp": 300, "atk": 1.2, "spd": 170, "rest": 0.8},
         "boss": {"r": 135, "m": 12.0, "hp": 1500, "atk": 0.7, "spd": 150, "rest": 0.6}}


class Body:
    def __init__(self, kind, team, x, y, stats, role=None):
        self.kind, self.team, self.role = kind, team, role
        self.x, self.y = x, y
        self.vx = self.vy = 0.0
        self.r, self.m = stats["r"], stats["m"]
        self.hp = self.max = float(stats["hp"])
        self.atk, self.spd, self.rest = stats["atk"], stats["spd"], stats["rest"]
        self.color = stats.get("color", WHITE)
        self.launched = 0.0        # seconds of "launched" state left
        self.hit_t = -9.0
        self.dead = False
        self.dead_t = 0.0
        self.angle = 0.0
        self.combo = 0
        self.ghost = self.max
        self.trail: list[tuple[float, float]] = []
        self.bounces = 0
        self.explode = False


class Game(BaseGame):
    def __init__(self, params):
        super().__init__(params)
        self.bodies: list[Body] = []
        self.bumpers = [(300, 760, 52), (780, 760, 52), (540, 1020, 60), (300, 1290, 52), (780, 1290, 52)]
        self.state = "prep"
        self.st_t = 0.0
        self.finger = hud.Finger()
        self.glide = hud.Glide(W / 2, H - 200)
        self.picks: list[str] = []
        self.prep_order = ["tank", "bounce", "bomb"]
        self.round = 1
        self.charges = 3
        self.charge_t = 0.0
        self.aim = None
        self.banner = None
        self.combo = None
        self.upgrades: list[str] = []
        self.menu = None
        self.result_t = None
        self.floor = None
        self.boss = None
        self.round_won = False
        self.mvp = {"bounces": 0, "kills": 0}
        self.stats = {"launches": 0, "max_combo": 0, "kills": 0}

    # ------------------------------------------------------------- setup
    def spawn_team(self):
        x0, y0, x1, y1 = self.p["arena"]
        slots = [(W / 2 - 260, y1 - 170), (W / 2, y1 - 130), (W / 2 + 260, y1 - 170)]
        mine = [b for b in self.bodies if b.team == 0 and not b.dead]
        for b in mine:
            self.bodies.remove(b)
        for role, (x, y) in zip(self.picks, slots):
            b = Body("slice", 0, x, y, ROLES[role], role)
            if role == "bounce" and "double" in self.upgrades:
                b.rest = 1.06
            self.bodies.append(b)

    def spawn_enemies(self, wave):
        x0, y0, x1, y1 = self.p["arena"]
        if wave == 1:
            pts = [(W / 2 - 300, y0 + 170, "maxixe"), (W / 2 - 100, y0 + 220, "maxixe"), (W / 2 + 100, y0 + 200, "big"),
                   (W / 2 + 300, y0 + 170, "maxixe"), (W / 2, y0 + 360, "maxixe")]
        else:
            pts = [(W / 2, y0 + 260, "boss"), (W / 2 - 300, y0 + 200, "maxixe"), (W / 2 + 300, y0 + 200, "maxixe")]
        for x, y, k in pts:
            b = Body(k, 1, x, y - 300, ENEMY[k])
            b.vy = 600
            self.bodies.append(b)
            if k == "boss":
                b.max = b.hp = self.p["boss_hp"]
                b.ghost = b.max
                self.boss = b

    def alive(self, team):
        return [b for b in self.bodies if b.team == team and not b.dead]

    # ------------------------------------------------------------- physics
    def physics(self, dt):
        x0, y0, x1, y1 = self.p["arena"]
        bs = [b for b in self.bodies if not b.dead]
        for b in bs:
            if b.launched > 0:
                b.launched -= dt
                if b.launched <= 0 and b.combo:
                    self.end_combo(b)
            else:
                tgt = self.nearest(b)
                if tgt is not None:
                    dx, dy = tgt.x - b.x, tgt.y - b.y
                    d = math.hypot(dx, dy) + 1e-3
                    thrust = 520 if b.kind != "boss" else 260
                    b.vx += dx / d * thrust * dt
                    b.vy += dy / d * thrust * dt
                sp_ = math.hypot(b.vx, b.vy)
                if sp_ > b.spd * 1.0 and b.launched <= 0:
                    k = math.exp(-dt * 2.5)
                    b.vx *= k
                    b.vy *= k
            drag = self.p["drag"] if b.launched <= 0 else 0.998
            b.vx *= drag
            b.vy *= drag
            b.x += b.vx * dt
            b.y += b.vy * dt
            b.angle += (b.vx + b.vy) * dt / max(20, b.r) * 0.6
            if b.launched > 0:
                b.trail.append((b.x, b.y))
                b.trail = b.trail[-14:]
            elif b.trail:
                b.trail = b.trail[2:]
            # walls
            hit = False
            if b.x - b.r < x0:
                b.x = x0 + b.r
                b.vx = abs(b.vx) * b.rest
                hit = True
            elif b.x + b.r > x1:
                b.x = x1 - b.r
                b.vx = -abs(b.vx) * b.rest
                hit = True
            if b.y - b.r < y0:
                b.y = y0 + b.r
                b.vy = abs(b.vy) * b.rest
                hit = True
            elif b.y + b.r > y1:
                b.y = y1 - b.r
                b.vy = -abs(b.vy) * b.rest
                hit = True
            if hit and math.hypot(b.vx, b.vy) > 450:
                self.sound("boing", 0.3, b.x, semis=float(self.rng.uniform(-2, 4)))
                if b.launched > 0:
                    b.bounces += 1
                    self.fx.rings.add(b.x, b.y, 10, 80, WHITE, 0.2, 6)
            # bumpers: pinball kick
            for (bx, by, br) in self.bumpers:
                dx, dy = b.x - bx, b.y - by
                d = math.hypot(dx, dy)
                if d < b.r + br and d > 1e-3:
                    nx, ny = dx / d, dy / d
                    b.x, b.y = bx + nx * (b.r + br), by + ny * (b.r + br)
                    vn = b.vx * nx + b.vy * ny
                    if vn < 0:
                        b.vx -= 2 * vn * nx
                        b.vy -= 2 * vn * ny
                        sp_ = math.hypot(b.vx, b.vy)
                        kick = max(sp_ * 1.15, 650 if b.kind != "boss" else 200)
                        b.vx, b.vy = b.vx / sp_ * kick, b.vy / sp_ * kick
                        self.bumper_hit = (bx, by, self.real)
                        self.sound("boing", 0.5, bx, semis=5)
                        self.fx.rings.add(bx, by, br, br + 50, GOLD, 0.25, 10)
                        if b.launched > 0:
                            b.bounces += 1
                            b.combo += 1
                            self.combo = (b.combo, self.real, b.x, b.y) if b.combo >= 2 else self.combo
        # pairwise collisions
        n = len(bs)
        for i in range(n):
            a = bs[i]
            for j in range(i + 1, n):
                c = bs[j]
                dx, dy = c.x - a.x, c.y - a.y
                d = math.hypot(dx, dy)
                rr = a.r + c.r
                if d >= rr or d < 1e-3:
                    continue
                nx, ny = dx / d, dy / d
                over = rr - d
                ma, mc = a.m, c.m
                a.x -= nx * over * mc / (ma + mc)
                a.y -= ny * over * mc / (ma + mc)
                c.x += nx * over * ma / (ma + mc)
                c.y += ny * over * ma / (ma + mc)
                vrel = (a.vx - c.vx) * nx + (a.vy - c.vy) * ny
                if vrel <= 0:
                    continue
                e = 0.92
                jimp = (1 + e) * vrel / (1 / ma + 1 / mc)
                a.vx -= jimp / ma * nx
                a.vy -= jimp / ma * ny
                c.vx += jimp / mc * nx
                c.vy += jimp / mc * ny
                if a.team != c.team:
                    self.impact(a, c, vrel, (a.x + c.x) / 2 + nx * (a.r - c.r) / 2, (a.y + c.y) / 2)

    def nearest(self, b):
        best, bd = None, 1e9
        for o in self.bodies:
            if o.dead or o.team == b.team:
                continue
            d = (o.x - b.x) ** 2 + (o.y - b.y) ** 2
            if d < bd:
                best, bd = o, d
        return best

    def impact(self, a, c, vrel, x, y):
        big = False
        for att, dfn in ((a, c), (c, a)):
            mult = self.p["launch_mult"] if att.launched > 0 else 1.0
            share = min(1.5, max(0.6, att.m / (att.m + dfn.m) * 2))
            dmg = att.atk * (6 + vrel * 0.05 * share) * mult
            if dfn.kind == "boss" and att.launched > 0:
                dmg *= 1.4
            if att.role == "bomb" and att.launched > 0 and not att.explode:
                att.explode = True
                self.explode(att)
            if dfn.team == 0 and att.launched <= 0:
                dmg *= 0.5                         # our slices: sturdier shells (player-friendly tuning)
            self.damage(dfn, dmg, att)
            if att.launched > 0:
                att.combo += 1
                big = True
        self.sound("hit", 0.6 if big else 0.35, x, semis=float(self.rng.uniform(-3, 3)))
        if big or vrel > 500:
            self.fx.stamps.impact(x, y, 170 if big else 110, 0.2)
            self.fx.shake.add(0.25 if big else 0.08)
            self.fx.parts.burst(self.rng, x, y, 10 if big else 4, [WHITE, GOLD], speed=(300, 800), kind=1,
                                size=(4, 7), grav=0, life=(0.12, 0.25))
            if big:
                self.fx.hitstop(0.07)
                self.sound("crunch", 0.5, x)
        if big:
            l = a if a.launched > 0 else c
            if l.combo >= 2:
                self.combo = (l.combo, self.real, l.x, l.y)
                self.stats["max_combo"] = max(self.stats["max_combo"], l.combo)

    def damage(self, b, dmg, src=None):
        if b.dead:
            return
        b.hp -= dmg
        b.hit_t = self.real
        if dmg >= 8:
            self.fx.float.add(b.x + self.rng.uniform(-20, 20), b.y - b.r - 30, int(dmg),
                              GOLD if dmg > 120 else WHITE, 64 if dmg > 120 else 44, life=0.7, rise=90)
        if b.hp <= 0:
            self.kill(b, src)

    def kill(self, b, src=None):
        b.dead = True
        b.dead_t = self.real
        b.hp = 0
        if b.team == 1:
            self.stats["kills"] += 1
            if src is not None and src.role == "bounce":
                self.mvp["kills"] += 1
        self.fx.kill_burst(b.x, b.y, [b.color if b.team == 0 else OKRA, WHITE, YELLOW], b.kind != "slice")
        self.fx.shake.add(0.3)
        self.sound("pop", 0.8, b.x)
        if b.kind == "boss":
            self.boss_down(b)

    def explode(self, b):
        R = 250 if "blast" not in self.upgrades else 340
        self.fx.rings.add(b.x, b.y, 30, R, ORANGE, 0.4, 30, fill=0.25)
        self.fx.rings.add(b.x, b.y, 20, R * 0.8, YELLOW, 0.3, 14)
        self.fx.stamps.impact(b.x, b.y, 320, 0.3)
        self.fx.parts.burst(self.rng, b.x, b.y, 40, [ORANGE, YELLOW, WHITE, BAD], speed=(400, 1200), size=(7, 13),
                            life=(0.4, 0.9), up=100)
        self.fx.shake.add(0.7)
        self.fx.flash.hit(0.35, (1, 0.8, 0.4))
        self.fx.hitstop(0.12)
        self.sound("boom", 0.9, b.x)
        self.banner = ("BUM!", self.real, ORANGE)
        self.d.mark("explosion")
        for o in self.bodies:
            if o.dead or o.team == b.team:
                continue
            dx, dy = o.x - b.x, o.y - b.y
            d = math.hypot(dx, dy) + 1e-3
            if d < R + o.r:
                k = (1 - d / (R + o.r))
                push = (1300 if o.kind != "boss" else 300) * (0.5 + k)
                o.vx += dx / d * push
                o.vy += dy / d * push
                self.damage(o, 60 + 120 * k, b)

    def end_combo(self, b):
        if b.combo >= 3:
            self.sound("chest", 0.6)
        if b.role == "bounce":
            self.mvp["bounces"] += b.bounces
        b.combo = 0
        b.bounces = 0
        b.explode = False

    # ------------------------------------------------------------- slingshot
    def best_shot(self):
        """Pick our slice and a direction: bomb into the densest cluster, bouncer into
        the boss (direct or banked off a wall), tank at whoever is closest to dying."""
        mine = self.alive(0)
        foes = self.alive(1)
        if not mine or not foes:
            return None
        pref = self.shot_plan.pop(0) if self.shot_plan else None
        cands = [b for b in mine if b.role == pref] or mine
        shooter = cands[0]
        if shooter.role == "bomb":
            def density(f):
                return sum(1 for o in foes if math.hypot(o.x - f.x, o.y - f.y) < 260)
            tgt = max(foes, key=density)
        elif self.boss is not None and not self.boss.dead:
            tgt = self.boss
        else:
            tgt = min(foes, key=lambda f: f.hp)
        ang = math.atan2(tgt.y - shooter.y, tgt.x - shooter.x)
        bank = pref == "bounce_bank"
        if shooter.role == "bounce" and self.boss is not None:
            # bank shot: aim at the boss mirrored across the side wall (hits after a ricochet)
            x0, y0, x1, y1 = self.p["arena"]
            mx = 2 * x0 - tgt.x if shooter.x < W / 2 else 2 * x1 - tgt.x
            ang = math.atan2(tgt.y - shooter.y, mx - shooter.x)
        return shooter, ang

    def preview_path(self, b, ang, length=1100):
        x0, y0, x1, y1 = self.p["arena"]
        x, y = b.x, b.y
        dx, dy = math.cos(ang), math.sin(ang)
        pts = [(x, y)]
        left = length
        for _ in range(3):
            ts = []
            if dx > 0:
                ts.append(((x1 - b.r - x) / dx, "x"))
            if dx < 0:
                ts.append(((x0 + b.r - x) / dx, "x"))
            if dy > 0:
                ts.append(((y1 - b.r - y) / dy, "y"))
            if dy < 0:
                ts.append(((y0 + b.r - y) / dy, "y"))
            t, ax = min(ts)
            t = min(t, left)
            x, y = x + dx * t, y + dy * t
            pts.append((x, y))
            left -= t
            if left <= 1:
                break
            if ax == "x":
                dx = -dx
            else:
                dy = -dy
        return pts

    def start_aim(self):
        shot = self.best_shot()
        if not shot or self.charges <= 0:
            return False
        b, ang = shot
        self.aim = {"b": b, "ang": ang, "t0": self.real, "phase": "reach"}
        self.paused = True
        self.glide = hud.Glide(self.finger.x, self.finger.y)
        self.glide.to(b.x + 10, b.y + 10, 2400)
        self.finger.visible = True
        self.sound("tap", 0.4)
        return True

    def aim_ui(self, dt):
        a = self.aim
        b = a["b"]
        el = self.real - a["t0"]
        f = self.finger
        pull = 230
        back = (b.x - math.cos(a["ang"]) * pull, b.y - math.sin(a["ang"]) * pull)
        if a["phase"] == "reach":
            self.glide.update(dt)
            f.point(self.glide.x, self.glide.y, down=False)
            if self.glide.arrived:
                a["phase"], a["t1"] = "pull", self.real
                f.point(b.x, b.y, down=True)
                self.sound("charge", 0.7)
        elif a["phase"] == "pull":
            u = min(1.0, (self.real - a["t1"]) / 0.55)
            e = 1 - (1 - u) ** 2
            f.point(b.x + (back[0] - b.x) * e, b.y + (back[1] - b.y) * e, down=True)
            a["u"] = e
            if self.real - a["t1"] > 0.85:
                self.launch(b, a["ang"])
                f.point(f.x, f.y, down=False)
                self.aim = None
                self.paused = False

    def launch(self, b, ang):
        s = self.p["launch_speed"]
        b.vx, b.vy = math.cos(ang) * s, math.sin(ang) * s
        b.launched = 1.3 if b.role != "bounce" else 2.3
        b.combo = 0
        b.bounces = 0
        b.explode = False
        self.charges -= 1
        self.stats["launches"] += 1
        self.sound("launch", 0.9, b.x)
        self.fx.rings.add(b.x, b.y, b.r, b.r + 90, b.color, 0.3, 12)
        self.d.mark(f"launch_{b.role}")

    # ------------------------------------------------------------- update
    def update(self, dt):
        if self.state == "fight":
            self.physics(dt)
            self.boss_ai(dt)
            self.charge_t += dt
            if self.charge_t > 3.0 and self.charges < 3:
                self.charge_t = 0.0
                self.charges += 1
            if not self.alive(1) and not self.round_won:
                self.round_won = True
                self.won_t = self.real
                self.sound("win" if self.round == 2 else "chest", 0.8)
                self.banner = ("VITÓRIA!" if self.round == 2 else "RODADA VENCIDA!", self.real, GOLD)
                self.d.mark(f"round_{self.round}_won")

    def boss_ai(self, dt):
        b = self.boss
        if b is None or b.dead:
            return
        b.ghost = max(b.hp, b.ghost - b.max * 0.3 * dt)
        b.stomp = getattr(b, "stomp", 3.0) - dt
        if b.stomp <= 0:
            b.stomp = 3.6
            b.stomp_t = self.real
            self.sound("roar", 0.7)
            self.sound("boom_small", 0.7)
            self.fx.rings.add(b.x, b.y, b.r, b.r + 330, WHITE, 0.4, 18, fill=0.08)
            self.fx.shake.add(0.4)
            for o in self.bodies:
                if o.dead or o is b:
                    continue
                dx, dy = o.x - b.x, o.y - b.y
                d = math.hypot(dx, dy) + 1e-3
                if d < b.r + 330:
                    o.vx += dx / d * 1100
                    o.vy += dy / d * 1100
                    if o.team == 0:
                        self.damage(o, 12, b)
        b.summon = getattr(b, "summon", 6.5) - dt
        if b.summon <= 0 and len(self.alive(1)) < 4:
            b.summon = 7.0
            for sx in (-1, 1):
                m = Body("maxixe", 1, b.x + sx * 200, b.y, ENEMY["maxixe"])
                m.vx = sx * 500
                self.bodies.append(m)
                self.fx.stamps.puff(m.x, m.y, 140)
            self.sound("roar", 0.4)

    def boss_down(self, b):
        self.fx.hitstop(0.35)
        self.fx.flash.hit(0.9)
        self.fx.shake.add(0.9)
        self.fx.rings.add(b.x, b.y, 60, 900, GOLD, 0.7, 30)
        self.fx.parts.burst(self.rng, b.x, b.y, 70, [GOLD, YELLOW, PINK, TEAL, WHITE], speed=(400, 1300),
                            life=(0.6, 1.3), size=(8, 15), up=300)
        self.sound("boom", 1.0)
        self.d.mark("boss_defeated")
        for o in self.alive(1):
            o.hp = 0
            self.kill(o)

    def ui(self, dt):
        self.st_t += dt
        self.finger.update(dt)
        if self.aim is not None:
            self.aim_ui(dt)
            return
        if self.menu is not None:
            self.menu_ui(dt)
            return
        if self.state == "prep":
            self.prep_ui(dt)

    # ------------------------------------------------------------- prep
    def card_pos(self, i):
        return 70 + (i % 3) * 320, 620 + (i // 3) * 390

    def prep_ui(self, dt):
        t = self.st_t
        f = self.finger
        f.visible = True
        order = list(ROLES)
        times = [1.0, 1.75, 2.5]
        for k, role in enumerate(self.prep_order):
            i = order.index(role)
            cx, cy = self.card_pos(i)
            tx, ty = cx + 150, cy + 200
            if t < times[k] and t > times[k] - 0.55 and (self.glide.tx, self.glide.ty) != (tx, ty):
                self.glide.to(tx, ty, 2200)
            if t >= times[k] and role not in self.picks:
                self.picks.append(role)
                f.tap(tx, ty)
                self.sound("select", 0.6, semis=k * 2)
                self.pick_t = self.real
        bt = (W / 2, 1640)
        if 2.75 < t < 3.25 and (self.glide.tx, self.glide.ty) != (bt[0] + 60, bt[1] + 10):
            self.glide.to(bt[0] + 60, bt[1] + 10, 2000)
        if t >= 3.55 and not getattr(self, "fight_pressed", False):
            self.fight_pressed = True
            f.tap(bt[0] + 60, bt[1] + 10)
            self.sound("tap", 0.7)
            self.sound("go", 0.7)
        self.glide.update(dt)
        f.point(self.glide.x, self.glide.y, down=t > 3.5 and t < 3.7)
        if t > 4.1:
            self.state, self.st_t = "fight", 0.0
            self.spawn_team()
            self.spawn_enemies(1)
            self.banner = ("LUTEM!", self.real, GOLD)
            self.sound("roar", 0.4)
            self.finger.visible = False
            self.d.mark("fight_start")

    def open_upgrade(self):
        keys = ["double", "blast", "shield"]
        cards = [{"title": "Ricochete Duplo", "desc": "Saltitante quica mais forte", "icon": (sp.SLICE, sp.S_HAPPY, TEAL),
                  "rarity": "épico", "tag": "NOVO"},
                 {"title": "Explosão Gigante", "desc": "Raio da Fatia Explosiva +35%",
                  "icon": (sp.PROP, sp.P_IMPACT), "rarity": "lendário", "tag": "NOVO"},
                 {"title": "Casca Grossa", "desc": "Parruda recebe -30% de dano", "icon": (sp.SLICE, sp.S_ANGRY, OKRA),
                  "rarity": "raro", "tag": "NOVO"}]
        self.menu = {"keys": keys, "pick": 1, "t0": self.real, "chosen": None, "tc": 0.0, "cards": cards}
        self.paused = True
        self.sound("levelup", 0.8)
        self.d.log.muffle.append((self.d.vt, self.d.vt + 2.3))
        self.d.mark("upgrade")

    def menu_ui(self, dt):
        m = self.menu
        since = self.real - m["t0"]
        cx, cy = hud.card_center(m["pick"], 640)
        f = self.finger
        f.visible = True
        if m["chosen"] is None:
            if since > 0.6 and (self.glide.tx, self.glide.ty) != (cx + 140, cy + 30):
                self.glide.to(cx + 140, cy + 30, 1800)
            self.glide.update(dt)
            f.point(self.glide.x, self.glide.y)
            if since > 1.4:
                f.point(cx + 140, cy + 30, down=True)
                f.tap()
                m["chosen"], m["tc"] = m["pick"], self.real
                self.sound("tap", 0.6)
                self.sound("select", 0.8)
        else:
            if self.real - m["tc"] > 0.12:
                f.point(f.x, f.y, down=False)
            if self.real - m["tc"] > 0.75:
                self.upgrades.append(m["keys"][m["chosen"]])
                self.menu = None
                self.paused = False
                f.visible = False

    def next_round(self):
        self.round = 2
        self.round_won = False
        self.bodies = [b for b in self.bodies if not b.dead and b.team == 0]
        for b in self.bodies:
            b.hp = b.max
            b.vx = b.vy = 0
        self.spawn_team_keep()
        self.spawn_enemies(2)
        self.charges = 3
        self.banner = ("CHEFÃO!", self.real, BAD)
        self.sound("alarm", 0.6)
        self.sound("roar", 0.9)
        self.fx.shake.add(0.6)
        self.d.log.sections.append((self.d.vt, "cyberpunk"))
        self.d.mark("boss_round")

    def spawn_team_keep(self):
        x0, y0, x1, y1 = self.p["arena"]
        alive_roles = {b.role for b in self.bodies}
        slots = {"tank": (W / 2 - 260, y1 - 170), "bounce": (W / 2, y1 - 130), "bomb": (W / 2 + 260, y1 - 170)}
        for b in self.bodies:
            b.x, b.y = slots[b.role]
            b.explode = False
        for role in self.picks:
            if role not in alive_roles:                    # fallen slices come back for the boss
                b = Body("slice", 0, *slots[role], ROLES[role], role)
                self.bodies.append(b)

    # ------------------------------------------------------------- draw
    def intensity(self):
        if self.state == "prep":
            return 0.35
        return 1.0 if self.round == 2 else 0.7

    def render(self, cv: Canvas):
        bg = brand_backdrop("bg_roxo", cv.k, 0.45)
        cv.begin(bg)
        if self.state == "prep":
            self.draw_prep(cv)
            self.finger.draw(cv)
            return
        ctx = cv.ctx
        sx, sy = self.fx.shake.offset()
        ctx.save()
        ctx.translate(sx, sy)
        self.draw_arena(cv)
        self.draw_bodies(cv)
        self.fx.draw_world(cv)
        self.draw_aim(cv)
        self.fx.draw_floaters(cv)
        ctx.restore()
        self.draw_hud(cv)
        self.fx.flash.draw(cv)

    def draw_prep(self, cv):
        t = self.st_t
        cv.text("MONTE SEU TIME", W / 2, 250, 92, fill=GOLD)
        cv.text("Escolha 3 fatias", W / 2, 345, 46)
        order = list(ROLES)
        for i, role in enumerate(order):
            R = ROLES[role]
            x, y = self.card_pos(i)
            picked = role in self.picks
            w, h = 300, 360
            u = min(1.0, max(0.0, (t - 0.1 * i) / 0.4))
            yy = y + (1 - spring(u, 14, 6)) * 300
            col = hud.RARITY[R["rarity"]]
            panel(cv.ctx, x, yy, w, h, 30, (0.14, 0.08, 0.24), u, gloss=False, depth=10, rim_w=5)
            rounded(cv.ctx, x + 8, yy + 8, w - 16, h - 16, 24)
            cv.ctx.set_source_rgba(*col, (1.0 if picked else 0.6) * u)
            cv.ctx.set_line_width(9 if picked else 5)
            cv.ctx.stroke()
            bob = math.sin(self.real * 3 + i) * 6
            cv.sprite(sp.SLICE, sp.S_CONFIDENT if picked else sp.S_NEUTRAL, x + w / 2, yy + 130 + bob,
                      R["r"] * 2.4, rgb=R["color"], alpha=u)
            cv.text(R["title"], x + w / 2, yy + 262, 34, alpha=u, max_w=w - 24)
            cv.text(R["desc"], x + w / 2, yy + 312, 24, alpha=u * 0.9, max_w=w - 24, fill=(0.85, 0.85, 0.95),
                    shadow=False, outline_w=0.1)
            if picked:
                k = self.picks.index(role)
                cv.disc(x + w - 30, yy + 30, 34, GOOD)
                cv.ring(x + w - 30, yy + 30, 34, INK, 1, 4)
                cv.text(str(k + 1), x + w - 30, yy + 32, 40)
        # slots + fight button
        for k in range(3):
            sx = W / 2 - 220 + k * 220
            cv.ctx.arc(sx, 1460, 70, 0, TAU)
            cv.ctx.set_source_rgba(1, 1, 1, 0.08)
            cv.ctx.fill_preserve()
            cv.ctx.set_source_rgba(1, 1, 1, 0.35)
            cv.ctx.set_line_width(5)
            cv.ctx.stroke()
            if k < len(self.picks):
                R = ROLES[self.picks[k]]
                cv.sprite(sp.SLICE, sp.S_CONFIDENT, sx, 1460, 120, rgb=R["color"])
        press = 1.0 if 3.5 < t < 3.7 else 0.0
        ready = len(self.picks) == 3
        hud.button(cv, W / 2, 1640, 520, 140, "LUTAR!", GOOD if ready else (0.35, 0.32, 0.42), 1.0, press)
        cv.text("Liga Prata · 1.240 troféus", W / 2, 1790, 36, fill=(0.85, 0.85, 0.95))

    def draw_arena(self, cv):
        ctx = cv.ctx
        x0, y0, x1, y1 = self.p["arena"]
        if self.floor is None:
            self.floor = memphis_floor(x1 - x0, y1 - y0, cv.k, 77, base=(0.20, 0.10, 0.34), base2=(0.14, 0.07, 0.26),
                                       alpha=0.18, tile=90)
            fl = self.floor
            self.floor_surf = cairo.ImageSurface.create_for_data(memoryview(np.ascontiguousarray(fl)),
                                                                 cairo.FORMAT_ARGB32, fl.shape[1], fl.shape[0],
                                                                 fl.shape[1] * 4)
        panel(ctx, x0 - 30, y0 - 30, x1 - x0 + 60, y1 - y0 + 60, 50, (0.30, 0.16, 0.48), 1.0, gloss=False, depth=16,
              rim_w=6)
        ctx.save()
        rounded(ctx, x0, y0, x1 - x0, y1 - y0, 30)
        ctx.clip()
        ctx.translate(x0, y0)
        ctx.scale(1 / cv.k, 1 / cv.k)
        ctx.set_source_surface(self.floor_surf, 0, 0)
        ctx.paint()
        ctx.restore()
        rounded(ctx, x0, y0, x1 - x0, y1 - y0, 30)
        ctx.set_source_rgba(*INK, 1)
        ctx.set_line_width(6)
        ctx.stroke()
        # center circle like a stadium
        cv.ring(W / 2, (y0 + y1) / 2, 160, WHITE, 0.08, 6)
        ctx.move_to(x0, (y0 + y1) / 2)
        ctx.line_to(x1, (y0 + y1) / 2)
        ctx.set_source_rgba(1, 1, 1, 0.06)
        ctx.set_line_width(5)
        ctx.stroke()
        bh = getattr(self, "bumper_hit", None)
        for (bx, by, br) in self.bumpers:
            pop = 1.0
            if bh and bh[0] == bx and bh[1] == by:
                pop = 1 + 0.25 * math.exp(-(self.real - bh[2]) * 12)
            cv.disc(bx, by + 6, br, (0, 0, 0), 0.3)
            cv.sprite(sp.PROP, sp.P_CRATE, bx, by, br * 2.1 * pop)

    def draw_bodies(self, cv):
        t = self.real
        ctx = cv.ctx
        for b in sorted(self.bodies, key=lambda b: b.y):
            if b.dead:
                u = (t - b.dead_t) / 0.5
                if u < 1:
                    if b.kind == "slice":
                        cv.sprite(sp.SLICE, sp.S_KO, b.x, b.y - 80 * u, b.r * 2.3, rgb=b.color, alpha=1 - u,
                                  angle=u * 6)
                    elif b.kind == "boss":
                        cv.sprite(sp.BOSS, sp.B_DEFEATED, b.x, b.y, b.r * 2.4)
                    else:
                        cv.sprite(sp.MAXIXE, sp.X_KO, b.x, b.y - 60 * u, b.r * 2.4, alpha=1 - u, angle=u * 5)
                elif b.kind == "boss":
                    cv.sprite(sp.BOSS, sp.B_DEFEATED, b.x, b.y, b.r * 2.4)
                continue
            if len(b.trail) > 2:
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                for i in range(1, len(b.trail)):
                    a = i / len(b.trail)
                    ctx.move_to(*b.trail[i - 1])
                    ctx.line_to(*b.trail[i])
                    ctx.set_source_rgba(*lift(b.color, 0.4), 0.5 * a)
                    ctx.set_line_width(b.r * 1.4 * a)
                    ctx.stroke()
            cv.shadow(b.x, b.y + b.r * 0.85, b.r * 0.9, alpha=0.35)
            fl = max(0.0, 1 - (t - b.hit_t) / 0.12)
            if b.kind == "slice":
                if b.launched > 0:
                    cv.disc(b.x, b.y, b.r * 1.25, b.color, 0.3)
                expr = sp.S_ANGRY if b.launched > 0 else (sp.S_SCARED if b.hp < b.max * 0.3 else sp.S_CONFIDENT)
                cv.sprite(sp.SLICE, expr, b.x, b.y, b.r * 2.3, rgb=b.color, flash=fl, angle=b.angle * 0.3)
            elif b.kind == "boss":
                st = t - getattr(b, "stomp_t", -9)
                pose = sp.B_ROAR if st < 0.5 or getattr(b, "stomp", 9) < 0.5 else sp.B_IDLE
                if b.hp < b.max * 0.35 and fl > 0:
                    pose = sp.B_HURT
                cv.sprite(sp.BOSS, pose, b.x, b.y + b.r * 0.9, b.r * 3.1, anchor="bottom", flash=fl * 0.7)
            else:
                pose = sp.X_HIT if fl > 0.3 else sp.X_RAGE
                cv.sprite(sp.MAXIXE, pose, b.x, b.y, b.r * 2.5, flash=fl, angle=b.angle * 0.15)
            if b.kind != "boss":
                cv.bar(b.x - 48, b.y - b.r - 34, 96, 14, b.hp / b.max, GOOD if b.team == 0 else BAD)

    def draw_aim(self, cv):
        a = self.aim
        if a is None or a["phase"] != "pull":
            return
        b = a["b"]
        u = a.get("u", 0.0)
        ctx = cv.ctx
        f = self.finger
        # rubber band from the slice to the finger
        ctx.move_to(b.x, b.y)
        ctx.line_to(f.x, f.y)
        ctx.set_source_rgba(1, 1, 1, 0.75)
        ctx.set_line_width(10 * (1.2 - 0.5 * u))
        ctx.stroke()
        pts = self.preview_path(b, a["ang"], 300 + 1000 * u)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.set_dash([4, 30], -self.real * 80)
        ctx.set_source_rgba(1, 0.95, 0.5, 0.95)
        ctx.set_line_width(14)
        ctx.stroke()
        ctx.set_dash([])
        cv.ring(b.x, b.y, b.r + 18 + 10 * u, GOLD, 0.9, 6)

    def draw_hud(self, cv):
        t = self.real
        ctx = cv.ctx
        cv.panel(40, 60, W - 80, 110, 36, (0.13, 0.07, 0.22), 0.95, gloss=False, depth=6, rim_w=4)
        cv.text(f"RODADA {self.round}/2", 80, 114, 50, align="left", fill=GOLD)
        # team portraits
        x = 470
        for b in [b for b in self.bodies if b.team == 0]:
            a = 0.35 if b.dead else 1.0
            cv.sprite(sp.SLICE, sp.S_KO if b.dead else sp.S_CONFIDENT, x, 104, 64, rgb=b.color, alpha=a)
            cv.bar(x - 36, 140, 72, 12, b.hp / b.max, GOOD, alpha=a)
            x += 100
        foes = self.alive(1)
        cv.sprite(sp.MAXIXE, sp.X_RAGE, W - 180, 112, 70)
        cv.text(f"x{len(foes)}", W - 120, 114, 50, align="left")
        if self.boss is not None and not self.boss.dead:
            b = self.boss
            hud.boss_bar(cv, "JILÓ REI", b.hp / b.max, b.ghost / b.max, y=280)
        # slingshot charges
        cv.text("ESTILINGUE", W / 2, 1650, 40, fill=(0.9, 0.9, 1.0))
        for i in range(3):
            xx = W / 2 - 110 + i * 110
            full = i < self.charges
            cv.disc(xx, 1730, 40, GOLD if full else (0.25, 0.22, 0.32))
            cv.ring(xx, 1730, 40, INK, 1, 5)
            if full:
                cv.sprite(sp.SLICE, sp.S_ANGRY, xx, 1730, 56, rgb=ORANGE)
            elif i == self.charges:
                frac = min(1.0, self.charge_t / 3.0)
                ctx.new_path()
                ctx.arc(xx, 1730, 32, -math.pi / 2, -math.pi / 2 + TAU * frac)
                ctx.set_source_rgba(1, 1, 1, 0.7)
                ctx.set_line_width(7)
                ctx.stroke()
        cv.text("arraste uma fatia para trás e solte", W / 2, 1830, 32, fill=(0.75, 0.75, 0.85), shadow=False)
        if self.aim is not None:
            cv.text("TEMPO PARADO · MIRANDO", W / 2, 400, 40, fill=TEAL)
        if self.combo:
            n, t0, x, y = self.combo
            if t - t0 < 1.0:
                hud.popup_banner(cv, f"COMBO x{n}!", t - t0, y=H * 0.22, color=GOLD, size=96, dur=1.0)
        if self.banner:
            text, t0, col = self.banner
            hud.popup_banner(cv, text, t - t0, y=H * 0.40, color=col, size=120, dur=1.3)
        if self.menu is not None:
            m = self.menu
            since = t - m["t0"]
            blur_region(cv, 10, 0.55)
            hud.upgrade_cards(cv, m["cards"], since, m["chosen"], t - m["tc"] if m["chosen"] is not None else 0,
                              title="MELHORIA!", subtitle="Antes do chefão, escolha 1", y0=640)
        if self.finger.visible or self.finger.alpha > 0.05:
            self.finger.draw(cv)
        if self.result_t is not None:
            self.draw_result(cv, t - self.result_t)

    def draw_result(self, cv, since):
        blur_region(cv, 12, 0.5)
        rows = [((sp.BOSS, sp.B_DEFEATED), "Jiló Rei", "NOCAUTE", GOLD),
                ((sp.SLICE, sp.S_ANGRY, ORANGE), "Lançamentos", str(self.stats["launches"])),
                ((sp.PROP, sp.P_IMPACT), "Maior combo", f"x{max(self.stats['max_combo'], 2)}", GOLD),
                (hud.trophy_icon, "Troféus", "+28", GOLD)]

        def footer(yb):
            u = since - 1.6
            if u > 0:
                a = min(1.0, u / 0.3)
                cv.panel(W / 2 - 430, yb + 40, 860, 200, 36, (0.30, 0.12, 0.45), a, depth=8)
                cv.sprite(sp.SLICE, sp.S_HAPPY, W / 2 - 330, yb + 140, 140 * (0.8 + 0.2 * spring(u / 0.6)), rgb=TEAL,
                          alpha=a)
                cv.text("MVP: Fatia Saltitante", W / 2 + 60, yb + 105, 44, fill=GOLD, alpha=a, max_w=560)
                cv.text(f"{max(6, self.mvp['bounces'])} ricochetes · {max(2, self.mvp['kills'])} nocautes",
                        W / 2 + 60, yb + 170, 36, alpha=a, max_w=560)
            u2 = since - 2.4
            if u2 > 0:
                a = min(1.0, u2 / 0.3)
                cv.bar(W / 2 - 300, yb + 300, 600, 36, 0.86, GOLD, alpha=a)
                cv.text("Liga Prata → Ouro: faltam 32 troféus", W / 2, yb + 370, 38, alpha=a)
                hud.button(cv, W / 2, yb + 510, 560, 130, "PRÓXIMA LUTA", GOOD, a)

        hud.result_panel(cv, since, "VITÓRIA!", rows, GOLD, y=440, footer=footer)

    def summary(self):
        return dict(self.stats, upgrades=self.upgrades)


def script(d, g: Game):
    d.mark("prep")
    d.play_until(lambda: g.state == "fight", 6)
    d.play(2.4)                                     # automatic combat
    g.shot_plan = ["bomb", "bounce", "tank", "bounce", "bomb", "bounce", "tank"]
    g.start_aim()                                   # bomb into the crowd
    d.play_until(lambda: g.aim is None, 3)
    d.play(2.6)
    if g.alive(1):
        g.start_aim()                               # bouncer
        d.play_until(lambda: g.aim is None, 3)
    d.play_until(lambda: g.round_won, 9)
    d.play(1.4)
    g.open_upgrade()
    d.play_until(lambda: g.menu is None, 4)
    g.next_round()
    d.play(2.6)
    shots = 0
    while g.boss is not None and not g.boss.dead and shots < 7:
        if g.charges > 0:
            g.start_aim()
            d.play_until(lambda: g.aim is None, 3)
            shots += 1
        d.play_until(lambda: g.boss.dead, 2.3)
    d.play_until(lambda: g.round_won, 6)
    d.play(1.8)
    g.result_t = g.real
    d.mark("result")
    d.play(5.4)


def probe(g: Game) -> str:
    b = g.boss
    return (f"state {g.state} round {g.round} mine {[int(x.hp) for x in g.alive(0)]} foes {len(g.alive(1))} "
            f"charges {g.charges}" + (f" boss {b.hp:.0f}" if b else ""))
