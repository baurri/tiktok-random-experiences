from datetime import timedelta
from pathlib import Path
from unittest import TestCase, mock

from app import db
from app.config import tz
from app.server import MonthApproval, approve_month, unapprove


class MonthlyApprovalTest(TestCase):
    def setUp(self):
        self.old_path = db.DB_PATH
        db.DB_PATH = Path(__file__).with_name("_approval_test.db")
        db.DB_PATH.unlink(missing_ok=True)
        db.init()
        now = db.now_utc()
        self.later = now + timedelta(days=2)
        self.month = self.later.astimezone(tz()).strftime("%Y-%m")

        def add(status, when, path="v.mp4"):
            return db.insert(status=status, style="zen", mechanic="grow", seed=1, duration=65,
                             scheduled_at=db.iso(when), video_path=path)
        self.ready = add("ready", self.later)
        self.planned = add("planned", self.later, None)
        self.past = add("ready", now - timedelta(hours=1))
        self.other_month = add("ready", now + timedelta(days=70))

    def tearDown(self):
        db.DB_PATH.unlink(missing_ok=True)
        db.DB_PATH = self.old_path

    def test_approves_only_rendered_future_videos_of_that_month(self):
        result = approve_month(MonthApproval(month=self.month))
        self.assertEqual(db.get(self.ready)["status"], "approved")
        self.assertEqual(db.get(self.ready)["consent_version"], db.CONSENT_VERSION)
        self.assertIsNotNone(db.get(self.ready)["approved_at"])
        self.assertEqual(db.get(self.planned)["status"], "planned")
        self.assertEqual(db.get(self.past)["status"], "ready")
        self.assertEqual(db.get(self.other_month)["status"], "ready")
        self.assertGreaterEqual(result["approved"], 1)

    def test_approve_all_upcoming(self):
        result = approve_month(MonthApproval())
        self.assertEqual(result["approved"], 2)
        self.assertEqual(db.get(self.other_month)["status"], "approved")
        self.assertEqual(db.get(self.past)["status"], "ready")

    def test_unapprove_puts_it_back_in_review(self):
        approve_month(MonthApproval(month=self.month))
        unapprove(self.ready)
        row = db.get(self.ready)
        self.assertEqual(row["status"], "ready")
        self.assertIsNone(row["approved_at"])


class DraftUploadTest(TestCase):
    @mock.patch("app.tiktok.time.sleep")
    @mock.patch("app.tiktok.requests.put")
    @mock.patch("app.tiktok._api")
    def test_upload_draft_goes_to_inbox(self, api, put, _sleep):
        from app import tiktok
        api.side_effect = [{"publish_id": "p1", "upload_url": "https://up"}, {"status": "PROCESSING_UPLOAD"},
                           {"status": "SEND_TO_USER_INBOX"}]
        put.return_value = mock.Mock(status_code=201)
        video = Path(__file__)
        out = tiktok.upload_draft({}, video)
        self.assertEqual(api.call_args_list[0].args[1], "/post/publish/inbox/video/init/")
        self.assertNotIn("post_info", api.call_args_list[0].args[2])
        self.assertEqual(out, {"publish_id": "p1", "status": "SEND_TO_USER_INBOX"})


class TelegramDeliveryTest(TestCase):
    @mock.patch("app.notify.send")
    @mock.patch("app.notify.send_video")
    def test_telegram_mode_sends_the_mp4_then_the_caption(self, send_video, send_text):
        from app import worker
        send_video.return_value = {"video": {"file_size": 123}}
        row = {"id": 7, "video_path": "test_approval.py", "duration": 41.6, "caption": "legenda #fyp",
               "meta_json": '{"audio": "sfx"}', "scheduled_at": "2026-11-28T02:24:16+00:00",
               "style": "zen", "mechanic": "guess"}
        with mock.patch.object(worker, "VIDEOS", Path(__file__).parent):
            out = worker.send({"post_mode": "telegram", "timezone": "America/Sao_Paulo"}, row)
        self.assertEqual(out, {"publish_id": None, "privacy": None, "error": None})
        video, notice = send_video.call_args.args[1:3]
        self.assertEqual(video.name, "test_approval.py")
        self.assertIn("SEM MÚSICA", notice)
        self.assertIn("Compartilhar", notice)
        self.assertEqual(send_text.call_args.args[1], "legenda #fyp")


class SweepTest(TestCase):
    def setUp(self):
        import tempfile
        self.old_path = db.DB_PATH
        db.DB_PATH = Path(__file__).with_name("_sweep_test.db")
        db.DB_PATH.unlink(missing_ok=True)
        db.init()
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        db.DB_PATH.unlink(missing_ok=True)
        db.DB_PATH = self.old_path
        self.tmp.cleanup()

    def test_deletes_only_files_no_slot_will_use(self):
        import os
        from app import worker
        when = db.iso(db.now_utc())
        add = lambda status, name: db.insert(status=status, style="zen", mechanic="grow", seed=1, duration=40,
                                             scheduled_at=when, video_path=name)
        skipped, kept = add("skipped", "a_x_1.mp4"), add("approved", "b_x_2.mp4")
        names = ["a_x_1.mp4", "a_x_1.json", "b_x_2.mp4", "b_x_2.json", "c_x_3.wav", "c_x_3.mp4.ffmpeg.log",
                 "d_x_4.mp4"]
        for n in names:
            (self.dir / n).write_bytes(b"x")
        old = 1_000_000_000
        for n in names[:-1]:
            os.utime(self.dir / n, (old, old))             # d_x_4 is fresh: a render may be writing it
        with mock.patch.object(worker, "VIDEOS", self.dir):
            self.assertEqual(worker.sweep_unused_files(), 4)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["b_x_2.json", "b_x_2.mp4", "d_x_4.mp4"])
        self.assertIsNone(db.get(skipped)["video_path"])
        self.assertEqual(db.get(kept)["video_path"], "b_x_2.mp4")
