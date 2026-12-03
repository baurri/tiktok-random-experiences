"""HTTP API + dashboard. Run with:  .venv\\Scripts\\python run.py"""
from __future__ import annotations

import random
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from engine.styles import STYLES

from . import config, db, notify, photos, planner, tiktok, worker
from .config import DATA, ensure_dirs, load, tz

STATIC = Path(__file__).parent / "static"

STYLE_NAMES = {
    "cyberpunk": "Cyberpunk Neon", "zen": "Asian Zen", "clean": "Clean Minimal", "gotico": "Dark Gothic",
    "vaporwave": "Vaporwave", "synthwave": "Synthwave 80s", "oceano": "Deep Ocean", "arcade": "Arcade 8-bit",
    "cosmico": "Cosmic", "floresta": "Enchanted Forest", "glitch": "Digital Glitch", "lofi": "Lo-fi Cafe",
    "aurora": "Northern Lights",
}

RULE_NAMES = {
    "multiply": "Portal split", "pendulum": "Pendulum wave", "arcs": "Polyrhythm arcs",
    "shatter": "Split until gone", "orbits": "Harmonic orbits", "grow": "Grows on every bounce",
    "escape": "Escape the rings", "spiro": "Spirograph", "chain": "Chain reaction",
    "battle": "Color battle", "spiral": "Spiral illusion", "chaser": "Ghost okra illusion",
    "afterimage": "Afterimage illusion", "territory": "Paint war", "royale": "Battle royale",
    "race": "Okra race", "zone": "King of the hill", "waves": "Color waves",
    "drops": "Lake drops", "horde": "Horde vs boss", "crowd": "Crowd gates", "pixels": "Pixel shooters",
    "merge": "Merge jar", "bricks": "Bricks rounds", "tower": "Power tower", "ballrun": "Ball multiplier",
    "elim": "Number elimination", "sort": "Ball sort", "guess": "Guess the count",
    "contagem": "Counting series",
    "diferencas": "Attention: spot the difference", "mudou": "Attention: what changed",
    "panelas": "Attention: pot shuffle", "intruso": "Attention: odd one out", "desfile": "Attention: parade count",
}


class MonthApproval(BaseModel):
    month: str = "all"  # "all" = every upcoming video, or "YYYY-MM" in the studio's timezone


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_dirs()
    worker.start()
    yield
    worker.stop()


app = FastAPI(title="Random Video Studio", lifespan=lifespan)
ensure_dirs()
# only the media folders: data/ also holds settings.json (bot token, keys), the TikTok token,
# the database and the log, and the panel listens on the whole network (server_host 0.0.0.0)
for _sub in ("videos", "thumbs", "social", "showcase"):
    app.mount(f"/media/{_sub}", StaticFiles(directory=DATA / _sub, check_dir=False), name=f"media-{_sub}")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _public(row: dict) -> dict:
    out = db.to_public(row)
    out["video_url"] = f"/media/videos/{row['video_path']}" if row.get("video_path") else None
    out["thumb_url"] = f"/media/thumbs/{row['thumb_path']}" if row.get("thumb_path") else None
    out["style_name"] = STYLE_NAMES.get(row["style"], row["style"])
    out["rule_name"] = RULE_NAMES.get(row["mechanic"], row["mechanic"])
    if row.get("episode"):
        out["rule_name"] += f" #{row['episode']}"
    return out


def _photo_public(row: dict) -> dict:
    image = config.SOCIAL / row["image"] if row.get("image") else None
    return {**row, "kind": "photo",
            "image_url": f"/media/social/{row['image']}" if image and image.exists() else None}


def photo_timeline(start, end) -> list[dict]:
    """Photo posts for the panel: what happened on past photo days, and the next ones."""
    rows = [_photo_public(r) for r in db.query("SELECT * FROM photos WHERE scheduled_at BETWEEN ? AND ? "
                                               "ORDER BY scheduled_at", (db.iso(start), db.iso(end)))]
    cfg = load()
    rows += [{"kind": "photo", "status": "upcoming", "scheduled_at": db.iso(when), "id": f"next-{i}"}
             for i, when in enumerate(photos.upcoming(cfg, db.now_utc(), n=12)) if when <= end]
    return rows


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/timeline")
def timeline(days_back: int = 7, days_ahead: int = 62):  # covers the next month to approve
    now = db.now_utc()
    rows = db.query("SELECT * FROM videos WHERE scheduled_at BETWEEN ? AND ? ORDER BY scheduled_at",
                    (db.iso(now - timedelta(days=days_back)), db.iso(now + timedelta(days=days_ahead))))
    return {"now": db.iso(now), "videos": [_public(r) for r in rows],
            "photos": photo_timeline(now - timedelta(days=days_back), now + timedelta(days=days_ahead))}


@app.get("/api/status")
def status():
    cfg = load()
    counts = {r["status"]: r["n"] for r in db.query("SELECT status, COUNT(*) n FROM videos GROUP BY status")}
    nxt = db.query("SELECT * FROM videos WHERE status IN ('ready','approved','planned','rendering','needs_auth') "
                   "AND scheduled_at >= ? ORDER BY scheduled_at LIMIT 1", (db.iso(db.now_utc()),))
    return {
        "now": db.iso(db.now_utc()),
        "timezone": cfg["timezone"],
        "slots": cfg["slots"],
        "tiktok_connected": tiktok.is_connected(cfg),
        "tiktok_configured": bool(cfg.get("tiktok_client_key")),
        "telegram_configured": notify.configured(cfg),
        "counts": counts,
        "post_mode": cfg.get("post_mode", "private"),
        "auto_approve": bool(cfg.get("auto_approve")),
        "next": _public(nxt[0]) if nxt else None,
        "worker": {k: v for k, v in worker.state.items() if k != "last_error"},
        "last_error": (worker.state.get("last_error") or "")[-600:],
        "styles": {k: {"name": STYLE_NAMES.get(k, s.name), "colors": list(s.palette[:3]), "bg": s.bg_bottom}
                   for k, s in STYLES.items()},
        "rules": RULE_NAMES,
    }


def _require(video_id: int) -> dict:
    row = db.get(video_id)
    if not row:
        raise HTTPException(404, "video not found")
    return row


@app.post("/api/videos/{video_id}/skip")
def skip(video_id: int):
    row = _require(video_id)
    if row["status"] not in ("planned", "ready", "approved", "needs_auth", "failed"):
        raise HTTPException(409, f"cannot skip a '{row['status']}' video")
    db.update(video_id, status="skipped")
    planner.ensure_plan()                      # its slot gets a fresh video
    return {"ok": True}


@app.post("/api/videos/{video_id}/rerender")
def rerender(video_id: int):
    row = _require(video_id)
    if row["status"] in ("rendering", "posting", "posted"):
        raise HTTPException(409, f"cannot regenerate a '{row['status']}' video")
    db.update(video_id, status="planned", seed=random.randrange(10**9), video_path=None, thumb_path=None,
              hook=None, caption=None, meta_json=None, error=None,
              approved_at=None, consent_version=None)
    return {"ok": True}


def _require_delivery() -> None:
    """The channel the video goes out through must be ready (see config "post_mode")."""
    cfg = load()
    if cfg.get("post_mode") == "telegram":
        if not notify.configured(cfg):
            raise HTTPException(409, "Telegram not set up: run scripts/telegram_setup.py first")
    elif not tiktok.is_connected(cfg):
        raise HTTPException(409, "TikTok not connected: run scripts/tiktok_login.py first")


def _approve_fields() -> dict:
    return {"status": "approved", "approved_at": db.iso(db.now_utc()),
            "consent_version": db.CONSENT_VERSION, "error": None}


@app.post("/api/approve-month")
def approve_month(body: MonthApproval):
    """Bulk approval with the default settings: every rendered, still-future video
    (of that month, or all of them) is sent at its time slot."""
    zone = tz(load())
    soon = db.now_utc() + timedelta(minutes=1)
    ids = [r["id"] for r in db.query("SELECT id, scheduled_at FROM videos WHERE status = 'ready' "
                                     "AND video_path IS NOT NULL AND scheduled_at > ?", (db.iso(soon),))
           if body.month == "all"
           or datetime.fromisoformat(r["scheduled_at"]).astimezone(zone).strftime("%Y-%m") == body.month]
    for vid in ids:
        db.update(vid, **_approve_fields())
    return {"ok": True, "approved": len(ids)}


@app.post("/api/videos/{video_id}/unapprove")
def unapprove(video_id: int):
    row = _require(video_id)
    if row["status"] != "approved":
        raise HTTPException(409, "only approved videos can go back to review")
    db.update(video_id, status="ready", approved_at=None, consent_version=None)   # hold it: skipped at its time
    return {"ok": True}


@app.post("/api/videos/{video_id}/send-now")
def send_now(video_id: int):
    """Approve this one video and send it right away (Telegram, or the TikTok inbox)."""
    row = _require(video_id)
    if row["status"] not in ("ready", "approved", "needs_auth") or not row.get("video_path"):
        raise HTTPException(409, "the video must be rendered first")
    _require_delivery()
    db.update(video_id, **_approve_fields(), scheduled_at=db.iso(db.now_utc()))
    worker.wake()
    return {"ok": True}


@app.post("/api/videos/{video_id}/retry")
def retry(video_id: int):
    """Post again a video that failed AFTER the creator approved it (e.g. a network drop).
    Reuses that approval; anything else must be approved again."""
    row = _require(video_id)
    if row["status"] != "failed":
        raise HTTPException(409, "only failed posts can be retried")
    if not row.get("approved_at") or row.get("consent_version") != db.CONSENT_VERSION:
        raise HTTPException(409, "this post needs to be reviewed and approved again")
    if not row.get("video_path"):
        raise HTTPException(409, "the video file is missing: generate another video")
    _require_delivery()
    db.update(video_id, status="approved", error=None, scheduled_at=db.iso(db.now_utc()))
    worker.wake()
    return {"ok": True}
