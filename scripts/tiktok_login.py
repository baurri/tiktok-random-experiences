"""One-time TikTok authorization.

1. Create an app at developers.tiktok.com with Login Kit + Content Posting API
   (Direct Post), and register the redirect URI from data/settings.json
   (default http://localhost:8765/callback/).
2. Put tiktok_client_key / tiktok_client_secret in data/settings.json.
3. Run:  .venv\\Scripts\\python scripts\\tiktok_login.py
   Your browser opens TikTok; YOU log in and approve. The token is saved to
   data/tiktok_token.json (keep it private, it is git-ignored).
"""
from __future__ import annotations

import http.server
import secrets
import sys
import urllib.parse
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import tiktok  # noqa: E402
from app.config import load  # noqa: E402


def main() -> None:
    cfg = load()
    if not cfg.get("tiktok_client_key") or not cfg.get("tiktok_client_secret"):
        sys.exit("Preencha tiktok_client_key e tiktok_client_secret em data/settings.json primeiro.")
    redirect = urllib.parse.urlparse(cfg["tiktok_redirect_uri"])
    verifier, challenge = tiktok.pkce_pair()
    state = secrets.token_urlsafe(16)
    result: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            ok = q.get("state", [""])[0] == state and "code" in q
            if ok:
                result["code"] = q["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = "Pronto! Pode fechar esta aba." if ok else f"Falhou: {q.get('error_description', q)}"
            self.wfile.write(f"<h2 style='font-family:sans-serif'>{msg}</h2>".encode())

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer((redirect.hostname, redirect.port or 80), Handler)
    url = tiktok.authorize_url(cfg, state, challenge)
    print("Abrindo o TikTok no navegador para você autorizar...\n", url)
    webbrowser.open(url)
    while "code" not in result:
        server.handle_request()
    tiktok.exchange_code(cfg, result["code"], verifier)
    print("Conectado! Token salvo em data/tiktok_token.json")


if __name__ == "__main__":
    main()
