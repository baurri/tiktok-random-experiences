"""Re-plan an already planned/approved queue for the daily series
(CLI: scripts/replan_series.py).

- every future video in the series slot on a series day becomes "Desafio da contagem #N"
  for that date (a new 'planned' row: the studio renders it and approves it);
- every future video in the attention slot (12:30) becomes that day's attention game
  (planner.attention_game), unless it already is that game;
- every future video of a format in "rotation_exclude" (guess), or an attention game / series
  episode outside its own slot, becomes another format, picked like the planner does,
  avoiding its neighbours' styles/formats;
- everything else stays as it is.
Each replacement happens in one transaction (old row 'skipped', new row 'planned' at the
same minute), so the planner never sees an empty slot. Running it again changes nothing
that is already right.
"""
from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from engine.mechanics import SERIES

from . import db, planner
from .config import tz

LIVE = ("planned", "ready", "approved", "needs_auth")
MIN_LEAD = timedelta(minutes=20)      # leave alone what the post loop may be sending right now


def backup() -> Path:
    """data/app.db -> data/app.db.bak-YYYYmmdd-HHMMSS (a consistent copy even while the studio writes)."""
    out = db.DB_PATH.with_name(f"{db.DB_PATH.name}.bak-{datetime.now():%Y%m%d-%H%M%S}")
    src, dst = sqlite3.connect(db.DB_PATH), sqlite3.connect(out)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return out


def slot_of(cfg: dict, local: datetime) -> str | None:
    minute = local.hour * 60 + local.minute
    for s in cfg["slots"]:
        h, m = map(int, s.split(":"))
        if abs(minute - (h * 60 + m)) < 40:
            return s
    return None


def _neighbours(rows: list[dict], row: dict):
    others = [r for r in rows if r["id"] != row["id"] and r["status"] in planner.OCCUPIED]
    before = [(r["style"], r["mechanic"]) for r in others if r["scheduled_at"] < row["scheduled_at"]]
    after = [(r["style"], r["mechanic"]) for r in others if r["scheduled_at"] > row["scheduled_at"]]
    return before, after


def pick_between(rng: random.Random, before, after, weights: dict, exclude: set[str]) -> tuple[str, str]:
    """Like planner._pick, for a slot in the middle of a queue: no style of the 3 posts before
    or after it, no format of the 2 before or after it."""
    styles = {s for s, _ in before[-3:] + after[:3]}
    mechs = {m for _, m in before[-2:] + after[:2]}
    recent = set(before[-30:])
    pairs = planner.valid_pairs(exclude)
    pool = ([p for p in pairs if p[0] not in styles and p[1] not in mechs and p not in recent]
            or [p for p in pairs if p[0] not in styles] or pairs)
    w = [weights.get("style", {}).get(s, 1.0) * weights.get("mechanic", {}).get(m, 1.0) for s, m in pool]
    return rng.choices(pool, weights=w, k=1)[0]


def _replace(old: dict, new: dict, reason: str) -> int:
    """Old row skipped and its replacement inserted in one transaction."""
    new = {**new, "created_at": db.iso(db.now_utc())}
    with db.connect() as con:
        cur = con.execute("UPDATE videos SET status = 'skipped', error = ? WHERE id = ? AND status = ?",
                          (reason, old["id"], old["status"]))
        if cur.rowcount != 1:
            raise RuntimeError(f"#{old['id']} changed while re-planning; run again")
        cur = con.execute(f"INSERT INTO videos ({', '.join(new)}) VALUES ({', '.join('?' for _ in new)})",
                          tuple(new.values()))
        return int(cur.lastrowid)


def replan(cfg: dict, now: datetime | None = None, guess_only: bool = False, dry_run: bool = False) -> list[str]:
    """Apply the series rules (counting series, attention games) to the future queue. Returns one
    line per replacement."""
    now = now or db.now_utc()
    zone = tz(cfg)
    s_slot, a_slot, exclude = planner.series_slot(cfg), planner.attention_slot(cfg), planner.rotation_exclude(cfg)
    weights = cfg.get("weights", {})
    lo, hi = cfg["duration_range"]
    lines = []
    rows = db.query("SELECT * FROM videos ORDER BY scheduled_at")
    for row in [r for r in rows if r["status"] in LIVE]:
        when = datetime.fromisoformat(row["scheduled_at"])
        if when <= now + MIN_LEAD:
            continue
        local = when.astimezone(zone)
        slot = slot_of(cfg, local)
        episode = planner.episode_for(cfg, local.date()) if slot and slot == s_slot else None
        game = planner.attention_game(cfg, local.date()) if slot and slot == a_slot else None
        rng = random.Random(f"replan#{row['id']}")
        before, after = _neighbours(rows, row)
        base = {"status": "planned", "seed": rng.randrange(10**9), "scheduled_at": row["scheduled_at"]}
        if episode:
            if guess_only or (row["mechanic"] == SERIES and row.get("episode") == episode):
                continue
            new = {**base, "style": planner.pick_series_style(rng, before[-3:] + after[:3], weights),
                   "mechanic": SERIES, "duration": planner.series_duration(cfg, episode), "episode": episode}
            reason = f"replaced: daily counting series #{episode} takes this slot"
        elif game:
            if guess_only or row["mechanic"] == game:
                continue
            new = {**base, "style": planner.pick_series_style(rng, before[-3:] + after[:3], weights, game),
                   "mechanic": game, "duration": planner.attention_duration(game)}
            reason = f"replaced: the daily attention game ({game}) takes this slot"
        elif row["mechanic"] in exclude:
            style, mech = pick_between(rng, before, after, weights, exclude)
            new = {**base, "style": style, "mechanic": mech, "duration": round(rng.uniform(lo, hi), 1)}
            reason = f"replaced: {row['mechanic']} left the rotation (daily series)"
        else:
            continue
        lines.append(f"{local:%a %d/%m %H:%M}  #{row['id']} {row['style']}/{row['mechanic']} ({row['status']})  ->  "
                     f"{new['style']}/{new['mechanic']}{' #%d' % episode if episode else ''}")
        if not dry_run:
            new_id = _replace(row, new, reason)
            rows = sorted([r for r in rows if r["id"] != row["id"]] + [{**new, "id": new_id}],
                          key=lambda r: r["scheduled_at"])
    return lines
