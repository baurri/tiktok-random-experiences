"""Director: runs a game at a fixed 60 Hz step, records the frames to FFmpeg and the
sound events to the audio log, and handles time cuts.

Rules the prototypes follow (so what the video shows is reproducible in a real game):
- the simulation always advances 1/60 s per step; one video second = one game second;
- hit-stop / menu pauses freeze the game clock, never speed it up;
- a time cut fast-forwards the simulation *without rendering* (the game keeps playing
  on its own: AI input, upgrades picked by the same AI) and shows a clear "+1:30" card.
"""
from __future__ import annotations

import json
import math
import subprocess
import time
from pathlib import Path

import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

from . import sfx
from .gfx import GOLD, H, INK, W, WHITE, Canvas, ease_out, panel

DT = 1 / 60


class Writer:
    def __init__(self, path: str, w: int, h: int, fps: int, crf: int = 20, preset: str = "medium"):
        self.path = path
        cmd = [get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
               "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", preset,
               "-crf", str(crf), "-pix_fmt", "yuv420p", "-profile:v", "high", "-g", str(fps * 2),
               "-movflags", "+faststart", path]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def write(self, frame: np.ndarray):
        self.proc.stdin.write(frame.tobytes())

    def close(self):
        self.proc.stdin.close()
        if self.proc.wait() != 0:
            raise RuntimeError("ffmpeg failed")


def mux(video: str, audio: str, out: str):
    cmd = [get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", video, "-i", audio, "-c:v", "copy",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


class Director:
    def __init__(self, game, out_path: str, scale: float = 1.0, fps: int = 60, preview_frames: dict | None = None,
                 max_seconds: float | None = None, dry: bool = False):
        self.game = game
        self.dry = dry                        # dry run: simulate + log, no drawing (balance tuning)
        self.out_path = Path(out_path)
        self.cv = Canvas(scale)
        self.fps = fps
        self.steps_per_frame = max(1, round(60 / fps))
        self.vt = 0.0                         # video time (seconds)
        self.frame_i = 0
        self.log = sfx.SoundLog()
        self.cut_card: dict | None = None
        self.stills = preview_frames or {}    # {video_second: path}: save PNG stills while rendering
        self.max_seconds = max_seconds
        self.cuts: list[dict] = []
        self.marks: list[tuple[float, str]] = []
        game.attach(self)
        self.tmp_video = str(self.out_path.with_suffix(".video.mp4"))
        self.writer = None if dry else Writer(self.tmp_video, self.cv.w, self.cv.h, fps)
        self.t_start = time.time()
        self.done = False

    # ------------------------------------------------------------ sound api
    def sound(self, name, gain=1.0, x=W / 2, semis=0.0):
        if self.game.silent:
            return
        self.log.add(self.vt, name, gain, x / W, semis)

    def mark(self, label: str):
        """Named moment (used to pick highlight clips for the comparison video)."""
        self.marks.append((round(self.vt, 2), label))

    # ------------------------------------------------------------ recording
    def _emit(self):
        if self.max_seconds is not None and self.vt >= self.max_seconds:
            self.done = True
            return
        if self.dry:
            self.log.intensity.append(float(self.game.intensity()))
            self.frame_i += 1
            self.vt = self.frame_i / self.fps
            return
        cv = self.cv
        self.game.render(cv)
        if self.cut_card:
            self._draw_cut(cv)
        frame = cv.end()
        self.writer.write(frame)
        for sec, path in list(self.stills.items()):
            if self.vt >= sec:
                import cv2
                cv2.imwrite(path, frame[..., :3])
                del self.stills[sec]
        self.log.intensity.append(float(self.game.intensity()))
        self.frame_i += 1
        self.vt = self.frame_i / self.fps

    def play(self, seconds: float):
        """Record `seconds` of video, stepping the game in real time."""
        n = int(round(seconds * self.fps))
        for _ in range(n):
            if self.done:
                return
            for _ in range(self.steps_per_frame):
                self.game.tick(DT)
            self._emit()

    def play_until(self, cond, max_seconds: float, after: float = 0.0):
        n = int(round(max_seconds * self.fps))
        for _ in range(n):
            if self.done or cond():
                break
            for _ in range(self.steps_per_frame):
                self.game.tick(DT)
            self._emit()
        if after:
            self.play(after)

    def skip(self, sim_seconds: float, label: str | None = None, card_seconds: float = 0.9):
        """Time cut: the game keeps running unseen for `sim_seconds`, then a card says so."""
        g = self.game
        g.silent = True
        steps = int(round(sim_seconds / DT))
        t0 = time.time()
        for _ in range(steps):
            g.tick(DT)
        g.silent = False
        g.after_skip()
        self.cuts.append({"video_t": round(self.vt, 2), "skipped": sim_seconds, "label": label,
                          "cpu": round(time.time() - t0, 1)})
        self.sound("whoosh", 0.9)
        self.cut_card = {"t0": self.vt, "label": label or f"+{int(sim_seconds // 60)}:{int(sim_seconds % 60):02d}",
                         "dur": card_seconds}

    def _draw_cut(self, cv: Canvas):
        c = self.cut_card
        u = (self.vt - c["t0"]) / c["dur"]
        if u >= 1:
            self.cut_card = None
            return
        # white flash at the cut, then a badge that slides in and away
        if u < 0.18:
            cv.fill_screen(WHITE, 0.85 * (1 - u / 0.18))
        a = min(1.0, u / 0.12) * min(1.0, (1 - u) / 0.25)
        s = 0.7 + 0.3 * ease_out(u / 0.25)
        bw, bh = 520 * s, 128 * s
        x, y = W / 2 - bw / 2, H * 0.30 - bh / 2
        panel(cv.ctx, x, y, bw, bh, 36 * s, (0.12, 0.07, 0.22), a, depth=8)
        # fast-forward chevrons drawn as shapes (the font has no ⏩ glyph)
        ctx = cv.ctx
        for i in range(2):
            cx = x + 60 * s + i * 34 * s
            cy = y + bh / 2
            ctx.move_to(cx - 18 * s, cy - 26 * s)
            ctx.line_to(cx + 16 * s, cy)
            ctx.line_to(cx - 18 * s, cy + 26 * s)
            ctx.close_path()
        ctx.set_source_rgba(*GOLD, a)
        ctx.fill_preserve()
        ctx.set_source_rgba(*INK, a)
        ctx.set_line_width(4)
        ctx.stroke()
        cv.text(c["label"], x + bw / 2 + 40 * s, y + bh / 2, 70 * s, fill=WHITE, alpha=a)

    # ------------------------------------------------------------- finish
    def finish(self, seed: int, meta: dict, music_level=1.0, bpm=128.0, root=None) -> dict:
        self.writer.close()
        wav = str(self.out_path.with_suffix(".wav"))
        sfx.render(self.log, self.vt, self.fps, wav, seed=seed, music_level=music_level, bpm=bpm, root=root)
        mux(self.tmp_video, wav, str(self.out_path))
        Path(self.tmp_video).unlink(missing_ok=True)
        Path(wav).unlink(missing_ok=True)
        info = {"video": self.out_path.name, "seconds": round(self.vt, 2), "fps": self.fps,
                "size": [self.cv.w, self.cv.h], "seed": seed, "cuts": self.cuts, "marks": self.marks,
                "render_seconds": round(time.time() - self.t_start, 1), **meta}
        self.out_path.with_suffix(".json").write_text(json.dumps(info, indent=2, ensure_ascii=False),
                                                      encoding="utf-8")
        return info


class Game:
    """Base class for a prototype. Subclasses implement update(dt) and draw(cv)."""

    seed = 1

    def __init__(self, params: dict):
        self.p = params
        self.rng = np.random.default_rng(params.get("seed", self.seed))
        self.clock = 0.0              # game time shown on the HUD
        self.real = 0.0               # real time since start (menus included)
        self.silent = False
        self.paused = False           # menus: game clock frozen
        self.d: Director | None = None
        from .fx import Juice
        self.fx = Juice(self.rng)

    def attach(self, d: Director):
        self.d = d

    def sound(self, name, gain=1.0, x=W / 2, semis=0.0):
        if self.d is not None:
            self.d.sound(name, gain, x, semis)

    def tick(self, dt):
        self.real += dt
        self.fx.update_screen(dt)
        if self.fx.freeze > 0:
            self.fx.freeze -= dt
            self.ui(dt)
            return
        if not self.paused:
            self.clock += dt
            self.update(dt)
            self.fx.update(dt)
        self.ui(dt)

    def update(self, dt):
        ...

    def ui(self, dt):
        """Runs every step, paused or not (menus, cards, finger)."""

    def after_skip(self):
        ...

    def render(self, cv: Canvas):
        ...

    def intensity(self) -> float:
        return 0.5


def fmt_time(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"


def fmt_int(n: float) -> str:
    return f"{int(n):,}".replace(",", ".")


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def lerp(a, b, u):
    return a + (b - a) * u


def approach(cur, target, rate, dt):
    """Frame-rate independent exponential smoothing."""
    return target + (cur - target) * math.exp(-rate * dt)
