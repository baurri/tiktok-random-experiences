from pathlib import Path
from unittest import TestCase, mock

from fastapi import HTTPException

from app import db
from app.server import Approval, approve


CREATOR = {
    "creator_nickname": "quiabomocassim",
    "privacy_level_options": ["SELF_ONLY"],
    "comment_disabled": False,
    "duet_disabled": False,
    "stitch_disabled": False,
}


class ApprovalTest(TestCase):
    def setUp(self):
        self.old_path = db.DB_PATH
        db.DB_PATH = Path(__file__).with_name("_approval_test.db")
        db.DB_PATH.unlink(missing_ok=True)
        db.init()
        self.video_id = db.insert(
            status="ready", style="zen", mechanic="grow", seed=1, duration=65,
            scheduled_at=db.iso(db.now_utc()), video_path="ready.mp4",
        )

    def tearDown(self):
        db.DB_PATH.unlink(missing_ok=True)
        db.DB_PATH = self.old_path

    @mock.patch("app.server.tiktok.creator_info", return_value=CREATOR)
    @mock.patch("app.server.tiktok.is_connected", return_value=True)
    def test_approval_records_every_post_option(self, _connected, _info):
        result = approve(self.video_id, Approval(
            caption="Legenda editada #teste", privacy="SELF_ONLY", disable_comment=False, disable_duet=True,
            disable_stitch=False, consent=True,
        ))
        row = db.get(self.video_id)
        self.assertEqual(result["status"], "approved")
        self.assertEqual(row["status"], "approved")
        self.assertEqual(row["privacy"], "SELF_ONLY")
        self.assertEqual(row["caption"], "Legenda editada #teste")
        self.assertEqual(row["disable_comment"], 0)
        self.assertEqual(row["disable_duet"], 1)
        self.assertEqual(row["disable_stitch"], 0)
        self.assertEqual(row["brand_content_toggle"], 0)
        self.assertEqual(row["brand_organic_toggle"], 0)
        self.assertEqual(row["is_aigc"], 0)
        self.assertTrue(row["approved_at"])
        self.assertEqual(row["consent_version"], db.CONSENT_VERSION)

    @mock.patch("app.server.tiktok.creator_info", return_value=CREATOR)
    @mock.patch("app.server.tiktok.is_connected", return_value=True)
    def test_privacy_must_be_explicit_and_available(self, _connected, _info):
        with self.assertRaises(HTTPException) as caught:
            approve(self.video_id, Approval(
                caption="Teste", privacy="", disable_comment=False, disable_duet=False,
                disable_stitch=False, consent=True,
            ))
        self.assertEqual(caught.exception.status_code, 422)
        self.assertEqual(db.get(self.video_id)["status"], "ready")

    def test_consent_is_required(self):
        with self.assertRaises(HTTPException) as caught:
            approve(self.video_id, Approval(
                caption="Teste", privacy="SELF_ONLY", disable_comment=False, disable_duet=False,
                disable_stitch=False, consent=False,
            ))
        self.assertEqual(caught.exception.status_code, 422)
        self.assertEqual(db.get(self.video_id)["status"], "ready")

    @mock.patch("app.server.tiktok.creator_info", return_value=CREATOR)
    @mock.patch("app.server.tiktok.is_connected", return_value=True)
    def test_branded_content_cannot_be_private(self, _connected, _info):
        with self.assertRaises(HTTPException) as caught:
            approve(self.video_id, Approval(
                caption="Parceria", privacy="SELF_ONLY", disable_comment=True,
                disable_duet=True, disable_stitch=True, commercial=True,
                brand_content=True, consent=True,
            ))
        self.assertEqual(caught.exception.status_code, 422)

