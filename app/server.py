"""HTTP API + dashboard. Run with:  .venv\\Scripts\\python run.py"""
from __future__ import annotations

import random
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from engine.styles import STYLES

from . import db, planner, tiktok, worker
from .config import DATA, ensure_dirs, load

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
    "drops": "Lake drops",
}


class Approval(BaseModel):
    caption: str
    privacy: str
    disable_comment: bool
    disable_duet: bool
    disable_stitch: bool
    commercial: bool = False
    brand_content: bool = False
    brand_organic: bool = False
    is_aigc: bool = False
    consent: bool
    post_now: bool = False


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_dirs()
    worker.start()
    yield
    worker.stop()


app = FastAPI(title="Random Video Studio", lifespan=lifespan)
ensure_dirs()
app.mount("/media", StaticFiles(directory=DATA), name="media")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _public(row: dict) -> dict:
    out = db.to_public(row)
    out["video_url"] = f"/media/videos/{row['video_path']}" if row.get("video_path") else None
    out["thumb_url"] = f"/media/thumbs/{row['thumb_path']}" if row.get("thumb_path") else None
    out["style_name"] = STYLE_NAMES.get(row["style"], row["style"])
    out["rule_name"] = RULE_NAMES.get(row["mechanic"], row["mechanic"])
    return out


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/timeline")
def timeline(days_back: int = 7, days_ahead: int = 10):  # covers the whole week to approve
    now = db.now_utc()
    rows = db.query("SELECT * FROM videos WHERE scheduled_at BETWEEN ? AND ? ORDER BY scheduled_at",
                    (db.iso(now - timedelta(days=days_back)), db.iso(now + timedelta(days=days_ahead))))
    return {"now": db.iso(now), "videos": [_public(r) for r in rows]}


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
        "privacy": cfg.get("tiktok_privacy"),
        "counts": counts,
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
              hook=None, caption=None, meta_json=None, error=None, privacy=None,
              disable_comment=None, disable_duet=None, disable_stitch=None,
              brand_content_toggle=None, brand_organic_toggle=None, is_aigc=None,
              approved_at=None, consent_version=None)
    return {"ok": True}


@app.get("/api/tiktok/creator-info")
def creator_info():
    cfg = load()
    if not tiktok.is_connected(cfg):
        raise HTTPException(409, "TikTok not connected")
    try:
        info = tiktok.creator_info(cfg)
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc
    return {
        "nickname": info.get("creator_nickname") or "—",
        "privacy_options": info.get("privacy_level_options") or [],
        "comment_disabled": bool(info.get("comment_disabled")),
        "duet_disabled": bool(info.get("duet_disabled")),
        "stitch_disabled": bool(info.get("stitch_disabled")),
        "max_duration": info.get("max_video_post_duration_sec"),
    }


@app.post("/api/videos/{video_id}/approve")
def approve(video_id: int, approval: Approval):
    row = _require(video_id)
    if row["status"] not in ("ready", "approved", "needs_auth", "failed") or not row.get("video_path"):
        raise HTTPException(409, "the video must be ready first")
    if not approval.consent:
        raise HTTPException(422, "confirme o consentimento antes de aprovar")
    if not approval.post_now and row["scheduled_at"] <= db.iso(db.now_utc() + timedelta(minutes=1)):
        raise HTTPException(409, "this video's time slot has passed; use Post now instead")
    if len(approval.caption.encode("utf-16-le")) // 2 > 2200:
        raise HTTPException(422, "a legenda excede 2.200 caracteres")
    cfg = load()
    if not tiktok.is_connected(cfg):
        raise HTTPException(409, "TikTok not connected")
    try:
        info = tiktok.creator_info(cfg)
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc
    options = info.get("privacy_level_options") or []
    if approval.privacy not in options:
        raise HTTPException(422, "choose a privacy option available for this account")
    max_duration = info.get("max_video_post_duration_sec")
    if max_duration and row["duration"] > max_duration:
        raise HTTPException(422, f"the video exceeds this account's {max_duration}-second limit")
    if approval.commercial and not (approval.brand_content or approval.brand_organic):
        raise HTTPException(422, "indicate whether the content promotes your brand, a third party, or both")
    if not approval.commercial and (approval.brand_content or approval.brand_organic):
        raise HTTPException(422, "turn on commercial content disclosure")
    if approval.brand_content and approval.privacy == "SELF_ONLY":
        raise HTTPException(422, "branded content cannot use the Only me privacy option")
    if info.get("comment_disabled") and not approval.disable_comment:
        raise HTTPException(422, "comments are disabled in the account settings")
    if info.get("duet_disabled") and not approval.disable_duet:
        raise HTTPException(422, "duet is disabled in the account settings")
    if info.get("stitch_disabled") and not approval.disable_stitch:
        raise HTTPException(422, "stitch is disabled in the account settings")
    fields = {
        "status": "approved",
        "caption": approval.caption,
        "privacy": approval.privacy,
        "disable_comment": int(approval.disable_comment),
        "disable_duet": int(approval.disable_duet),
        "disable_stitch": int(approval.disable_stitch),
        "brand_content_toggle": int(approval.brand_content),
        "brand_organic_toggle": int(approval.brand_organic),
        "is_aigc": int(approval.is_aigc),
        "approved_at": db.iso(db.now_utc()),
        "consent_version": db.CONSENT_VERSION,
        "error": None,
    }
    if approval.post_now:
        fields["scheduled_at"] = db.iso(db.now_utc())
    db.update(video_id, **fields)
    if approval.post_now:
        worker.wake()
    return {"ok": True, "status": "approved"}


@app.post("/api/videos/{video_id}/retry")
def retry(video_id: int):
    """Post again a video that failed AFTER the creator approved it (e.g. a network drop).
    Reuses that explicit approval; anything else must go through the review screen again."""
    row = _require(video_id)
    if row["status"] != "failed":
        raise HTTPException(409, "only failed posts can be retried")
    if not row.get("approved_at") or row.get("consent_version") != db.CONSENT_VERSION:
        raise HTTPException(409, "this post needs to be reviewed and approved again")
    if not row.get("video_path"):
        raise HTTPException(409, "the video file is missing: generate another video")
    if not tiktok.is_connected(load()):
        raise HTTPException(409, "TikTok not connected: run scripts/tiktok_login.py first")
    db.update(video_id, status="approved", error=None, scheduled_at=db.iso(db.now_utc()))
    worker.wake()
    return {"ok": True}


@app.post("/api/videos/{video_id}/post-now")
def post_now(video_id: int):
    row = _require(video_id)
    if row["status"] != "approved" or not row.get("approved_at"):
        raise HTTPException(409, "approve the post options first")
    db.update(video_id, scheduled_at=db.iso(db.now_utc()))
    worker.wake()
    return {"ok": True}
