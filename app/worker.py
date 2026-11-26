"""Background workers: keep the plan full, render ahead of time, send on time.

Two threads so a long render never delays a send:
- render thread: earliest planned video inside the render window -> mp4 + thumbnail
- post thread: approved videos whose time has come -> TikTok inbox as a draft (or needs_auth)
"""
from __future__ import annotations

import gc
import json
import logging
import random
import subprocess
import threading
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe

from engine.generate import generate_video

from . import db, notify, planner, tiktok
from .captions import make_caption
from .config import THUMBS, VIDEOS, load, tz

log = logging.getLogger("worker")
state = {"rendering": None, "last_render_tick": None, "last_post_tick": None, "started": None,
         "last_error": None}
_stop = threading.Event()
_wake = threading.Event()      # set by the API on "post now" so we don't wait for the next tick


def thumbnail(video: Path, out: Path, at: float) -> None:
    subprocess.run([get_ffmpeg_exe(), "-y", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", str(video),
                    "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "4", str(out)], check=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))   # no console flash under pythonw


def render_one(row: dict) -> None:
    vid = row["id"]
    db.update(vid, status="rendering", error=None)
    state["rendering"] = vid
    t0 = time.perf_counter()
    try:
        for attempt in range(4):          # transient failures (out of memory, ffmpeg): try again
            try:
                cfg = load()
                # some videos carry only impact sounds: the creator adds a trending sound in TikTok
                sfx = random.Random(row["seed"] * 7919 + 17).random() < cfg.get("sfx_share", 0.0)
                meta = generate_video(row["style"], row["mechanic"], row["seed"], row["duration"], VIDEOS,
                                      langs=cfg.get("langs"), sfx=sfx)
                break
            except Exception as exc:
                # other heavy programs on the PC can exhaust RAM mid-render (numpy/OpenCV then raise
                # MemoryError, or a SystemError caused by one): wait for memory to free up
                low_mem = isinstance(exc, MemoryError) or isinstance(exc.__cause__, MemoryError)
                if not (low_mem or (isinstance(exc, RuntimeError) and "ffmpeg" in str(exc))) or attempt == 3:
                    raise
                log.warning("render #%s attempt %s failed (%s); retrying", vid, attempt + 1, exc)
                gc.collect()
                time.sleep(90 if low_mem else 20)
        video = Path(meta["video"])
        thumb = THUMBS / f"{video.stem}.jpg"
        thumbnail(video, thumb, meta.get("cover_ms", 1500) / 1000)   # same frame TikTok shows
        caption = make_caption(meta["hook"], row["style"], row["mechanic"], row["seed"], meta.get("lang", "pt"))
        db.update(vid, status="ready", video_path=video.name, thumb_path=thumb.name, hook=meta["hook"],
                  caption=caption, meta_json=json.dumps(meta, ensure_ascii=False),
                  render_seconds=round(time.perf_counter() - t0, 1), rendered_at=db.iso(db.now_utc()))
        if load().get("auto_approve"):
            auto_approve(vid)
        log.info("rendered #%s %s/%s", vid, row["style"], row["mechanic"])
    except Exception as exc:  # keep the worker alive; the slot gets re-planned
        db.update(vid, status="failed", error=f"render: {exc}")
        notify.send(load(), f"⚠️ Falha ao gerar o vídeo {_label(row)}\n{str(exc)[:300]}")
        state["last_error"] = traceback.format_exc()
        log.exception("render failed #%s", vid)
    finally:
        state["rendering"] = None


def auto_approve(vid: int) -> None:
    db.update(vid, status="approved", approved_at=db.iso(db.now_utc()), consent_version=db.CONSENT_VERSION)


def send(cfg: dict, row: dict) -> dict:
    """Deliver one video to TikTok the way settings say (see config "post_mode")."""
    video = VIDEOS / row["video_path"]
    if cfg.get("post_mode", "private") == "draft":
        result = tiktok.upload_draft(cfg, video)
        return {"publish_id": result.get("publish_id"), "privacy": None,
                "error": "TikTok still processing" if result["status"] == "PROCESSING" else None}
    meta = json.loads(row["meta_json"] or "{}")
    result = tiktok.post_video(cfg, video, row["caption"] or "", privacy="SELF_ONLY",
                               disable_comment=False, disable_duet=False, disable_stitch=False,
                               brand_content=False, brand_organic=False, is_aigc=False,
                               cover_ms=int(meta.get("cover_ms", 1500)))
    return {"publish_id": result.get("publish_id"), "privacy": "SELF_ONLY",
            "error": "TikTok still processing" if result.get("note") else None}


def _label(row: dict) -> str:
    from .server import RULE_NAMES, STYLE_NAMES          # lazy: server imports this module
    local = datetime.fromisoformat(row["scheduled_at"]).astimezone(tz(load()))
    return (f"{local:%d/%m %H:%M} · {STYLE_NAMES.get(row['style'], row['style'])} · "
            f"{RULE_NAMES.get(row['mechanic'], row['mechanic'])}")


def notify_posted(cfg: dict, row: dict, result: dict) -> None:
    if result.get("privacy") == "SELF_ONLY":
        text = (f"🎬 Novo vídeo privado no TikTok\n{_label(row)}\n“{row.get('hook') or ''}”\n\n"
                "Para liberar: abra o vídeo → ⋯ → Privacidade → Todos\n"
                f"👉 https://www.tiktok.com/@{cfg.get('tiktok_username', 'quiabomocassim')}")
    else:
        # notice first, then the caption alone in its own message: long-press -> copy -> paste
        meta = json.loads(row.get("meta_json") or "{}")
        sound = ("\n🔇 Vídeo SEM MÚSICA: no TikTok toque em “Adicionar som” e escolha um som viral\n"
                 if meta.get("audio") == "sfx" else "")
        notify.send(cfg, f"📥 Rascunho na sua caixa do TikTok\n{_label(row)}\n{sound}\n"
                         "Descrição na próxima mensagem 👇 (segure → Copiar)")
        notify.send(cfg, row.get("caption") or "")
        return
    notify.send(cfg, text)


def send_due_notices(cfg: dict, now: datetime) -> None:
    """Announce posted videos once TikTok has probably delivered them (see notify_after_upload_minutes)."""
    wait = timedelta(minutes=cfg.get("notify_after_upload_minutes", 0))
    for row in db.query("SELECT * FROM videos WHERE status = 'posted' AND notified_at IS NULL "
                        "AND posted_at <= ? ORDER BY posted_at", (db.iso(now - wait),)):
        db.update(row["id"], notified_at=db.iso(db.now_utc()))     # first: never announce twice
        notify_posted(cfg, row, row)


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
            # TikTok takes ~30 min to show an inbox draft to the creator: upload that much earlier,
            # so the draft is there at the time slot
            lead = timedelta(minutes=cfg.get("upload_lead_minutes", 0))
            due = db.query("SELECT * FROM videos WHERE status IN ('approved', 'needs_auth', 'planned', 'ready') "
                           "AND scheduled_at <= ? ORDER BY scheduled_at", (db.iso(now + lead),))
            for row in due:
                if row["status"] in ("ready", "planned") and row["scheduled_at"] > db.iso(now):
                    continue                    # not rendered/approved yet, but its slot hasn't come: wait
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
                        notify.send(cfg, f"⚠️ TikTok desconectado: o vídeo de {_label(row)} não foi postado. "
                                         "Rode scripts/tiktok_login.py")
                    continue
                db.update(row["id"], status="posting", error=None)
                try:
                    result = send(cfg, row)
                    db.update(row["id"], status="posted", posted_at=db.iso(db.now_utc()), **result)
                    # the Telegram notice goes out later, when the draft has most likely reached the app
                except Exception as exc:
                    db.update(row["id"], status="failed", error=f"post: {exc}")
                    notify.send(cfg, f"⚠️ Falha ao postar no TikTok\n{_label(row)}\n{str(exc)[:300]}")
                    state["last_error"] = traceback.format_exc()
            send_due_notices(cfg, now)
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
    if load().get("auto_approve"):
        for row in db.query("SELECT id FROM videos WHERE status = 'ready' AND scheduled_at > ?",
                            (db.iso(db.now_utc()),)):
            auto_approve(row["id"])
    state["started"] = db.iso(db.now_utc())
    for target in (render_loop, post_loop):
        threading.Thread(target=target, daemon=True, name=target.__name__).start()


def wake() -> None:
    """Run the post loop now (used by \"Approve and post now\")."""
    _wake.set()


def stop() -> None:
    _stop.set()
