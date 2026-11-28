"""Telegram bot: phone notifications, and (post_mode "telegram") the delivery of each video.

Set up once with scripts/telegram_setup.py, which stores telegram_bot_token and
telegram_chat_id in data/settings.json (git-ignored). Without them send() is a no-op.
A failed text notification never breaks posting; a failed send_video() raises.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path

import requests

log = logging.getLogger("notify")
API = "https://api.telegram.org/bot{token}/{method}"


def call(token: str, method: str, **params) -> dict:
    # long polls (getUpdates timeout=N) need the HTTP timeout to be longer than N
    r = requests.post(API.format(token=token, method=method), json=params,
                      timeout=int(params.get("timeout", 0)) + 20)
    body = r.json()
    if not body.get("ok"):
        raise RuntimeError(f"telegram {method}: {body.get('description')}")
    return body["result"]


def configured(cfg: dict) -> bool:
    return bool(cfg.get("telegram_bot_token") and cfg.get("telegram_chat_id"))


def send_video(cfg: dict, video: Path, caption: str, *, duration: float = 0,
               width: int = 1080, height: int = 1920) -> dict:
    """Send the mp4 itself (the original file: Telegram doesn't re-encode what a bot uploads).
    Raises when it can't be delivered, so the caller can mark the post as failed."""
    if not configured(cfg):
        raise RuntimeError("Telegram not set up: run scripts/telegram_setup.py")
    url = API.format(token=cfg["telegram_bot_token"], method="sendVideo")
    fields = {"chat_id": cfg["telegram_chat_id"], "caption": caption[:1024], "supports_streaming": "true",
              "duration": str(round(duration)), "width": str(width), "height": str(height)}
    for attempt in range(3):
        try:
            with open(video, "rb") as fh:
                r = requests.post(url, data=fields, files={"video": (video.name, fh, "video/mp4")}, timeout=600)
            body = r.json()
            if not body.get("ok"):
                raise RuntimeError(f"telegram sendVideo: {body.get('description')}")
            return body["result"]
        except (requests.ConnectionError, requests.Timeout):   # nothing reached the chat: try again
            if attempt == 2:
                raise
            time.sleep(10)
    raise AssertionError("unreachable")


def send(cfg: dict, text: str) -> bool:
    token, chat = cfg.get("telegram_bot_token"), cfg.get("telegram_chat_id")
    if not token or not chat:
        return False
    for attempt in range(3):              # flaky network: try a few times
        try:
            call(token, "sendMessage", chat_id=chat, text=text, disable_web_page_preview=True)
            return True
        except Exception:                 # network down, bot blocked...: posting goes on
            if attempt == 2:
                log.exception("telegram notification failed")
            else:
                time.sleep(5)
    return False
