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
    # posting slots (local time). Evening-heavy: TikTok usage in Brazil peaks at night.
    "slots": ["07:30", "11:30", "13:30", "18:00", "20:00", "22:00"],
    "slot_jitter_min": 12,          # +-minutes, so posts don't look robotic
    "plan_days_ahead": 8,           # weekly approval (Monday night): today + 8 days always planned
    "render_hours_ahead": 200,      # render the whole coming week ahead, ready to approve
    "late_post_grace_hours": 3,     # PC was off: still post if this late, else mark missed
    "duration_range": [62, 90],     # monetizable (> 1 min)
    # TikTok Content Posting API (fill after creating the developer app)
    "tiktok_client_key": "",
    "tiktok_client_secret": "",
    "tiktok_redirect_uri": "http://localhost:8765/callback/",
    # until the app passes TikTok's audit, only private (SELF_ONLY) posts are allowed
    "tiktok_privacy": "SELF_ONLY",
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
