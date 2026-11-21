"""Phone notifications through a Telegram bot (optional).

Set up once with scripts/telegram_setup.py, which stores telegram_bot_token and
telegram_chat_id in data/settings.json (git-ignored). Without them this is a no-op.
A failed notification never breaks posting.
"""
from __future__ import annotations

import logging
import time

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
