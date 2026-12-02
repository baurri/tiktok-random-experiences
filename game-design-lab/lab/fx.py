"""Game-feel effects: particles, damage numbers, shockwave rings, comic impacts,
screen shake (trauma model), white flash and hit-stop. All in world coordinates;
everything advances with the game clock (frozen during hit-stop / menus)."""
from __future__ import annotations

import math

import cairo
import numpy as np

from engine import sprites as sp

from .gfx import BAD, GOLD, INK, TAU, WHITE, Canvas


class Particles:
    """Confetti, sparks and dots. Columns: x y vx vy age life size r g b kind spin grav."""

    N = 13

    def __init__(self, cap: int = 700):
        self.p = np.zeros((0, self.N))
        self.cap = cap

    def burst(self, rng, x, y, n, colors, speed=(200, 600), life=(0.35, 0.8), size=(6, 12), kind=0,
              up=0.0, grav=900.0, spread=TAU, angle=0.0):
        """kind 0 confetti, 1 spark (stretched along velocity), 2 round dot."""
        if n <= 0:
            return
        a = angle + rng.uniform(-spread / 2, spread / 2, n)
        s = rng.uniform(*speed, n)
        cols = np.array([colors[i] for i in rng.integers(0, len(colors), n)], float)
        new = np.column_stack([np.full(n, x), np.full(n, y), np.cos(a) * s, np.sin(a) * s - up,
                               np.zeros(n), rng.uniform(*life, n), rng.uniform(*size, n),
                               cols, np.full(n, kind), rng.uniform(-10, 10, n), np.full(n, grav)])
        self.p = np.vstack([self.p, new])[-self.cap:]

    def update(self, dt):
        if not len(self.p):
            return
        p = self.p
        p[:, 4] += dt
        p[:, 3] += p[:, 12] * dt
        drag = np.where(p[:, 10] == 1, 0.90, 0.97) ** (dt * 60)
        p[:, 2] *= drag
        p[:, 3] *= drag
        p[:, 0] += p[:, 2] * dt
        p[:, 1] += p[:, 3] * dt
        self.p = p[p[:, 4] < p[:, 5]]

    def draw(self, cv: Canvas):
        ctx = cv.ctx
        for row in self.p:
            x, y, vx, vy, age, life, size, r, g, b, kind, spin, _ = row
            u = age / life
            a = min(1.0, (1 - u) * 1.8)
            if kind == 1:
                sp_ = math.hypot(vx, vy)
                ln = min(60.0, sp_ * 0.045) + size
                ang = math.atan2(vy, vx)
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(ang)
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.set_line_width(size * (1 - u * 0.6))
                ctx.move_to(-ln, 0)
                ctx.line_to(0, 0)
                ctx.set_source_rgba(r, g, b, a)
                ctx.stroke()
                ctx.restore()
            elif kind == 2:
                ctx.arc(x, y, size * (1 - 0.5 * u), 0, TAU)
                ctx.set_source_rgba(r, g, b, a)
                ctx.fill()
            else:
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(spin * age)
                s = size * (0.7 + 0.3 * (1 - u))
                ctx.rectangle(-s, -s * 0.55, 2 * s, 1.1 * s)
                ctx.set_source_rgba(r, g, b, a)
                ctx.fill_preserve()
                ctx.set_source_rgba(*INK, 0.4 * a)
                ctx.set_line_width(1.5)
                ctx.stroke()
                ctx.restore()


class Floaters:
    """Rising numbers / words: damage, +XP, COMBO, CRIT."""

    def __init__(self, cap=90):
        self.items: list[list] = []
        self.cap = cap

    def add(self, x, y, text, color=WHITE, size=44, life=0.8, rise=110, pop=0.45, vx=0.0):
        self.items.append([x, y, str(text), color, size, 0.0, life, rise, pop, vx])
        if len(self.items) > self.cap:
            self.items = self.items[-self.cap:]

    def update(self, dt):
        for it in self.items:
            it[5] += dt
        self.items = [it for it in self.items if it[5] < it[6]]

    def draw(self, cv: Canvas):
        for x, y, text, col, size, age, life, rise, pop, vx in self.items:
            u = age / life
            yy = y - rise * (1 - (1 - u) ** 2)
            a = 1.0 if u < 0.6 else max(0.0, (1 - u) / 0.4)
            cv.text(text, x + vx * age, yy, size, fill=col, alpha=a, scale=1 + pop * math.exp(-age * 12))


class Rings:
    """Expanding shockwave rings."""

    def __init__(self):
        self.items: list[list] = []

    def add(self, x, y, r0, r1, color=WHITE, life=0.35, width=10.0, fill=0.0):
        self.items.append([x, y, r0, r1, color, 0.0, life, width, fill])

    def update(self, dt):
        for it in self.items:
            it[5] += dt
        self.items = [it for it in self.items if it[5] < it[6]]

    def draw(self, cv: Canvas):
        ctx = cv.ctx
        for x, y, r0, r1, col, age, life, wd, fill in self.items:
            u = age / life
            e = 1 - (1 - u) ** 3
            r = r0 + (r1 - r0) * e
            if fill:
                ctx.arc(x, y, r, 0, TAU)
                ctx.set_source_rgba(*col, fill * (1 - u))
                ctx.fill()
            ctx.new_path()
            ctx.arc(x, y, r, 0, TAU)
            ctx.set_line_width(max(1.0, wd * (1 - u)))
            ctx.set_source_rgba(*col, (1 - u) ** 1.2)
            ctx.stroke()


class Stamps:
    """Short sprite effects: comic impact star, "puf" cloud, dizzy stars, coin pops."""

    def __init__(self):
        self.items: list[list] = []

    def add(self, kind, x, y, size, life=0.3, grow=0.6, spin=0.0, alpha=1.0, pose=None):
        self.items.append([kind, x, y, size, 0.0, life, grow, spin, alpha, pose])

    def impact(self, x, y, size=140, life=0.22):
        self.add("impact", x, y, size, life, 0.6, 7.0)

    def puff(self, x, y, size=110, life=0.4):
        self.add("puff", x, y, size, life, 0.7, 0.0, 0.85)

    def update(self, dt):
        for it in self.items:
            it[4] += dt
        self.items = [it for it in self.items if it[4] < it[5]][-60:]

    def draw(self, cv: Canvas):
        for kind, x, y, size, age, life, grow, spin, alpha, pose in self.items:
            u = age / life
            if kind == "impact":
                cv.sprite(sp.PROP, sp.P_IMPACT, x, y, size * (0.6 + grow * u), alpha=alpha * (1 - u),
                          angle=spin * (x * 0.01 + age))
            elif kind == "puff":
                cv.sprite(sp.PROP, sp.P_PUFF, x, y, size * (0.5 + grow * u), alpha=alpha * (1 - u) ** 1.5)
            elif kind == "dizzy":
                cv.sprite(sp.PROP, sp.P_DIZZY, x, y, size, alpha=alpha * min(1.0, (1 - u) * 3),
                          angle=0.3 * math.sin(age * 9))
            elif kind == "sprite":
                k_, p_ = pose
                cv.sprite(k_, p_, x, y, size * (1 + grow * u), alpha=alpha * (1 - u))


class Shake:
    """Trauma-based camera shake (shake = trauma^2): small hits add a little,
    explosions a lot; decays smoothly."""

    def __init__(self, seed=0, max_offset=26.0):
        self.trauma = 0.0
        self.max = max_offset
        self.t = seed * 13.7

    def add(self, amount):
        self.trauma = min(1.0, self.trauma + amount)

    def update(self, dt):
        self.t += dt
        self.trauma = max(0.0, self.trauma - dt * 1.8)

    def offset(self):
        s = self.trauma ** 2 * self.max
        if s < 0.3:
            return 0.0, 0.0
        q = self.t * 47
        return s * (math.sin(q) * 0.6 + math.sin(q * 2.13 + 1.1) * 0.4), \
            s * (math.cos(q * 1.37) * 0.6 + math.sin(q * 2.71 + 2.3) * 0.4)


class Flash:
    def __init__(self):
        self.a = 0.0
        self.color = WHITE

    def hit(self, a=0.6, color=WHITE):
        if a >= self.a:
            self.color = color
        self.a = max(self.a, a)

    def update(self, dt):
        self.a = max(0.0, self.a - dt * 4.0)

    def draw(self, cv: Canvas):
        cv.fill_screen(self.color, self.a)


class Juice:
    """Bundle of every effect a game scene uses, plus hit-stop and slow-motion requests."""

    def __init__(self, rng):
        self.rng = rng
        self.parts = Particles()
        self.float = Floaters()
        self.rings = Rings()
        self.stamps = Stamps()
        self.shake = Shake(int(rng.integers(1000)))
        self.flash = Flash()
        self.freeze = 0.0               # hit-stop seconds left (game clock frozen)

    def hitstop(self, seconds):
        self.freeze = max(self.freeze, seconds)

    def update(self, dt):
        self.parts.update(dt)
        self.float.update(dt)
        self.rings.update(dt)
        self.stamps.update(dt)

    def update_screen(self, dt):
        """Shake/flash run on real time (they keep moving during hit-stop)."""
        self.shake.update(dt)
        self.flash.update(dt)

    def draw_world(self, cv: Canvas):
        self.rings.draw(cv)
        self.parts.draw(cv)
        self.stamps.draw(cv)

    def draw_floaters(self, cv: Canvas):
        self.float.draw(cv)

    def kill_burst(self, x, y, colors, big=False):
        r = self.rng
        self.parts.burst(r, x, y, 14 if big else 7, colors, speed=(220, 620), life=(0.3, 0.6), size=(5, 10),
                         kind=0, up=120)
        self.parts.burst(r, x, y, 6 if big else 3, [(1, 1, 1)], speed=(400, 900), life=(0.12, 0.25),
                         size=(4, 7), kind=1, grav=0)
        self.stamps.puff(x, y, 120 if big else 80)


def damage_color(crit: bool):
    return GOLD if crit else WHITE


def hurt_color():
    return BAD
