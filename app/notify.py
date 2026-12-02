"""Telegram bot: phone notifications, and (post_mode "telegram") the delivery of each video
and of each photo post.

Set up once with scripts/telegram_setup.py, which stores telegram_bot_token and
telegram_chat_id in data/settings.json (git-ignored). Without them send() is a no-op.
A failed text notification never breaks posting; a failed send_video()/send_document() raises.
Errors never carry the bot token: requests puts the request URL (token included) in its
messages, so they are scrubbed before they reach the log, the database or the panel.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path

import requests

log = logging.getLogger("notify")
API = "https://api.telegram.org/bot{token}/{method}"


def scrub(text: str, token: str | None) -> str:
    return text.replace(token, "<token>") if token else text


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


def _upload(cfg: dict, method: str, field: str, path: Path, mime: str, fields: dict) -> dict:
    """One file to the chat, as is (Telegram doesn't re-encode videos or documents a bot uploads)."""
    if not configured(cfg):
        raise RuntimeError("Telegram not set up: run scripts/telegram_setup.py")
    token = cfg["telegram_bot_token"]
    url = API.format(token=token, method=method)
    fields = {"chat_id": cfg["telegram_chat_id"], **fields}
    for attempt in range(3):
        try:
            with open(path, "rb") as fh:
                r = requests.post(url, data=fields, files={field: (path.name, fh, mime)}, timeout=600)
            body = r.json()
            if not body.get("ok"):
                raise RuntimeError(f"telegram {method}: {body.get('description')}")
            return body["result"]
        except (requests.ConnectionError, requests.Timeout) as exc:   # nothing reached the chat: try again
            if attempt == 2:
                raise RuntimeError(f"telegram {method}: {scrub(str(exc), token)}") from None
            time.sleep(10)
        except requests.RequestException as exc:
            raise RuntimeError(f"telegram {method}: {scrub(str(exc), token)}") from None
    raise AssertionError("unreachable")


def send_video(cfg: dict, video: Path, caption: str, *, duration: float = 0,
               width: int = 1080, height: int = 1920) -> dict:
    """Send the mp4 itself. Raises when it can't be delivered, so the caller can mark the post as failed."""
    return _upload(cfg, "sendVideo", "video", video, "video/mp4",
                   {"caption": caption[:1024], "supports_streaming": "true", "duration": str(round(duration)),
                    "width": str(width), "height": str(height)})


def send_document(cfg: dict, path: Path, caption: str, mime: str = "image/png") -> dict:
    """Send a file as a document: the original bytes arrive (sendPhoto would recompress an
    image to a smaller JPEG). Raises when it can't be delivered."""
    return _upload(cfg, "sendDocument", "document", path, mime, {"caption": caption[:1024]})


def send(cfg: dict, text: str) -> bool:
    token, chat = cfg.get("telegram_bot_token"), cfg.get("telegram_chat_id")
    if not token or not chat:
        return False
    for attempt in range(3):              # flaky network: try a few times
        try:
            call(token, "sendMessage", chat_id=chat, text=text, disable_web_page_preview=True)
            return True
        except Exception as exc:          # network down, bot blocked...: posting goes on
            if attempt == 2:
                log.error("telegram notification failed: %s", scrub(str(exc), token))
            else:
                time.sleep(5)
    return False
