from datetime import timedelta
from pathlib import Path
from unittest import TestCase, mock

from fastapi import HTTPException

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
        result = approve_month(MonthApproval(month=self.month, consent=True))
        self.assertEqual(db.get(self.ready)["status"], "approved")
        self.assertEqual(db.get(self.ready)["consent_version"], db.CONSENT_VERSION)
        self.assertIsNotNone(db.get(self.ready)["approved_at"])
        self.assertEqual(db.get(self.planned)["status"], "planned")
        self.assertEqual(db.get(self.past)["status"], "ready")
        self.assertEqual(db.get(self.other_month)["status"], "ready")
        self.assertGreaterEqual(result["approved"], 1)

    def test_confirmation_is_required(self):
        with self.assertRaises(HTTPException) as ctx:
            approve_month(MonthApproval(month=self.month, consent=False))
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertEqual(db.get(self.ready)["status"], "ready")

    def test_unapprove_puts_it_back_in_review(self):
        approve_month(MonthApproval(month=self.month, consent=True))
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
