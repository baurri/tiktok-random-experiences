"""SQLite storage. One row per video, from plan to post."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import DB_PATH, ensure_dirs

# planned -> rendering -> ready -> approved -> posting -> posted
#                     \-> failed                    \-> failed | needs_auth | missed
STATUSES = ("planned", "rendering", "ready", "approved", "posting", "posted", "failed",
            "needs_auth", "missed", "skipped")
CONSENT_VERSION = "inbox-monthly-v1"   # approvals from older flows must be redone

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    status        TEXT NOT NULL DEFAULT 'planned',
    style         TEXT NOT NULL,
    mechanic      TEXT NOT NULL,
    seed          INTEGER NOT NULL,
    duration      REAL NOT NULL,
    scheduled_at  TEXT NOT NULL,          -- UTC ISO-8601
    hook          TEXT,
    caption       TEXT,
    video_path    TEXT,
    thumb_path    TEXT,
    meta_json     TEXT,
    error         TEXT,
    privacy       TEXT,
    disable_comment INTEGER,
    disable_duet  INTEGER,
    disable_stitch INTEGER,
    brand_content_toggle INTEGER,
    brand_organic_toggle INTEGER,
    is_aigc      INTEGER,
    approved_at   TEXT,
    consent_version TEXT,
    publish_id    TEXT,
    render_seconds REAL,
    created_at    TEXT NOT NULL,
    rendered_at   TEXT,
    posted_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_videos_sched ON videos(scheduled_at);
CREATE INDEX IF NOT EXISTS idx_videos_status ON videos(status);

-- photo posts (Dec 2026): one row per photo day, whatever happened on it
CREATE TABLE IF NOT EXISTS photos (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    day           TEXT NOT NULL UNIQUE,   -- local date of the photo day (YYYY-MM-DD)
    scheduled_at  TEXT NOT NULL,          -- UTC ISO-8601
    status        TEXT NOT NULL,          -- sending | sent | failed | skipped | missed
    num           TEXT,                   -- NN of data/social/NN.png (an image counts as used once 'sent')
    image         TEXT,
    caption       TEXT,
    error         TEXT,
    sent_at       TEXT,
    created_at    TEXT NOT NULL
);
"""

_lock = threading.Lock()


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    ensure_dirs()
    with _lock:
        con = sqlite3.connect(DB_PATH, timeout=30)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        finally:
            con.close()


def init() -> None:
    with connect() as con:
        con.executescript(SCHEMA)
        # Additive migration for databases created before per-post approval.
        columns = {row[1] for row in con.execute("PRAGMA table_info(videos)")}
        additions = {
            "disable_comment": "INTEGER",
            "disable_duet": "INTEGER",
            "disable_stitch": "INTEGER",
            "brand_content_toggle": "INTEGER",
            "brand_organic_toggle": "INTEGER",
            "is_aigc": "INTEGER",
            "approved_at": "TEXT",
            "consent_version": "TEXT",
            "notified_at": "TEXT",      # Telegram notice sent (it waits until TikTok shows the draft)
            "episode": "INTEGER",       # daily counting series: episode number (NULL for other videos)
        }
        for name, kind in additions.items():
            if name not in columns:
                con.execute(f"ALTER TABLE videos ADD COLUMN {name} {kind}")
                if name == "notified_at":       # everything posted before this column was already announced
                    con.execute("UPDATE videos SET notified_at = posted_at WHERE posted_at IS NOT NULL")


def insert(**fields) -> int:
    fields.setdefault("created_at", iso(now_utc()))
    cols = ", ".join(fields)
    qs = ", ".join("?" for _ in fields)
    with connect() as con:
        cur = con.execute(f"INSERT INTO videos ({cols}) VALUES ({qs})", tuple(fields.values()))
        return int(cur.lastrowid)


def update(video_id: int, **fields) -> None:
    sets = ", ".join(f"{k} = ?" for k in fields)
    with connect() as con:
        con.execute(f"UPDATE videos SET {sets} WHERE id = ?", (*fields.values(), video_id))


def get(video_id: int) -> dict | None:
    with connect() as con:
        row = con.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
    return dict(row) if row else None


def query(sql: str, args: tuple = ()) -> list[dict]:
    with connect() as con:
        return [dict(r) for r in con.execute(sql, args).fetchall()]


def photo_insert(**fields) -> int:
    fields.setdefault("created_at", iso(now_utc()))
    with connect() as con:
        cur = con.execute(f"INSERT INTO photos ({', '.join(fields)}) VALUES ({', '.join('?' for _ in fields)})",
                          tuple(fields.values()))
        return int(cur.lastrowid)


def photo_update(photo_id: int, **fields) -> None:
    with connect() as con:
        con.execute(f"UPDATE photos SET {', '.join(f'{k} = ?' for k in fields)} WHERE id = ?",
                    (*fields.values(), photo_id))


def to_public(row: dict) -> dict:
    out = dict(row)
    out["meta"] = json.loads(row["meta_json"]) if row.get("meta_json") else {}
    out.pop("meta_json", None)
    return out
