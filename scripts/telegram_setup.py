"""One-time Telegram setup for post notifications.

1. In Telegram, talk to @BotFather -> /newbot -> pick a name -> copy the token.
2. Run:  .venv\\Scripts\\python scripts\\telegram_setup.py
   Paste the token when asked (it is not shown on screen), then send any
   message to your new bot. The token and your chat id are saved to
   data/settings.json (git-ignored) and a test message arrives.
"""
from __future__ import annotations

import getpass
import json
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import SETTINGS_PATH  # noqa: E402
from app.notify import call  # noqa: E402


def main() -> None:
    token = getpass.getpass("Bot token from @BotFather (hidden): ").strip()
    bot = call(token, "getMe")
    print(f"Bot found: @{bot['username']}. Now open it in Telegram and send it any message (e.g. /start)...")
    offset, chat = None, None
    deadline = time.time() + 300
    while chat is None and time.time() < deadline:
        try:
            updates = call(token, "getUpdates", timeout=15, offset=offset)
        except requests.RequestException:     # slow network: just ask again
            continue
        for upd in updates:
            offset = upd["update_id"] + 1
            msg = upd.get("message") or {}
            if msg.get("chat", {}).get("type") == "private":
                chat = msg["chat"]["id"]
    if chat is None:
        sys.exit("No message received in 5 minutes. Run the script again.")
    settings = json.loads(SETTINGS_PATH.read_text(encoding="utf-8")) if SETTINGS_PATH.exists() else {}
    settings.update(telegram_bot_token=token, telegram_chat_id=chat)
    SETTINGS_PATH.write_text(json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8")
    call(token, "sendMessage", chat_id=chat,
         text="✅ Quiabo Mocassim conectado! Você vai receber um aviso a cada vídeo postado.")
    print("Done: saved to data/settings.json and a test message was sent.")


if __name__ == "__main__":
    main()
