"""Photo posts (Dec 2026): every 2-3 days one image and its description reach the creator's
Telegram, to post on the TikTok profile (photo mode) and on Instagram.

- Source: data/social/NN.png + NN.json {"caption": "..."}, taken in number order, each sent
  once (an image counts as used once its delivery is 'sent' in the photos table).
- Days: from photo_start, the gap to the next photo day cycles through photo_gap_days
  (2, 3, 2, 3...), at photo_time (17:30, clear of the video slots). Calendar days, like the
  series numbering: a skipped or missed day never moves the next ones.
- Sending: the image as a document (sendDocument), so the original file arrives; sendPhoto
  would recompress it to a smaller JPEG, and TikTok/Instagram compress once more. Then the
  description alone in its own message (long-press -> copy), the same way the videos work.
- Nothing here ever fails the studio: an empty or short folder, a half-written file, a bad
  json -> a log line, and the day is recorded as skipped.
"""
from __future__ import annotations

import json
import logging
import re
import time
from datetime import date as Date, datetime, timedelta
from pathlib import Path

from . import config, db, notify
from .config import tz

log = logging.getLogger("photos")
SETTLE_SECONDS = 60          # a file younger than this may still be being written: not ready yet
PNG_SIG = b"\x89PNG\r\n\x1a\n"
PNG_END = b"IEND\xaeB`\x82"  # a complete png ends with its IEND chunk


def photo_days(cfg: dict, first: Date, last: Date) -> list[Date]:
    """Photo days from `first` to `last` (inclusive)."""
    if not cfg.get("photos_enabled"):
        return []
    gaps = [max(1, int(g)) for g in cfg.get("photo_gap_days") or [2, 3]]
    day, i, out = Date.fromisoformat(cfg["photo_start"]), 0, []
    while day <= last:
        if day >= first:
            out.append(day)
        day += timedelta(days=gaps[i % len(gaps)])
        i += 1
    return out


def is_photo_day(cfg: dict, day: Date) -> bool:
    return bool(photo_days(cfg, day, day))


def slot_time(cfg: dict, day: Date) -> datetime:
    hh, mm = map(int, cfg["photo_time"].split(":"))
    return datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz(cfg))


def upcoming(cfg: dict, now: datetime, n: int = 3) -> list[datetime]:
    """The next n photo deliveries not handled yet (today's too, until its grace time is over)."""
    grace = timedelta(hours=cfg["late_post_grace_hours"])
    today = now.astimezone(tz(cfg)).date()
    done = {r["day"] for r in db.query("SELECT day FROM photos")}
    out = []
    for day in photo_days(cfg, today, today + timedelta(days=7 * n + 7)):
        when = slot_time(cfg, day)
        if day.isoformat() not in done and when + grace > now:
            out.append(when)
    return out[:n]


def _complete_png(path: Path) -> bool:
    try:
        with open(path, "rb") as fh:
            head = fh.read(8)
            fh.seek(-8, 2)
            return head == PNG_SIG and fh.read(8) == PNG_END
    except OSError:
        return False


def ready_images(folder: Path | None = None, now_ts: float | None = None,
                 problems: list | None = None) -> list[dict]:
    """Complete, unsent image + caption pairs, in number order. What isn't usable (yet) is
    left out and, if `problems` is given, described there."""
    folder = folder or config.SOCIAL
    if not folder.is_dir():
        return []
    sent = {r["num"] for r in db.query("SELECT num FROM photos WHERE status = 'sent'")}
    now_ts = time.time() if now_ts is None else now_ts
    out = []
    pngs = [p for p in folder.glob("*.png") if re.fullmatch(r"\d+", p.stem) and p.stem not in sent]
    for png in sorted(pngs, key=lambda p: int(p.stem)):
        meta = png.with_suffix(".json")
        try:
            if not meta.exists():
                raise ValueError("no matching .json")
            if now_ts - max(png.stat().st_mtime, meta.stat().st_mtime) < SETTLE_SECONDS:
                raise ValueError("still being written")
            if not _complete_png(png):
                raise ValueError("incomplete png")
            caption = json.loads(meta.read_text(encoding="utf-8")).get("caption")
            if not isinstance(caption, str) or not caption.strip():
                raise ValueError("json without a caption")
        except (OSError, ValueError, AttributeError) as exc:     # bad json is a ValueError too
            if problems is not None:
                problems.append(f"{png.name}: {exc}")
            continue
        out.append({"num": png.stem, "path": png, "caption": caption.strip()})
    return out


def send_photo(cfg: dict, img: dict, when: datetime) -> bool:
    """The image as a document (original quality), then its description alone, ready to copy.
    Raises if the image can't be delivered; returns False if only the description failed."""
    text = (f"🖼️ Post de foto · {when.astimezone(tz(cfg)):%d/%m}\n\n"
            "Abra a imagem → salve na galeria → poste no TikTok (modo foto) e no Instagram\n\n"
            "Descrição na próxima mensagem 👇 (segure → Copiar)")
    msg = notify.send_document(cfg, img["path"], text)
    got = (msg.get("document") or {}).get("file_size")
    log.info("photo %s: %s bytes delivered (file has %s)", img["num"], got, img["path"].stat().st_size)
    return notify.send(cfg, img["caption"])


def handle_due(cfg: dict, now: datetime) -> None:
    """Post loop, every tick: once today's photo time has come, deliver the next image (once)."""
    if not cfg.get("photos_enabled"):
        return
    day = now.astimezone(tz(cfg)).date()
    if not is_photo_day(cfg, day):
        return
    when = slot_time(cfg, day)
    if now < when or db.query("SELECT id FROM photos WHERE day = ?", (day.isoformat(),)):
        return                                    # not yet, or already handled today
    base = {"day": day.isoformat(), "scheduled_at": db.iso(when)}
    late = now - when
    if late > timedelta(hours=cfg["late_post_grace_hours"]):
        db.photo_insert(**base, status="missed", error=f"{late.total_seconds() / 3600:.1f} h past its time (was the PC off?)")
        log.warning("photo day %s missed: %.1f h late", day, late.total_seconds() / 3600)
        return
    if not notify.configured(cfg):
        db.photo_insert(**base, status="skipped", error="Telegram not set up")
        log.warning("photo day %s skipped: Telegram not set up", day)
        return
    problems: list[str] = []
    ready = ready_images(problems=problems)
    for p in problems:
        log.warning("photo not usable yet: %s", p)
    if not ready:
        db.photo_insert(**base, status="skipped", error=f"no image ready in {config.SOCIAL}")
        log.warning("photo day %s skipped: no image ready in %s", day, config.SOCIAL)
        return
    img = ready[0]
    pid = db.photo_insert(**base, status="sending", num=img["num"], image=img["path"].name, caption=img["caption"])
    try:
        caption_ok = send_photo(cfg, img, when)
    except Exception as exc:                      # the image is not used up: it goes out next time
        db.photo_update(pid, status="failed", error=f"send: {exc}"[:500])
        log.error("photo %s failed: %s", img["num"], exc)
        return
    db.photo_update(pid, status="sent", sent_at=db.iso(db.now_utc()),
                    error=None if caption_ok else "the description message failed: copy it from data/social")
    log.info("photo %s sent; %s more ready in data/social", img["num"], len(ready) - 1)
    if len(ready) == 1:
        log.warning("data/social has no unsent image left: add NN.png + NN.json for the next photo days")


def queue_summary(cfg: dict, now: datetime) -> str:
    """One line for the log: when the next photos go out and how many images are waiting."""
    if not cfg.get("photos_enabled"):
        return "photo posts: off"
    nxt = ", ".join(f"{w:%d/%m %H:%M}" for w in upcoming(cfg, now))
    return f"photo posts: next {nxt or 'none'}; {len(ready_images())} image(s) ready in {config.SOCIAL}"
