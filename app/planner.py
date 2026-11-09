"""Daily schedule: which video goes out when.

Strategy (v1, before we have analytics):
- 6 posts/day at Brazilian peak-ish times (configurable), +-12 min of jitter
- never the same style twice within the last 3 posts, nor the same rule
  within the last 2, nor the exact same combo within the last 30
- style/rule pairs must match moods (no frantic rule on a calm style)
- every duration is monetizable (62-90 s)
Later, `weights` in settings.json can bias styles/rules toward what performs.
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta

from engine.mechanics import MECHANICS, MOODS
from engine.styles import STYLES

from . import db
from .config import load, tz

OCCUPIED = ("planned", "rendering", "ready", "approved", "posting", "posted", "needs_auth")


def valid_pairs() -> list[tuple[str, str]]:
    return [(s, m) for s, st in STYLES.items() for m in MECHANICS if st.mood in MOODS[m]]


def _pick(rng: random.Random, recent: list[tuple[str, str]], weights: dict) -> tuple[str, str]:
    last_styles = [s for s, _ in recent[-3:]]
    last_mechs = [m for _, m in recent[-2:]]
    recent_pairs = set(recent[-30:])
    pool = [(s, m) for s, m in valid_pairs()
            if s not in last_styles and m not in last_mechs and (s, m) not in recent_pairs]
    if not pool:                                   # relax gracefully if constraints are too tight
        pool = [(s, m) for s, m in valid_pairs() if s not in last_styles[-1:]] or valid_pairs()
    w = [weights.get("style", {}).get(s, 1.0) * weights.get("mechanic", {}).get(m, 1.0) for s, m in pool]
    return rng.choices(pool, weights=w, k=1)[0]


def ensure_plan(now: datetime | None = None) -> int:
    """Fill every empty future slot for today + N days. Returns how many were added."""
    cfg = load()
    zone = tz(cfg)
    now = now or db.now_utc()
    local_now = now.astimezone(zone)
    rows = db.query("SELECT style, mechanic, scheduled_at, status FROM videos ORDER BY scheduled_at")
    taken = [datetime.fromisoformat(r["scheduled_at"]) for r in rows if r["status"] in OCCUPIED]
    recent = [(r["style"], r["mechanic"]) for r in rows if r["status"] in OCCUPIED]
    added = 0
    lo, hi = cfg["duration_range"]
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
            style, mech = _pick(rng, recent, cfg.get("weights", {}))
            db.insert(status="planned", style=style, mechanic=mech, seed=rng.randrange(10**9),
                      duration=round(rng.uniform(lo, hi), 1), scheduled_at=db.iso(when))
            taken.append(when)
            recent.append((style, mech))
            added += 1
    return added
