"""Daily counting series (numbering, slot rule, re-plan), photo posts and their Telegram notices.
No real Telegram message is ever sent: every sender is mocked."""
import json
import os
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import TestCase, mock
from zoneinfo import ZoneInfo

import numpy as np

from app import config, db, photos, planner, replan
from engine import sprites as sp
from engine.mechanics import ACTIVE, SERIES
from engine.mechanics import series
from engine.mechanics.base import ALPHA, COLOR, EXPR, KIND, R, X, Y
from engine.mechanics.series import level, natural_duration

ZONE = ZoneInfo("America/Sao_Paulo")


def make_cfg(**over):
    cfg = dict(config.DEFAULTS)
    cfg.update({"series_start": "2030-01-01", "photo_start": "2030-01-01", "plan_days_ahead": 4,
                "telegram_bot_token": "TEST-TOKEN", "telegram_chat_id": "1"})
    cfg.update(over)
    return cfg


def local(y, m, d, hh=12, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=ZONE)


class TempDB(TestCase):
    def setUp(self):
        self.old_path = db.DB_PATH
        db.DB_PATH = Path(tempfile.gettempdir()) / f"_series_test_{os.getpid()}_{id(self)}.db"
        db.DB_PATH.unlink(missing_ok=True)
        db.init()

    def tearDown(self):
        db.DB_PATH.unlink(missing_ok=True)
        db.DB_PATH = self.old_path


class NumberingTest(TestCase):
    def test_episode_is_days_since_start_plus_one(self):
        cfg = make_cfg()
        self.assertEqual(planner.episode_for(cfg, date(2030, 1, 1)), 1)
        self.assertEqual(planner.episode_for(cfg, date(2030, 1, 2)), 2)
        self.assertEqual(planner.episode_for(cfg, date(2030, 2, 1)), 32)
        self.assertIsNone(planner.episode_for(cfg, date(2029, 12, 31)))
        self.assertIsNone(planner.episode_for(make_cfg(series_enabled=False), date(2030, 1, 5)))

    def test_series_slot_must_be_a_real_slot(self):
        self.assertEqual(planner.series_slot(make_cfg()), "21:30")
        self.assertIsNone(planner.series_slot(make_cfg(series_slot="05:00")))
        self.assertIsNone(planner.series_slot(make_cfg(series_enabled=False)))

    def test_difficulty_grows_slowly_and_stays_fair(self):
        first, month = level(1), level(30)
        self.assertFalse(first["golden"])
        # a real challenge from day 1 (Dec 2 2026); Dec 4 2026: every comment got it right, one step
        # harder (was >= 25 pieces in bursts of up to 4, a burst every 1.25 s)
        self.assertGreaterEqual(first["target"], 38)
        self.assertGreaterEqual(first["burst"], 5)             # several tokens in the air at once
        self.assertLessEqual(first["gap"], 1.05)
        self.assertLess(first["total"], month["total"])         # more pieces as the month goes on
        self.assertGreater(first["gap"], month["gap"])
        # what is counted changes every day, in turn: okra tokens, maxixes, life cycle, moccasins...
        self.assertEqual([level(n)["variant"] for n in range(1, 10)],
                         ["classic", "maxixe", "life", "mocassim", "jilo", "flor", "oculos", "gold", "classic"])
        self.assertEqual([n for n in range(1, 25) if level(n)["golden"]], [8, 16, 24])
        for n in range(1, 200):
            lv = level(n)
            self.assertGreaterEqual(lv["gap"], 0.8)            # each burst still reads as one
            self.assertLessEqual(lv["burst"], 7)               # capped: never unfair
            self.assertLessEqual(lv["total"], 56)              # ...and the pile never squeezes
            self.assertLessEqual(lv["near"], 0.6)
            self.assertLessEqual(natural_duration(n), 50)      # always fits duration_range
            self.assertGreaterEqual(natural_duration(n), 20)


class TokenLookTest(TestCase):
    """The series draws the game's okra tokens (Dec 2 2026), not okra slices."""

    def test_tokens_are_the_studios_own_assets(self):
        engine_dir = Path(sp.__file__).resolve().parent
        self.assertTrue(sp.TOKEN_DIR.is_relative_to(engine_dir))   # never read from the game folders
        names = sp.POSES[sp.TOKEN]
        self.assertGreaterEqual(len(names), 7)                     # 6 colours + the golden coin + the new pieces
        self.assertEqual(len(names), len(sp.TOKEN_RGB))
        for name in names:
            img = sp._source(name)
            self.assertEqual(img.shape[2], 4, name)
            self.assertEqual(img.shape[0], img.shape[1], name)
        self.assertNotIn(sp.TOKEN, sp.TINTED)                      # colours are baked in

    def test_golden_coin_never_passes_for_the_yellow_token(self):
        def light_span(name):
            img = sp._source(name)
            h, w = img.shape[:2]
            yy, xx = np.mgrid[:h, :w]
            rho = np.hypot(xx - w / 2 + 0.5, yy - h / 2 + 0.5) / (0.481 * w)
            rim = (rho > 0.78) & (rho < 0.90) & (img[..., 3] == 255)
            lum = img[..., :3] @ np.array([0.114, 0.587, 0.299])
            return np.percentile(lum[rim], 95) - np.percentile(lum[rim], 5)
        # metallic: deep shadows next to bright highlights on its ring; the yellow token is flat
        self.assertGreater(light_span("token_gold"), 2 * light_span("token_01"))
        for n in (8, 16, 40):
            tok, counts = series.pick_tokens(level(n), np.random.default_rng(n))
            self.assertEqual(int(counts.sum()), level(n)["target"])
            self.assertTrue((tok[counts] == sp.T_GOLD).all())
            self.assertFalse(set(tok[~counts]) & {sp.T_YELLOW, sp.T_ORANGE, sp.T_GOLD})   # nothing gold-ish

    def test_regular_episodes_mix_four_colours_and_count_them_all(self):
        tok, counts = series.pick_tokens(level(9), np.random.default_rng(5))
        self.assertTrue(counts.all())
        self.assertLessEqual(len(set(tok)), series.COLORS)
        self.assertNotIn(sp.T_GOLD, set(tok))

    def test_only_variants_hide_targets_that_look_nothing_like_the_decoys(self):
        for n in range(1, 9):
            lv = level(n)
            tok, counts = series.pick_tokens(lv, np.random.default_rng(n))
            self.assertEqual(int(counts.sum()), lv["target"])
            self.assertEqual(len(tok), lv["total"])
            if lv["decoys"]:
                self.assertFalse(set(tok[counts]) & set(tok[~counts]), lv["variant"])   # never the same piece
            for t in tok:
                sp._source(sp.POSES[sp.TOKEN][t])                  # every piece exists
        from app.captions import series_caption
        self.assertIn("MAXIXE", series_caption(2, "pt"))
        self.assertIn("MOCASSIM", series_caption(4, "pt"))

    def test_decoys_wear_the_targets_colours_but_are_never_the_target(self):
        # Dec 4 2026: the colour alone never gives the target away (harder), the piece always does
        for n in (2, 5, 6, 7, 26, 31):
            lv = level(n)
            tok, counts = series.pick_tokens(lv, np.random.default_rng(n))
            near = np.isin(tok[~counts], series.LOOKALIKE[lv["variant"]]).mean()
            self.assertGreater(near, 0.2, lv["variant"])
            self.assertFalse(set(tok[counts]) & set(tok[~counts]), lv["variant"])
        for n in (4, 12, 20):                                      # a moccasin's disc is always a decoy colour too
            tok, counts = series.pick_tokens(level(n), np.random.default_rng(n))
            decoy_colours = set(tok[~counts].tolist())
            self.assertTrue({sp.T_MOC.index(t) for t in tok[counts]} <= decoy_colours)

    def test_bursts_fall_together_and_the_answer_is_never_shown(self):
        from engine.styles import STYLES
        lv = level(1)
        sizes = series.burst_sizes(lv, np.random.default_rng(3))
        self.assertEqual(sum(sizes), lv["total"])
        self.assertTrue(all(2 <= s <= lv["burst"] + 1 for s in sizes))
        tl = series.simulate_series(STYLES["glitch"], np.random.default_rng([3, 1]), width=1080, height=1920, fps=30,
                                    duration=natural_duration(1), episode=1)
        self.assertFalse(tl.meta["answer_shown"])
        self.assertEqual(tl.meta["count"], lv["total"])
        self.assertGreaterEqual(tl.meta["max_burst"], 3)
        self.assertNotIn("answer_at", tl.meta)

    def test_tokens_touch_but_never_cover_each_other(self):
        from engine.styles import STYLES
        style = STYLES["glitch"]
        tl = series.simulate_series(style, np.random.default_rng([7, 1]), width=1080, height=1920, fps=30,
                                    duration=35.0, episode=8)
        pal = style.palette_rgb() + [tuple(c) for c in tl.meta["extra_colors"]]
        for t in (tl.duration - 0.1,):
            rows = tl.frames[int(t * 30)]
            rows = rows[rows[:, ALPHA] > 0.01]
            self.assertTrue((rows[:, KIND] == sp.TOKEN).all())
            for row in rows:                                       # each token glows in its own colour
                self.assertEqual(pal[int(row[COLOR])], sp.TOKEN_RGB[int(row[EXPR])])
            xy, r = rows[:, [X, Y]], rows[:, R]
            d = np.hypot(*(xy[:, None] - xy[None]).transpose(2, 0, 1)) + np.eye(len(r)) * 1e9
            self.assertTrue((d >= 0.96 * (r[:, None] + r[None])).all(), "visible discs overlap")
        gold = rows[:, EXPR] == sp.T_GOLD
        self.assertEqual(int(gold.sum()), level(8)["target"])

    def test_the_fullest_jar_still_never_squeezes(self):
        # Dec 4 2026: more pieces; when the floor almost fits one more token, one used to wedge into
        # the bottom row (visible discs overlapping): the token size steps around that
        from engine.styles import STYLES
        for seed, ep in ((7, 41), (11, 1)):                        # 56 pieces (the cap), 38 (day 1)
            tl = series.simulate_series(STYLES["glitch"], np.random.default_rng([seed, 1]), width=1080, height=1920,
                                        fps=30, duration=natural_duration(ep), episode=ep)
            rows = tl.frames[int((tl.duration - 0.1) * 30)]
            rows = rows[rows[:, ALPHA] > 0.01]
            self.assertEqual(len(rows), level(ep)["total"])
            xy, r = rows[:, [X, Y]], rows[:, R]
            d = np.hypot(*(xy[:, None] - xy[None]).transpose(2, 0, 1)) + np.eye(len(r)) * 1e9
            self.assertTrue((d >= 0.96 * (r[:, None] + r[None])).all(), (seed, ep))


class PlannerSlotRuleTest(TempDB):
    def plan(self, cfg, now):
        with mock.patch.object(planner, "load", return_value=cfg):
            return planner.ensure_plan(now)

    def test_series_every_day_at_2330_and_no_guess_elsewhere(self):
        cfg = make_cfg()
        self.plan(cfg, local(2030, 1, 1, 8).astimezone(ZoneInfo("UTC")))
        rows = db.query("SELECT * FROM videos ORDER BY scheduled_at")
        self.assertEqual(len(rows), 15)                        # 5 days x 3 slots
        by_day = {}
        for r in rows:
            when = datetime.fromisoformat(r["scheduled_at"]).astimezone(ZONE)
            by_day.setdefault(when.date(), []).append((when, r))
        for day, items in by_day.items():
            counting = [r for _, r in items if r["mechanic"] in (SERIES, "guess")]
            self.assertEqual(len(counting), 1, f"{day}: exactly one counting video a day")
            for when, r in items:
                if abs((when.hour * 60 + when.minute) - (21 * 60 + 30)) < 40:
                    self.assertEqual(r["mechanic"], SERIES)
                    self.assertEqual(r["episode"], (day - date(2030, 1, 1)).days + 1)
                    _, hi = cfg["duration_range"]
                    self.assertTrue(20 <= r["duration"] <= hi)     # a short, packed count (Dec 2 2026)
                else:
                    self.assertNotIn(r["mechanic"], (SERIES, "guess"))
                    self.assertIsNone(r["episode"])

    def test_numbering_survives_skips_and_missed_posts(self):
        cfg = make_cfg()
        self.plan(cfg, local(2030, 1, 1, 8).astimezone(ZoneInfo("UTC")))
        series = db.query("SELECT * FROM videos WHERE mechanic = ? ORDER BY scheduled_at", (SERIES,))
        self.assertEqual([r["episode"] for r in series], [1, 2, 3, 4, 5])
        db.update(series[0]["id"], status="missed")          # a day later: #1 never went out (PC off)...
        db.update(series[1]["id"], status="skipped")         # ...and #2 was skipped from the panel
        self.plan(cfg, local(2030, 1, 2, 8).astimezone(ZoneInfo("UTC")))
        live = db.query("SELECT * FROM videos WHERE mechanic = ? AND status = 'planned' ORDER BY scheduled_at",
                        (SERIES,))
        self.assertEqual([r["episode"] for r in live], [2, 3, 4, 5, 6])  # #2 re-planned as #2: nothing shifts

    def test_series_off_brings_guess_back_to_the_rotation(self):
        self.assertIn("guess", {m for _, m in planner.valid_pairs(planner.rotation_exclude(make_cfg(series_enabled=False)))})
        self.assertNotIn("guess", {m for _, m in planner.valid_pairs(planner.rotation_exclude(make_cfg()))})
        self.assertNotIn(SERIES, ACTIVE)                       # never picked by the rotation itself


class ReplanTest(TempDB):
    def test_replaces_2330_with_episodes_and_guess_elsewhere_keeps_the_rest(self):
        cfg = make_cfg(series_start="2030-01-02")
        ids = {}
        for d in (1, 2, 3):
            for hh, mm, mech in ((12, 30, "guess"), (20, 0, "tower"), (21, 30, "sort")):
                ids[(d, hh)] = db.insert(status="approved", style="zen", mechanic=mech, seed=1, duration=40,
                                         scheduled_at=db.iso(local(2030, 1, d, hh, mm)), video_path="x.mp4")
        now = local(2030, 1, 1, 8).astimezone(ZoneInfo("UTC"))
        lines = replan.replan(cfg, now)
        self.assertEqual(len(lines), 5)                        # 3 guess + the 21:30 of the 2nd and 3rd
        live = db.query("SELECT * FROM videos WHERE status != 'skipped' ORDER BY scheduled_at")
        self.assertEqual(len(live), 9)
        for r in live:
            when = datetime.fromisoformat(r["scheduled_at"]).astimezone(ZONE)
            if when.hour == 21 and when.day > 1:
                self.assertEqual((r["mechanic"], r["episode"], r["status"]), (SERIES, when.day - 1, "planned"))
            elif when.hour == 21:
                self.assertEqual(r["id"], ids[(1, 21)])        # before the series starts: untouched
            elif when.hour == 20:
                self.assertEqual(r["id"], ids[(when.day, 20)])  # everything else stays as it is
            else:
                self.assertNotIn(r["mechanic"], ("guess", SERIES))
        self.assertEqual(replan.replan(cfg, now), [])          # running it again changes nothing

    def test_backup_has_a_timestamp_in_its_name(self):
        out = replan.backup()
        try:
            self.assertRegex(out.name, r"\.db\.bak-\d{8}-\d{6}$")
            self.assertTrue(out.exists())
        finally:
            out.unlink(missing_ok=True)


class PhotoScheduleTest(TempDB):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.patch = mock.patch.object(config, "SOCIAL", self.folder)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()
        super().tearDown()

    def add(self, num, caption="Legenda #quiabomocassim", old=True):
        png = self.folder / f"{num}.png"
        png.write_bytes(photos.PNG_SIG + b"\0" * 64 + photos.PNG_END)
        (self.folder / f"{num}.json").write_text(json.dumps({"caption": caption}), encoding="utf-8")
        if old:
            for f in (png, png.with_suffix(".json")):
                os.utime(f, (1_000_000_000, 1_000_000_000))

    def test_every_2_to_3_days_from_the_start(self):
        cfg = make_cfg()
        days = photos.photo_days(cfg, date(2030, 1, 1), date(2030, 1, 15))
        self.assertEqual([d.day for d in days], [1, 3, 6, 8, 11, 13])
        gaps = {(b - a).days for a, b in zip(days, days[1:])}
        self.assertEqual(gaps, {2, 3})
        self.assertEqual(photos.photo_days(make_cfg(photos_enabled=False), date(2030, 1, 1), date(2030, 1, 15)), [])

    def test_photo_time_never_collides_with_a_video_slot(self):
        cfg = make_cfg()
        hh, mm = map(int, cfg["photo_time"].split(":"))
        for slot in cfg["slots"]:
            sh, sm = map(int, slot.split(":"))
            self.assertGreater(abs((hh * 60 + mm) - (sh * 60 + sm)), cfg["slot_jitter_min"] + 30)

    @mock.patch("app.notify.send", return_value=True)
    @mock.patch("app.notify.send_document")
    def test_sends_in_order_once_each_then_skips_when_empty(self, send_doc, send_text):
        send_doc.return_value = {"document": {"file_size": 80}}
        cfg = make_cfg()
        self.add("02")
        self.add("01", "Primeira legenda")
        photos.handle_due(cfg, local(2030, 1, 1, 17, 29))     # not yet
        send_doc.assert_not_called()
        photos.handle_due(cfg, local(2030, 1, 1, 17, 31))
        photos.handle_due(cfg, local(2030, 1, 1, 17, 45))     # same day: once only
        self.assertEqual(send_doc.call_count, 1)
        self.assertEqual(send_doc.call_args.args[1].name, "01.png")
        self.assertIn("Instagram", send_doc.call_args.args[2])
        self.assertEqual(send_text.call_args.args[1], "Primeira legenda")   # description alone, easy to copy
        photos.handle_due(cfg, local(2030, 1, 2, 18, 0))      # not a photo day
        photos.handle_due(cfg, local(2030, 1, 3, 17, 40))
        self.assertEqual(send_doc.call_args.args[1].name, "02.png")
        photos.handle_due(cfg, local(2030, 1, 6, 17, 40))     # nothing left: a log line and a skip, no error
        self.assertEqual(send_doc.call_count, 2)
        rows = db.query("SELECT day, status, num FROM photos ORDER BY day")
        self.assertEqual([(r["day"], r["status"], r["num"]) for r in rows],
                         [("2030-01-01", "sent", "01"), ("2030-01-03", "sent", "02"), ("2030-01-06", "skipped", None)])

    @mock.patch("app.notify.send", return_value=True)
    @mock.patch("app.notify.send_document")
    def test_unfinished_files_wait_and_failures_keep_the_image(self, send_doc, send_text):
        cfg = make_cfg()
        self.add("01", old=False)                              # just written: maybe still being written
        (self.folder / "02.png").write_bytes(photos.PNG_SIG + b"half")
        photos.handle_due(cfg, local(2030, 1, 1, 17, 31))
        send_doc.assert_not_called()
        self.assertEqual(db.query("SELECT status FROM photos")[0]["status"], "skipped")
        self.add("01")
        send_doc.side_effect = RuntimeError("telegram sendDocument: network down")
        photos.handle_due(cfg, local(2030, 1, 3, 17, 31))
        self.assertEqual(db.query("SELECT status FROM photos WHERE day = '2030-01-03'")[0]["status"], "failed")
        send_doc.side_effect, send_doc.return_value = None, {"document": {"file_size": 80}}
        photos.handle_due(cfg, local(2030, 1, 6, 17, 31))      # the failed image goes out next time
        self.assertEqual(send_doc.call_args.args[1].name, "01.png")

    @mock.patch("app.notify.send_document")
    def test_pc_off_past_the_grace_time_is_missed(self, send_doc):
        cfg = make_cfg()
        self.add("01")
        photos.handle_due(cfg, local(2030, 1, 1, 21, 45))     # 4h15 late, grace is 3 h
        send_doc.assert_not_called()
        self.assertEqual(db.query("SELECT status FROM photos")[0]["status"], "missed")
        self.assertEqual(len(photos.ready_images()), 1)        # still waiting for the next photo day

    def test_empty_or_missing_folder_never_fails(self):
        cfg = make_cfg()
        with mock.patch.object(config, "SOCIAL", self.folder / "nope"):
            photos.handle_due(cfg, local(2030, 1, 1, 17, 31))
        self.assertEqual(db.query("SELECT status FROM photos")[0]["status"], "skipped")

    def test_upcoming_lists_the_next_photo_days(self):
        cfg = make_cfg()
        nxt = photos.upcoming(cfg, local(2030, 1, 2, 9).astimezone(ZoneInfo("UTC")))
        self.assertEqual([(w.day, w.hour, w.minute) for w in nxt], [(3, 17, 30), (6, 17, 30), (8, 17, 30)])


class SeriesTextTest(TestCase):
    def test_no_episode_number_and_a_new_invitation_every_day(self):
        # "#2" read as noise to viewers (Dec 2 2026): no number on screen or in the caption
        from app.captions import series_caption
        from engine.hooks import series_cta, series_hook
        self.assertEqual(series_hook("pt", 12), "Desafio da contagem")
        self.assertNotRegex(series_cta("pt", 12), r"\d")
        self.assertIn("Comenta aí!", series_cta("pt", 12))
        self.assertNotEqual(series_cta("pt", 12), series_cta("pt", 13))   # the invitation changes daily
        cap = series_caption(12, "pt")
        self.assertNotRegex(cap, r"n[º°] ?\d")
        self.assertIn("Manda seu número", cap)
        self.assertNotIn("resposta", cap)                      # the answer is never shown
        self.assertNotRegex(cap, r"#\d")                       # "#12" would become a TikTok hashtag
        self.assertLessEqual(cap.count("#"), 5)
        self.assertIn("DOURADOS", series_caption(14, "pt", golden=True))

    @mock.patch("app.notify.send")
    @mock.patch("app.notify.send_video")
    def test_series_notice_adds_the_instagram_line(self, send_video, send_text):
        from app import worker
        send_video.return_value = {"video": {"file_size": 1}}
        row = {"id": 9, "video_path": "test_series.py", "duration": 35, "caption": "legenda", "meta_json": "{}",
               "scheduled_at": "2030-01-02T02:30:00+00:00", "style": "zen", "mechanic": SERIES, "episode": 4}
        cfg = make_cfg(post_mode="telegram")
        with mock.patch.object(worker, "VIDEOS", Path(__file__).parent), mock.patch.object(worker, "load", return_value=cfg):
            worker.send(cfg, row)
            notice = send_video.call_args.args[2]
            self.assertIn("Instagram Reels", notice)
            self.assertIn("Desafio da contagem #4", notice)
            worker.send(cfg, {**row, "mechanic": "tower", "episode": None})
            self.assertNotIn("Instagram", send_video.call_args.args[2])


class TokenScrubTest(TestCase):
    @mock.patch("app.notify.time.sleep")
    @mock.patch("app.notify.requests.post")
    def test_errors_never_carry_the_bot_token(self, post, _sleep):
        import requests
        from app import notify
        post.side_effect = requests.ConnectionError("Max retries exceeded with url: /botSECRET123/sendDocument")
        with self.assertRaises(RuntimeError) as ctx:
            notify.send_document({"telegram_bot_token": "SECRET123", "telegram_chat_id": "1"}, Path(__file__), "x")
        self.assertNotIn("SECRET123", str(ctx.exception))
        self.assertIsNone(ctx.exception.__cause__)


class MediaMountTest(TestCase):
    def test_only_media_folders_are_served(self):
        from starlette.routing import Mount
        from app.server import app
        mounts = {r.path for r in app.routes if isinstance(r, Mount)}
        self.assertNotIn("/media", mounts)                     # data/settings.json, the token, the db: never
        self.assertTrue({"/media/videos", "/media/thumbs", "/media/social"} <= mounts)
