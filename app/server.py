"""HTTP API + dashboard. Run with:  .venv\\Scripts\\python run.py"""
from __future__ import annotations

import random
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from engine.styles import STYLES

from . import db, planner, tiktok, worker
from .config import DATA, ensure_dirs, load

STATIC = Path(__file__).parent / "static"

RULE_NAMES = {
    "multiply": "Portal duplica", "pendulum": "Onda de pêndulos", "arcs": "Arcos de polirritmo",
    "shatter": "Divide até sumir", "orbits": "Órbitas harmônicas", "grow": "Cresce a cada batida",
    "escape": "Fuga dos anéis", "spiro": "Espirógrafo", "chain": "Reação em cadeia",
    "drops": "Gotas no lago",
}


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
    out["style_name"] = STYLES[row["style"]].name if row["style"] in STYLES else row["style"]
    out["rule_name"] = RULE_NAMES.get(row["mechanic"], row["mechanic"])
    return out


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/timeline")
def timeline(days_back: int = 7, days_ahead: int = 3):
    now = db.now_utc()
    rows = db.query("SELECT * FROM videos WHERE scheduled_at BETWEEN ? AND ? ORDER BY scheduled_at",
                    (db.iso(now - timedelta(days=days_back)), db.iso(now + timedelta(days=days_ahead))))
    return {"now": db.iso(now), "videos": [_public(r) for r in rows]}


@app.get("/api/status")
def status():
    cfg = load()
    counts = {r["status"]: r["n"] for r in db.query("SELECT status, COUNT(*) n FROM videos GROUP BY status")}
    nxt = db.query("SELECT * FROM videos WHERE status IN ('ready','planned','rendering','needs_auth') "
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
        "styles": {k: {"name": s.name, "colors": list(s.palette[:3]), "bg": s.bg_bottom}
                   for k, s in STYLES.items()},
        "rules": RULE_NAMES,
    }


def _require(video_id: int) -> dict:
    row = db.get(video_id)
    if not row:
        raise HTTPException(404, "vídeo não encontrado")
    return row


@app.post("/api/videos/{video_id}/skip")
def skip(video_id: int):
    row = _require(video_id)
    if row["status"] not in ("planned", "ready", "needs_auth", "failed"):
        raise HTTPException(409, f"não dá para pular um vídeo '{row['status']}'")
    db.update(video_id, status="skipped")
    planner.ensure_plan()                      # its slot gets a fresh video
    return {"ok": True}


@app.post("/api/videos/{video_id}/rerender")
def rerender(video_id: int):
    row = _require(video_id)
    if row["status"] in ("rendering", "posting", "posted"):
        raise HTTPException(409, f"não dá para re-gerar um vídeo '{row['status']}'")
    db.update(video_id, status="planned", seed=random.randrange(10**9), video_path=None, thumb_path=None,
              hook=None, caption=None, meta_json=None, error=None)
    return {"ok": True}


@app.post("/api/videos/{video_id}/post-now")
def post_now(video_id: int):
    row = _require(video_id)
    if row["status"] not in ("ready", "needs_auth"):
        raise HTTPException(409, "o vídeo precisa estar pronto")
    db.update(video_id, scheduled_at=db.iso(db.now_utc()), status="ready")
    return {"ok": True}
