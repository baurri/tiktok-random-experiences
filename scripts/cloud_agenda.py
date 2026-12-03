"""PC off for a day: hand the next Telegram deliveries to Cloudflare, so they go out on time anyway.

    python scripts/cloud_agenda.py build --until 2026-12-04T03:00Z   # media + schedule.json
    python scripts/cloud_agenda.py mark                              # after the deploy: the local studio skips them

`build` takes the approved videos whose slot falls between now and --until, and the photo of a photo
day in that window, and records the exact texts the studio would send (app.worker.send_telegram and
app.photos.send_photo run with the Telegram senders swapped for a recorder: nothing is sent from
here). Files go to cloud/agenda/media/<random folder>/ (published on Cloudflare Pages, project
quiabo-agenda); cloud/agenda/schedule.json lists what goes out when. The Worker in cloud/agenda/
(cron every minute) sends the item whose minute has come: sendVideo by URL (Telegram fetches it,
up to 20 MB), the photo uploaded as a document, then the description in its own message.
`mark` sets those videos to posted and today's photo to sent, so the local studio does not send
them again when the PC comes back on. Never prints the bot token.
"""
from __future__ import annotations

import json
import secrets
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import db, notify, photos, worker  # noqa: E402
from app.config import load  # noqa: E402

AGENDA = ROOT / "cloud" / "agenda"
NOTE = "entregue pelo Cloudflare (agenda com o PC desligado)"


def record() -> list:
    rec: list = []
    notify.send_video = lambda cfg, video, caption, **kw: rec.append(("video", Path(video), caption)) or {}
    notify.send_document = lambda cfg, path, caption, mime="image/png": rec.append(("photo", Path(path), caption)) or {}
    notify.send = lambda cfg, text: rec.append(("text", None, text)) or True
    return rec


def build(until: datetime, ping_min: int) -> None:
    cfg = load()
    now = db.now_utc()
    rec = record()
    token = secrets.token_urlsafe(18)
    media = AGENDA / "media"
    shutil.rmtree(media, ignore_errors=True)
    (media / token).mkdir(parents=True)
    items = []
    rows = db.query("SELECT * FROM videos WHERE status = 'approved' AND scheduled_at > ? AND scheduled_at <= ? "
                    "ORDER BY scheduled_at", (db.iso(now), db.iso(until)))
    for row in rows:
        rec.clear()
        worker.send_telegram(cfg, row)
        (kind, video, text), (_, _, caption) = rec[0], rec[1]
        shutil.copy2(video, media / token / video.name)
        items.append({"id": row["id"], "kind": "video", "at": row["scheduled_at"], "file": video.name,
                      "text": text, "caption": caption, "duration": round(row.get("duration") or 0),
                      "label": f"vídeo {datetime.fromisoformat(row['scheduled_at']).astimezone(photos.tz(cfg)):%H:%M}"})
    day = now.astimezone(photos.tz(cfg)).date()
    ready = photos.ready_images()
    while photos.slot_time(cfg, day) <= until:
        when = photos.slot_time(cfg, day)
        if (cfg.get("photos_enabled") and photos.is_photo_day(cfg, day) and when > now and ready
                and not db.query("SELECT id FROM photos WHERE day = ?", (day.isoformat(),))):
            img = ready.pop(0)
            rec.clear()
            photos.send_photo(cfg, img, when)
            (_, path, text), (_, _, caption) = rec[0], rec[1]
            shutil.copy2(path, media / token / path.name)
            items.append({"kind": "photo", "at": db.iso(when), "day": day.isoformat(), "num": img["num"],
                          "file": path.name, "text": text, "caption": caption, "label": f"foto {when.astimezone(photos.tz(cfg)):%H:%M}"})
        day += timedelta(days=1)
    items.sort(key=lambda it: it["at"])
    if ping_min:
        lines = "\n".join(f"• {it['label']}" for it in items)
        items.insert(0, {"kind": "text", "at": db.iso(now + timedelta(minutes=ping_min)), "label": "aviso",
                         "text": f"✅ Agenda no Cloudflare ativa: com o PC desligado, chegam hoje\n{lines}"})
    (AGENDA / "schedule.json").write_text(json.dumps({"media": token, "items": items}, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    for it in items:
        print(it["at"], it["kind"], it.get("file", ""), f"{(media / token / it['file']).stat().st_size / 1e6:.1f} MB" if it.get("file") else "")


def mark() -> None:
    sched = json.loads((AGENDA / "schedule.json").read_text(encoding="utf-8"))
    for it in sched["items"]:
        if it["kind"] == "video":
            db.update(it["id"], status="posted", posted_at=it["at"], notified_at=it["at"], error=NOTE)
        elif it["kind"] == "photo":
            db.photo_insert(day=it["day"], scheduled_at=it["at"], status="sent", num=it["num"], image=it["file"],
                            caption=it["caption"], sent_at=it["at"], error=NOTE)
        print("marcado:", it["label"])


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "build":
        until = datetime.fromisoformat(sys.argv[sys.argv.index("--until") + 1].replace("Z", "+00:00"))
        ping = int(sys.argv[sys.argv.index("--ping") + 1]) if "--ping" in sys.argv else 0
        build(until.astimezone(timezone.utc), ping)
    elif cmd == "mark":
        mark()
