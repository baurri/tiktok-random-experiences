"""Scene games of the lunch series (engine/mechanics/attention.py):

- diferencas, "Ache as diferenças": the same little room twice, top and bottom, with 4-8
  differences (a token of another colour, something missing or extra, mirrored, moved,
  bigger, swapped for another thing, turned). A timer runs, then "Quantas diferenças você
  achou?". The differences are never circled: people compare their counts in the comments.
- mudou, "O que mudou?": one bigger room, a blink, the same room with ONE change; shown
  twice (ANTES / DEPOIS / ANTES / DEPOIS), then "O que mudou? Comenta!". Never revealed.

A room is built from the studio's own sprites: the Quiabo Mocassim, mini okras, the game's
okra tokens and props (coin, crown, trophy, heart, crate) on a wall with a window and
shelves, and a wooden floor. Each room is drawn once into a cairo surface (render_room), the
same function the fairness tests use: every difference must change a clearly visible patch
of pixels, and nothing else may differ.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import cairo
import numpy as np

from .. import sprites as sp
from . import attention as at
from .attention_games import ramp as subtlety     # the lunch games' day ramp: 0 on day 1, 1 from day 31 on
from .base import Event

PANEL_X0, PANEL_X1 = 64 / 1080, 1016 / 1080       # 88% of the width
REACH = 0.92            # items stay in the left 92% of a panel (TikTok's buttons sit on the right edge)
GAP = 12.0              # px (at 1080 wide) between items

WALLS = [(0.80, 0.90, 0.98), (0.84, 0.95, 0.86), (0.99, 0.88, 0.80), (0.91, 0.86, 0.98), (0.99, 0.95, 0.78)]
FLOORS = [(0.78, 0.55, 0.34), (0.68, 0.47, 0.30), (0.60, 0.64, 0.70), (0.80, 0.62, 0.45)]
TOKENS = [sp.T_GREEN, sp.T_YELLOW, sp.T_ORANGE, sp.T_PINK, sp.T_PURPLE, sp.T_TURQUOISE]
PROPS = [sp.P_COIN, sp.P_CROWN, sp.P_TROPHY, sp.P_HEART]
HERO_POSES = [sp.H_PEACE, sp.H_VICTORY, sp.H_POINT, sp.H_THINK, sp.H_SHOCKED]
MINI_TINTS = [(0.95, 0.45, 0.70), (0.35, 0.60, 0.98), (0.98, 0.60, 0.20)]

TEXT = {
    "before": {"pt": "ANTES", "es": "ANTES", "en": "BEFORE"},
    "after": {"pt": "DEPOIS", "es": "DESPUÉS", "en": "AFTER"},
}


@dataclass(frozen=True)
class Item:
    tag: str            # "hero" | "mini" | "token" | "prop" | "crate"
    kind: int           # sprite kind (engine/sprites.py)
    pose: int
    x: float            # centre, panel px
    y: float
    h: float
    zone: str           # "floor" | "shelf0" | "shelf1" | "wall"
    flip: bool = False
    angle: float = 0.0
    tint: tuple | None = None

    @property
    def w(self) -> float:
        return self.h * sp.aspect(sp.name_for(self.kind, self.pose))

    @property
    def standing(self) -> bool:
        return self.zone != "wall"

    def box(self, pad: float = 0.0) -> tuple[float, float, float, float]:
        c, s = abs(math.cos(self.angle)), abs(math.sin(self.angle))
        hw = (self.w * c + self.h * s) / 2 + pad
        hh = (self.w * s + self.h * c) / 2 + pad
        return (self.x - hw, self.y - hh, self.x + hw, self.y + hh)


@dataclass
class Room:
    pw: float
    ph: float
    k: float            # px per 1080-wide px
    wall: tuple
    floor: tuple
    floor_y: float
    window: tuple       # x, y, w, h
    shelves: list       # [(x0, x1, y)]
    frame: tuple        # picture frame: x, y, size, token
    items: list
    s: float = 1.0      # item scale (1.0: the 920 px wide panels of 'diferencas')


def _overlaps(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _inside(box, x0, y0, x1, y1) -> bool:
    return box[0] >= x0 and box[1] >= y0 and box[2] <= x1 and box[3] <= y1


def _zone_of(room: Room, zone: str):
    """(x0, x1, y_bottom or None, y0, y1) limits of a zone (standing things: y0..y1 = feet)."""
    k, pw, ph = room.k, room.pw, room.ph
    if zone.startswith("shelf"):
        x0, x1, y = room.shelves[int(zone[-1])]
        return x0, x1, y, 0.0, y
    if zone == "floor":
        return 14 * k, pw * REACH, None, room.floor_y + 14 * k, ph - 10 * k
    return 18 * k, pw * REACH, None, 16 * k, room.floor_y - 30 * k        # wall: hanging stickers


def _obstacles(room: Room):
    """What no item may cover: the window, the picture and the shelf boards."""
    k = room.k
    wx, wy, ww, wh = room.window
    fx, fy, fs, _ = room.frame
    yield (wx - 8 * k, wy - 8 * k, wx + ww + 8 * k, wy + wh + 8 * k)
    yield (fx - fs / 2 - 8 * k, fy - fs / 2 - 8 * k, fx + fs / 2 + 8 * k, fy + fs / 2 + 8 * k)
    for x0, x1, y in room.shelves:
        yield (x0 - 4 * k, y + 6 * k, x1 + 4 * k, y + 30 * k)


def fits(room: Room, item: Item, ignore: tuple = ()) -> bool:
    k = room.k
    box = item.box(GAP * k / 2)
    if not _inside(item.box(), 6 * k, 6 * k, room.pw * REACH, room.ph - 6 * k):
        return False
    if item.zone.startswith("shelf"):                     # stays on its shelf
        x0, x1, _ = room.shelves[int(item.zone[-1])]
        if item.box()[0] < x0 or item.box()[2] > x1:
            return False
    elif item.zone == "floor":                            # feet on the floor
        feet = item.y + item.h / 2
        if not room.floor_y + 10 * k <= feet <= room.ph - 6 * k:
            return False
    if any(_overlaps(item.box(4 * k), ob) for ob in _obstacles(room)):
        return False
    return not any(_overlaps(box, o.box(GAP * k / 2)) for o in room.items if o not in ignore)


def _place(room: Room, rng, tag, kind, pose, h, zone, tries=80, **kw) -> Item | None:
    x0, x1, base, y0, y1 = _zone_of(room, zone)
    for _ in range(tries):
        x = float(rng.uniform(x0, x1))
        if base is not None:
            y = base - h / 2
        elif zone == "floor":
            y = float(rng.uniform(y0, y1)) - h / 2
        else:
            y = float(rng.uniform(y0 + h / 2, y1 - h / 2))
        item = Item(tag, kind, pose, x, y, h, zone, **kw)
        if fits(room, item):
            return item
    return None


def _shelf_row(room: Room, rng, s: int, sz: float):
    """Fill a shelf left to right with small things, evenly spread."""
    x0, x1, y = room.shelves[s]
    things = []
    for _ in range(5):
        if rng.random() < 0.55:
            things.append(("token", sp.TOKEN, int(rng.choice(TOKENS)), sz))
        else:
            p = int(rng.choice(PROPS))
            things.append(("prop", sp.PROP, p, sz * (0.8 if p == sp.P_CROWN else 1.0)))
    widths = [h * sp.aspect(sp.name_for(kind, pose)) for _, kind, pose, h in things]
    while things and sum(widths) + GAP * room.k * 2.6 * (len(things) + 1) > x1 - x0:
        things.pop()
        widths.pop()
    free = (x1 - x0) - sum(widths)
    step = free / (len(things) + 1)
    x = x0
    for (tag, kind, pose, h), w in zip(things, widths):
        x += step + w / 2
        it = Item(tag, kind, pose, x + float(rng.uniform(-0.2, 0.2)) * step, y - h / 2, h, f"shelf{s}")
        if fits(room, it):
            room.items.append(it)
        x += w / 2


def make_room(rng, pw: float, ph: float, k: float, scale: float = 1.0, clutter: int = 0) -> Room:
    """A room filled with things, `scale` = item size (1.0 for the 920x470 panels of
    'diferencas'), `clutter` = extra tries for things on the floor (and half as many wall
    stickers): more to look at. The window on one side, a shelf (two in a tall room) and a
    picture on the other, things on the floor and stickers on the wall; nothing overlaps.
    Deterministic for a given rng."""
    s = pw / 920 * scale
    tall = ph / pw >= 0.8                                 # the big single picture of 'O que mudou?'
    floor_y = ph * (0.64 if not tall else 0.69)
    left = bool(rng.random() < 0.5)                       # window on the left?

    def side(x):                                          # mirror x (fraction of pw) for a right window
        return pw * (x if left else 1.0 - x)

    ww, wh = pw * 0.21, ph * (0.31 if not tall else 0.21)
    wx = side(0.05) if left else side(0.05) - ww
    window = (wx, ph * 0.07, ww, wh)
    shelves = []
    a, b = sorted((side(0.33), side(0.72)))
    shelves.append((a, b, ph * (0.43 if not tall else 0.31)))
    if tall:
        a, b = sorted((side(0.05), side(0.42)))
        shelves.append((a, b, ph * 0.52))
    fs = 90 * s
    frame = (side(0.84), ph * (0.21 if not tall else 0.13), fs, int(rng.choice(TOKENS)))
    room = Room(pw, ph, k, WALLS[int(rng.integers(len(WALLS)))], FLOORS[int(rng.integers(len(FLOORS)))],
                floor_y, window, shelves, frame, [], s)
    for i in range(len(shelves)):
        _shelf_row(room, rng, i, 70 * s)
    # the floor: the Quiabo Mocassim, mini okras, a crate, tokens and props
    hero = _place(room, rng, "hero", sp.HERO, int(rng.choice(HERO_POSES)), 200 * s, "floor",
                  flip=bool(rng.random() < 0.5))
    if hero:
        room.items.append(hero)
    for _ in range(int(rng.integers(1, 3))):
        m = _place(room, rng, "mini", sp.MINI, int(rng.choice([sp.M_FRONT, sp.M_CHEER])), 120 * s, "floor",
                   tint=MINI_TINTS[int(rng.integers(len(MINI_TINTS)))] if rng.random() < 0.35 else None)
        if m:
            room.items.append(m)
    if rng.random() < 0.8:
        c = _place(room, rng, "crate", sp.PROP, sp.P_CRATE, 88 * s, "floor", flip=bool(rng.random() < 0.5))
        if c:
            room.items.append(c)
    for _ in range(7 + clutter):
        if rng.random() < 0.6:
            it = _place(room, rng, "token", sp.TOKEN, int(rng.choice(TOKENS)), 78 * s, "floor")
        else:
            it = _place(room, rng, "prop", sp.PROP, int(rng.choice([sp.P_TROPHY, sp.P_COIN, sp.P_HEART])),
                        80 * s, "floor")
        if it:
            room.items.append(it)
    for _ in range(4 + clutter // 2):                     # stickers on the wall
        kind, pose = ((sp.TOKEN, int(rng.choice(TOKENS))) if rng.random() < 0.5
                      else (sp.PROP, int(rng.choice([sp.P_HEART, sp.P_COIN, sp.P_CROWN]))))
        it = _place(room, rng, "token" if kind == sp.TOKEN else "prop", kind, pose, 64 * s, "wall")
        if it:
            room.items.append(it)
    return room


# ------------------------------------------------------------------ differences
OPS = ("cor", "some", "extra", "espelho", "move", "tamanho", "troca", "gira")
MIRROR_OK = {"hero", "token", "crate"}       # visibly asymmetric sprites only
MIRROR_ONE = {"hero"}                         # "O que mudou?" (one change only): the big one only
# Dec 4 2026: every comment got it right, so the changes got subtler (still a clearly visible patch
# of pixels, tests/test_attention.py): a token turns into the NEIGHBOUR colour (was any colour),
# sizes change by ~30% and things can also shrink (was always 45% bigger), turns of 29-43 degrees
# (was 43-60), moves of 1.05-1.5 widths (was 1.15-1.9). `subtle` (0..1, the day's ramp) tightens it
NEAR_COLOR = {sp.T_GREEN: sp.T_TURQUOISE, sp.T_TURQUOISE: sp.T_GREEN, sp.T_YELLOW: sp.T_ORANGE,
              sp.T_ORANGE: sp.T_YELLOW, sp.T_PINK: sp.T_PURPLE, sp.T_PURPLE: sp.T_PINK}
MIN_SIDE = 56.0         # px at 1080 wide: nothing shrinks below this (still easy to see on a phone)
BIG = {"hero", "mini", "crate"}               # the obvious things in a room


def _options(item: Item, ops, single: bool = False) -> list[str]:
    """What can change about this item. single: the only change of the picture ("O que
    mudou?"), so nothing as subtle as a mirrored token."""
    out = []
    if "cor" in ops and item.tag == "token":
        out.append("cor")
    if "some" in ops and item.tag != "hero":
        out.append("some")
    if "espelho" in ops and item.tag in (MIRROR_ONE if single else MIRROR_OK):
        out.append("espelho")
    if "move" in ops and item.tag != "hero":
        out.append("move")
    if "tamanho" in ops and item.tag in ("token", "prop", "mini", "crate"):
        out.append("tamanho")
    if "troca" in ops and item.tag in ("prop", "hero", "mini"):
        out.append("troca")
    if "gira" in ops and item.tag in ("token", "prop") and item.pose != sp.P_COIN:
        out.append("gira")
    return out


def _change(room: Room, item: Item, op: str, rng, subtle: float = 0.0) -> Item | None:
    """The item as it looks in the other picture (None: it is gone)."""
    k = room.k
    if op == "some":
        return None
    if op == "cor":
        if item.pose in NEAR_COLOR and rng.random() < 0.6 + 0.4 * subtle:
            return replace(item, pose=NEAR_COLOR[item.pose])
        return replace(item, pose=int(rng.choice([p for p in TOKENS if p != item.pose])))
    if op == "espelho":
        return replace(item, flip=not item.flip)
    # what changes shape must still fit where it is: inside the reachable part, clear of the rest
    others = tuple(o for o in room.items if o is not item)
    probe = replace(room, items=list(others))
    if op == "gira":
        turn = rng.uniform(0.5, 0.75) * (1 - 0.15 * subtle)
        new = replace(item, angle=item.angle + float(rng.choice([-1, 1]) * turn))
        # its turned box overestimates a round token, so only the edges are checked (TikTok's buttons)
        return new if _inside(new.box(), 6 * k, 6 * k, room.pw * REACH, room.ph - 6 * k) else None
    if op == "troca":
        if item.tag == "hero":
            new = replace(item, pose=int(rng.choice([p for p in HERO_POSES if p != item.pose])))
        elif item.tag == "mini":
            new = replace(item, pose=sp.M_CHEER if item.pose == sp.M_FRONT else sp.M_FRONT)
        else:
            new = replace(item, pose=int(rng.choice([p for p in PROPS if p != item.pose])))
            new = replace(new, y=item.y + item.h / 2 - new.h / 2) if item.standing else new
        return new if fits(probe, new) else None
    if op == "tamanho":
        grow, shrink = 1.32 - 0.07 * subtle, 0.78 + 0.04 * subtle
        sizes = [grow, shrink] if rng.random() < 0.5 else [shrink, grow]
        for f in sizes:
            h = item.h * f
            if f < 1 and min(h, item.w * f) < MIN_SIDE * k:
                continue
            new = replace(item, h=h, y=item.y + item.h / 2 - h / 2 if item.standing else item.y)
            if fits(probe, new):
                return new
        return None
    if op == "move":
        for _ in range(40):
            d = float(rng.choice([-1, 1]) * rng.uniform(1.05, 1.5)) * max(item.w, 70 * k)
            dy = 0.0 if item.standing else float(rng.uniform(-0.5, 0.5)) * item.h
            new = replace(item, x=item.x + d, y=item.y + dy)
            if fits(probe, new) and not _overlaps(new.box(), item.box()):
                return new
        return None
    return None


# Dec 4 2026: fewer of the obvious "it's gone" and more colour / turn changes (was some 1.0, cor 1.0, gira 0.55)
OP_WEIGHT = {"cor": 1.2, "some": 0.7, "espelho": 0.8, "move": 0.9, "tamanho": 0.8, "troca": 1.0, "gira": 0.75}
MAX_SAME = 2            # a picture pair never has more than 2 differences of the same kind


def _op_order(rng, options: list[str], used: list[str]) -> list[str]:
    """Ops to try for an item, most wanted first: a mix of kinds, never 3 of the same."""
    pool = [o for o in options if used.count(o) < MAX_SAME]
    order = []
    while pool:
        w = np.array([OP_WEIGHT.get(o, 1.0) / (1 + used.count(o)) for o in pool])
        o = pool[int(rng.choice(len(pool), p=w / w.sum()))]
        order.append(o)
        pool.remove(o)
    return order


def differences(room: Room, rng, n: int, ops=OPS, spread: float = 0.17,
                subtle: float = 0.0) -> tuple[list, list[dict]]:
    """The other picture's items and the list of n differences: [{"op", "a": box | None,
    "b": box | None}] (a: where it is in the first picture, b: in the second). Differences
    are far enough apart to count as separate ones (a little closer only if the room is
    too crowded for n of them). A single change ("O que mudou?") goes to one of the small
    things first (a sticker, a token, a prop: not the hero, a mini or the crate), mostly."""
    items = list(room.items)
    diffs: list[dict] = []
    centres: list[tuple[float, float]] = []
    order = [int(i) for i in rng.permutation(len(items))]
    if n == 1 and rng.random() < 0.75 + 0.25 * subtle:
        order.sort(key=lambda i: items[i].tag in BIG)        # stable: still random within each group
    touched: set[int] = set()

    def far(x, y, min_d):
        return all(math.hypot(x - cx, y - cy) >= min_d for cx, cy in centres)

    def change_items(limit, min_d):
        for i in order:
            if len(diffs) >= limit:
                return
            item = items[i]
            if i in touched or not far(item.x, item.y, min_d):
                continue
            cur = replace(room, items=[it for it in items if it is not None])
            for op in _op_order(rng, _options(item, ops, single=n == 1), [d["op"] for d in diffs]):
                new = _change(cur, item, str(op), rng, subtle)
                if new is None and op != "some":
                    continue
                if new is not None and not far(new.x, new.y, min_d):
                    continue
                items[i] = new
                touched.add(i)
                diffs.append({"op": str(op), "a": item.box(), "b": new.box() if new else None})
                centres.append((item.x, item.y))
                if new is not None:
                    centres.append((new.x, new.y))
                break

    def add_extra(min_d) -> bool:                          # something that isn't in the first picture
        cur = replace(room, items=[it for it in items if it is not None] + list(room.items))
        for _ in range(80):
            zone = str(rng.choice(["wall", "floor"]))
            props = [sp.P_HEART, sp.P_COIN] + ([sp.P_TROPHY] if zone == "floor" else [])   # nothing odd hangs
            kind, pose = ((sp.TOKEN, int(rng.choice(TOKENS))) if rng.random() < 0.5
                          else (sp.PROP, int(rng.choice(props))))
            new = _place(cur, rng, "token" if kind == sp.TOKEN else "prop", kind, pose,
                         (66 if zone == "wall" else 80) * room.s, zone, tries=6)
            if new is not None and far(new.x, new.y, min_d):
                items.append(new)
                diffs.append({"op": "extra", "a": None, "b": new.box()})
                centres.append((new.x, new.y))
                return True
        return False

    min_d = spread * room.pw
    want_extra = "extra" in ops and rng.random() < (0.7 if n >= 3 else 0.15)
    change_items(n - (1 if want_extra else 0), min_d)
    if want_extra:
        add_extra(min_d)
    for relax in (1.0, 0.9):                               # a crowded room: try again, a bit closer
        change_items(n, min_d * relax)
        if len(diffs) < n and "extra" in ops and sum(d["op"] == "extra" for d in diffs) < MAX_SAME:
            add_extra(min_d * relax)
    return [it for it in items if it is not None], diffs


# ------------------------------------------------------------------ drawing
def _draw_item(ctx, it: Item, k: float) -> None:
    if it.standing and abs(it.angle) < 0.01:                # a soft shadow under what stands
        ctx.save()
        ctx.translate(it.x, it.y + it.h / 2 - 2 * k)
        ctx.scale(it.w * 0.42, it.w * 0.07 + 3 * k)
        ctx.arc(0, 0, 1, 0, at.TAU)
        ctx.restore()
        ctx.set_source_rgba(0, 0, 0, 0.18)
        ctx.fill()
    sp.draw(ctx, it.kind, it.pose, it.x, it.y, it.h, rgb=it.tint, angle=it.angle, flip=it.flip)


def draw_room(ctx, room: Room, items: list[Item]) -> None:
    """The room in panel coordinates (0, 0)-(pw, ph), clipped to a rounded card."""
    k, pw, ph = room.k, room.pw, room.ph
    ctx.save()
    at.rounded(ctx, 0, 0, pw, ph, 30 * k)
    ctx.clip()
    g = cairo.LinearGradient(0, 0, 0, room.floor_y)
    g.add_color_stop_rgb(0, *room.wall)
    g.add_color_stop_rgb(1, *[c * 0.92 for c in room.wall])
    ctx.set_source(g)
    ctx.paint()
    ctx.set_source_rgba(1, 1, 1, 0.35)                    # wallpaper dots
    step = 46 * k
    for j, y in enumerate(np.arange(step / 2, room.floor_y, step)):
        for x in np.arange(step / 2 + (step / 2 if j % 2 else 0), pw, step):
            ctx.arc(x, y, 4 * k, 0, at.TAU)
            ctx.fill()
    wx, wy, ww, wh = room.window                          # the window: sky, a cloud, a white frame
    at.rounded(ctx, wx, wy, ww, wh, 14 * k)
    sky = cairo.LinearGradient(0, wy, 0, wy + wh)
    sky.add_color_stop_rgb(0, 0.45, 0.75, 0.98)
    sky.add_color_stop_rgb(1, 0.75, 0.90, 1.0)
    ctx.set_source(sky)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.95)
    for dx, dy, r in ((0.30, 0.42, 0.11), (0.42, 0.36, 0.13), (0.54, 0.43, 0.10)):
        ctx.arc(wx + ww * dx, wy + wh * dy, ww * r, 0, at.TAU)
        ctx.fill()
    at.rounded(ctx, wx, wy, ww, wh, 14 * k)
    ctx.set_source_rgb(1, 1, 1)
    ctx.set_line_width(12 * k)
    ctx.stroke()
    ctx.move_to(wx + ww / 2, wy)
    ctx.line_to(wx + ww / 2, wy + wh)
    ctx.move_to(wx, wy + wh / 2)
    ctx.line_to(wx + ww, wy + wh / 2)
    ctx.set_line_width(8 * k)
    ctx.stroke()
    at.rounded(ctx, wx - 6 * k, wy - 6 * k, ww + 12 * k, wh + 12 * k, 18 * k)
    ctx.set_source_rgba(*at.INK, 0.8)
    ctx.set_line_width(4 * k)
    ctx.stroke()
    fx, fy, fs, tok = room.frame                          # a picture on the wall (never a difference)
    at.rounded(ctx, fx - fs / 2, fy - fs / 2, fs, fs, 8 * k)
    ctx.set_source_rgb(0.55, 0.36, 0.20)
    ctx.fill_preserve()
    ctx.set_source_rgba(*at.INK, 0.8)
    ctx.set_line_width(4 * k)
    ctx.stroke()
    ctx.rectangle(fx - fs * 0.36, fy - fs * 0.36, fs * 0.72, fs * 0.72)
    ctx.set_source_rgb(0.98, 0.96, 0.90)
    ctx.fill()
    sp.draw(ctx, sp.TOKEN, tok, fx, fy, fs * 0.6)
    ctx.rectangle(0, room.floor_y, pw, ph - room.floor_y)  # wooden floor
    ctx.set_source_rgb(*room.floor)
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.10)
    for y in np.arange(room.floor_y + 34 * k, ph, 34 * k):
        ctx.rectangle(0, y, pw, 3 * k)
        ctx.fill()
    ctx.rectangle(0, room.floor_y - 9 * k, pw, 12 * k)     # baseboard
    ctx.set_source_rgb(*[c * 0.75 for c in room.floor])
    ctx.fill()
    for x0, x1, y in room.shelves:                        # shelves with brackets
        for bx in (x0 + 0.15 * (x1 - x0), x1 - 0.15 * (x1 - x0)):
            ctx.move_to(bx, y)
            ctx.line_to(bx, y + 26 * k)
            ctx.line_to(bx + 18 * k, y)
            ctx.close_path()
            ctx.set_source_rgb(0.40, 0.26, 0.15)
            ctx.fill()
        at.rounded(ctx, x0, y, x1 - x0, 14 * k, 4 * k)
        ctx.set_source_rgb(0.62, 0.42, 0.24)
        ctx.fill_preserve()
        ctx.set_source_rgba(*at.INK, 0.7)
        ctx.set_line_width(3 * k)
        ctx.stroke()
    for it in sorted(items, key=lambda i: (i.zone == "floor", i.y + i.h / 2)):   # floor things by depth
        _draw_item(ctx, it, k)
    ctx.restore()
    at.rounded(ctx, 0, 0, pw, ph, 30 * k)                  # the card's rim
    ctx.set_source_rgba(*at.INK, 0.95)
    ctx.set_line_width(9 * k)
    ctx.stroke_preserve()
    ctx.set_source_rgba(1, 1, 1, 0.6)
    ctx.set_line_width(3 * k)
    ctx.stroke()


def render_room(room: Room, items: list[Item]) -> cairo.ImageSurface:
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(math.ceil(room.pw)), int(math.ceil(room.ph)))
    draw_room(cairo.Context(surf), room, items)
    surf.flush()
    return surf


def pixels(surf: cairo.ImageSurface) -> np.ndarray:
    """(h, w, 4) uint8 copy of a surface (for the fairness tests)."""
    h, w = surf.get_height(), surf.get_width()
    a = np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, surf.get_data())
    return a[:, :w].copy()


# ------------------------------------------------------------------ diferencas
# Dec 4 2026: every comment got it right, so one clear step harder: 13 s on the clock (was 15),
# 4-8 differences (was 3-7), subtler ones (see NEAR_COLOR above), a fuller room of slightly
# smaller things (~17 things, was ~14 at scale 1.2); from day 15 one more in the mix, and the
# changes keep getting subtler up to day 31 (subtlety())
SEARCH = 13.0           # seconds on the clock
DIF_RANGE = (4, 8)
DIF_SCALE = 1.12        # item size in the two pictures (a token ~90 px tall at 1080 wide)
CLUTTER = 2             # extra things in a room (make_room; 'diferencas' gets one more)


def diff_count(rng, day: int = 1) -> int:
    """How many differences today: 4 to 8, mostly 5-7 (from day 15: a 4 gives way to an 8)."""
    pool = [4, 5, 5, 6, 6, 6, 7, 7, 8]
    if max(1, int(day or 1)) >= 15:
        pool = pool[1:] + [8]
    return int(rng.choice(pool))


def natural_duration_diferencas() -> float:
    return round(at.T_TITLE + SEARCH + at.ASK_SECONDS + at.FINALE, 1)


def panels(width: int, height: int):
    """Rects (x, y, w, h) of the two pictures while the game plays (they take the whole stage)."""
    k = width / 1080
    x0, x1 = PANEL_X0 * width, PANEL_X1 * width
    top, bottom = at.GAME_TOP * height + 4 * k, at.PLAY_BOTTOM * height - 4 * k
    gap = 20 * k
    ph = (bottom - top - gap) / 2
    return (x0, top, x1 - x0, ph), (x0, top + ph + gap, x1 - x0, ph)


def build_diferencas(seed_rng, width: int, height: int, day: int = 1):
    """(room, items A, items B, differences) of today's picture pair."""
    k = width / 1080
    (_, _, pw, ph), _ = panels(width, height)
    seed = int(seed_rng.integers(2**31))
    n = diff_count(np.random.default_rng([seed, 70]), day)
    rng = np.random.default_rng([seed, 71])
    room = make_room(rng, pw, ph, k, scale=DIF_SCALE, clutter=CLUTTER + 1)
    items_b, diffs = differences(room, rng, n, subtle=subtlety(day))
    return room, list(room.items), items_b, diffs


def simulate_diferencas(style, rng, *, width, height, fps, duration, day: int = 1):
    k = width / 1080
    room, items_a, items_b, diffs = build_diferencas(rng, width, height, day)
    top_on_b = bool(rng.random() < 0.5)               # which picture is the "changed" one: either
    surf_a, surf_b = render_room(room, items_a), render_room(room, items_b)
    if top_on_b:
        surf_a, surf_b = surf_b, surf_a
    (ax, ay, _, _), (bx, by, _, _) = panels(width, height)
    ask_t, end_t = at.windows(duration)
    t0 = at.T_TITLE

    def stage(ctx, t, lang, kk):                      # the two pictures, never marked
        a = min(1.0, t / 0.25)
        for surf, x, y, d in ((surf_a, ax, ay, 0.0), (surf_b, bx, by, 0.08)):
            u = min(1.0, max(0.0, (t - d) / 0.35))
            ctx.save()
            ctx.translate(x, y + (1 - at.ease(u)) * 40 * kk)
            ctx.set_source_surface(surf, 0, 0)
            ctx.paint_with_alpha(a * u)
            ctx.restore()

    def overlay(ctx, t, lang, kk):
        at.timer_bar(ctx, t, t0, ask_t, width, height, kk)
        at.alert(ctx, at.tr(at.TIME_UP, lang), t - ask_t, width / 2, height * 0.42, kk)
        at.talk(ctx, t, ask_t, end_t, at.tr(at.ASK["diferencas"], lang), lang, day, style, width, height, kk)

    draw = at.compose(stage, overlay, ask_t, width, height)

    def intensity(ts):
        return np.where(ts < t0, 0.35, np.where(ts < ask_t, 0.4 + 0.5 * (ts - t0) / (ask_t - t0), 0.55))

    events = [Event(0.05, "lane", 0.5, 0.3, 3, 0.5)] + at.ticks(t0, ask_t, width)
    tl = at.timeline("diferencas", style, width, height, fps, duration, draw, events,
                     {"differences": len(diffs), "ops": [d["op"] for d in diffs], "ask_at": round(ask_t, 2),
                      "cover_at": round(t0 + 0.6, 2), "salt": len(diffs) * 7 + len(items_a)}, intensity)
    tl.meta["_stage"] = stage                          # for the tests: the game without the talk zone
    return tl


# ------------------------------------------------------------------ mudou
# Dec 4 2026: every comment got it right, so one clear step harder: shorter looks (12.8 s in all,
# was 14.9), a longer blink, a fuller room of smaller things (scale 1.35 + clutter, was 1.6) and
# the change mostly on one of the small things, subtler (differences(); more so as the days go by)
SHOW = (3.6, 3.6, 2.8, 2.8)     # ANTES, DEPOIS, ANTES, DEPOIS (seconds, from T_TITLE)
BLINK = 0.40                    # the blink hides the swap completely (change blindness)
MUDOU_OPS = ("cor", "some", "extra", "espelho", "move", "tamanho", "troca")
MUDOU_SCALE = 1.35


def natural_duration_mudou() -> float:
    return round(at.T_TITLE + sum(SHOW) + at.ASK_SECONDS + at.FINALE, 1)


def mudou_panel(width: int, height: int):
    k = width / 1080
    x0, x1 = PANEL_X0 * width, PANEL_X1 * width
    top = at.GAME_TOP * height + 40 * k                 # room for ANTES / DEPOIS above it
    return (x0, top, x1 - x0, at.PLAY_BOTTOM * height - 6 * k - top)


def build_mudou(seed_rng, width: int, height: int, day: int = 1):
    k = width / 1080
    _, _, pw, ph = mudou_panel(width, height)
    rng = np.random.default_rng([int(seed_rng.integers(2**31)), 72])
    room = make_room(rng, pw, ph, k, scale=MUDOU_SCALE, clutter=CLUTTER)
    items_b, diffs = differences(room, rng, 1, ops=MUDOU_OPS, subtle=subtlety(day))
    return room, list(room.items), items_b, diffs


def blinks(duration: float) -> list[float]:
    """Moments the picture blinks (and swaps): after each ANTES/DEPOIS showing but the last."""
    ask_t, _ = at.windows(duration)
    stretch = (ask_t - at.T_TITLE) / sum(SHOW)
    out, t = [], at.T_TITLE
    for s in SHOW[:-1]:
        t += s * stretch
        out.append(round(t, 3))
    return out


def showing_after(t: float, marks: list[float]) -> bool:
    """True when the DEPOIS picture is on screen at time t (swaps happen mid-blink)."""
    return sum(1 for b in marks if t >= b) % 2 == 1


def simulate_mudou(style, rng, *, width, height, fps, duration, day: int = 1):
    k = width / 1080
    room, items_a, items_b, diffs = build_mudou(rng, width, height, day)
    surf_a, surf_b = render_room(room, items_a), render_room(room, items_b)
    px, py, pw, ph = mudou_panel(width, height)
    ask_t, end_t = at.windows(duration)
    marks = blinks(duration)

    def stage(ctx, t, lang, kk):                      # the picture, never marked
        after = showing_after(t, marks)
        a = min(1.0, t / 0.25)
        ctx.set_source_surface(surf_b if after else surf_a, px, py)
        ctx.paint_with_alpha(a)
        cover = max([0.0] + [min(1.0, (BLINK / 2 - abs(t - b)) / 0.07) for b in marks if abs(t - b) < BLINK / 2])
        if cover > 0:                                      # the blink: an opaque flash over the picture
            at.rounded(ctx, px, py, pw, ph, 30 * kk)
            ctx.set_source_rgba(0.98, 0.98, 1.0, cover)
            ctx.fill()
        if t >= at.T_TITLE - 0.4:                          # which picture is this?
            txt = at.tr(TEXT["after" if after else "before"], lang)
            since = t - max([at.T_TITLE - 0.4] + [b for b in marks if t >= b])
            at.label(ctx, txt, px + pw / 2, py - 2 * kk, 64 * kk, min(1.0, since / 0.15),
                     scale=1 + 0.3 * math.exp(-since * 8), fill=at.GOLD if after else at.WHITE)

    def overlay(ctx, t, lang, kk):
        at.talk(ctx, t, ask_t, end_t, at.tr(at.ASK["mudou"], lang), lang, day, style, width, height, kk)

    draw = at.compose(stage, overlay, ask_t, width, height)

    def intensity(ts):
        return np.where(ts < ask_t, 0.4 + 0.45 * np.clip((ts - at.T_TITLE) / (ask_t - at.T_TITLE), 0, 1), 0.55)

    events = [Event(b, "lane", 0.5, 0.4, 7, 0.6) for b in marks] + [Event(0.05, "lane", 0.5, 0.3, 3, 0.5)]
    events += [Event(ask_t, "lane", 0.5, 0.5, p, 0.7) for p in (2, 4, 7)]
    tl = at.timeline("mudou", style, width, height, fps, duration, draw, events,
                     {"change": diffs[0]["op"] if diffs else "", "blinks": marks, "ask_at": round(ask_t, 2),
                      "cover_at": round(at.T_TITLE + 0.8, 2), "salt": len(items_a)}, intensity)
    tl.meta["_stage"] = stage
    return tl
