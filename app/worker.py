"""Background workers: keep the plan full, render ahead of time, post on time.

Two threads so a long render never delays a post:
- render thread: earliest planned video inside the render window -> mp4 + thumbnail
- post thread: approved videos whose time has come -> TikTok (or needs_auth)
"""
from __future__ import annotations

import json
import logging
import subprocess
import threading
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe

from engine.generate import generate_video

from . import db, planner, tiktok
from .captions import make_caption
from .config import THUMBS, VIDEOS, load

log = logging.getLogger("worker")
state = {"rendering": None, "last_render_tick": None, "last_post_tick": None, "started": None,
         "last_error": None}
_stop = threading.Event()
_wake = threading.Event()      # set by the API on "post now" so we don't wait for the next tick


def thumbnail(video: Path, out: Path, at: float) -> None:
    subprocess.run([get_ffmpeg_exe(), "-y", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", str(video),
                    "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "4", str(out)], check=True)


def render_one(row: dict) -> None:
    vid = row["id"]
    db.update(vid, status="rendering", error=None)
    state["rendering"] = vid
    t0 = time.perf_counter()
    try:
        for attempt in range(3):          # transient failures (e.g. ffmpeg out of memory): try again
            try:
                meta = generate_video(row["style"], row["mechanic"], row["seed"], row["duration"], VIDEOS)
                break
            except RuntimeError as exc:
                if "ffmpeg" not in str(exc) or attempt == 2:
                    raise
                log.warning("render #%s attempt %s failed (%s); retrying", vid, attempt + 1, exc)
                time.sleep(20)
        video = Path(meta["video"])
        thumb = THUMBS / f"{video.stem}.jpg"
        thumbnail(video, thumb, meta.get("cover_ms", 1500) / 1000)   # same frame TikTok shows
        caption = make_caption(meta["hook"], row["style"], row["mechanic"], row["seed"], meta.get("lang", "pt"))
        db.update(vid, status="ready", video_path=video.name, thumb_path=thumb.name, hook=meta["hook"],
                  caption=caption, meta_json=json.dumps(meta, ensure_ascii=False),
                  render_seconds=round(time.perf_counter() - t0, 1), rendered_at=db.iso(db.now_utc()))
        log.info("rendered #%s %s/%s", vid, row["style"], row["mechanic"])
    except Exception as exc:  # keep the worker alive; the slot gets re-planned
        db.update(vid, status="failed", error=f"render: {exc}")
        state["last_error"] = traceback.format_exc()
        log.exception("render failed #%s", vid)
    finally:
        state["rendering"] = None


def render_loop() -> None:
    while not _stop.is_set():
        state["last_render_tick"] = db.iso(db.now_utc())
        try:
            cfg = load()
            planner.ensure_plan()
            horizon = db.iso(db.now_utc() + timedelta(hours=cfg["render_hours_ahead"]))
            rows = db.query("SELECT * FROM videos WHERE status = 'planned' AND scheduled_at <= ? "
                            "AND scheduled_at > ? ORDER BY scheduled_at LIMIT 1",
                            (horizon, db.iso(db.now_utc() + timedelta(minutes=2))))
            if rows:
                render_one(rows[0])
                continue
        except Exception:
            state["last_error"] = traceback.format_exc()
            log.exception("render loop")
        _stop.wait(20)


def post_loop() -> None:
    while not _stop.is_set():
        state["last_post_tick"] = db.iso(db.now_utc())
        try:
            cfg = load()
            now = db.now_utc()
            grace = timedelta(hours=cfg["late_post_grace_hours"])
            due = db.query("SELECT * FROM videos WHERE status IN ('approved', 'needs_auth', 'planned', 'ready') "
                           "AND scheduled_at <= ? ORDER BY scheduled_at", (db.iso(now),))
            for row in due:
                if row["status"] == "approved" and row.get("consent_version") != db.CONSENT_VERSION:
                    db.update(row["id"], status="ready", error="please review and approve again with the current flow")
                    row["status"] = "ready"
                if row["status"] in ("ready", "planned") or (row["status"] == "needs_auth" and not row.get("approved_at")):
                    # its time came and nobody approved it: quietly drop it from the approval list
                    db.update(row["id"], status="skipped", error="time slot passed without approval")
                    continue
                late = now - datetime.fromisoformat(row["scheduled_at"])
                if late > grace:
                    db.update(row["id"], status="missed",
                              error=f"{late.total_seconds() / 3600:.1f} h past its time slot (was the PC off?)")
                    continue
                if not tiktok.is_connected(cfg):
                    if row["status"] != "needs_auth":
                        db.update(row["id"], status="needs_auth", error="TikTok not connected")
                    continue
                db.update(row["id"], status="posting", error=None)
                try:
                    result = tiktok.post_video(
                        cfg, VIDEOS / row["video_path"], row["caption"] or "",
                        cover_ms=int(json.loads(row["meta_json"] or "{}").get("cover_ms", 1500)),
                        privacy=row["privacy"],
                        disable_comment=bool(row["disable_comment"]),
                        disable_duet=bool(row["disable_duet"]),
                        disable_stitch=bool(row["disable_stitch"]),
                        brand_content=bool(row["brand_content_toggle"]),
                        brand_organic=bool(row["brand_organic_toggle"]),
                        is_aigc=bool(row["is_aigc"]),
                    )
                    db.update(row["id"], status="posted", posted_at=db.iso(db.now_utc()),
                              publish_id=result.get("publish_id"), privacy=result.get("privacy"))
                except Exception as exc:
                    db.update(row["id"], status="failed", error=f"post: {exc}")
                    state["last_error"] = traceback.format_exc()
        except Exception:
            state["last_error"] = traceback.format_exc()
            log.exception("post loop")
        _wake.wait(15)
        _wake.clear()


def start() -> None:
    db.init()
    # a crash mid-render leaves rows in 'rendering': put them back in the queue
    for row in db.query("SELECT id FROM videos WHERE status = 'rendering'"):
        db.update(row["id"], status="planned")
    # interrupted mid-upload: never retry blindly (could double-post); flag it for a human
    for row in db.query("SELECT id FROM videos WHERE status = 'posting'"):
        db.update(row["id"], status="failed", error="interrupted while posting: check TikTok")
    # videos whose slot passed before anyone approved them are not problems, just unused: skip them
    for row in db.query("SELECT id FROM videos WHERE status = 'missed' "
                        "AND (approved_at IS NULL OR approved_at > scheduled_at)"):
        db.update(row["id"], status="skipped", error="time slot passed without approval")
    state["started"] = db.iso(db.now_utc())
    for target in (render_loop, post_loop):
        threading.Thread(target=target, daemon=True, name=target.__name__).start()


def wake() -> None:
    """Run the post loop now (used by \"Approve and post now\")."""
    _wake.set()


def stop() -> None:
    _stop.set()
