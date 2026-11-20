"""TikTok Content Posting API (official): OAuth tokens + upload.

Flow (docs: developers.tiktok.com -> Content Posting API):
1. user authorizes once (scripts/tiktok_login.py) -> access + refresh token saved locally
2. per video: inbox/video/init (FILE_UPLOAD) -> PUT the file -> poll status

TikTok does not approve apps for personal use, and an unaudited app can only Direct Post
privately. So the studio sends each video as a DRAFT to the creator's TikTok inbox
(`upload_draft`): the creator gets a notification, pastes the caption and posts it
publicly from the TikTok app. `post_video` (Direct Post) is kept for reference.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import time
import urllib.parse
from pathlib import Path

import requests

from .config import TOKEN_PATH

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
API = "https://open.tiktokapis.com/v2"
SCOPES = "user.info.basic,video.publish,video.upload"


# ------------------------------------------------------------------ tokens
def load_token() -> dict | None:
    if TOKEN_PATH.exists():
        return json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
    return None


def save_token(tok: dict) -> None:
    tok = dict(tok)
    tok["expires_at"] = time.time() + int(tok.get("expires_in", 0)) - 120
    tok["refresh_expires_at"] = time.time() + int(tok.get("refresh_expires_in", 0)) - 120
    TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_PATH.write_text(json.dumps(tok, indent=2), encoding="utf-8")


def is_connected(cfg: dict) -> bool:
    tok = load_token()
    return bool(cfg.get("tiktok_client_key") and tok and tok.get("refresh_expires_at", 0) > time.time())


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    # TikTok Desktop Login Kit expects the SHA-256 digest as lowercase hex,
    # rather than the base64url encoding used by RFC 7636's usual S256 flow.
    challenge = hashlib.sha256(verifier.encode()).hexdigest()
    return verifier, challenge


def authorize_url(cfg: dict, state: str, challenge: str) -> str:
    q = {"client_key": cfg["tiktok_client_key"], "scope": SCOPES, "response_type": "code",
         "redirect_uri": cfg["tiktok_redirect_uri"], "state": state,
         "code_challenge": challenge, "code_challenge_method": "S256"}
    return AUTH_URL + "?" + urllib.parse.urlencode(q)


def exchange_code(cfg: dict, code: str, verifier: str) -> dict:
    r = requests.post(TOKEN_URL, timeout=30, headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": cfg["tiktok_client_key"], "client_secret": cfg["tiktok_client_secret"],
                            "code": code, "grant_type": "authorization_code",
                            "redirect_uri": cfg["tiktok_redirect_uri"], "code_verifier": verifier})
    tok = r.json()
    if "access_token" not in tok:
        raise RuntimeError(f"token exchange failed: {tok}")
    save_token(tok)
    return tok


def access_token(cfg: dict) -> str:
    tok = load_token()
    if not tok:
        raise RuntimeError("TikTok not connected (run scripts/tiktok_login.py)")
    if tok.get("expires_at", 0) > time.time():
        return tok["access_token"]
    r = requests.post(TOKEN_URL, timeout=30, headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": cfg["tiktok_client_key"], "client_secret": cfg["tiktok_client_secret"],
                            "grant_type": "refresh_token", "refresh_token": tok["refresh_token"]})
    new = r.json()
    if "access_token" not in new:
        raise RuntimeError(f"token refresh failed: {new}")
    save_token(new)
    return new["access_token"]


# ------------------------------------------------------------------ posting
def _api(cfg: dict, path: str, payload: dict) -> dict:
    # Transient network/DNS hiccups (e.g. getaddrinfo failed) are retried with backoff.
    # These are JSON API calls made before or after the upload, so retrying never double-posts.
    for attempt in range(5):
        try:
            r = requests.post(f"{API}{path}", timeout=60, json=payload,
                              headers={"Authorization": f"Bearer {access_token(cfg)}",
                                       "Content-Type": "application/json; charset=UTF-8"})
            break
        except (requests.ConnectionError, requests.Timeout):
            if attempt == 4:
                raise
            time.sleep(3 * (attempt + 1))                 # 3, 6, 9, 12 s
    body = r.json()
    err = body.get("error", {})
    if r.status_code != 200 or err.get("code", "ok") != "ok":
        raise RuntimeError(f"{path}: {err.get('code')} {err.get('message')}")
    return body.get("data", {})


def creator_info(cfg: dict) -> dict:
    return _api(cfg, "/post/publish/creator_info/query/", {})


def post_video(cfg: dict, video: Path, caption: str, *, privacy: str,
               disable_comment: bool, disable_duet: bool, disable_stitch: bool,
               brand_content: bool, brand_organic: bool, is_aigc: bool, cover_ms: int = 1500) -> dict:
    info = creator_info(cfg)
    options = info.get("privacy_level_options") or []
    if privacy not in options:
        raise RuntimeError(f"privacy '{privacy}' is not available for this account")
    size = video.stat().st_size
    # files under 64 MB go up as a single chunk (ours are ~10-20 MB)
    data = _api(cfg, "/post/publish/video/init/", {
        "post_info": {"title": caption[:2200], "privacy_level": privacy,
                      "disable_duet": disable_duet, "disable_comment": disable_comment,
                      "disable_stitch": disable_stitch,
                      "brand_content_toggle": brand_content,
                      "brand_organic_toggle": brand_organic,
                      "is_aigc": is_aigc,
                      "video_cover_timestamp_ms": int(cover_ms)},   # the hook cover card
        "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size,
                        "total_chunk_count": 1},
    })
    publish_id, upload_url = data["publish_id"], data["upload_url"]
    with open(video, "rb") as fh:
        r = requests.put(upload_url, data=fh, timeout=600,
                         headers={"Content-Type": "video/mp4", "Content-Length": str(size),
                                  "Content-Range": f"bytes 0-{size - 1}/{size}"})
    if r.status_code not in (200, 201):
        raise RuntimeError(f"upload failed: HTTP {r.status_code} {r.text[:200]}")
    for _ in range(60):                                   # up to ~5 min of processing
        st = _api(cfg, "/post/publish/status/fetch/", {"publish_id": publish_id})
        status = st.get("status")
        if status == "PUBLISH_COMPLETE":
            return {"publish_id": publish_id, "privacy": privacy}
        if status == "FAILED":
            raise RuntimeError(f"TikTok recusou: {st.get('fail_reason')}")
        time.sleep(5)
    return {"publish_id": publish_id, "privacy": privacy, "note": "still processing"}


def upload_draft(cfg: dict, video: Path) -> dict:
    """Send a video to the creator's TikTok inbox as a draft (scope video.upload)."""
    size = video.stat().st_size
    data = _api(cfg, "/post/publish/inbox/video/init/", {
        "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size,
                        "total_chunk_count": 1},
    })
    publish_id, upload_url = data["publish_id"], data["upload_url"]
    with open(video, "rb") as fh:
        r = requests.put(upload_url, data=fh, timeout=600,
                         headers={"Content-Type": "video/mp4", "Content-Length": str(size),
                                  "Content-Range": f"bytes 0-{size - 1}/{size}"})
    if r.status_code not in (200, 201):
        raise RuntimeError(f"upload failed: HTTP {r.status_code} {r.text[:200]}")
    for _ in range(60):                                   # up to ~5 min of processing
        st = _api(cfg, "/post/publish/status/fetch/", {"publish_id": publish_id})
        status = st.get("status")
        if status in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            return {"publish_id": publish_id, "status": status}
        if status == "FAILED":
            raise RuntimeError(f"TikTok rejected the upload: {st.get('fail_reason')}")
        time.sleep(5)
    return {"publish_id": publish_id, "status": "PROCESSING"}
