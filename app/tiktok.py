"""TikTok Content Posting API (official): OAuth tokens + Direct Post.

Flow (docs: developers.tiktok.com -> Content Posting API):
1. user authorizes once (scripts/tiktok_login.py) -> access + refresh token saved locally
2. per post: creator_info/query -> video/init (FILE_UPLOAD) -> PUT the file -> poll status

Until TikTok audits the app, every post is forced to SELF_ONLY (private).
Nothing here has been exercised against the live API yet: it needs the
developer app credentials first.
"""
from __future__ import annotations

import base64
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
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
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
        raise RuntimeError("TikTok não conectado (rode scripts/tiktok_login.py)")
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
    r = requests.post(f"{API}{path}", timeout=60, json=payload,
                      headers={"Authorization": f"Bearer {access_token(cfg)}",
                               "Content-Type": "application/json; charset=UTF-8"})
    body = r.json()
    err = body.get("error", {})
    if r.status_code != 200 or err.get("code", "ok") != "ok":
        raise RuntimeError(f"{path}: {err.get('code')} {err.get('message')}")
    return body.get("data", {})


def post_video(cfg: dict, video: Path, caption: str) -> dict:
    info = _api(cfg, "/post/publish/creator_info/query/", {})
    options = info.get("privacy_level_options") or ["SELF_ONLY"]
    privacy = cfg.get("tiktok_privacy", "SELF_ONLY")
    if privacy not in options:
        privacy = "SELF_ONLY" if "SELF_ONLY" in options else options[0]
    size = video.stat().st_size
    # files under 64 MB go up as a single chunk (ours are ~10-20 MB)
    data = _api(cfg, "/post/publish/video/init/", {
        "post_info": {"title": caption[:2200], "privacy_level": privacy,
                      "disable_duet": False, "disable_comment": False, "disable_stitch": False,
                      "video_cover_timestamp_ms": 1500},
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
