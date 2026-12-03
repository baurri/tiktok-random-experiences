"""Daily schedule: which video goes out when.

Strategy (v1, before we have analytics):
- 3 posts/day at Brazilian peak-ish times (configurable), +-12 min of jitter
- never the same style twice within the last 3 posts, nor the same rule
  within the last 2, nor the exact same combo within the last 30
- style/rule pairs must match moods (no frantic rule on a calm style)
- 35-50 s videos: long enough for a story with tension; config duration_range
Later, `weights` in settings.json can bias styles/rules toward what performs.

Daily counting series (Dec 2026): the series slot (config "series_slot", 21:30) carries
"Desafio da contagem #N" every day. N belongs to the slot's date (see episode_for), so
re-plans, skips and missed posts never shift the numbering. The other slots keep rotating
the test formats, minus "rotation_exclude" (guess): never two counting videos in a day.

Daily lunch series (Dec 2026): the attention slot (config "attention_slot", 12:30) carries a
"Jogo de atenção" every day (engine/mechanics/attention.py). The game belongs to the slot's
date (attention_game): shuffled cycles of all the games, so each one comes round once per
cycle and the same game never runs two days in a row. The attention games and the counting
series never enter the other slots' rotation.
"""
from __future__ import annotations

import random
from datetime import date as Date, datetime, timedelta
from functools import lru_cache

from engine.mechanics import ACTIVE, ATTENTION, ATTENTION_DURATION, MOODS, SERIES
from engine.styles import STYLES

from . import db
from .config import load, tz

OCCUPIED = ("planned", "rendering", "ready", "approved", "posting", "posted", "needs_auth")


def episode_for(cfg: dict, day: Date) -> int | None:
    """Episode number of the series video planned on `day` (local date of the slot):
    days since series_start + 1, or None when the series is off or hasn't started."""
    if not cfg.get("series_enabled"):
        return None
    n = (day - Date.fromisoformat(cfg["series_start"])).days + 1
    return n if n >= 1 else None


def series_slot(cfg: dict) -> str | None:
    """The slot that carries the series ("HH:MM"), or None when the series is off."""
    slot = cfg.get("series_slot")
    return slot if cfg.get("series_enabled") and slot in cfg["slots"] else None


def rotation_exclude(cfg: dict) -> set[str]:
    """Formats the rotating slots never get: the series and the attention games always (they have
    their own slots), plus config "rotation_exclude" while the series runs."""
    return ({SERIES} | set(ATTENTION)
            | (set(cfg.get("rotation_exclude", [])) if cfg.get("series_enabled") else set()))


def attention_slot(cfg: dict) -> str | None:
    """The slot of the lunch attention game ("HH:MM"), or None when it is off. The counting
    series keeps its slot if both ask for the same one."""
    slot = cfg.get("attention_slot")
    ok = cfg.get("attention_enabled") and slot in cfg["slots"] and slot != series_slot(cfg)
    return slot if ok else None


def attention_day(cfg: dict, day: Date) -> int | None:
    """Day number of the attention game on `day` (local date of the slot): days since
    attention_start + 1, or None when it is off or hasn't started. Never shown: it only
    turns the rotation and the end card's invitation."""
    if not cfg.get("attention_enabled"):
        return None
    n = (day - Date.fromisoformat(cfg["attention_start"])).days + 1
    return n if n >= 1 else None


def attention_games(cfg: dict) -> tuple[str, ...]:
    games = [g for g in cfg.get("attention_games") or ATTENTION if g in ATTENTION]
    return tuple(dict.fromkeys(games))


@lru_cache(maxsize=4096)
def _attention_cycle(games: tuple[str, ...], block: int) -> tuple[str, ...]:
    """The order of the games in cycle `block`: the first cycle in config order, then a shuffle of
    all of them that never starts with the game that ended the previous cycle."""
    if block == 0:
        return games
    order = random.Random(f"attention#{block}#{','.join(games)}").sample(list(games), len(games))
    if block > 0 and len(games) > 1 and order[0] == _attention_cycle(games, block - 1)[-1]:
        order[0], order[1] = order[1], order[0]
    return tuple(order)


def attention_game(cfg: dict, day: Date) -> str | None:
    """The attention game of `day`: cycles of all the games, each cycle shuffled, so every game
    comes round once per cycle and the same game never runs two days in a row."""
    n, games = attention_day(cfg, day), attention_games(cfg)
    if n is None or not games:
        return None
    block, pos = divmod(n - 1, len(games))
    for b in range(0, block, 256):                     # warm the cache in steps (no deep recursion)
        _attention_cycle(games, b)
    return _attention_cycle(games, block)[pos]


def attention_duration(game: str) -> float:
    """Video length of an attention game: what it needs at its exact tempo (about 22-26 s)."""
    return round(max(20.0, ATTENTION_DURATION[game]), 1)


def valid_pairs(exclude: set[str] | frozenset = frozenset()) -> list[tuple[str, str]]:
    return [(s, m) for s, st in STYLES.items() for m in ACTIVE if m not in exclude and st.mood in MOODS[m]]


def _pick(rng: random.Random, recent: list[tuple[str, str]], weights: dict,
          exclude: set[str] | frozenset = frozenset()) -> tuple[str, str]:
    last_styles = [s for s, _ in recent[-3:]]
    last_mechs = [m for _, m in recent[-2:]]
    recent_pairs = set(recent[-30:])
    pairs = valid_pairs(exclude)
    pool = [(s, m) for s, m in pairs
            if s not in last_styles and m not in last_mechs and (s, m) not in recent_pairs]
    if not pool:                                   # relax gracefully if constraints are too tight
        pool = [(s, m) for s, m in pairs if s not in last_styles[-1:]] or pairs
    w = [weights.get("style", {}).get(s, 1.0) * weights.get("mechanic", {}).get(m, 1.0) for s, m in pool]
    return rng.choices(pool, weights=w, k=1)[0]


def pick_series_style(rng: random.Random, recent: list[tuple[str, str]], weights: dict,
                      mechanic: str = SERIES) -> str:
    """The episode's look: a style that suits the series (or the attention game), not used by the
    last 3 posts."""
    last_styles = [s for s, _ in recent[-3:]]
    fits = [s for s, st in STYLES.items() if st.mood in MOODS[mechanic]]
    pool = [s for s in fits if s not in last_styles] or fits
    return rng.choices(pool, weights=[weights.get("style", {}).get(s, 1.0) for s in pool], k=1)[0]


def series_duration(cfg: dict, episode: int) -> float:
    """Video length of an episode: what its count needs (about 25 s at first), at most the top of
    config duration_range. Shorter than the other formats on purpose: a fast, packed count."""
    from engine.mechanics.series import natural_duration     # heavy module: only when planning one
    _, hi = cfg["duration_range"]
    return round(min(hi, max(20.0, natural_duration(episode))), 1)


def _drop_off_slot(cfg: dict, zone, now: datetime) -> None:
    """When the slots change, future videos that no longer sit on a slot are skipped."""
    slots = [tuple(map(int, s.split(":"))) for s in cfg["slots"]]
    for r in db.query("SELECT id, scheduled_at FROM videos WHERE status IN "
                      "('planned', 'ready', 'approved', 'needs_auth') AND scheduled_at > ?", (db.iso(now),)):
        local = datetime.fromisoformat(r["scheduled_at"]).astimezone(zone)
        minute = local.hour * 60 + local.minute
        if not any(abs(minute - (h * 60 + m)) < 40 for h, m in slots):
            db.update(r["id"], status="skipped", error="schedule changed: no longer a time slot")


def ensure_plan(now: datetime | None = None) -> int:
    """Fill every empty future slot for today + N days. Returns how many were added."""
    cfg = load()
    zone = tz(cfg)
    now = now or db.now_utc()
    local_now = now.astimezone(zone)
    _drop_off_slot(cfg, zone, now)
    rows = db.query("SELECT style, mechanic, scheduled_at, status FROM videos ORDER BY scheduled_at")
    taken = [datetime.fromisoformat(r["scheduled_at"]) for r in rows if r["status"] in OCCUPIED]
    recent = [(r["style"], r["mechanic"]) for r in rows if r["status"] in OCCUPIED]
    added = 0
    lo, hi = cfg["duration_range"]
    s_slot, a_slot, exclude = series_slot(cfg), attention_slot(cfg), rotation_exclude(cfg)
    for day in range(cfg["plan_days_ahead"] + 1):
        date = (local_now + timedelta(days=day)).date()
        for i, slot in enumerate(cfg["slots"]):
            hh, mm = map(int, slot.split(":"))
            base = datetime(date.year, date.month, date.day, hh, mm, tzinfo=zone)
            if any(abs((t - base).total_seconds()) < 40 * 60 for t in taken):
                continue
            rng = random.Random(f"{date.isoformat()}#{i}#{len(rows)}")
            when = base + timedelta(minutes=rng.uniform(-1, 1) * cfg["slot_jitter_min"])
            if when <= now + timedelta(minutes=10):
                continue
            episode = episode_for(cfg, date) if slot == s_slot else None
            game = attention_game(cfg, date) if slot == a_slot else None
            if episode:
                style, mech = pick_series_style(rng, recent, cfg.get("weights", {})), SERIES
                duration = series_duration(cfg, episode)
            elif game:
                style, mech = pick_series_style(rng, recent, cfg.get("weights", {}), game), game
                duration = attention_duration(game)
            else:
                style, mech = _pick(rng, recent, cfg.get("weights", {}), exclude)
                duration = round(rng.uniform(lo, hi), 1)
            db.insert(status="planned", style=style, mechanic=mech, seed=rng.randrange(10**9),
                      duration=duration, scheduled_at=db.iso(when), episode=episode)
            taken.append(when)
            recent.append((style, mech))
            added += 1
    return added
