r"""Generate images with Google's Nano Banana (Gemini image models) through the REST API.

    ..\.venv\Scripts\python tools\nano.py models
    ..\.venv\Scripts\python tools\nano.py gen --prompt-file P.txt --refs a.png,b.png --out art-gen\x.png
    ..\.venv\Scripts\python tools\nano.py spent

The key is read from game-prototype/.env.local (GEMINI_API_KEY=...) or the environment and
is never printed. Every call is logged to art-gen/ledger.jsonl with its estimated cost, and a
call that would push the total past the budget (BUDGET_USD, approved by the user) is refused.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
PROTO = HERE.parent
GEN = PROTO / "art-gen"
LEDGER = GEN / "ledger.jsonl"
API = "https://generativelanguage.googleapis.com/v1beta"
BUDGET_USD = 20.0   # raised from 12 with the user's OK on 2026-12-02 (R$ 50 more in Google credits); the real stop is Google's 402
DEFAULT_MODEL = "gemini-3.1-flash-image"
# estimated USD per output image (third-party price lists, Nov 2026); unknown models are billed high
PRICE = {
    ("gemini-3.1-flash-image", "512"): 0.045, ("gemini-3.1-flash-image", "1K"): 0.067,
    ("gemini-3.1-flash-image", "2K"): 0.101, ("gemini-3.1-flash-image", "4K"): 0.151,
    ("gemini-3-pro-image", "1K"): 0.134, ("gemini-3-pro-image", "2K"): 0.134,
    ("gemini-2.5-flash-image", "1K"): 0.039,
}


def key() -> str:
    env = PROTO / ".env.local"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            if k.strip() == "GEMINI_API_KEY" and v.strip():
                return v.strip().strip('"').strip("'")
    v = os.environ.get("GEMINI_API_KEY", "").strip()
    if not v:
        sys.exit("GEMINI_API_KEY not found: create game-prototype/.env.local with GEMINI_API_KEY=...")
    return v


def price(model: str, size: str) -> float:
    for (m, s), p in PRICE.items():
        if model.startswith(m) and s == size:
            return p
    return 0.20


def spent() -> float:
    if not LEDGER.exists():
        return 0.0
    return sum(json.loads(l)["usd"] for l in LEDGER.read_text(encoding="utf-8").splitlines() if l.strip())


def list_models():
    r = requests.get(f"{API}/models", headers={"x-goog-api-key": key()}, params={"pageSize": 200}, timeout=60)
    r.raise_for_status()
    for m in r.json().get("models", []):
        if "image" in m["name"]:
            print(m["name"].removeprefix("models/"), "-", m.get("displayName", ""))


def generate(prompt: str, refs: list[Path], out: Path, *, model: str = DEFAULT_MODEL, aspect: str = "3:2",
             size: str = "1K", job: str = "") -> Path | None:
    cost = price(model, size)
    total = spent()
    if total + cost > BUDGET_USD + 1e-9:
        sys.exit(f"budget reached: spent ~US$ {total:.2f} of US$ {BUDGET_USD:.2f}; ask the user before continuing")
    parts: list[dict] = [{"text": prompt}]
    for p in refs:
        mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
        parts.append({"inlineData": {"mimeType": mime, "data": base64.b64encode(p.read_bytes()).decode()}})
    image_cfg: dict = {"aspectRatio": aspect}
    if not model.startswith("gemini-2.5"):
        image_cfg["imageSize"] = size
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": image_cfg}}
    t0 = time.time()
    r = requests.post(f"{API}/models/{model}:generateContent", headers={"x-goog-api-key": key()},
                      json=body, timeout=300)
    if r.status_code != 200:
        print(f"HTTP {r.status_code}: {r.text[:800]}")
        return None
    data = r.json()
    img = None
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            if "inlineData" in part:
                img = base64.b64decode(part["inlineData"]["data"])
            elif part.get("text"):
                print("model says:", part["text"][:300])
    GEN.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "job": job, "model": model, "size": size,
                            "usd": cost if img else 0.0, "out": str(out), "ok": bool(img),
                            "usage": data.get("usageMetadata", {})}) + "\n")
    if not img:
        print("no image returned:", json.dumps(data.get("promptFeedback", data.get("candidates", [{}])[0].get("finishReason", "")))[:400])
        return None
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(img)
    print(f"saved {out} in {time.time() - t0:.0f}s, ~US$ {cost:.3f} (total ~US$ {spent():.2f} of {BUDGET_USD:.2f})")
    return out


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("models")
    sub.add_parser("spent")
    g = sub.add_parser("gen")
    g.add_argument("--prompt-file", required=True)
    g.add_argument("--refs", default="")
    g.add_argument("--out", required=True)
    g.add_argument("--model", default=DEFAULT_MODEL)
    g.add_argument("--aspect", default="3:2")
    g.add_argument("--size", default="1K")
    g.add_argument("--job", default="")
    a = ap.parse_args()
    if a.cmd == "models":
        list_models()
    elif a.cmd == "spent":
        print(f"~US$ {spent():.2f} of US$ {BUDGET_USD:.2f}")
    else:
        refs = [Path(p) for p in a.refs.split(",") if p.strip()]
        prompt = Path(a.prompt_file).read_text(encoding="utf-8")
        generate(prompt, refs, Path(a.out), model=a.model, aspect=a.aspect, size=a.size, job=a.job)


if __name__ == "__main__":
    main()
