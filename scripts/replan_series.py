r"""Re-plan the already planned/approved queue for the daily series (counting, attention).

    .venv\Scripts\python scripts\replan_series.py [--dry-run] [--guess-only]

1. backs up data/app.db to data/app.db.bak-YYYYmmdd-HHMMSS (safe while the studio runs);
2. every future video in the series slot (config "series_slot") on a series day becomes
   "Desafio da contagem #N" for that date: a new 'planned' row that the studio renders and
   approves on its own;
3. every future video in the attention slot (config "attention_slot", 12:30) becomes that day's
   attention game ("Jogo de atenção"), also a new 'planned' row;
4. every future video of a format in "rotation_exclude" (guess), or an attention game / episode
   outside its own slot, in the other slots becomes another format;
5. everything else stays as it is. Safe to run again. --guess-only does step 4 only.
The logic lives in app/replan.py.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db, replan  # noqa: E402
from app.config import load  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="show what would change, change nothing")
    ap.add_argument("--guess-only", action="store_true", help="only take the excluded formats out of the rotation")
    args = ap.parse_args()
    if not args.dry_run:
        print(f"backup: {replan.backup()}")     # first, before anything touches the database
        db.init()                               # columns this code needs (episode)
    lines = replan.replan(load(), guess_only=args.guess_only, dry_run=args.dry_run)
    print("\n".join(lines))
    print(f"{len(lines)} replacement(s){' (dry run: nothing changed)' if args.dry_run else ''}")


if __name__ == "__main__":
    main()
