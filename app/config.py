"""Runtime configuration. Values can be overridden in data/settings.json."""
from __future__ import annotations

import json
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
VIDEOS = DATA / "videos"
THUMBS = DATA / "thumbs"
SOCIAL = DATA / "social"        # photo posts: NN.png + NN.json {"caption": "..."} (see app/photos.py)
DB_PATH = DATA / "app.db"
SETTINGS_PATH = DATA / "settings.json"
TOKEN_PATH = DATA / "tiktok_token.json"

DEFAULTS = {
    "timezone": "America/Sao_Paulo",
    # posting slots (local time): lunch break and evening, when TikTok usage in Brazil peaks
    # TikTok analytics (Nov 2026): viewers most active around midnight, then 8 pm and lunch.
    # The last slot is 21:30, not 23:30 (Dec 2 2026): the creator posts each video by hand from
    # Telegram and sleeps before 23:30, so every post must arrive by 22:00 (21:30 + 12 min jitter)
    "slots": ["12:30", "20:00", "21:30"],
    # hook/caption languages, repeats = weight: Brazil 68% / Bolivia 26% of viewers,
    # and the top video so far was in Spanish. The counting series uses "series_lang" instead
    "langs": ["pt", "pt", "pt", "es"],
    # planner bias. Test phase (from Nov 26 2026): the ten "what happens next?" game-ad
    # formats get equal weight (~85% of posts) so they can be compared; the best color
    # battle (race) stays as the baseline; calm pattern rules are nearly gone
    "weights": {"mechanic": {"horde": 3.0, "crowd": 3.0, "pixels": 3.0, "merge": 3.0, "bricks": 3.0,
                             "tower": 3.0, "ballrun": 3.0, "elim": 3.0, "sort": 3.0, "guess": 4.5,   # creator's favorite; rotation_exclude keeps it out while the series runs
                             "race": 1.5, "battle": 0.6, "territory": 0.5, "zone": 0.5, "waves": 0.5,
                             "multiply": 0.3, "shatter": 0.2, "grow": 0.2, "escape": 0.2, "spiro": 0.2,
                             "chain": 0.2, "drops": 0.1, "pendulum": 0.1, "arcs": 0.1, "orbits": 0.1}},
    "slot_jitter_min": 12,          # +-minutes, so posts don't look robotic
    # Daily numbered counting series (Dec 2 2026): "Desafio da contagem #N" goes out every day in
    # series_slot (the only 2 videos with comments were counting videos, both at night)
    "series_enabled": True,
    "series_slot": "21:30",         # must be one of "slots"
    # date of episode #1. Numbered by posting date: episode N = days since this date + 1, in the
    # local calendar. A skipped or missed day leaves a gap; numbers never shift on a re-plan
    "series_start": "2026-12-02",
    # the series is pt-BR only: one numbered sequence for one audience, and the comment game
    # works in one language. Spanish lives in the other slots (see "langs")
    "series_lang": "pt",
    # formats the other slots never get while the series runs: guess is the old counting
    # format, so a day never has two counting videos
    "rotation_exclude": ["guess"],
    # Daily lunch series "Jogo de atenção" (Dec 2 2026): an attention game every day in
    # attention_slot (spot the difference, what changed, the pot shuffle, the odd one out, the
    # parade count). Never shows the answer: people discuss it in the comments
    "attention_enabled": True,
    "attention_slot": "12:30",      # must be one of "slots" (and not the series slot)
    # day 1 of the rotation (the game and the end card's invitation follow the date, so re-plans,
    # skips and missed posts never shift them). No number is ever shown
    "attention_start": "2026-12-03",
    "attention_lang": "pt",         # pt-BR only, like the counting series
    # the games in the rotation (drop one here to rest it); each comes round once per cycle and
    # never two days in a row. The first cycle goes in this order, the next ones are shuffled
    "attention_games": ["diferencas", "panelas", "intruso", "mudou", "desfile"],
    # Photo posts (Dec 2026): on photo days an image + its description reach Telegram, to post on
    # the TikTok profile (photo mode) and on Instagram. Files: data/social/NN.png + NN.json
    "photos_enabled": True,
    "photo_time": "17:30",          # local time, clear of the video slots (12:30, 20:00, 21:30 +-12 min)
    "photo_start": "2026-12-03",    # the first photo day
    # days from one photo day to the next, cycled: 2, 3, 2, 3... = every 2-3 days (calendar days:
    # a skipped or missed photo day never moves the next ones)
    "photo_gap_days": [2, 3],
    "plan_days_ahead": 30,          # bulk approval: the next 30 days are always planned
    "render_hours_ahead": 30 * 24,  # ...and rendered, ready to approve in one click
    "late_post_grace_hours": 3,     # PC was off: still post if this late, else mark missed
    # long enough to build tension (20-35 s was too short for a story); Creator Rewards needs > 60 s
    "duration_range": [35, 50],
    # share of videos with impact sounds only (no music): the creator adds a trending
    # TikTok sound to the draft; the Telegram notice says which ones
    "sfx_share": 0.4,
    # how a video reaches TikTok at its time slot:
    #   "telegram": the mp4 + caption go to the creator's Telegram on time; they post it from the
    #               TikTok app (share -> TikTok). Since Nov 27 2026: TikTok held inbox drafts for hours
    #   "draft":    sent to the creator's TikTok inbox; caption pasted by hand in the app
    #   "private":  Direct Post as "Only me" with caption + default settings; the creator
    #               makes it public in the TikTok app (unaudited apps: only works if the account itself is private)
    "post_mode": "telegram",
    "auto_approve": True,           # every rendered video is posted on time, no approval step
    # "draft" mode only. TikTok shows an inbox draft to the creator ~30 min after the upload
    # (sometimes hours): upload this much before the slot, and send the Telegram notice this long after
    "upload_lead_minutes": 35,
    "notify_after_upload_minutes": 32,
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
