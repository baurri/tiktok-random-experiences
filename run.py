r"""Start everything: background workers + dashboard.

    .venv\Scripts\python run.py
Then open http://studio.localhost (or your Tailscale address from the phone).
Works from any working directory (e.g. a Windows logon task with pythonw).
"""
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
if sys.prefix == sys.base_prefix:
    # Started by the base interpreter (the autostart task uses the base pythonw.exe so
    # no console window ever appears): load the project's .venv packages ourselves.
    import site
    site.addsitedir(str(ROOT / ".venv" / "Lib" / "site-packages"))

import uvicorn  # noqa: E402

from app.config import DATA, load  # noqa: E402

if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    handlers = [logging.FileHandler(DATA / "studio.log", encoding="utf-8")]
    if sys.stdout is not None:                       # pythonw has no console
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(name)s %(levelname)s %(message)s")
    cfg = load()
    uvicorn.run("app.server:app", host=cfg["server_host"], port=cfg["server_port"],
                log_level="info", log_config=None)
