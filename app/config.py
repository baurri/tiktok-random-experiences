"""Runtime configuration. Values can be overridden in data/settings.json."""
from __future__ import annotations

import json
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
VIDEOS = DATA / "videos"
THUMBS = DATA / "thumbs"
DB_PATH = DATA / "app.db"
SETTINGS_PATH = DATA / "settings.json"
TOKEN_PATH = DATA / "tiktok_token.json"

DEFAULTS = {
    "timezone": "America/Sao_Paulo",
    # posting slots (local time): lunch break and evening, when TikTok usage in Brazil peaks
    # TikTok analytics (Nov 2026): viewers most active around midnight, then 8 pm and lunch
    "slots": ["12:30", "20:00", "23:30"],
    # hook/caption languages, repeats = weight: Brazil 68% / Bolivia 26% of viewers,
    # and the top video so far was in Spanish
    "langs": ["pt", "pt", "pt", "es"],
    # planner bias: color battles get the most views (viewers pick a side); calm
    # pattern rules the fewest
    "weights": {"mechanic": {"race": 3.0, "battle": 2.5, "territory": 2.5, "zone": 2.5, "waves": 2.5,
                             "multiply": 1.5, "pendulum": 0.5, "arcs": 0.5, "orbits": 0.5}},
    "slot_jitter_min": 12,          # +-minutes, so posts don't look robotic
    "plan_days_ahead": 30,          # bulk approval: the next 30 days are always planned
    "render_hours_ahead": 30 * 24,  # ...and rendered, ready to approve in one click
    "late_post_grace_hours": 3,     # PC was off: still post if this late, else mark missed
    "duration_range": [20, 35],     # short loops for reach (Creator Rewards needs > 60 s: [62, 90])
    # how a video reaches TikTok at its time slot:
    #   "private": Direct Post as "Only me" with caption + default settings; the creator
    #              makes it public in the TikTok app (unaudited apps: only works if the account itself is private)
    #   "draft":   sent to the creator's TikTok inbox; caption pasted by hand in the app
    "post_mode": "draft",
    "auto_approve": True,           # every rendered video is posted on time, no approval step
    # TikTok Content Posting API (fill after creating the developer app)
    "tiktok_username": "quiabomocassim",   # profile link in the Telegram notifications
    "tiktok_client_key": "",
    "tiktok_client_secret": "",
    "tiktok_redirect_uri": "http://localhost:8765/callback/",
    "server_host": "0.0.0.0",
    "server_port": 80,              # http://studio.localhost (any *.localhost name works)
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    if SETTINGS_PATH.exists():
        cfg.update(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))
    return cfg


def tz(cfg: dict | None = None) -> ZoneInfo:
    return ZoneInfo((cfg or load())["timezone"])


def ensure_dirs() -> None:
    for d in (DATA, VIDEOS, THUMBS):
        d.mkdir(parents=True, exist_ok=True)
