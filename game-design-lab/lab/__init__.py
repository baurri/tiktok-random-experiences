"""QuiaboMocassim Game Design Lab: procedural gameplay prototypes rendered to video.

Everything here is isolated from the TikTok studio. The studio's engine is only
imported (sprites, game font, music synthesis); nothing in engine/ or app/ changes.
"""
from __future__ import annotations

import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent          # game-design-lab/
ROOT = LAB.parent                                     # repository root (engine/ lives here)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
