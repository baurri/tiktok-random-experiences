"""HUD pieces in the studio's game look (Lilita One labels, ink rims, glossy panels)
and the simulated finger that shows how the player would be touching the screen."""
from __future__ import annotations

import math

import cairo

from engine import sprites as sp

from .gfx import (BAD, GOLD, GOOD, H, INK, PINK, PURPLE, TAU, TEAL, W, WHITE, Canvas, ease_out, lift, panel,
                  rounded, shade, spring)

RARITY = {"comum": (0.55, 0.62, 0.72), "raro": (0.25, 0.55, 1.0), "épico": (0.68, 0.32, 0.95),
          "lendário": (1.0, 0.70, 0.12), "evolução": (1.0, 0.36, 0.55)}


# ------------------------------------------------------------------ finger
class Finger:
    """A discreet touch indicator. Modes:
    - joystick: floating stick (ring where the thumb went down + knob toward the drag);
    - pointer: a fingertip that glides to targets and taps / drags."""

    def __init__(self, x=W / 2, y=H * 0.8):
        self.x, self.y = x, y
        self.down = False
        self.ax, self.ay = x, y          # joystick anchor
        self.vx, self.vy = 0.0, 0.0      # joystick vector, |v| <= 1
        self.mode = "pointer"
        self.visible = True
        self.alpha = 0.0
        self.taps: list[list] = []       # x, y, age
        self.trail: list[tuple[float, float]] = []
        self.keep_trail = False

    def stick(self, ax, ay, vx, vy):
        self.mode = "joystick"
        self.down = True
        self.ax, self.ay = ax, ay
        m = math.hypot(vx, vy)
        if m > 1:
            vx, vy = vx / m, vy / m
        self.vx, self.vy = vx, vy
        self.x, self.y = ax + vx * 95, ay + vy * 95

    def point(self, x, y, down=None):
        self.mode = "pointer"
        self.x, self.y = x, y
        if down is not None:
            self.down = down
        if self.keep_trail and self.down:
            if not self.trail or math.hypot(self.trail[-1][0] - x, self.trail[-1][1] - y) > 6:
                self.trail.append((x, y))

    def tap(self, x=None, y=None):
        x = self.x if x is None else x
        y = self.y if y is None else y
        self.x, self.y = x, y
        self.taps.append([x, y, 0.0])

    def update(self, dt):
        target = 1.0 if self.visible else 0.0
        self.alpha += (target - self.alpha) * min(1.0, dt * 10)
        for t in self.taps:
            t[2] += dt
        self.taps = [t for t in self.taps if t[2] < 0.45]

    def draw(self, cv: Canvas):
        a = self.alpha
        if a < 0.02:
            return
        ctx = cv.ctx
        for x, y, age in self.taps:                         # tap ripple
            u = age / 0.45
            ctx.new_path()
            ctx.arc(x, y, 30 + 70 * ease_out(u), 0, TAU)
            ctx.set_source_rgba(1, 1, 1, 0.55 * (1 - u) * a)
            ctx.set_line_width(6 * (1 - u) + 1)
            ctx.stroke()
        if len(self.trail) > 1:                             # drawn path (route planning)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.move_to(*self.trail[0])
            for p in self.trail[1:]:
                ctx.line_to(*p)
            ctx.set_source_rgba(1, 1, 1, 0.22 * a)
            ctx.set_line_width(26)
            ctx.stroke_preserve()
            ctx.set_source_rgba(1, 1, 1, 0.65 * a)
            ctx.set_line_width(8)
            ctx.stroke()
        if self.mode == "joystick" and self.down:
            ctx.new_path()
            ctx.arc(self.ax, self.ay, 95, 0, TAU)
            ctx.set_source_rgba(1, 1, 1, 0.07 * a)
            ctx.fill_preserve()
            ctx.set_source_rgba(1, 1, 1, 0.30 * a)
            ctx.set_line_width(5)
            ctx.stroke()
            ctx.arc(self.x, self.y, 44, 0, TAU)
            ctx.set_source_rgba(1, 1, 1, 0.32 * a)
            ctx.fill_preserve()
            ctx.set_source_rgba(1, 1, 1, 0.55 * a)
            ctx.set_line_width(4)
            ctx.stroke()
            return
        # fingertip: soft shadowed disc, smaller and brighter when pressed
        r = 34 if self.down else 40
        ctx.arc(self.x + 4, self.y + 8, r, 0, TAU)
        ctx.set_source_rgba(0, 0, 0, 0.18 * a)
        ctx.fill()
        ctx.arc(self.x, self.y, r, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, (0.42 if self.down else 0.28) * a)
        ctx.fill_preserve()
        ctx.set_source_rgba(1, 1, 1, 0.7 * a)
        ctx.set_line_width(4)
        ctx.stroke()


class Glide:
    """Moves a value toward targets at a human speed (px/s), easing in/out."""

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.tx, self.ty = x, y
        self.sx, self.sy = x, y
        self.u = 1.0
        self.dur = 0.0

    def to(self, x, y, speed=1600.0, min_t=0.18):
        self.sx, self.sy = self.x, self.y
        self.tx, self.ty = x, y
        d = math.hypot(x - self.x, y - self.y)
        self.dur = max(min_t, d / speed)
        self.u = 0.0

    def update(self, dt):
        if self.u < 1:
            self.u = min(1.0, self.u + dt / self.dur)
            e = self.u * self.u * (3 - 2 * self.u)
            self.x = self.sx + (self.tx - self.sx) * e
            self.y = self.sy + (self.ty - self.sy) * e

    @property
    def arrived(self):
        return self.u >= 1


# ------------------------------------------------------------------ pieces
def icon(cv: Canvas, ic, x, y, size, alpha=1.0):
    """ic: (kind, pose[, rgb]) sprite, or a callable(cv, x, y, size, alpha)."""
    if callable(ic):
        ic(cv, x, y, size, alpha)
        return
    kind, pose = ic[0], ic[1]
    rgb = ic[2] if len(ic) > 2 else None
    cv.sprite(kind, pose, x, y, size, alpha=alpha, rgb=rgb)


def stat_chip(cv: Canvas, x, y, ic, text, w=210, h=70, color=(0.12, 0.07, 0.22), alpha=0.92, text_scale=1.0,
              size=44):
    """Dark rounded chip with an icon on the left and a number."""
    panel(cv.ctx, x, y, w, h, h / 2, color, alpha, gloss=False, depth=4, rim_w=4)
    icon(cv, ic, x + h * 0.52, y + h / 2, h * 0.95, alpha)
    cv.text(text, x + h * 0.98, y + h / 2 + 2, size, alpha=alpha, align="left", scale=text_scale,
            max_w=w - h * 1.15)


def level_badge(cv: Canvas, x, y, level, scale=1.0, color=PURPLE):
    r = 46 * scale
    ctx = cv.ctx
    ctx.arc(x + 3, y + 6, r, 0, TAU)
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.fill()
    ctx.arc(x, y, r, 0, TAU)
    g = cairo.LinearGradient(0, y - r, 0, y + r)
    g.add_color_stop_rgb(0, *lift(color, 0.3))
    g.add_color_stop_rgb(1, *shade(color, 0.8))
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(5)
    ctx.stroke()
    cv.text("NV", x, y - 18 * scale, 22 * scale, fill=GOLD)
    cv.text(str(level), x, y + 10 * scale, 44 * scale)


def button(cv: Canvas, x, y, w, h, label, color=GOOD, alpha=1.0, press=0.0, size=None, sub=None, ic=None):
    """Big mobile-game button centered at (x, y). press 0..1 pushes it down."""
    d = 10 * (1 - press)
    panel(cv.ctx, x - w / 2, y - h / 2 + (10 - d), w, h, h * 0.32, color, alpha, depth=d, rim_w=5)
    s = size or h * 0.42
    ty = y + (10 - d) + (-h * 0.12 if sub else 0)
    if ic is not None:
        icon(cv, ic, x - w / 2 + h * 0.55, y + (10 - d), h * 0.75, alpha)
        cv.text(label, x + h * 0.25, ty, s, alpha=alpha, max_w=w - h * 1.3)
    else:
        cv.text(label, x, ty, s, alpha=alpha, max_w=w - 30)
    if sub:
        cv.text(sub, x, y + (10 - d) + h * 0.24, s * 0.55, alpha=alpha * 0.95, fill=lift(color, 0.7))


def upgrade_cards(cv: Canvas, cards, since_open: float, chosen: int | None = None, since_chosen: float = 0.0,
                  title="SUBIU DE NÍVEL!", subtitle="Escolha 1 melhoria", y0=600, level=None):
    """Three wide cards stacked vertically (portrait-friendly). Each card:
    {title, desc, icon, rarity, tag?, stars?}."""
    ctx = cv.ctx
    a_all = min(1.0, since_open / 0.15)
    if chosen is not None:
        a_all *= max(0.0, 1 - max(0.0, since_chosen - 0.45) / 0.25)
    if a_all <= 0.01:
        return
    tp = spring(since_open / 1.0, 14, 6)
    cv.text(title, W / 2, y0 - 190, 96, fill=GOLD, alpha=a_all, scale=0.6 + 0.4 * tp, angle=-0.03)
    if subtitle:
        cv.text(subtitle, W / 2, y0 - 105, 46, alpha=a_all * min(1.0, since_open / 0.3))
    cw, ch, gap = 900, 250, 40
    for i, c in enumerate(cards):
        delay = 0.08 + i * 0.07
        u = (since_open - delay) / 0.45
        if u <= 0:
            continue
        e = spring(u * 0.45 / 0.6, 16, 7)
        x = W / 2 - cw / 2 + (1 - e) * (W * (1 if i % 2 else -1))
        y = y0 + i * (ch + gap)
        sel = chosen == i
        alpha = a_all
        scale = 1.0
        if chosen is not None:
            if sel:
                scale = 1 + 0.06 * math.exp(-since_chosen * 6) * math.cos(since_chosen * 20) + 0.04
            else:
                alpha *= max(0.25, 1 - since_chosen / 0.2)
        col = RARITY.get(c.get("rarity", "comum"), RARITY["comum"])
        ctx.save()
        ctx.translate(x + cw / 2, y + ch / 2)
        ctx.scale(scale, scale)
        ctx.translate(-cw / 2, -ch / 2)
        panel(ctx, 0, 0, cw, ch, 34, (0.13, 0.08, 0.22), alpha, gloss=False, depth=10, rim=INK, rim_w=5)
        rounded(ctx, 8, 8, cw - 16, ch - 16, 28)                    # rarity frame
        ctx.set_source_rgba(*col, 0.95 * alpha)
        ctx.set_line_width(8)
        ctx.stroke()
        # icon well
        rounded(ctx, 30, 30, ch - 60, ch - 60, 26)
        g = cairo.RadialGradient(ch / 2, ch / 2, 10, ch / 2, ch / 2, ch * 0.6)
        g.add_color_stop_rgba(0, *lift(col, 0.35), 0.95 * alpha)
        g.add_color_stop_rgba(1, *shade(col, 0.45), 0.95 * alpha)
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, alpha)
        ctx.set_line_width(4)
        ctx.stroke()
        icon(cv, c["icon"], ch / 2, ch / 2, ch * 0.62, alpha)
        tx = ch + 4
        cv.text(c["title"], tx, 78, 56, alpha=alpha, align="left", max_w=cw - tx - 40,
                fill=GOLD if c.get("rarity") in ("lendário", "evolução") else WHITE)
        cv.text(c["desc"], tx, 150, 36, alpha=alpha * 0.92, align="left", max_w=cw - tx - 40,
                fill=(0.85, 0.85, 0.95), shadow=False, outline_w=0.12)
        if c.get("desc2"):
            cv.text(c["desc2"], tx, 196, 36, alpha=alpha * 0.92, align="left", max_w=cw - tx - 40,
                    fill=(0.85, 0.85, 0.95), shadow=False, outline_w=0.12)
        if c.get("tag"):
            tag = c["tag"]
            tw = cv.text_w(tag, 32) + 40
            panel(ctx, cw - tw - 24, -22, tw, 52, 22, col, alpha, gloss=True, depth=4, rim_w=4)
            cv.text(tag, cw - tw / 2 - 24, 4, 32, alpha=alpha)
        stars = c.get("stars")
        if stars:
            filled, total = stars
            for s_ in range(total):
                sx = cw - 50 - (total - 1 - s_) * 46
                _star(ctx, sx, ch - 46, 18, GOLD if s_ < filled else (0.3, 0.25, 0.4), alpha)
        if sel and since_chosen < 0.5:
            rounded(ctx, 0, 0, cw, ch, 34)
            ctx.set_source_rgba(1, 1, 1, 0.55 * (1 - since_chosen / 0.5) * alpha)
            ctx.fill()
        ctx.restore()


def card_center(i, y0=600):
    return W / 2, y0 + i * 290 + 125


def _star(ctx, x, y, r, color, alpha):
    for i in range(10):
        a = i * TAU / 10 - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.45
        (ctx.move_to if i == 0 else ctx.line_to)(x + rr * math.cos(a), y + rr * math.sin(a))
    ctx.close_path()
    ctx.set_source_rgba(*color, alpha)
    ctx.fill_preserve()
    ctx.set_source_rgba(*INK, alpha)
    ctx.set_line_width(3)
    ctx.stroke()


def star(cv, x, y, r, color=GOLD, alpha=1.0):
    _star(cv.ctx, x, y, r, color, alpha)


def warning(cv: Canvas, since: float, text="CHEFÃO!", sub=None, dur=2.4):
    """Boss warning: flashing red edges, hazard stripes sweeping across, big label."""
    if not 0 <= since < dur:
        return
    ctx = cv.ctx
    a = min(1.0, since / 0.15) * min(1.0, (dur - since) / 0.35)
    pulse = 0.5 + 0.5 * math.sin(since * 14)
    g = cairo.RadialGradient(W / 2, H / 2, W * 0.35, W / 2, H / 2, H * 0.7)
    g.add_color_stop_rgba(0, 1, 0, 0, 0)
    g.add_color_stop_rgba(1, 1, 0.05, 0.1, (0.25 + 0.3 * pulse) * a)
    ctx.set_source(g)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()
    for yb in (H * 0.38, H * 0.38 + 230):
        ctx.save()
        ctx.rectangle(0, yb, W, 54)
        ctx.clip()
        ctx.set_source_rgba(0.08, 0.02, 0.05, 0.85 * a)
        ctx.paint()
        off = (since * 300) % 80
        ctx.set_source_rgba(1.0, 0.82, 0.1, 0.9 * a)
        for i in range(-2, 16):
            x = i * 80 - off
            ctx.move_to(x, yb)
            ctx.line_to(x + 40, yb)
            ctx.line_to(x + 10, yb + 54)
            ctx.line_to(x - 30, yb + 54)
            ctx.close_path()
        ctx.fill()
        ctx.restore()
    pop = spring(since / 0.9, 16, 6)
    cv.text(text, W / 2, H * 0.38 + 140, 120, fill=(1, 0.3, 0.3), alpha=a, scale=0.5 + 0.5 * pop, angle=-0.03)
    if sub:
        cv.text(sub, W / 2, H * 0.38 + 330, 50, alpha=a)


def boss_bar(cv: Canvas, name, frac, ghost=None, y=230, alpha=1.0, ic=(sp.BOSS, sp.B_IDLE)):
    if alpha <= 0.01:
        return
    x, w, h = 170, 820, 46
    cv.bar(x, y, w, h, frac, (0.92, 0.2, 0.3), alpha, ghost=ghost)
    cv.text(name, x + w / 2, y - 34, 44, fill=GOLD, alpha=alpha)
    icon(cv, ic, x - 50, y + h / 2 - 6, 120, alpha)


def popup_banner(cv: Canvas, text, since, y=H * 0.42, color=GOLD, size=110, dur=1.4, angle=-0.04):
    if not 0 <= since < dur:
        return
    a = min(1.0, since / 0.1) * min(1.0, (dur - since) / 0.3)
    cv.text(text, W / 2, y, size, fill=color, alpha=a, scale=0.4 + 0.6 * spring(since / 0.8, 16, 6), angle=angle,
            max_w=W * 0.9)


def result_panel(cv: Canvas, since, title, rows, title_color=GOLD, y=420, footer=None):
    """Victory / defeat screen. rows: list of (icon, label, value[, color])."""
    ctx = cv.ctx
    a = min(1.0, since / 0.25)
    pw, ph = 900, 150 + 112 * len(rows)
    x = W / 2 - pw / 2
    yy = y + (1 - spring(since / 0.9, 12, 6)) * 400
    panel(ctx, x, yy, pw, ph, 44, (0.14, 0.08, 0.25), a * 0.97, gloss=False, depth=14, rim_w=6)
    rounded(ctx, x + 10, yy + 10, pw - 20, ph - 20, 36)
    ctx.set_source_rgba(*title_color, 0.6 * a)
    ctx.set_line_width(5)
    ctx.stroke()
    cv.text(title, W / 2, yy - 6, 118, fill=title_color, alpha=a, scale=0.5 + 0.5 * spring(since / 0.7, 15, 6),
            angle=-0.03, max_w=W * 0.86)
    for i, row in enumerate(rows):
        ic, label, value = row[:3]
        col = row[3] if len(row) > 3 else WHITE
        delay = 0.35 + i * 0.22
        u = (since - delay) / 0.3
        if u <= 0:
            continue
        ra = a * min(1.0, u)
        ry = yy + 125 + i * 112
        rounded(ctx, x + 40, ry - 46, pw - 80, 92, 30)
        ctx.set_source_rgba(1, 1, 1, 0.06 * ra)
        ctx.fill()
        icon(cv, ic, x + 100, ry, 84, ra)
        cv.text(label, x + 160, ry + 2, 46, alpha=ra, align="left", fill=(0.85, 0.85, 0.95))
        sc = 1 + 0.4 * math.exp(-max(0.0, since - delay) * 8)
        cv.text(value, x + pw - 70, ry + 2, 56, alpha=ra, align="right", fill=col, scale=sc)
    if footer:
        footer(yy + ph)
    return yy + ph


def coin_icon(cv, x, y, size, alpha=1.0):
    cv.sprite(sp.PROP, sp.P_COIN, x, y, size, alpha=alpha)


def gem_icon(cv, x, y, size, alpha=1.0):
    cv.sprite(sp.SLICE, sp.S_HAPPY, x, y, size * 0.8, alpha=alpha, rgb=TEAL)


def kills_icon(cv, x, y, size, alpha=1.0):
    cv.sprite(sp.MAXIXE, sp.X_KO, x, y, size * 0.85, alpha=alpha)


def heart_icon(cv, x, y, size, alpha=1.0):
    cv.sprite(sp.PROP, sp.P_HEART, x, y, size * 0.8, alpha=alpha)


def trophy_icon(cv, x, y, size, alpha=1.0):
    cv.sprite(sp.PROP, sp.P_TROPHY, x, y, size * 0.85, alpha=alpha)


def clock_icon(cv, x, y, size, alpha=1.0):
    ctx = cv.ctx
    r = size * 0.36
    ctx.arc(x, y, r, 0, TAU)
    ctx.set_source_rgba(1, 1, 1, alpha)
    ctx.fill_preserve()
    ctx.set_source_rgba(*INK, alpha)
    ctx.set_line_width(size * 0.08)
    ctx.stroke()
    ctx.move_to(x, y)
    ctx.line_to(x, y - r * 0.65)
    ctx.move_to(x, y)
    ctx.line_to(x + r * 0.5, y + r * 0.1)
    ctx.set_line_width(size * 0.07)
    ctx.stroke()


__all__ = ["Finger", "Glide", "upgrade_cards", "card_center", "warning", "boss_bar", "popup_banner",
           "result_panel", "button", "stat_chip", "level_badge", "icon", "star", "RARITY", "coin_icon",
           "gem_icon", "kills_icon", "heart_icon", "trophy_icon", "clock_icon", "BAD", "GOOD", "PINK", "TEAL"]
