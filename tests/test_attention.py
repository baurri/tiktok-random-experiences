"""Daily lunch series "Jogo de atenção" (Dec 2026): the 12:30 rule and the rotation, the re-plan,
the five games (deterministic, fair, and never showing the answer), the captions and the
Telegram notice. No real Telegram message is ever sent and no video is rendered here."""
import math
import os
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import TestCase, mock
from zoneinfo import ZoneInfo

import cairo
import numpy as np

from app import config, db, planner, replan
from engine.mechanics import ACTIVE, ATTENTION, ATTENTION_DURATION, MECHANICS, SERIES
from engine.mechanics import attention as at
from engine.mechanics import attention_games as ag
from engine.mechanics import attention_scene as sc
from engine.styles import STYLES

ZONE = ZoneInfo("America/Sao_Paulo")
W, H = 1080, 1920
STYLE = STYLES["floresta"]


def make_cfg(**over):
    cfg = dict(config.DEFAULTS)
    cfg.update({"series_start": "2030-01-01", "attention_start": "2030-01-01", "photo_start": "2030-01-01",
                "plan_days_ahead": 4, "telegram_bot_token": "TEST-TOKEN", "telegram_chat_id": "1"})
    cfg.update(over)
    return cfg


def local(y, m, d, hh=12, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=ZONE)


def slot_minute(when) -> int:
    return when.hour * 60 + when.minute


def simulate(game, seed=1, day=1, width=W, height=H):
    return MECHANICS[game](STYLE, np.random.default_rng([seed, 1]), width=width, height=height, fps=30,
                           duration=ATTENTION_DURATION[game], day=day)


def hud_pixels(tl, t, width=W, height=H) -> np.ndarray:
    """What the game draws at time t (everything is drawn by its hud), as (h, w, 4) uint8."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    tl.hud(cairo.Context(surf), int(t * tl.fps), t, False, width / 1080)
    return sc.pixels(surf)


def stage_pixels(tl, t, width=W, height=H) -> np.ndarray:
    """The game itself at time t, at its full playing size (without the timer, the question and
    the presenter, and without the shrink at the question)."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    tl.meta["_stage"](cairo.Context(surf), t, "pt", width / 1080)
    return sc.pixels(surf)


def changed(a: np.ndarray, b: np.ndarray, level: int = 40) -> np.ndarray:
    return np.abs(a[..., :3].astype(int) - b[..., :3].astype(int)).max(-1) > level


class TempDB(TestCase):
    def setUp(self):
        self.old_path = db.DB_PATH
        db.DB_PATH = Path(tempfile.gettempdir()) / f"_attention_test_{os.getpid()}_{id(self)}.db"
        db.DB_PATH.unlink(missing_ok=True)
        db.init()

    def tearDown(self):
        db.DB_PATH.unlink(missing_ok=True)
        db.DB_PATH = self.old_path


# ------------------------------------------------------------------ the 12:30 rule
class RotationTest(TestCase):
    def test_the_slot_and_its_day_number(self):
        cfg = make_cfg()
        self.assertEqual(planner.attention_slot(cfg), "12:30")
        self.assertIsNone(planner.attention_slot(make_cfg(attention_enabled=False)))
        self.assertIsNone(planner.attention_slot(make_cfg(attention_slot="05:00")))
        self.assertIsNone(planner.attention_slot(make_cfg(attention_slot="21:30")))   # the series keeps its slot
        self.assertEqual(planner.attention_day(cfg, date(2030, 1, 1)), 1)
        self.assertEqual(planner.attention_day(cfg, date(2030, 1, 31)), 31)
        self.assertIsNone(planner.attention_day(cfg, date(2029, 12, 31)))
        self.assertIsNone(planner.attention_game(cfg, date(2029, 12, 31)))

    def test_never_twice_in_a_row_and_all_of_them_come_round(self):
        cfg = make_cfg()
        games = planner.attention_games(cfg)
        self.assertEqual(set(games), set(ATTENTION))
        self.assertGreaterEqual(len(games), 4)
        seq = [planner.attention_game(cfg, date(2030, 1, 1) + timedelta(days=i)) for i in range(400)]
        for a, b in zip(seq, seq[1:]):
            self.assertNotEqual(a, b)
        for start in range(0, 400 - len(games), len(games)):      # each cycle has every game once
            self.assertEqual(sorted(seq[start:start + len(games)]), sorted(games))
        self.assertEqual(seq[:len(games)], list(games))            # the first cycle: config order
        # it belongs to the date: asking again (a re-plan, a restart) gives the same game
        self.assertEqual(seq, [planner.attention_game(cfg, date(2030, 1, 1) + timedelta(days=i)) for i in range(400)])

    def test_resting_a_game_and_unknown_names(self):
        cfg = make_cfg(attention_games=["panelas", "intruso", "nope", "panelas"])
        seq = [planner.attention_game(cfg, date(2030, 1, 1) + timedelta(days=i)) for i in range(30)]
        self.assertEqual(set(seq), {"panelas", "intruso"})
        self.assertTrue(all(a != b for a, b in zip(seq, seq[1:])))

    def test_attention_games_never_enter_the_other_slots(self):
        for game in ATTENTION:
            self.assertNotIn(game, ACTIVE)
        exclude = planner.rotation_exclude(make_cfg())
        self.assertTrue(set(ATTENTION) <= exclude and SERIES in exclude)
        self.assertFalse({m for _, m in planner.valid_pairs(exclude)} & (set(ATTENTION) | {SERIES}))
        for game, d in ATTENTION_DURATION.items():                 # about 20-30 s, a valid video length
            self.assertTrue(20 <= d <= 30, (game, d))


class PlannerTest(TempDB):
    def plan(self, cfg, now):
        with mock.patch.object(planner, "load", return_value=cfg):
            return planner.ensure_plan(now)

    def test_1230_daily_2130_series_2000_rotation(self):
        cfg = make_cfg()
        self.plan(cfg, local(2030, 1, 1, 8).astimezone(ZoneInfo("UTC")))
        rows = db.query("SELECT * FROM videos ORDER BY scheduled_at")
        self.assertEqual(len(rows), 15)                            # 5 days x 3 slots
        lunch = []
        for r in rows:
            when = datetime.fromisoformat(r["scheduled_at"]).astimezone(ZONE)
            m = slot_minute(when)
            if abs(m - (12 * 60 + 30)) < 40:
                self.assertEqual(r["mechanic"], planner.attention_game(cfg, when.date()))
                self.assertEqual(r["duration"], ATTENTION_DURATION[r["mechanic"]])
                self.assertIsNone(r["episode"])
                lunch.append(r["mechanic"])
            elif abs(m - (21 * 60 + 30)) < 40:
                self.assertEqual(r["mechanic"], SERIES)
            else:
                self.assertNotIn(r["mechanic"], set(ATTENTION) | {SERIES, "guess"})
        self.assertEqual(len(lunch), 5)
        self.assertTrue(all(a != b for a, b in zip(lunch, lunch[1:])))

    def test_off_gives_the_slot_back_to_the_rotation(self):
        cfg = make_cfg(attention_enabled=False)
        self.plan(cfg, local(2030, 1, 1, 8).astimezone(ZoneInfo("UTC")))
        mechs = {r["mechanic"] for r in db.query("SELECT mechanic FROM videos")}
        self.assertFalse(mechs & set(ATTENTION))


class ReplanTest(TempDB):
    def test_every_1230_becomes_the_days_game_and_the_rest_stays(self):
        cfg = make_cfg(series_start="2030-01-02", attention_start="2030-01-02")
        ids = {}
        for d in (1, 2, 3):
            for hh, mm, mech in ((12, 30, "tower"), (20, 0, "sort"), (21, 30, "merge")):
                ids[(d, hh)] = db.insert(status="approved", style="zen", mechanic=mech, seed=1, duration=40,
                                         scheduled_at=db.iso(local(2030, 1, d, hh, mm)), video_path="x.mp4")
        # an attention game in the wrong slot leaves; the right game on the right day stays
        stray = db.insert(status="planned", style="zen", mechanic="panelas", seed=2, duration=24,
                          scheduled_at=db.iso(local(2030, 1, 4, 20, 0)))
        right = db.insert(status="approved", style="zen", mechanic=planner.attention_game(cfg, date(2030, 1, 4)),
                          seed=3, duration=24, scheduled_at=db.iso(local(2030, 1, 4, 12, 31)), video_path="y.mp4")
        now = local(2030, 1, 1, 8).astimezone(ZoneInfo("UTC"))
        lines = replan.replan(cfg, now)
        # 12:30 of the 2nd and 3rd, 21:30 of the 2nd and 3rd, the stray game
        self.assertEqual(len(lines), 5)
        live = db.query("SELECT * FROM videos WHERE status != 'skipped' ORDER BY scheduled_at")
        self.assertEqual(len(live), 11)
        for r in live:
            when = datetime.fromisoformat(r["scheduled_at"]).astimezone(ZONE)
            if when.hour == 12 and when.day in (2, 3):
                self.assertEqual((r["mechanic"], r["status"]), (planner.attention_game(cfg, when.date()), "planned"))
                self.assertEqual(r["duration"], ATTENTION_DURATION[r["mechanic"]])
            elif when.hour == 12 and when.day == 1:
                self.assertEqual(r["id"], ids[(1, 12)])            # before the start: untouched
            elif when.hour == 12:
                self.assertEqual(r["id"], right)                   # already right: untouched
            elif when.hour == 20 and when.day == 4:
                self.assertNotIn(r["mechanic"], set(ATTENTION) | {SERIES})
            elif when.hour == 20:
                self.assertEqual(r["id"], ids[(when.day, 20)])
        old = db.query("SELECT * FROM videos WHERE id = ?", (ids[(2, 12)],))[0]
        new = [r for r in live if r["scheduled_at"] == old["scheduled_at"]]
        self.assertEqual((old["status"], len(new)), ("skipped", 1))   # same minute, one live row
        self.assertNotIn(stray, {r["id"] for r in live})
        self.assertEqual(replan.replan(cfg, now), [])              # running it again changes nothing


# ------------------------------------------------------------------ the games
class CommonTest(TestCase):
    def test_every_game_plays_at_exact_tempo_and_never_shows_the_answer(self):
        for game in ATTENTION:
            tl = simulate(game, seed=3, width=270, height=480)
            self.assertEqual(tl.n_frames, round(ATTENTION_DURATION[game] * 30), game)
            self.assertEqual(tl.meta["fit_speed"], 1.0)
            self.assertFalse(tl.meta["answer_shown"])
            self.assertTrue(tl.meta["hook_banner"])                # the title stays at the top
            self.assertLess(tl.meta["cover_at"], tl.meta["ask_at"])
            self.assertEqual(tl.meta["ask_at"], round(tl.duration - at.FINALE - at.ASK_SECONDS, 2))
            again = simulate(game, seed=3, width=270, height=480)  # deterministic from the seed
            self.assertEqual({k: v for k, v in tl.meta.items() if not k.startswith("_")},
                             {k: v for k, v in again.meta.items() if not k.startswith("_")})
            self.assertEqual([(e.t, e.kind, e.pitch) for e in tl.events], [(e.t, e.kind, e.pitch) for e in again.events])

    def test_the_game_gets_the_screen_then_makes_room_for_the_question(self):
        # while playing, the stage goes down to PLAY_BOTTOM (the details as big as possible on a
        # phone); at the question it shrinks, top-centred, into GAME_TOP..GAME_BOTTOM, clear of the
        # presenter and the end text
        self.assertGreater(at.PLAY_BOTTOM * H, 1500)
        self.assertGreater(at.TIMER_Y, at.PLAY_BOTTOM)
        self.assertLess(at.TIMER_Y * H, 1590)                     # above TikTok's caption
        bottom = at.GAME_TOP + (at.PLAY_BOTTOM - at.GAME_TOP) * at.stage_scale(30.0, 10.0)
        self.assertAlmostEqual(bottom, at.GAME_BOTTOM, places=6)
        self.assertLess(at.GAME_BOTTOM * H, (at.HERO_FEET * H) - at.HERO_H * W + 5)
        self.assertEqual(at.stage_scale(9.99, 10.0), 1.0)
        (_, ay, pw, ph), (_, by, _, _) = sc.panels(W, H)
        self.assertGreater(by + ph, 0.98 * at.PLAY_BOTTOM * H)
        self.assertGreater(pw, 0.85 * W)
        for variant in ag.VARIANTS:
            *_, cw, ch, piece = ag.grid_geometry(variant, W, H)
            self.assertGreaterEqual(min(cw, ch), 150)
            x0 = ag.grid_geometry(variant, W, H)[2]
            self.assertLessEqual(x0 + ag.grid_geometry(variant, W, H)[0] * cw, 955)   # clear of the buttons
        self.assertGreaterEqual(ag.POT_W * W, 250)
        x, y, s, _ = ag.pot_states(0.0, [], W, H, 1.0)[2]
        self.assertLessEqual(x + 0.6 * ag.POT_W * W, 1000)

    def test_titles_and_end_text(self):
        for game in ATTENTION:
            self.assertNotRegex(at.hook(game, "pt"), r"\d")
        self.assertTrue(at.end_text("pt", 4).startswith("Comenta aí!\n"))
        self.assertNotEqual(at.end_text("pt", 4), at.end_text("pt", 5))   # a new invitation every day
        self.assertNotRegex(at.end_text("pt", 4), r"\d")
        self.assertEqual(len({at.invite("pt", d) for d in range(1, 30)}), len(at.INVITE["pt"]))


class DiferencasTest(TestCase):
    MIN_PIXELS = 1100       # changed pixels per difference at 1080 wide (about a 33 x 33 px patch)

    def test_4_to_8_fair_differences_and_nothing_else(self):
        # Dec 4 2026: harder (was 3-7 and bolder changes), still fair: every one a visible patch,
        # also once the day ramp has made them as subtle as they get (day 40)
        self.assertEqual(sc.DIF_RANGE, (4, 8))
        for seed, day in [(s, 1) for s in range(10)] + [(s, 40) for s in range(4)]:
            room, a, b, diffs = sc.build_diferencas(np.random.default_rng([seed, 1]), W, H, day)
            want = sc.diff_count(np.random.default_rng([int(np.random.default_rng([seed, 1]).integers(2**31)), 70]), day)
            self.assertTrue(sc.DIF_RANGE[0] <= len(diffs) <= sc.DIF_RANGE[1], seed)
            self.assertGreaterEqual(len(diffs), want - 1, seed)
            self.assertLessEqual(max([sum(d["op"] == o for d in diffs) for o in sc.OPS]), sc.MAX_SAME)
            pa, pb = sc.pixels(sc.render_room(room, a)), sc.pixels(sc.render_room(room, b))
            diff = changed(pa, pb)
            covered = np.zeros(diff.shape, bool)
            boxes = []
            for d in diffs:
                patch = np.zeros(diff.shape, bool)
                for box in (d["a"], d["b"]):
                    if box is None:
                        continue
                    x0, y0, x1, y1 = (int(max(0, math.floor(box[0] - 14))), int(max(0, math.floor(box[1] - 14))),
                                      int(math.ceil(box[2] + 14)), int(math.ceil(box[3] + 22)))
                    patch[y0:y1, x0:x1] = True
                    boxes.append((x0, y0, x1, y1))
                self.assertGreater(int((diff & patch).sum()), self.MIN_PIXELS, (seed, d["op"]))
                covered |= patch
            self.assertEqual(int((diff & ~covered).sum()), 0, f"seed {seed}: something else differs")
            for d in diffs:                                        # each one is visible at phone size
                for box in (d["a"], d["b"]):
                    if box is not None:
                        self.assertGreater(min(box[2] - box[0], box[3] - box[1]), 50)

    def test_differences_are_apart_and_inside_the_reachable_part(self):
        for seed in range(10):
            room, a, b, diffs = sc.build_diferencas(np.random.default_rng([seed, 1]), W, H)
            centres = [((bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2) for d in diffs for bx in [d["a"] or d["b"]]]
            for i in range(len(centres)):
                for j in range(i + 1, len(centres)):
                    self.assertGreater(math.dist(centres[i], centres[j]), 0.15 * room.pw, seed)
            for it in b:                                           # clear of TikTok's buttons on the right
                self.assertLessEqual(it.box()[2], room.pw * sc.REACH + 1)

    def test_the_pictures_are_never_marked(self):
        tl = simulate("diferencas", seed=5)
        during, end = stage_pixels(tl, 6.0), stage_pixels(tl, tl.duration - 0.1)
        self.assertEqual(int(changed(during, end, 8).sum()), 0)


class MudouTest(TestCase):
    def test_exactly_one_clear_change(self):
        # Dec 4 2026: a fuller room and a smaller change, still a clearly visible one (also on day 40)
        for seed, day in [(s, 1) for s in range(10)] + [(s, 40) for s in range(4)]:
            room, a, b, diffs = sc.build_mudou(np.random.default_rng([seed, 1]), W, H, day)
            self.assertEqual(len(diffs), 1, seed)
            self.assertNotEqual(diffs[0]["op"], "gira")
            diff = changed(sc.pixels(sc.render_room(room, a)), sc.pixels(sc.render_room(room, b)))
            self.assertGreater(int(diff.sum()), 2500, (seed, diffs[0]["op"]))
            boxes = [bx for bx in (diffs[0]["a"], diffs[0]["b"]) if bx is not None]
            ys, xs = np.nonzero(diff)
            for x, y in zip(xs[::50], ys[::50]):                   # nothing changes anywhere else
                self.assertTrue(any(bx[0] - 14 <= x <= bx[2] + 14 and bx[1] - 14 <= y <= bx[3] + 22 for bx in boxes))

    def test_shown_twice_with_blinks_and_never_marked(self):
        tl = simulate("mudou", seed=2)
        marks = tl.meta["blinks"]
        self.assertEqual(len(marks), 3)                            # ANTES, DEPOIS, ANTES, DEPOIS
        self.assertFalse(sc.showing_after(at.T_TITLE, marks))
        self.assertTrue(sc.showing_after(marks[0] + 0.2, marks))
        self.assertFalse(sc.showing_after(marks[1] + 0.2, marks))
        self.assertTrue(sc.showing_after(tl.duration - 0.1, marks))
        px, py, pw, ph = sc.mudou_panel(W, H)
        after, end = stage_pixels(tl, marks[2] + 1.0), stage_pixels(tl, tl.duration - 0.1)
        self.assertEqual(int(changed(after, end, 8).sum()), 0)
        mid = hud_pixels(tl, marks[0])                             # mid-blink: the picture is fully hidden
        inner = (slice(int(py + 40), int(py + ph - 40)), slice(int(px + 40), int(px + pw - 40)))
        self.assertLess(np.ptp(mid[inner][..., :3].astype(int)), 12)


class PanelasTest(TestCase):
    def test_answer_follows_the_pot_and_every_pot_can_win(self):
        answers = set()
        for seed in range(30):
            start, moves, answer = ag.build_panelas(np.random.default_rng([seed, 1]), ag.natural_duration_panelas())
            answers.add(answer)
            final = ag.pot_states(100.0, moves, W, H, 1.0)          # where each pot really ends
            order = sorted(range(3), key=lambda p: final[p][0])
            self.assertEqual(order.index(start) + 1, answer, seed)
            self.assertGreaterEqual(len(moves), 18)                  # Dec 4 2026: ~21 moves (was >= 10, ~16)
        self.assertEqual(answers, {1, 2, 3})

    def test_fast_but_followable(self):
        # also at the ramp's cap (day 40: as fast as it ever gets)
        for seed, day in [(s, 1) for s in range(15)] + [(s, 40) for s in range(6)]:
            start, moves, _ = ag.build_panelas(np.random.default_rng([seed, 1]), ag.natural_duration_panelas(), day)
            for m in moves:
                self.assertGreaterEqual(m["t1"] - m["t0"], ag.MIN_MOVE - 1e-9)
                if m["type"] in ("swap", "far", "rotate"):       # mid-swap: one clearly in front of the other
                    st = ag.pot_states((m["t0"] + m["t1"]) / 2, moves, W, H, 1.0)
                    ys = sorted(st[p][1] for p in m["pots"])
                    self.assertGreater(ys[-1] - ys[0], 1.6 * ag.DEPTH * W * 0.9)
            prev = ag.pot_states(0, moves, W, H, 1.0)
            for f in range(1, int(30 * 30)):                       # no jumps from one frame to the next
                cur = ag.pot_states(f / 30, moves, W, H, 1.0)
                for p in range(3):
                    self.assertLess(math.dist(prev[p][:2], cur[p][:2]), 0.075 * W)
                prev = cur

    def test_the_okra_never_comes_out_again(self):
        for t in np.arange(ag.T_SINK, 40, 0.05):
            self.assertIsNone(ag.okra_state(float(t), 1, W, H, 1.0))
        tl = simulate("panelas", seed=4)
        self.assertGreater(tl.meta["ask_at"], tl.meta["hidden_at"] + 10)
        for t in np.arange(ag.T_LIDS_DOWN + 0.25, tl.duration, 0.1):
            self.assertEqual(ag.lid_height(float(t), 1.0), 0.0)


class IntrusoTest(TestCase):
    def test_one_cell_is_different_and_only_one(self):
        # Dec 4 2026: subtler (smaller turn, closer shade, a 12% smaller piece), still visible at
        # phone size, also once the day ramp is at its cap (day 40)
        variants = set()
        for seed, day in [(s, 1) for s in range(10)] + [(s, 40) for s in range(24, 34)]:
            variant, pose, col, row, change = ag.build_intruso(np.random.default_rng([seed, 1]), day)
            variants.add(variant)
            grid = sc.pixels(ag.render_grid(variant, pose, col, row, change, W, H))
            cols, rows, *_ = ag.grid_geometry(variant, W, H)

            _, _, _, _, cw, ch, _ = ag.grid_geometry(variant, W, H)

            def cell(i, j):                                    # same-size crops of each cell
                x0, y0, _, _ = ag.cell_box(variant, i, j, W, H)
                return grid[y0 + 3:y0 + int(ch) - 5, x0 + 3:x0 + int(cw) - 5]

            ref = cell((col + 1) % cols, (row + 1) % rows)
            odd = int(changed(cell(col, row), ref, 48).sum())
            self.assertGreater(odd, 500, (seed, variant))           # visible at phone size
            for j in range(rows):
                for i in range(cols):
                    if (i, j) != (col, row):
                        self.assertLess(int(changed(cell(i, j), ref, 48).sum()), odd // 6, (seed, i, j))
        self.assertEqual(variants, set(ag.VARIANTS))

    def test_labels_answer_and_never_marked(self):
        tl = simulate("intruso", seed=6)
        self.assertRegex(tl.meta["answer"], r"^[A-E][1-7]$")
        during, end = stage_pixels(tl, 6.0), stage_pixels(tl, tl.duration - 0.1)
        self.assertEqual(int(changed(during, end, 8).sum()), 0)

    def test_the_question_never_covers_the_shrunk_grid(self):
        tl = simulate("intruso", seed=6)
        end = hud_pixels(tl, tl.duration - 0.1)
        talk_top = int(at.HERO_FEET * H - at.HERO_H * W) - 2
        stage_only = sc.pixels(cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H))
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        ctx = cairo.Context(surf)
        s = at.stage_scale(tl.duration - 0.1, tl.meta["ask_at"])
        ctx.translate(W / 2, at.GAME_TOP * H)
        ctx.scale(s, s)
        ctx.translate(-W / 2, -at.GAME_TOP * H)
        tl.meta["_stage"](ctx, tl.duration - 0.1, "pt", 1.0)
        stage_only = sc.pixels(surf)
        self.assertFalse(stage_only[talk_top:, :, 3].any())     # the shrunk grid ends above the talk zone
        self.assertEqual(int(changed(end[:talk_top], stage_only[:talk_top], 8).sum()), 0)


class DesfileTest(TestCase):
    def test_fair_parade(self):
        # Dec 4 2026: faster and denser (~18 walkers, 6-12 that count; was ~15 and 3-11), still
        # fair, also at the ramp's cap (day 40)
        targets = set()
        for seed, day in [(s, 1) for s in range(15)] + [(s, 40) for s in range(6)]:
            d = ag.natural_duration_desfile()
            target, walkers = ag.build_desfile(np.random.default_rng([seed, 1]), d, W, day)
            targets.add(target)
            ask_t, _ = at.windows(d)
            n = sum(wk["target"] for wk in walkers)
            self.assertTrue(5 <= n <= 13, (seed, n))
            self.assertGreaterEqual(len(walkers) - n, 5)
            for wk in walkers:
                self.assertLessEqual(wk["t1"], ask_t)              # everybody is across before the question
                if target == "bone":
                    self.assertEqual(wk["who"] == "hero", wk["target"])
                else:
                    item = "crown" if target == "coroa" else "heart"
                    self.assertEqual(wk["item"] == item, wk["target"])
                    if wk["who"] == "hero":
                        self.assertIsNone(wk["item"])
            for t in np.arange(0, d, 0.05):
                on = [wk for wk in walkers if wk["t0"] <= t <= wk["t1"]]
                self.assertLessEqual(len(on), ag.MAX_ON)
                for lane in range(3):                              # in a lane nobody covers anybody
                    xs = sorted(ag.walker_pos(wk, float(t), W, H)[0] for wk in on if wk["lane"] == lane)
                    for a, b in zip(xs, xs[1:]):
                        self.assertGreater(b - a, 300)
        self.assertGreaterEqual(len(targets), 2)

    def test_nothing_is_counted_on_screen(self):
        tl = simulate("desfile", seed=2)
        empty = stage_pixels(tl, tl.meta["ask_at"] + 0.1)
        self.assertEqual(int(changed(empty, stage_pixels(tl, tl.duration - 0.1), 8).sum()), 0)

    def test_nothing_on_the_paths_during_the_question(self):
        tl = simulate("desfile", seed=2)
        for t in (tl.meta["ask_at"] + 0.1, tl.duration - 0.1):
            self.assertFalse(any(ag.walker_pos(wk, t, W, H) for wk in
                                 ag.build_desfile(np.random.default_rng([2, 1]), tl.duration, W)[1]))


# ------------------------------------------------------------------ captions and notices
class CaptionTest(TestCase):
    def test_ask_invitation_hashtags_and_never_the_answer(self):
        from app.captions import attention_caption
        for game in ATTENTION:
            tl = simulate(game, seed=1, width=270, height=480)
            cap = attention_caption(game, 7, "pt", tl.meta)
            self.assertRegex(cap, "Comenta|Manda")      # the comment ask (Dec 4 2026: looser wording)
            self.assertIn(at.invite("pt", 7), cap)
            self.assertLessEqual(cap.count("#"), 5)
            self.assertNotRegex(cap, r"#\d")
            self.assertIn("#testedeatencao", cap)
            self.assertNotIn("resposta", cap)
            if "answer" in tl.meta and game != "panelas":           # "Comenta 1, 2 ou 3" is the ask
                self.assertNotIn(str(tl.meta["answer"]), cap)
        self.assertNotEqual(attention_caption("panelas", 7), attention_caption("panelas", 8))


class WorkerTest(TempDB):
    @mock.patch("app.worker.thumbnail")
    @mock.patch("app.worker.generate_video")
    def test_render_one_uses_the_day_portuguese_and_approves(self, gen, _thumb):
        from app import worker
        cfg = make_cfg(auto_approve=False)
        vid = db.insert(status="planned", style="zen", mechanic="intruso", seed=9, duration=22.6,
                        scheduled_at=db.iso(local(2030, 1, 5, 12, 30)))
        gen.return_value = {"video": str(Path(tempfile.gettempdir()) / "zen_intruso_9.mp4"), "hook": "Ache o diferente",
                            "lang": "pt", "answer": "C4", "cover_ms": 250}
        with mock.patch.object(worker, "load", return_value=cfg):
            worker.render_one(db.query("SELECT * FROM videos WHERE id = ?", (vid,))[0])
        kw = gen.call_args.kwargs
        self.assertEqual((kw["day"], kw["langs"], kw["sfx"]), (5, ["pt"], False))
        row = db.query("SELECT * FROM videos WHERE id = ?", (vid,))[0]
        self.assertEqual(row["status"], "approved")                 # approved as a series, like the counting one
        self.assertIn(at.invite("pt", 5), row["caption"])
        self.assertNotIn("C4", row["caption"])

    @mock.patch("app.notify.send")
    @mock.patch("app.notify.send_video")
    def test_notice_names_the_game_and_adds_instagram(self, send_video, _send_text):
        from app import worker
        send_video.return_value = {"video": {"file_size": 1}}
        row = {"id": 9, "video_path": "test_attention.py", "duration": 24, "caption": "legenda", "meta_json": "{}",
               "scheduled_at": "2030-01-02T15:30:00+00:00", "style": "zen", "mechanic": "panelas", "episode": None}
        cfg = make_cfg(post_mode="telegram")
        with mock.patch.object(worker, "VIDEOS", Path(__file__).parent), mock.patch.object(worker, "load", return_value=cfg):
            worker.send(cfg, row)
        notice = send_video.call_args.args[2]
        self.assertIn("Jogo de atenção: Onde está o quiabo?", notice)
        self.assertIn("Instagram Reels", notice)
