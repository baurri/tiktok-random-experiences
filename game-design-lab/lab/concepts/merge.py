"""CONCEITO E — Quiabo Merge (referências: Suika Game, puzzles de fusão com física).

One finger slides the next piece along the top of the jar and lets go. Two equal pieces
that touch fuse into the next one. The ladder keeps every character intact: okra slices
recolored by rarity (as in the TikTok videos) -> two turquoise slices make a Mini
Quiabo -> two Mini Quiabos make the Quiabo Mocassim -> two of him make the legendary
skateboard Quiabo (the logo pose). A permanent collection fills as tiers are discovered.

Experimental twist: the Maxixe invasor drops now and then, never fuses, and only leaves
when a fusion happens touching it (it pops, often starting a chain reaction).
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from engine import sprites as sp

from .. import hud
from ..director import Game as BaseGame, approach, clamp, fmt_int
from ..gfx import (BAD, GOLD, GOOD, H, INK, OKRA, ORANGE, PINK, PURPLE, TAU, TEAL, W, WHITE, YELLOW, Canvas,
                   blur_region, brand_backdrop, lift, panel, rounded, shade, spring)

PARAMS = {
    "seed": 8,
    "jar": [150, 600, 930, 1660],       # inner x0 y0 x1 y1
    "danger_y": 760,
    "gravity": 2600.0,
    "drop_every": 0.8,                 # seconds between drops (human pace)
    "maxixe_every": 11,                 # every N drops an invader falls
    "substeps": 4,
}
AUDIO = {"bpm": 112.0, "music_level": 0.85}

# tier: (name, radius, kind, pose, color)
TIERS = [
    ("Fatia Verde", 44, sp.SLICE, sp.S_NEUTRAL, OKRA),
    ("Fatia Amarela", 57, sp.SLICE, sp.S_HAPPY, YELLOW),
    ("Fatia Laranja", 71, sp.SLICE, sp.S_CONFIDENT, ORANGE),
    ("Fatia Rosa", 87, sp.SLICE, sp.S_HAPPY, PINK),
    ("Fatia Roxa", 104, sp.SLICE, sp.S_CONFIDENT, (0.62, 0.36, 0.95)),
    ("Fatia Turquesa", 122, sp.SLICE, sp.S_HAPPY, TEAL),
    ("Mini Quiabo", 144, sp.MINI, sp.M_CHEER, (0.35, 0.75, 0.35)),
    ("Quiabo Mocassim", 168, sp.HERO, sp.H_PEACE, (0.62, 0.40, 0.95)),
    ("Quiabo Lendário", 194, sp.HERO, sp.H_SKATE, GOLD),
]
POINTS = [1, 3, 6, 10, 15, 21, 28, 36, 45, 55]
MAXIXE_R = 56


class Game(BaseGame):
    def __init__(self, params):
        super().__init__(params)
        n = 0
        self.X = np.zeros(n)
        self.Y = np.zeros(n)
        self.PX = np.zeros(n)
        self.PY = np.zeros(n)
        self.R = np.zeros(n)
        self.RT = np.zeros(n)
        self.T = np.zeros(n, int)            # tier (-1 = maxixe)
        self.AGE = np.zeros(n)
        self.ID = np.zeros(n, int)
        self.next_id = 0
        self.score = 0
        self.best = 1420
        self.drops = 0
        self.queue = [self.roll() for _ in range(2)]
        self.hold_x = W / 2
        self.drop_cd = 0.6
        self.found = {0, 1, 2, 3}             # droppable tiers start in the collection
        self.combo = 0
        self.combo_t = -9.0
        self.combo_show = None
        self.discover = None
        self.danger = 0.0
        self.over_t = None
        self.finger = hud.Finger()
        self.finger.visible = True
        self.glide = hud.Glide(W / 2, 470)
        self.target_x = W / 2
        self.result_t = None
        self.banner = None
        self.merges = 0
        self.max_chain = 0
        self.saved = False
        self.auto = True
        self.pops: list[list] = []
        self.noise = 9.0                     # how imprecise the simulated thumb is

    # ------------------------------------------------------------- pieces
    def roll(self):
        if self.drops and self.drops % self.p["maxixe_every"] == self.p["maxixe_every"] - 1:
            return -1
        return int(self.rng.choice([0, 0, 0, 1, 1, 1, 2, 2, 3]))

    def radius(self, tier):
        return MAXIXE_R if tier < 0 else TIERS[tier][1]

    def add(self, x, y, tier, r0=None, vy=0.0):
        r = self.radius(tier)
        self.X = np.append(self.X, x)
        self.Y = np.append(self.Y, y)
        self.PX = np.append(self.PX, x)
        self.PY = np.append(self.PY, y - vy / 240)
        self.R = np.append(self.R, r if r0 is None else r0)
        self.RT = np.append(self.RT, r)
        self.T = np.append(self.T, tier)
        self.AGE = np.append(self.AGE, 0.0)
        self.ID = np.append(self.ID, self.next_id)
        self.next_id += 1

    def remove(self, idx):
        keep = np.ones(len(self.X), bool)
        keep[list(idx)] = False
        for name in ("X", "Y", "PX", "PY", "R", "RT", "T", "AGE", "ID"):
            setattr(self, name, getattr(self, name)[keep])

    # ------------------------------------------------------------- physics
    def physics(self, dt):
        p = self.p
        x0, y0, x1, y1 = p["jar"]
        sub = p["substeps"]
        h = dt / sub
        g = p["gravity"]
        for _ in range(sub):
            if not len(self.X):
                return
            self.R += (self.RT - self.R) * min(1.0, h * 14)
            vx = (self.X - self.PX) * 0.995
            vy = (self.Y - self.PY) * 0.995
            self.PX, self.PY = self.X.copy(), self.Y.copy()
            self.X += vx
            self.Y += vy + g * h * h
            for _ in range(2):
                self.collide()
            r = self.R
            self.X = np.clip(self.X, x0 + r, x1 - r)
            below = self.Y > y1 - r
            self.Y = np.where(below, y1 - r, self.Y)
            # floor friction
            self.PX = np.where(below, self.X + (self.PX - self.X) * 0.6, self.PX)
        self.AGE += dt

    def collide(self):
        X, Y, R = self.X, self.Y, self.R
        n = len(X)
        if n < 2:
            return
        dx = X[None, :] - X[:, None]
        dy = Y[None, :] - Y[:, None]
        d = np.sqrt(dx * dx + dy * dy) + 1e-6
        ov = (R[:, None] + R[None, :]) - d
        np.fill_diagonal(ov, -1)
        m = ov > 0
        if not m.any():
            return
        mass = R * R
        w = mass[None, :] / (mass[:, None] + mass[None, :])      # i moves by j's share
        corr = np.where(m, ov * w / d * 0.5, 0.0)
        self.X = X - (dx * corr).sum(1)
        self.Y = Y - (dy * corr).sum(1)

    def merges_step(self):
        X, Y, R, T = self.X, self.Y, self.R, self.T
        n = len(X)
        if n < 2:
            return
        dx = X[None, :] - X[:, None]
        dy = Y[None, :] - Y[:, None]
        d = np.sqrt(dx * dx + dy * dy)
        touch = d < (R[:, None] + R[None, :] + 3)
        same = (T[:, None] == T[None, :]) & (T[:, None] >= 0) & (T[:, None] < len(TIERS) - 1)
        ok = touch & same & np.triu(np.ones((n, n), bool), 1)
        ok &= (self.AGE[:, None] > 0.04) & (self.AGE[None, :] > 0.04)
        pairs = np.argwhere(ok)
        used = set()
        out = []
        for i, j in pairs:
            if i in used or j in used:
                continue
            used.update((i, j))
            out.append((i, j))
        if not out:
            return
        removed = set()
        births = []
        for i, j in out:
            tier = int(T[i]) + 1
            x, y = (X[i] + X[j]) / 2, (Y[i] + Y[j]) / 2
            removed.update((i, j))
            # invaders touching the fusion pop
            for k in np.nonzero(T < 0)[0]:
                for a in (i, j):
                    if math.hypot(X[k] - X[a], Y[k] - Y[a]) < R[k] + R[a] + 10:
                        removed.add(k)
                        self.pops.append([X[k], Y[k], 0.0])
                        self.score += 25
                        if not self.silent:
                            self.fx.float.add(X[k], Y[k] - 60, "+25", GOLD, 56)
                            self.fx.stamps.impact(X[k], Y[k], 200, 0.25)
                            self.sound("boom_small", 0.7, X[k])
                            self.d.mark("invader_pop")
            births.append((x, y, tier, (R[i] + R[j]) * 0.42))
        self.remove(removed)
        for x, y, tier, r0 in births:
            self.add(x, y, tier, r0=max(r0, self.radius(tier) * 0.7), vy=-120)
            self.on_merge(x, y, tier)

    def on_merge(self, x, y, tier):
        self.merges += 1
        self.score += POINTS[tier]
        if self.real - self.combo_t < 0.9:
            self.combo += 1
        else:
            self.combo = 1
        self.combo_t = self.real
        self.max_chain = max(self.max_chain, self.combo)
        if self.silent:
            if tier not in self.found:
                self.found.add(tier)
            return
        col = TIERS[tier][4]
        r = self.radius(tier)
        self.fx.rings.add(x, y, r * 0.5, r * 1.9, lift(col, 0.3), 0.35, 14)
        self.fx.parts.burst(self.rng, x, y, 10 + tier * 2, [col, WHITE, GOLD], speed=(250, 700), up=200,
                            life=(0.3, 0.7))
        self.fx.float.add(x, y - r - 20, f"+{POINTS[tier]}", WHITE, 46 + tier * 3, life=0.7)
        self.sound("merge", 0.7, x, semis=tier * 2 + min(self.combo - 1, 6))
        self.sound("pop", 0.4, x, semis=tier)
        if tier >= 5:
            self.fx.shake.add(0.2 + 0.08 * tier)
            self.fx.hitstop(0.05 + 0.02 * tier)
        if self.combo >= 2:
            self.combo_show = (self.combo, self.real)
            if self.combo >= 3:
                self.sound("chest", 0.5)
        if tier not in self.found:
            self.found.add(tier)
            self.discover = (tier, self.real)
            self.sound("unlock", 0.9)
            self.fx.flash.hit(0.4, lift(col, 0.5))
            self.d.mark(f"discover_{tier}")

    # ------------------------------------------------------------- AI
    def choose_x(self, tier):
        """Human-like aim: land on an equal piece if one is reachable from above, else keep
        small pieces away from the big ones and the stack low."""
        x0, y0, x1, y1 = self.p["jar"]
        r = self.radius(tier)
        best, bx = -1e9, W / 2
        for x in np.linspace(x0 + r, x1 - r, 34):
            # first piece hit when falling at x
            if len(self.X):
                horiz = np.abs(self.X - x) < (self.R + r)
                if horiz.any():
                    tops = self.Y - np.sqrt(np.maximum(0, (self.R + r) ** 2 - (self.X - x) ** 2))
                    tops = np.where(horiz, tops, 1e9)
                    k = int(np.argmin(tops))
                    land_y = tops[k]
                    under = self.T[k]
                else:
                    land_y, under = y1 - r, None
            else:
                land_y, under = y1 - r, None
            s = land_y * 0.02                                    # prefer low
            if under is not None:
                if tier >= 0 and under == tier:
                    s += 60
                elif tier >= 0 and under >= 0 and abs(under - tier) == 1:
                    s += 8
                elif tier >= 0 and under >= 0 and under > tier + 2:
                    s -= 10
                if tier < 0 and under >= 0:                       # invader: next to a pair about to fuse
                    near = np.abs(self.X - x) < 220
                    tiers = self.T[near]
                    if len(tiers) and len(set(tiers.tolist())) < len(tiers):
                        s += 12
            s += self.rng.normal(0, self.noise)
            if s > best:
                best, bx = s, x
        return float(bx)

    # ------------------------------------------------------------- update
    def update(self, dt):
        if self.over_t is not None:
            self.physics(dt)
            return
        self.physics(dt)
        self.merges_step()
        for pp in self.pops:
            pp[2] += dt
        self.pops = [pp for pp in self.pops if pp[2] < 0.5]
        # danger: a settled piece above the line
        if len(self.X):
            top = self.Y - self.R
            over = (top < self.p["danger_y"]) & (self.AGE > 1.2)
            if over.any():
                self.danger += dt
                if self.danger > 0.5 and not self.silent and int(self.real * 3) != int((self.real - dt) * 3):
                    self.sound("beep", 0.5)
            else:
                if self.danger > 1.0 and not self.silent and not self.saved:
                    self.saved = True
                    self.banner = ("UFA!", self.real, GOOD)
                    self.sound("select", 0.8)
                    self.d.mark("saved")
                self.danger = max(0.0, self.danger - dt * 2)
            if self.danger > 3.0 and self.allow_over:
                self.game_over()
        # dropping
        self.drop_cd -= dt
        if self.auto and self.drop_cd <= 0.25 and not getattr(self, "aimed", False):
            self.target_x = self.choose_x(self.queue[0])
            self.aimed = True
        if self.auto and self.drop_cd <= 0:
            self.drop()

    allow_over = False

    def drop(self):
        tier = self.queue.pop(0)
        self.queue.append(self.roll())
        self.add(self.hold_x, 500, tier, vy=200)
        self.drops += 1
        self.drop_cd = self.p["drop_every"]
        self.aimed = False
        self.sound("tap", 0.35, self.hold_x)
        if not self.silent:
            self.finger.tap(self.hold_x, 470)
            if tier < 0:
                self.banner = ("MAXIXE INVASOR!", self.real, BAD)
                self.sound("roar", 0.5)
                self.d.mark("invader")

    def game_over(self):
        self.over_t = self.real
        self.sound("lose", 0.8)
        self.fx.shake.add(0.5)
        self.fx.flash.hit(0.4, BAD)
        self.d.mark("game_over")

    def ui(self, dt):
        self.finger.update(dt)
        # the held piece follows the finger at a human speed
        self.hold_x = approach(self.hold_x, self.target_x, 9.0, dt)
        self.finger.point(self.hold_x + 18, 470 + 70, down=True)

    def after_skip(self):
        self.fx = type(self.fx)(self.rng)
        self.pops.clear()

    def intensity(self):
        return min(1.0, 0.35 + self.danger * 0.25 + len(self.X) / 80)

    # ------------------------------------------------------------- draw
    def render(self, cv: Canvas):
        bg = brand_backdrop("bg_vinho", cv.k, 0.5)
        cv.begin(bg)
        ctx = cv.ctx
        sx, sy = self.fx.shake.offset()
        ctx.save()
        ctx.translate(sx, sy)
        self.draw_jar_back(cv)
        self.draw_pieces(cv)
        self.draw_jar_front(cv)
        self.draw_held(cv)
        self.fx.draw_world(cv)
        self.fx.draw_floaters(cv)
        ctx.restore()
        self.draw_hud(cv)
        self.fx.flash.draw(cv)

    def jar_path(self, ctx, pad=0):
        x0, y0, x1, y1 = self.p["jar"]
        r = 60
        ctx.new_path()
        ctx.move_to(x0 - pad, y0 - 70)
        ctx.line_to(x0 - pad, y1 + pad - r)
        ctx.arc_negative(x0 - pad + r, y1 + pad - r, r, math.pi, math.pi / 2)
        ctx.line_to(x1 + pad - r, y1 + pad)
        ctx.arc_negative(x1 + pad - r, y1 + pad - r, r, math.pi / 2, 0)
        ctx.line_to(x1 + pad, y0 - 70)

    def draw_jar_back(self, cv):
        ctx = cv.ctx
        x0, y0, x1, y1 = self.p["jar"]
        self.jar_path(ctx)
        ctx.close_path()
        ctx.set_source_rgba(0.08, 0.03, 0.10, 0.55)
        ctx.fill()
        # danger line
        dy = self.p["danger_y"]
        a = 0.45 + (0.5 * (0.5 + 0.5 * math.sin(self.real * 14)) if self.danger > 0.3 else 0)
        ctx.move_to(x0, dy)
        ctx.line_to(x1, dy)
        ctx.set_dash([18, 14])
        ctx.set_source_rgba(*BAD, a)
        ctx.set_line_width(5)
        ctx.stroke()
        ctx.set_dash([])
        if self.danger > 0.3:
            g = cairo.LinearGradient(0, y0 - 60, 0, dy + 80)
            g.add_color_stop_rgba(0, 1, 0.1, 0.15, 0.0)
            g.add_color_stop_rgba(1, 1, 0.1, 0.15, 0.18 * min(1.0, self.danger))
            ctx.rectangle(x0, y0 - 60, x1 - x0, dy - y0 + 140)
            ctx.set_source(g)
            ctx.fill()

    def draw_jar_front(self, cv):
        ctx = cv.ctx
        self.jar_path(ctx, 10)
        ctx.set_source_rgba(*INK, 0.95)
        ctx.set_line_width(16)
        ctx.stroke_preserve()
        ctx.set_source_rgba(1, 1, 1, 0.55)
        ctx.set_line_width(5)
        ctx.stroke()
        x0, y0, x1, y1 = self.p["jar"]
        rounded(ctx, x0 + 24, y0 + 40, 26, y1 - y0 - 160, 13)          # glass shine
        ctx.set_source_rgba(1, 1, 1, 0.08)
        ctx.fill()

    def draw_piece(self, cv, x, y, r, tier, angle=0.0, alpha=1.0, flash=0.0):
        if tier < 0:
            cv.sprite(sp.MAXIXE, sp.X_LAUGH, x, y, r * 2.5, alpha=alpha, angle=angle * 0.3, flash=flash)
            return
        name, _, kind, pose, col = TIERS[tier]
        if kind == sp.SLICE:
            cv.sprite(sp.SLICE, pose, x, y, r * 2.25, rgb=col, alpha=alpha, angle=angle, flash=flash)
            return
        ctx = cv.ctx
        if tier == len(TIERS) - 1:
            cv.disc(x, y, r * 1.18, GOLD, 0.25 * alpha * (0.7 + 0.3 * math.sin(self.real * 6)))
        g = cairo.RadialGradient(x - r * 0.3, y - r * 0.4, r * 0.1, x, y, r)
        g.add_color_stop_rgba(0, *lift(col, 0.45), 0.95 * alpha)
        g.add_color_stop_rgba(1, *shade(col, 0.7), 0.95 * alpha)
        ctx.arc(x, y, r, 0, TAU)
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, alpha)
        ctx.set_line_width(6)
        ctx.stroke()
        ctx.save()
        ctx.arc(x, y, r - 3, 0, TAU)
        ctx.clip()
        cv.sprite(kind, pose, x, y + r * 0.08, r * 1.75, alpha=alpha,
                  angle=0.08 * math.sin(self.real * 2.5 + x * 0.01))          # characters stay upright
        ctx.restore()
        ctx.arc(x - r * 0.35, y - r * 0.45, r * 0.22, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, 0.35 * alpha)
        ctx.fill()

    def draw_pieces(self, cv):
        for i in range(len(self.X)):
            ang = (self.X[i] * 0.01 + self.ID[i]) * 0.6 + math.sin(self.real * 2 + self.ID[i]) * 0.05
            fl = max(0.0, 1 - self.AGE[i] / 0.15) if self.AGE[i] < 0.15 and self.T[i] >= 0 else 0.0
            self.draw_piece(cv, self.X[i], self.Y[i], self.R[i], int(self.T[i]), ang, flash=fl * 0.6)
        for x, y, age in self.pops:
            u = age / 0.5
            cv.sprite(sp.MAXIXE, sp.X_KO, x, y - 200 * u, MAXIXE_R * 2.5, alpha=1 - u, angle=u * 6)

    def draw_held(self, cv):
        if self.over_t is not None or self.result_t is not None:
            return
        tier = self.queue[0]
        r = self.radius(tier)
        x = self.hold_x
        ctx = cv.ctx
        x0, y0, x1, y1 = self.p["jar"]
        ctx.move_to(x, 470 + r)
        ctx.line_to(x, y1)
        ctx.set_dash([6, 18])
        ctx.set_source_rgba(1, 1, 1, 0.35)
        ctx.set_line_width(5)
        ctx.stroke()
        ctx.set_dash([])
        if self.drop_cd < self.p["drop_every"] - 0.15:
            self.draw_piece(cv, x, 470, r, tier, math.sin(self.real * 3) * 0.1)

    def draw_hud(self, cv):
        t = self.real
        ctx = cv.ctx
        cv.panel(40, 60, 420, 120, 36, (0.13, 0.07, 0.22), 0.95, gloss=False, depth=6, rim_w=4)
        cv.text("PONTOS", 90, 95, 30, align="left", fill=(0.8, 0.8, 0.9))
        cv.text(fmt_int(self.score), 90, 142, 60, align="left", fill=GOLD)
        cv.panel(W - 460, 60, 420, 120, 36, (0.13, 0.07, 0.22), 0.95, gloss=False, depth=6, rim_w=4)
        cv.text("RECORDE", W - 410, 95, 30, align="left", fill=(0.8, 0.8, 0.9))
        cv.text(fmt_int(max(self.best, self.score)), W - 410, 142, 52, align="left")
        hud.trophy_icon(cv, W - 100, 120, 80)
        # next piece
        cv.text("PRÓXIMA", W - 120, 230, 30, fill=(0.85, 0.85, 0.95))
        cv.disc(W - 120, 300, 56, (0.13, 0.07, 0.22), 0.9)
        cv.ring(W - 120, 300, 56, INK, 1, 5)
        nt = self.queue[1]
        self.draw_piece(cv, W - 120, 300, min(42, self.radius(nt)), nt)
        # collection ladder
        cv.text("COLEÇÃO", 110, 230, 30, fill=(0.85, 0.85, 0.95))
        for i in range(len(TIERS)):
            x = 90 + i * 84
            y = 300
            if i > 7:
                x, y = 90 + (i - 8) * 84, 380
            found = i in self.found
            cv.disc(x, y, 36, (0.13, 0.07, 0.22), 0.9)
            cv.ring(x, y, 36, GOLD if found else (0.4, 0.35, 0.5), 1, 4)
            if found:
                self.draw_piece(cv, x, y, 28, i)
            else:
                cv.text("?", x, y + 2, 40, fill=(0.5, 0.45, 0.6))
        if self.combo_show:
            n, t0 = self.combo_show
            if t - t0 < 1.0:
                hud.popup_banner(cv, f"COMBO x{n}!", t - t0, y=520, color=GOLD, size=90, dur=1.0)
        if self.danger > 0.4 and self.over_t is None:
            a = 0.6 + 0.4 * math.sin(t * 14)
            cv.text("PERIGO!", W / 2, 690, 80, fill=BAD, alpha=a, scale=1 + 0.05 * math.sin(t * 14))
        if self.banner:
            text, t0, col = self.banner
            hud.popup_banner(cv, text, t - t0, y=H * 0.47, color=col, size=96)
        if self.discover:
            tier, t0 = self.discover
            since = t - t0
            if since < 2.2:
                a = min(1.0, since / 0.15) * min(1.0, (2.2 - since) / 0.3)
                yy = 1760
                cv.panel(W / 2 - 400, yy - 85, 800, 170, 40, (0.30, 0.12, 0.45), a, depth=8)
                self.draw_piece(cv, W / 2 - 300, yy, 62 * (0.7 + 0.3 * spring(since / 0.6)), tier, alpha=a)
                cv.text("NOVO NA COLEÇÃO!", W / 2 + 60, yy - 30, 46, fill=GOLD, alpha=a, max_w=560)
                cv.text(TIERS[tier][0], W / 2 + 60, yy + 32, 44, alpha=a, max_w=560)
        if self.result_t is None and self.over_t is None:
            self.finger.draw(cv)
        if self.over_t is not None and self.result_t is None:
            hud.popup_banner(cv, "TRANSBORDOU!", t - self.over_t, y=H * 0.45, color=BAD, size=110, dur=2.0)
        if self.result_t is not None:
            self.draw_result(cv, t - self.result_t)

    def draw_result(self, cv, since):
        blur_region(cv, 12, 0.5)
        top = max(self.found)
        rows = [((sp.PROP, sp.P_TROPHY), "Pontos", fmt_int(self.score), GOLD),
                ((sp.SLICE, sp.S_HAPPY, YELLOW), "Fusões", str(self.merges)),
                ((sp.PROP, sp.P_IMPACT), "Maior combo", f"x{self.max_chain}"),
                ((TIERS[top][2], TIERS[top][3], TIERS[top][4]) if TIERS[top][2] in (sp.SLICE, sp.MINI)
                 else (TIERS[top][2], TIERS[top][3]), "Maior peça", TIERS[top][0], GOLD)]

        def footer(yb):
            u = since - 1.5
            if u > 0:
                a = min(1.0, u / 0.3)
                hud.popup_banner(cv, "NOVO RECORDE!", u, y=yb + 90, color=GOLD, size=90, dur=99)
                cv.text(f"Coleção {len(self.found)}/{len(TIERS)} · falta o Quiabo Lendário", W / 2, yb + 180, 38,
                        alpha=a)
            u2 = since - 2.3
            if u2 > 0:
                a = min(1.0, u2 / 0.3)
                cv.panel(W / 2 - 430, yb + 240, 860, 150, 36, (0.45, 0.30, 0.10), a, depth=8)
                cv.sprite(sp.SLICE, sp.S_CONFIDENT, W / 2 - 340, yb + 315, 110, rgb=GOLD, alpha=a)
                cv.text("EVENTO DA SEMANA", W / 2 + 50, yb + 285, 40, fill=GOLD, alpha=a)
                cv.text("Fatia Dourada vale x3", W / 2 + 50, yb + 345, 38, alpha=a)
                hud.button(cv, W / 2, yb + 500, 560, 130, "JOGAR DE NOVO", GOOD, a)

        hud.result_panel(cv, since, "FIM DE JOGO", rows, GOLD, y=420, footer=footer)

    def summary(self):
        return {"score": self.score, "merges": self.merges, "found": sorted(self.found), "drops": self.drops,
                "max_chain": self.max_chain}


def script(d, g: Game):
    d.mark("start")
    d.play(16.0)
    g.silent = True
    t0 = g.real
    while g.real - t0 < 80:
        g.tick(1 / 60)
    g.silent = False
    g.after_skip()
    d.cuts.append({"video_t": round(d.vt, 2), "skipped": 80, "label": "+1:20"})
    d.sound("whoosh", 0.9)
    d.cut_card = {"t0": d.vt, "label": "+1:20", "dur": 0.9}
    d.mark("late_game")
    d.play(20.0)
    g.allow_over = True
    d.play_until(lambda: g.over_t is not None, 14)
    d.play(1.8)
    g.result_t = g.real
    d.mark("result")
    d.play(5.6)


def probe(g: Game) -> str:
    top = (g.Y - g.R).min() if len(g.X) else 0
    return (f"n {len(g.X)} score {g.score} found {sorted(g.found)} top {top:.0f} danger {g.danger:.1f} "
            f"chain {g.max_chain} drops {g.drops}")
