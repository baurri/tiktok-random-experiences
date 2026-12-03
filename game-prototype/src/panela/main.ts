import { Application, Container } from 'pixi.js';
import { Audio } from './audio.ts';
import { ClipMaker, type Recording } from './clip.ts';
import { Kids } from './kids.ts';
import { baseUrl, cardImage, challengeUrl, download, shareNative, shareText, shortDate, stopAt, subtitle, whatsappUrl, type ShareCtx } from './share.ts';
import { Bot } from './sim/bot.ts';
import { dailySeed, dayNumber, type DailyEntry, type DailyTable } from './sim/daily.ts';
import { Pot, type PotEvent } from './sim/pot.ts';
import { CLOCK, H, MODES, NAMES, TOP, W, type ModeId } from './sim/rules.ts';
import { Seq } from './sim/seq.ts';
import { store, type Result } from './store.ts';
import { THEME, pickTheme, pieceSrc, surprise } from './themes.ts';
import { $, esc, fmt, missing, modal, pts } from './ui.ts';
import { ART, cssFrame, loadArt } from './view/assets.ts';
import { Coach } from './view/coach.ts';
import { PotView, type HudInfo, type ViewCue } from './view/potView.ts';
import { Galera } from './party/flow.ts';
import { Match, type PartySetup } from './party/match.ts';

/**
 * Panela do Quiabo — prototype 2. Screens: menu (the robot plays behind it) → Panela do Dia or
 * Panela livre → result with share card, challenge link and 15 s clip; or the Panela da Galera (2 to 6
 * people, one phone, one shared pot, UNO-like cards: party/), whose screens live in party/flow.ts.
 * Every mode wears the day's theme (themes.ts): scene, special pieces 6–8, a subtle accent, revealed on the menu.
 * URL: ?d=12&p=812&t=7 (challenge on a daily; no names in solo play), ?s=<seed>&p=… (challenge on a free panela),
 * ?bot=1 (autoplay; &mode=daily, &mode=duo or &mode=galera&players=4), ?speed=3, ?tutorial=1 (show
 * the tutorial again), ?theme=<id> (force a theme; nothing about it is saved).
 *
 * Every held piece has an hourglass (CLOCK in rules.ts, counted by the Pot in fixed steps, so it
 * pauses with the game and replays exactly). The first game ever starts with a tutorial (view/coach.ts):
 * a hand shows the gesture on the real piece; the hourglass turns on when it ends. It never spends the
 * counted Panela do Dia: if that is the first game, a short uncounted "Treino" comes first.
 */

const Q = new URLSearchParams(location.search);
const BOT = Q.has('bot');
/** ?baba=1: the baba do quiabo experiment in the Panela livre (as the switch in "Como jogar") */
const BABA_Q = Q.get('baba') === '1';
const SPEED = Math.max(0.25, Math.min(8, Number(Q.get('speed')) || 1));
const DT = 1 / 60;
const MERGE_SEMIS = [0, 2, 4, 7, 9, 12, 14, 16, 19];
/**
 * Aiming: touching the screen never moves the piece. While the finger (or the mouse button) is down,
 * the piece follows the finger's horizontal movement, 1:1 on screen, from wherever it was; letting go
 * drops it. A tap (shorter than TAP_MS and never farther than TAP_SLOP screen px from where it began)
 * drops the piece where it already was. Letting go during the cooldown keeps the drop for the moment
 * the cooldown ends (0.45 s at most); touching again before that cancels it (you are aiming again).
 */
const DRAG_GAIN = 1;
const TAP_SLOP = 10;
const TAP_MS = 250;
/** the tutorial's practice panela (uncounted, the same pieces every time: an easy start) */
const TUT_SEED = 20261201;

interface Drag {
  id: number;
  /** last horizontal position seen (screen px) */
  lastX: number;
  /** where it began (screen px), when, and where the piece was */
  x0: number;
  t0: number;
  from: number;
  /** moved farther than TAP_SLOP at some point: not a tap */
  far: boolean;
}

interface Run {
  kind: Result['kind'];
  mode: ModeId;
  seed: number;
  day: number | null;
  /** the one attempt that counts for this panela: today's Panela do Dia, or the first try at a challenge
   *  (kept under tryKey: the day's, or the seed's) */
  counted: boolean;
  /** a challenge: the score to beat (solo challenges carry no names) */
  target: { score: number; tier: number } | null;
  names?: [string, string];
  robot: DailyEntry['robot'] | null;
  /** an uncounted practice ("Treino") made for the tutorial: no record is saved */
  practice?: boolean;
  /** the game the player chose, offered when the tutorial practice is over */
  then?: Run;
  /** a Panela da Galera match (party/match.ts); its own rules, screens and end */
  party?: PartySetup;
}

interface Challenge { day: number | null; seed: number | null; score: number; tier: number }
interface SavedDay extends Result { rec?: Recording }
type Screen = 'loading' | 'menu' | 'play' | 'pause' | 'result';

/** the hourglass of the help screen (the same drawing as in the game, in SVG) */
const HOURGLASS_SVG = `<svg viewBox="-24 -32 48 64" width="52" height="60" aria-hidden="true" style="flex:none">
  <path d="M-15 -22 L15 -22 Q15 -8 2.6 0 Q15 8 15 22 L-15 22 Q-15 8 -2.6 0 Q-15 -8 -15 -22 Z" fill="#eaf6ff" fill-opacity=".55"/>
  <path d="M-9 -9 L9 -9 Q6 -4 2.6 0 L-2.6 0 Q-6 -4 -9 -9 Z" fill="#8fd4ff"/>
  <path d="M-14 22 Q-12 14 0 9 Q12 14 14 22 Z" fill="#8fd4ff"/>
  <path d="M0 0 L0 12" stroke="#8fd4ff" stroke-width="2.4"/>
  <path d="M-15 -22 L15 -22 Q15 -8 2.6 0 Q15 8 15 22 L-15 22 Q-15 8 -2.6 0 Q-15 -8 -15 -22 Z" fill="none" stroke="#1b0d26" stroke-width="3.2" stroke-linejoin="round"/>
  <rect x="-20" y="-23" width="5" height="46" rx="2.5" fill="#b5713a" stroke="#1b0d26" stroke-width="3"/>
  <rect x="15" y="-23" width="5" height="46" rx="2.5" fill="#b5713a" stroke="#1b0d26" stroke-width="3"/>
  <rect x="-22" y="-30" width="44" height="8" rx="4" fill="#b5713a" stroke="#1b0d26" stroke-width="3.2"/>
  <rect x="-22" y="22" width="44" height="8" rx="4" fill="#b5713a" stroke="#1b0d26" stroke-width="3.2"/>
</svg>`;
/** the pressure lid of the help screen: the lid and its valve, an arrow down */
const LID_SVG = `<svg viewBox="-26 -28 52 56" width="52" height="56" aria-hidden="true" style="flex:none">
  <path d="M-23 4 Q-23 -15 0 -15 Q23 -15 23 4 Z" fill="#b9c0cf" stroke="#1b0d26" stroke-width="3.2" stroke-linejoin="round"/>
  <rect x="-5" y="-24" width="10" height="9" rx="3" fill="#4a4458" stroke="#1b0d26" stroke-width="3"/>
  <path d="M0 9 L0 24 M-7 17 L0 24 L7 17" stroke="#ffd23f" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
</svg>`;
/** the icons of the sound switches (music, sound effects) */
const MUSIC_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 18V5l12-2v13" stroke="currentColor" stroke-width="2.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/><circle cx="6" cy="18" r="3.2" fill="currentColor"/><circle cx="18" cy="16" r="3.2" fill="currentColor"/></svg>';
const SFX_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M11 5 6 9H2v6h4l5 4z" fill="currentColor" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.8 5.2a9.6 9.6 0 0 1 0 13.6" stroke="currentColor" stroke-width="2.6" fill="none" stroke-linecap="round"/></svg>';
const MAXIXE_IMG = 'merge/piece_09.png';

const randomSeed = () => Math.floor(Math.random() * 4294967295) >>> 0;
/** the UI box is fitted with CSS zoom (laid out at its real size); browsers without it get a scale transform */
const CSS_ZOOM = typeof CSS !== 'undefined' && typeof CSS.supports === 'function' && CSS.supports('zoom', '1');
const typing = () => {
  const a = document.activeElement;
  return !!a && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA');
};

class Game {
  app = new Application();
  root = new Container();
  audio = new Audio({ music: store.get('music', true), sfx: store.get('sfx', true) });
  kids = new Kids();
  clips = new ClipMaker();
  view: PotView | null = null;
  pot: Pot | null = null;
  run: Run | null = null;
  bot: Bot | null = null;
  demo = false;
  screen: Screen = 'loading';
  acc = 0;
  scale = 1;
  offX = 0;
  offY = 0;
  vh = H;
  /** screen size of the last full layout (the on-screen keyboard does not count) */
  lastW = 0;
  lastH = 0;
  /** the finger (or mouse button) aiming the piece, while it is down */
  drag: Drag | null = null;
  /** a drop waiting for the cooldown to end */
  pending = false;
  keys = new Set<string>();
  table: DailyTable = {};
  today = dayNumber();
  endT = 0;
  result: Result | null = null;
  recording: Recording | null = null;
  liveT = 0;
  tut = Q.has('tutorial') ? 0 : store.get('tut', 0);
  tutFlags: Record<string, boolean> = Q.has('tutorial') ? {} : store.get('tutFlags', {});
  hintId = '';
  hintT = 0;
  /** the first-run tutorial, while it runs */
  coach: Coach | null = null;
  /** the Panela da Galera's screens and flow (party/flow.ts); its match while one is on */
  galera = new Galera(this);

  async start(): Promise<void> {
    store.readOnly = BOT;
    // fit the UI box (the loading card) at once, and on every resize from here on
    this.resize();
    window.addEventListener('resize', () => this.resize());
    await this.app.init({ resizeTo: window, background: '#120819', antialias: true, resolution: Math.min(window.devicePixelRatio || 1, 2), autoDensity: true });
    $('stage').appendChild(this.app.canvas);
    this.app.stage.addChild(this.root);
    const font = new FontFace('Lilita One', 'url(fonts/LilitaOne-Regular.ttf)');
    document.fonts.add(await font.load());
    // only the day's theme is downloaded (or the one forced with ?theme=)
    await loadArt(pickTheme(this.today, Q), (f) => { $('loadBar').style.width = `${Math.round(f * 100)}%`; });
    document.documentElement.style.setProperty('--accent', THEME.accent);
    try { this.table = (await (await fetch('panela/daily.json')).json()).days ?? {}; } catch { this.table = {}; }
    this.bindInput();
    this.resize();
    this.app.ticker.add((t) => this.tick(t.deltaMS / 1000));
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) { if (this.screen === 'play') this.pause(); this.kids.flush(); }
    });
    this.closeAbandoned();
    if (BOT) {
      // ?bot=1&mode=daily|duo|galera: watch the robot play that mode (nothing is saved)
      const m = Q.get('mode');
      if (m === 'galera') {
        const n = Math.max(2, Math.min(6, Math.floor(Number(Q.get('players')) || 4)));
        this.playGalera({ names: Array.from({ length: n }, (_, i) => `Robô ${i + 1}`), colors: [...Array(n).keys()], cards: true, stack: true, seed: randomSeed() });
        return;
      }
      this.begin(m === 'daily' ? this.dailyRun(this.today, 'practice') : m === 'duo'
        ? { kind: 'duo', mode: 'duo', seed: randomSeed(), day: null, counted: false, target: null, names: ['Robô 1', 'Robô 2'], robot: null }
        : this.freeRun());
      return;
    }
    const ch = this.readChallenge();
    if (ch) this.challengeScreen(ch); else this.menu();
  }

  // ------------------------------------------------------------------ layout and input

  /**
   * The game and the HTML screens share one 720-wide design box, as wide as the screen (or as tall,
   * on a wide screen) and at least 1280 tall. The UI box uses CSS zoom, so it is laid out at its
   * real size (the inline script in index.html does the same before the first paint).
   */
  resize(): void {
    const w = window.innerWidth;
    const h = window.innerHeight;
    if (!w || !h) return;
    // the on-screen keyboard (typing a name) only makes the screen shorter: keep the size and let the
    // screen scroll, instead of shrinking everything to fit above the keyboard
    const kb = this.lastW > 0 && w === this.lastW && h < this.lastH && typing();
    if (!kb) { this.lastW = w; this.lastH = h; }
    const s = kb ? this.scale : Math.min(w / W, h / H);
    this.scale = s;
    this.vh = Math.max(H, h / s);
    this.offX = (w - W * s) / 2;
    this.offY = Math.max(0, (h - this.vh * s) / 2);
    this.root.scale.set(s);
    this.root.position.set(this.offX, this.offY);
    const ui = $('ui');
    ui.style.height = `${kb ? h / s : this.vh}px`;
    ui.style.setProperty('--oy', `${(this.vh - H) / 2}px`);
    if (CSS_ZOOM) {
      // zoom also scales the box's own left/top, so they are given in design pixels
      ui.style.zoom = String(s);
      ui.style.transform = '';
      ui.style.left = `${this.offX / s}px`;
      ui.style.top = `${this.offY / s}px`;
    } else ui.style.transform = `translate(${this.offX}px, ${this.offY}px) scale(${s})`;
    this.view?.setSize(this.vh);
    this.coach?.setSize(this.vh);
  }

  toDesign(cx: number, cy: number): [number, number] {
    // the view is centered vertically inside vh: undo that offset too
    return [(cx - this.offX) / this.scale, (cy - this.offY) / this.scale - (this.vh - H) / 2];
  }

  human(): boolean {
    // in the Panela da Galera only during a turn's aiming (not on a hand-off card, an effect or a picker)
    return this.screen === 'play' && !!this.pot && !this.bot && !this.demo && (!this.galera.match || this.galera.canAim());
  }

  /** stop aiming (the finger left, the game paused or a new panela began) */
  endDrag(): void {
    this.drag = null;
    if (this.view) this.view.aiming = false;
  }

  bindInput(): void {
    const stage = $('stage');
    // touching anywhere grabs the piece where it is; a second finger is ignored
    stage.addEventListener('pointerdown', (e) => {
      this.audio.unlock();
      if (!this.human() || this.drag || (e.pointerType === 'mouse' && e.button !== 0)) return;
      this.drag = { id: e.pointerId, lastX: e.clientX, x0: e.clientX, t0: performance.now(), from: this.pot!.dropX, far: false };
      this.pending = false;
      this.view!.aiming = true;
      this.coach?.poke();
    });
    // the piece moves by the finger's horizontal movement (the Pot keeps it inside the pot)
    window.addEventListener('pointermove', (e) => {
      const d = this.drag;
      if (!d || e.pointerId !== d.id) return;
      if (!this.human()) { this.endDrag(); return; }
      const dx = ((e.clientX - d.lastX) / this.scale) * DRAG_GAIN;
      d.lastX = e.clientX;
      if (Math.abs(e.clientX - d.x0) > TAP_SLOP) d.far = true;
      if (dx) this.pot!.aim(this.pot!.dropX + dx);
    });
    // letting go drops it; a tap drops it where it was
    window.addEventListener('pointerup', (e) => {
      const d = this.drag;
      if (!d || e.pointerId !== d.id) return;
      this.endDrag();
      if (!this.human()) return;
      if (!d.far && performance.now() - d.t0 < TAP_MS) this.pot!.aim(d.from);
      this.pending = true;
      this.tryDrop();
    });
    window.addEventListener('pointercancel', (e) => { if (this.drag?.id === e.pointerId) this.endDrag(); });
    $('pauseBtn').addEventListener('click', () => { this.audio.unlock(); this.pause(); });
    window.addEventListener('keydown', (e) => {
      const k = e.key.toLowerCase();
      this.keys.add(k);
      if (k === ' ' || k === 'enter') {
        if (this.human()) { e.preventDefault(); this.audio.unlock(); this.pending = true; this.tryDrop(); }
      }
      if (this.human() && ['arrowleft', 'arrowright', 'a', 'd', ' ', 'enter'].includes(k)) this.coach?.poke();
      if (k === 'escape' || k === 'p') { if (this.screen === 'play') this.pause(); else if (this.screen === 'pause') this.resume(); }
    });
    window.addEventListener('keyup', (e) => this.keys.delete(e.key.toLowerCase()));
    $('skipBtn').addEventListener('click', () => { this.audio.unlock(); this.audio.play('card'); this.coach?.skip(); });
  }

  tryDrop(): void {
    const p = this.pot;
    if (!this.pending || !p || !p.canDrop()) return;
    if (p.drop()) this.pending = false;
  }

  // ------------------------------------------------------------------ runs

  freeRun(seed = randomSeed()): Run {
    return { kind: 'free', mode: 'free', seed, day: null, counted: false, target: null, robot: null };
  }

  /** the tutorial's practice panela; then: the game to offer when it is over */
  tutorialRun(then?: Run): Run {
    return { ...this.freeRun(TUT_SEED), practice: true, then };
  }

  dailyRun(day: number, kind: Result['kind']): Run {
    const e = this.table[String(day)];
    return { kind, mode: 'daily', seed: e?.seed ?? dailySeed(day), day, counted: kind === 'daily' && day === this.today, target: null, robot: e?.robot ?? null };
  }

  savedToday(): SavedDay | null {
    return store.get<SavedDay | null>(`day.${this.today}`, null);
  }

  /** where the attempt that counts for a panela is kept: a day's (Panela do Dia, played on its day or
   *  from a challenge later) or a free panela's seed (a challenge) */
  tryKey(day: number | null, seed: number): string {
    return day !== null ? `day.${day}` : `try.${seed}`;
  }

  /** the attempt that counts this player already made at a challenge's panela, if any */
  attemptAt(ch: Challenge): Result | null {
    return store.get<Result | null>(this.tryKey(ch.day, ch.seed ?? 0), null);
  }

  labelFor(run: Run): string {
    if (run.practice) return 'TREINO';
    if (run.kind === 'daily') return `PANELA DO DIA #${run.day}`;
    if (run.kind === 'practice') return run.day !== null ? `TREINO · DIA #${run.day}` : 'TREINO';
    if (run.kind === 'challenge') return 'DESAFIO';
    return this.babaFor(run) ? 'PANELA LIVRE · BABA' : 'PANELA LIVRE';
  }

  /** the "Laboratório: Baba do quiabo" switch (or ?baba=1) is on */
  babaOn(): boolean {
    return BABA_Q || store.get('baba', false);
  }

  /** the baba experiment plays only in a Panela livre the player starts (never in the Panela do Dia,
   *  a challenge or the tutorial's practice) */
  babaFor(run: Run): boolean {
    return run.kind === 'free' && run.mode === 'free' && !run.practice && this.babaOn();
  }

  /** start a panela; demo = the robot playing behind the menu (silent, never saved) */
  begin(run: Run, demo = false): void {
    if (!demo && this.kids.overLimit()) { this.limitScreen(); return; }
    this.endCoach(false);
    this.galera.detach();
    // a Panela da Galera match: its own pot (shared, the hourglass per turn: the two-player CLOCK)
    const party = !demo && run.party ? new Match(run.party, CLOCK[this.kids.on ? 'kids' : 'duo']) : null;
    // the first game ever starts with the tutorial, which never spends the counted Panela do Dia
    const coach = !demo && !BOT && this.tut === 0 && !party;
    if (coach && run.counted) run = this.tutorialRun(run);
    this.run = run;
    this.demo = demo;
    this.pot = party ? party.pot : new Pot(new Seq(run.seed, MODES[run.mode]), run.mode === 'duo');
    // the hourglass of each piece (not behind the menu; during the tutorial it waits for its turn)
    if (!demo && !party) this.pot.setClock(CLOCK[this.kids.on ? 'kids' : run.mode], coach ? Infinity : 0);
    // the baba do quiabo experiment (Panela livre only), then the kid mode's gentler pressure lid
    if (!demo && this.babaFor(run)) this.pot.setBaba(true);
    if (!demo && this.kids.on) this.pot.setLid(Pot.kidsLid(this.pot.lid));
    this.root.removeChildren();
    this.view?.root.destroy({ children: true });
    const info: HudInfo = {
      label: party ? 'PANELA DA GALERA' : this.labelFor(run), names: run.names, target: run.target ? { score: run.target.score } : null,
      calm: demo, kids: this.kids.on, cue: (c) => this.viewCue(c), secret: demo ? undefined : (t) => this.secret(t),
    };
    this.view = new PotView(this.app.renderer, info);
    this.view.setSize(this.vh);
    // the Galera draws its own HUD (whose turn, burns, cards) in HTML
    this.view.showHud(!demo && !party);
    this.root.addChild(this.view.root);
    this.bot = demo ? new Bot('good', randomSeed() % 100000) : BOT && !party ? new Bot('good', run.seed % 100000) : null;
    this.acc = 0;
    this.endT = 0;
    this.pending = false;
    this.drag = null;
    this.liveT = 0;
    if (coach) {
      // the HUD's label already says TREINO: the captions only show the gesture
      this.coach = new Coach();
      this.coach.setSize(this.vh);
      this.view.root.addChild(this.coach.layer);
      $('skipBtn').classList.remove('hidden');
      $('ui').classList.add('coaching');
    }
    if (demo) return;
    this.screen = 'play';
    this.hideScreen();
    $('hudTop').classList.remove('hidden');
    this.audio.unlock();
    this.audio.setIntensity(0);
    this.audio.playMusic();
    this.audio.muffle(false);
    if (party) this.galera.attach(party, this.view, BOT);
  }

  /** start a Panela da Galera match (the setup screen, Revanche, the autoplay) */
  playGalera(setup: PartySetup): void {
    this.begin({ kind: 'free', mode: 'duo', seed: setup.seed, day: null, counted: false, target: null, robot: null, party: setup });
  }

  /** the Galera's end screen is up */
  ended(): void {
    this.screen = 'result';
    this.endDrag();
    $('hudTop').classList.add('hidden');
  }

  /** sound for what the view shows: the heat stage (music), Jiló's roar, the last pieces counting down */
  viewCue(c: ViewCue): void {
    if (c.t === 'stage') this.audio.setIntensity(c.stage);
    else if (c.t === 'roar') this.audio.play('roar');
    else if (c.t === 'clock') this.audio.play('clock', 5 + c.n * 2);
    else this.audio.play('tick', Math.max(0, 10 - c.left));
  }

  showBackdrop(): void {
    this.begin(this.freeRun(), true);
  }

  // ------------------------------------------------------------------ frame

  tick(dtReal: number): void {
    const dt = Math.min(0.1, dtReal);
    const p = this.pot;
    const v = this.view;
    if (!p || !v) return;
    if (this.galera.match && !this.demo) { this.tickGalera(dt, p, v); return; }
    const running = this.screen === 'play' || this.demo;
    if (running && !p.done) {
      if (this.human()) {
        let k = 0;
        if (this.keys.has('arrowleft') || this.keys.has('a')) k -= 1;
        if (this.keys.has('arrowright') || this.keys.has('d')) k += 1;
        if (k) p.aim(p.dropX + k * 520 * dt);
      }
      this.acc += dt * (this.demo ? 1 : SPEED);
      let n = 0;
      while (this.acc >= DT && n < 40) {
        if (this.bot) this.bot.update(p);
        this.tryDrop();
        p.step(DT);
        this.acc -= DT;
        n++;
      }
      if (this.screen === 'play') this.kids.addTime(dt);
    }
    if (!this.demo) {
      for (const e of p.events) {
        this.sound(e);
        // the hourglass dropped the piece: this finger is spent (lift it and touch again to aim the next one)
        if (e.t === 'timeout') { this.endDrag(); this.pending = false; }
      }
    }
    v.consume(p.events, p);
    if (!this.demo) this.afterEvents(p, p.events, dt);
    p.events.length = 0;
    this.updateCoach(p, v, dt);
    v.render(p, dt);
    if (p.done) {
      this.endT += dt;
      if (this.screen === 'play' && this.endT > 1.7) this.finish();
      else if (this.demo && this.endT > 3) this.showBackdrop();
    }
    if (this.screen === 'play' && p.danger > 0.5 && !p.done) this.audio.play('alarm');
    this.updateHint(p, dt);
  }

  /**
   * A Panela da Galera frame: the match steps only while a turn is on (never under a hand-off card,
   * a card's effect or a picker), in fixed steps like the solo game. The pot's own 'over' is the
   * party's burn: drawn and heard by party/flow.ts, not as "TRANSBORDOU!".
   */
  tickGalera(dt: number, p: Pot, v: PotView): void {
    const g = this.galera;
    const m = g.match!;
    if (this.screen === 'play') {
      if (g.live()) {
        if (g.canAim()) {
          let k = 0;
          if (this.keys.has('arrowleft') || this.keys.has('a')) k -= 1;
          if (this.keys.has('arrowright') || this.keys.has('d')) k += 1;
          if (k) p.aim(p.dropX + k * 520 * dt);
        }
        this.acc += dt * SPEED;
        let n = 0;
        while (this.acc >= DT && n < 40 && g.live()) {
          g.botStep();
          if (!g.live()) break;
          if (m.phase === 'aim') this.tryDrop();
          m.step();
          this.acc -= DT;
          n++;
        }
        this.kids.addTime(dt);
      }
      if (!g.live()) this.acc = 0;
      // no aiming outside a turn's aim (a tap kept from before must not drop the next piece)
      if (!g.canAim()) { this.pending = false; if (this.drag) this.endDrag(); }
    }
    const evs = p.events.filter((e) => e.t !== 'over');
    for (const e of evs) {
      this.sound(e);
      if (e.t === 'timeout') { this.endDrag(); this.pending = false; }
    }
    v.consume(evs, p);
    p.events.length = 0;
    if (this.screen !== 'pause') g.frame(dt);
    v.render(p, dt);
    if (this.screen === 'play' && g.live() && p.danger > 0.5 && !p.done) this.audio.play('alarm');
  }

  sound(e: PotEvent): void {
    const a = this.audio;
    switch (e.t) {
      case 'drop': a.play('drop', e.tier < 0 ? -5 : -e.tier); if (this.run?.names) a.play('turn'); break;
      case 'merge':
        a.play('merge', MERGE_SEMIS[e.tier] + Math.min(5, e.chain - 1));
        if (e.gold) a.play('gold');
        if (e.chain === 3) a.play('combo');
        if (e.tier === TOP) a.play('legend');
        break;
      case 'feast': a.play('feast'); a.play('legend'); break;
      case 'pop': a.play('pop'); break;
      case 'lid': a.lid(e.k, e.tier); break;
      case 'link': a.play('tap', 2, 0.5); break;
      case 'snap': a.play('pop', 7, 0.6); break;
      case 'danger': a.play('alarm'); break;
      case 'save': a.play('save'); break;
      case 'over': a.play('over'); break;
      case 'complete': a.play('win'); break;
    }
  }

  /** tutorial progress, the outfits of the day seen so far and the counted attempt's safety copy */
  afterEvents(p: Pot, evs: PotEvent[], dt: number): void {
    for (const e of evs) {
      this.coach?.event(e);
      if (e.t === 'merge' && e.tier >= 6) this.markSeen(e.tier);
      if (e.t === 'danger') this.flagHint('line');
    }
    const run = this.run;
    if (run?.counted && p.index > 0 && !p.done) {
      this.liveT -= dt;
      if (this.liveT <= 0 || evs.some((e) => e.t === 'drop')) {
        this.liveT = 1;
        store.set('live', this.resultOf(p, run));
      }
    }
  }

  /** the tutorial's frame: the hand aims the real piece (only aiming; its drop is a ghost) */
  updateCoach(p: Pot, v: PotView, dt: number): void {
    const c = this.coach;
    if (!c || this.screen !== 'play') return;
    const out = c.update(dt, p, v.hourglass.spot, !!this.drag);
    if (out.aim !== null && !this.drag) p.aim(out.aim);
    v.holdAlpha = out.hold;
    // after the line step: the hourglass from the next piece on (a piece already in hand is never
    // timed halfway, so a replay that has the clock on from that piece counts exactly the same)
    if (c.armClock && !Number.isFinite(p.clockFrom)) p.clockFrom = p.index + 1;
    if (c.done) {
      this.endCoach(true);
      if (this.run?.practice && !p.done) this.tutorialDone();
    }
  }

  /** the tutorial is over (finished, skipped, or left after the first drop: it is not shown again) */
  endCoach(finished: boolean): void {
    const c = this.coach;
    if (!c) return;
    if (finished || c.step !== 'aim') { this.tut = 2; store.set('tut', 2); }
    if (this.pot && !Number.isFinite(this.pot.clockFrom)) this.pot.clockFrom = this.pot.index + 1;
    if (this.view) this.view.holdAlpha = 1;
    c.layer.destroy({ children: true });
    this.coach = null;
    $('skipBtn').classList.add('hidden');
    $('ui').classList.remove('coaching');
  }

  /** the tutorial's practice is over: on to the game the player chose, or keep practicing */
  tutorialDone(): void {
    this.screen = 'pause';
    this.endDrag();
    this.pending = false;
    this.audio.muffle(true);
    const then = this.run?.then;
    const real = then ? (then.kind === 'daily' ? `PANELA DO DIA #${then.day}` : 'DESAFIO') : '';
    this.showScreen(`
      <div class="card">
        <h1 class="txt">Pronto!</h1>
        <span class="spr hero small" id="doneHero"></span>
        ${then ? `<button class="btn daily" id="bReal">${real}<small>valendo!</small></button>` : ''}
        <button class="btn ${then ? 'alt' : ''}" id="bMore">${then ? 'Treinar mais' : 'Continuar'}</button>
        <button class="btn alt" id="bMenu">Menu</button>
      </div>`);
    cssFrame($('doneHero'), ART.strips.hero, 3);
    this.on('#bReal', () => then && this.begin(then));
    this.on('#bMore', () => this.resume());
    this.on('#bMenu', () => this.menu());
  }

  // ------------------------------------------------------------------ the day's theme

  /** best special reached today in the day's outfit (-1: none) */
  seenTier(): number {
    const s = store.get<{ day: number; id: string; tier: number } | null>('themeSeen', null);
    return s && s.day === this.today && s.id === THEME.id ? s.tier : -1;
  }

  /** a special still hidden in the ladders: its outfit of the day is a surprise until it is made */
  secret(tier: number): boolean {
    return !THEME.forced && surprise(tier) && tier > this.seenTier();
  }

  markSeen(tier: number): void {
    if (THEME.forced || !surprise(tier) || tier <= this.seenTier()) return;
    store.set('themeSeen', { day: this.today, id: THEME.id, tier });
  }

  /** the menu's announcement of the day's theme: only its name (the scene behind says the rest; the
   *  ladder's silhouettes are the surprise outfits). It pops in the first time it is seen each day. */
  themeTag(): string {
    const t = THEME;
    if (t.id !== t.planned) return '';   // the day's theme is not online yet: no announcement
    const fresh = t.forced || store.get('themeShown', 0) !== this.today;
    if (!t.forced) store.set('themeShown', this.today);
    return `<div class="theme-tag${fresh ? ' fresh' : ''}"><b>${esc(t.name)}</b></div>`;
  }

  flagHint(id: string): void {
    if (this.tutFlags[id] || BOT) return;
    this.tutFlags[id] = true;
    store.set('tutFlags', this.tutFlags);
    this.hintId = '';
    this.hintT = 4;
    this.pendingHint = id;
  }

  pendingHint = '';
  /** the last clip made and the theme in use (debugging from the console) */
  lastClip: { blob: Blob; mime: string; ext: string } | null = null;
  readonly theme = THEME;

  updateHint(p: Pot, dt: number): void {
    let text = '';
    // small hints at the bottom, the first time something new shows up (not during the tutorial)
    if (this.screen === 'play' && !BOT && !p.done && !this.coach) {
      if (p.current?.tier === -1) this.flagHint('maxixe');
      if (p.current?.gold) this.flagHint('gold');
      if (this.hintT > 0) {
        this.hintT -= dt;
        // a few words, next to the thing they are about (fixed strings only: innerHTML is safe)
        text = { maxixe: `<img src="${MAXIXE_IMG}" alt="Maxixe">Fusão ao lado estoura!`, gold: 'Dourada: pontos ×2!',
          line: p.lid ? 'Fusões empurram a tampa!' : 'Não passe da linha!' }[this.pendingHint] ?? '';
      }
    }
    const id = text;
    if (id === this.hintId) return;
    this.hintId = id;
    const box = $('hint');
    box.classList.toggle('hidden', !text);
    if (text) {
      box.innerHTML = text;
      box.style.animation = 'none';
      void box.offsetWidth;
      box.style.animation = '';
    }
  }

  // ------------------------------------------------------------------ end of a panela

  resultOf(p: Pot, run: Run): Result {
    const r: Result = {
      kind: run.kind, day: run.day, seed: run.seed, score: p.score, tier: p.maxTier, complete: p.complete, overflow: p.overflow,
      at: p.index, length: p.length, cells: [...p.cells], overCell: p.overCell, merges: p.merges, maxChain: p.maxChain, pops: p.pops, golds: p.goldMerges,
    };
    if (run.names) { r.names = run.names; r.scores = [...p.scores]; r.loser = p.loser; }
    return r;
  }

  finish(abandoned = false): void {
    const p = this.pot!;
    const run = this.run!;
    const r = this.resultOf(p, run);
    if (abandoned) r.abandoned = true;
    this.recording = {
      seed: run.seed, mode: run.mode, duo: run.mode === 'duo', log: [...p.log], end: p.steps, moments: [...p.moments],
      clock: p.clock && Number.isFinite(p.clockFrom) ? { secs: [...p.clock], from: p.clockFrom } : null,
      lid: p.lid, baba: p.baba,
    };
    this.endCoach(false);
    let record = false;
    if (run.counted) {
      store.set(this.tryKey(run.day, run.seed), { ...r, rec: this.recording } satisfies SavedDay);
      store.del('live');
    }
    if (run.kind === 'free' && !run.practice) {
      // the baba experiment keeps a record of its own
      const key = p.baba ? 'bestBaba' : 'bestFree';
      const best = store.get(key, 0);
      record = p.score > best && best > 0;
      if (p.score > best) store.set(key, p.score);
    }
    if (p.maxTier > store.get('bestTier', -1)) store.set('bestTier', p.maxTier);
    this.kids.flush();
    this.result = r;
    this.showResult(r, run, record);
  }

  /** a counted attempt left in the middle (app closed, reload) keeps the points it had */
  closeAbandoned(): void {
    const live = store.get<Result | null>('live', null);
    if (!live) return;
    const key = this.tryKey(live.day, live.seed);
    if (!store.get(key, null)) store.set(key, { ...live, abandoned: true });
    store.del('live');
  }

  // ------------------------------------------------------------------ screens

  showScreen(html: string, clear = false): HTMLElement {
    const sc = $('screen');
    sc.innerHTML = html;
    sc.classList.remove('hidden', 'galera');
    sc.classList.toggle('clear', clear);
    sc.scrollTop = 0;
    return sc;
  }

  hideScreen(): void {
    $('screen').classList.add('hidden');
  }

  on(sel: string, fn: () => void): void {
    document.querySelectorAll<HTMLElement>(sel).forEach((el) => el.addEventListener('click', () => {
      this.audio.unlock();
      this.audio.play('card');
      fn();
    }));
  }

  /** the music and sound switches: icons (crossed out when off), their names for screen readers */
  soundToggles(): string {
    const m = this.audio.musicOn;
    const s = this.audio.sfxOn;
    return `<button class="toggle icon ${m ? '' : 'off'}" id="tMusic" aria-label="Música" aria-pressed="${m}">${MUSIC_SVG}</button>
      <button class="toggle icon ${s ? '' : 'off'}" id="tSfx" aria-label="Sons" aria-pressed="${s}">${SFX_SVG}</button>`;
  }

  toggles(): string {
    return `<div class="toggles">${this.soundToggles()}</div>`;
  }

  wireToggles(): void {
    $('tMusic')?.addEventListener('click', (e) => {
      this.audio.unlock();
      this.audio.setMusic(!this.audio.musicOn);
      store.set('music', this.audio.musicOn);
      const b = e.currentTarget as HTMLElement;
      b.classList.toggle('off', !this.audio.musicOn);
      b.setAttribute('aria-pressed', String(this.audio.musicOn));
    });
    $('tSfx')?.addEventListener('click', (e) => {
      this.audio.unlock();
      this.audio.setSfx(!this.audio.sfxOn);
      store.set('sfx', this.audio.sfxOn);
      const b = e.currentTarget as HTMLElement;
      b.classList.toggle('off', !this.audio.sfxOn);
      b.setAttribute('aria-pressed', String(this.audio.sfxOn));
    });
  }

  ladderHtml(upTo = TOP): string {
    return `<div class="ladder">${Array.from({ length: TOP + 1 }, (_, i) => {
      const secret = this.secret(i);
      return `<img src="${pieceSrc(i)}" alt="${secret ? '?' : NAMES[i]}" class="${secret ? 'secret' : i <= upTo ? '' : 'dim'}">`;
    }).join('<i>›</i>')}</div>`;
  }

  menu(): void {
    this.screen = 'menu';
    if (!this.demo) this.showBackdrop();
    $('hudTop').classList.add('hidden');
    this.audio.muffle(true);
    this.audio.setIntensity(0);
    const done = this.savedToday();
    const best = store.get('bestFree', 0);
    // labels are the mode names; the small lines are numbers or icons (the date, the record, the players)
    const daily = done
      ? `<button class="btn daily done" id="bDaily">Panela do Dia #${this.today} ✓<small>${pts(done.score)}</small></button>`
      : `<button class="btn daily" id="bDaily">PANELA DO DIA #${this.today}<small>${shortDate(this.today)}</small></button>`;
    this.showScreen(`
      <div class="title">
        <h1 class="logo txt">PANELA<small>do Quiabo</small></h1>
        ${this.ladderHtml()}
        ${this.themeTag()}
        <span class="spr hero" id="titleHero"></span>
        ${daily}
        <div class="row">
          <button class="btn alt" id="bFree" aria-label="Panela livre${this.babaOn() ? ', com Baba do quiabo' : best ? `, recorde ${fmt(best)}` : ''}">Panela livre${this.babaOn() ? '<small>🧪 Baba</small>' : best ? `<small>🏆 ${fmt(best)}</small>` : ''}</button>
          <button class="btn alt galera" id="bGalera" aria-label="Panela da Galera, 2 a 6 pessoas num celular">Panela da Galera<small>👥 2–6</small></button>
        </div>
        <div class="toggles">
          ${this.soundToggles()}
          <button class="toggle icon ask" id="bHelp" aria-label="Como jogar">?</button>
          <button class="toggle ${this.kids.on ? 'kid' : ''}" id="bKids">Modo criança${this.kids.on ? ' ✓' : ''}</button>
        </div>
      </div>`, true);
    cssFrame($('titleHero'), ART.strips.hero, 3);
    this.on('#bDaily', () => {
      const s = this.savedToday();
      if (s) { this.recording = s.rec ?? null; this.result = s; this.showResult(s, this.dailyRun(this.today, 'daily'), false); }
      else this.begin(this.dailyRun(this.today, 'daily'));
    });
    this.on('#bFree', () => this.begin(this.freeRun()));
    this.on('#bGalera', () => this.galera.entry());
    this.on('#bHelp', () => this.help());
    this.on('#bKids', () => void this.kidsSettings());
    this.wireToggles();
  }

  help(): void {
    // one picture and a few words per rule (the ladder and the "+ =" row say the core rule with no words)
    void modal(`
      <h1 class="txt">Como jogar</h1>
      <div class="help-eq" aria-label="Duas peças iguais viram a próxima"><img src="${pieceSrc(0)}" alt=""><b>+</b><img src="${pieceSrc(0)}" alt=""><b>=</b><img src="${pieceSrc(1)}" alt=""></div>
      ${this.ladderHtml()}
      <div class="help">
        <div><i>☝</i>Arraste e solte</div>
        <div>${HOURGLASS_SVG}Acabou a areia, a peça cai</div>
        <div>${LID_SVG}A tampa desce. Fusões empurram!</div>
        <div><img src="${MAXIXE_IMG}" alt="Maxixe">Não junta. Fusão ao lado estoura!</div>
        <div><img class="gold" src="${pieceSrc(0)}" alt="Peça dourada">Dourada: pontos ×2</div>
        <div><i>#</i>Panela do Dia: 1 tentativa</div>
      </div>
      <button class="btn" id="mTut">Ver tutorial</button>
      <button class="btn alt" id="mGalera">Regras da Galera</button>
      <button class="toggle ${this.babaOn() ? '' : 'off'}" id="mBaba" aria-pressed="${this.babaOn()}">🧪 Baba do quiabo</button>
      <p class="small">Só na Panela livre</p>
      <button class="btn alt" id="mOk">Entendi</button>`, (root, close) => {
      root.querySelector('#mOk')!.addEventListener('click', () => close());
      root.querySelector('#mGalera')!.addEventListener('click', () => { this.audio.unlock(); this.audio.play('card'); close(); void this.galera.rules(); });
      root.querySelector('#mBaba')!.addEventListener('click', (e) => {
        this.audio.unlock();
        this.audio.play('card');
        store.set('baba', !store.get('baba', false));
        (e.currentTarget as HTMLElement).classList.toggle('off', !this.babaOn());
        (e.currentTarget as HTMLElement).setAttribute('aria-pressed', String(this.babaOn()));
      });
      root.querySelector('#mTut')!.addEventListener('click', () => {
        close();
        this.audio.unlock();
        this.tut = 0;
        this.begin(this.tutorialRun());
      });
    });
  }

  pause(): void {
    if (this.screen !== 'play') return;
    this.screen = 'pause';
    this.endDrag();
    this.pending = false;
    this.audio.muffle(true);
    const counted = !!this.run?.counted;
    const galera = !!this.galera.match;
    $('partyFx').classList.add('hidden');
    this.showScreen(`
      <div class="card">
        <h1 class="txt">Pausado</h1>
        <button class="btn" id="bResume">Continuar</button>
        ${this.toggles()}
        ${counted
          ? '<button class="btn alt" id="bQuit">Encerrar<small>guarda os pontos</small></button>'
          : galera ? '<button class="btn alt" id="bRules">Regras</button><button class="btn alt" id="bMenu">Sair</button>'
            : `${this.run?.kind === 'duo' ? '' : '<button class="btn alt" id="bRestart">Recomeçar</button>'}<button class="btn alt" id="bMenu">Menu</button>`}
      </div>`);
    this.on('#bResume', () => this.resume());
    this.on('#bRules', () => void this.galera.rules());
    this.on('#bQuit', () => { this.pot!.done = true; this.finish(true); });
    this.on('#bRestart', () => this.begin(this.run!.kind === 'free' ? this.freeRun() : this.run!));
    this.on('#bMenu', () => this.menu());
    this.wireToggles();
  }

  resume(): void {
    this.screen = 'play';
    this.hideScreen();
    this.audio.muffle(false);
    $('partyFx').classList.remove('hidden');
    // the Galera's hand-off card comes back if it was up
    this.galera.resumed();
  }

  readChallenge(): Challenge | null {
    const d = Number(Q.get('d'));
    const s = Number(Q.get('s'));
    const p = Number(Q.get('p'));
    if (!Q.has('p') || !Number.isFinite(p) || p < 0) return null;
    const day = Number.isInteger(d) && d >= 1 && d <= this.today ? d : null;
    const seed = !day && Number.isInteger(s) && s >= 0 && s < 4294967296 ? s : null;
    if (day === null && seed === null) return null;
    // solo challenges carry no name (an old link's &n= is ignored)
    const tier = Math.max(0, Math.min(TOP, Math.floor(Number(Q.get('t')) || 0)));
    history.replaceState(null, '', location.pathname);
    return { day, seed, score: Math.floor(p), tier };
  }

  /**
   * A friend's link. One panela, one attempt that counts, for everybody (Dec 3 2026: whoever had already
   * played could replay a challenge until beating it, while the friend had one try). Not played yet:
   * this is the attempt that counts ("valendo!"; today's panela: it is also the Panela do Dia). Already
   * played (the Panela do Dia, or this challenge before): the two results side by side, and only a
   * practice ("Treinar") from there, which beats nobody.
   */
  challengeScreen(ch: Challenge): void {
    this.screen = 'menu';
    if (!this.demo) this.showBackdrop();
    this.audio.muffle(true);
    const mine = this.attemptAt(ch);
    const where = `${ch.day ? shortDate(ch.day) : 'Panela livre'} · ${THEME.name}`;
    const target = { score: ch.score, tier: ch.tier };
    const run = (): Run => (ch.day ? this.dailyRun(ch.day, 'challenge') : { ...this.freeRun(ch.seed!), kind: 'challenge' });
    if (mine) {
      const beat = mine.score > ch.score;
      const t = Math.max(0, mine.tier);
      this.showScreen(`
        <div class="card">
          <h1 class="txt">Desafio!</h1>
          <h2>${where}</h2>
          <div class="versus">
            <div><img class="piece" src="${pieceSrc(ch.tier)}" alt="${NAMES[ch.tier]}"><p class="score txt">${pts(ch.score)}</p></div>
            <b class="vs txt">×</b>
            <div class="me"><img class="piece" src="${pieceSrc(t)}" alt="${NAMES[t]}"><p class="score txt">${pts(mine.score)}</p><span>você</span></div>
          </div>
          ${beat ? '<p class="win">🎯 Meta batida!</p>' : `<p class="lose">🎯 ${missing(ch.score - mine.score + 1)}</p>`}
          <button class="btn" id="bGo">Treinar</button>
          <button class="btn alt" id="bMenu">Menu</button>
        </div>`);
      this.on('#bGo', () => this.begin({ ...run(), kind: 'practice', counted: false, target }));
    } else {
      // the attempt that counts: today's is the Panela do Dia itself
      const today = ch.day === this.today;
      this.showScreen(`
        <div class="card">
          <h1 class="txt">Desafio!</h1>
          <h2>${where}</h2>
          <img class="piece" src="${pieceSrc(ch.tier)}" alt="${NAMES[ch.tier]}">
          <p class="score txt">${pts(ch.score)}</p>
          <button class="btn" id="bGo">Aceito!<small>valendo!</small></button>
          <button class="btn alt" id="bMenu">Agora não</button>
        </div>`);
      this.on('#bGo', () => this.begin({ ...(today ? this.dailyRun(ch.day!, 'daily') : run()), counted: true, target }));
    }
    this.on('#bMenu', () => this.menu());
  }

  limitScreen(): void {
    this.screen = 'menu';
    this.audio.muffle(true);
    this.showScreen(`
      <div class="card">
        <h1 class="txt">Hora de descansar!</h1>
        <span class="spr hero small" id="limitHero"></span>
        <button class="btn" id="bMore" aria-label="Mais 15 minutos, um adulto libera">+15 min<small>🔒 adulto</small></button>
        <button class="btn alt" id="bMenu">Menu</button>
      </div>`);
    cssFrame($('limitHero'), ART.strips.hero, 0);
    this.on('#bMore', async () => { if (await this.kids.gate()) { this.kids.grant(15); this.menu(); } });
    this.on('#bMenu', () => this.menu());
  }

  async kidsSettings(): Promise<void> {
    if (this.kids.on && !(await this.kids.gate())) return;
    const k = { ...this.kids.prefs };
    await modal(`
      <h1 class="txt">Modo criança</h1>
      <div class="kid-facts"><span>⏱ Limite por dia</span><span>🔒 Adulto libera vídeo e links</span><span>Sem anúncios</span></div>
      <div class="seg-row" id="kOn"><button data-v="1">Ligado</button><button data-v="0">Desligado</button></div>
      <div class="seg-row" id="kLim" aria-label="Tempo por dia"><i class="seg-ico" aria-hidden="true">⏱</i>${[15, 30, 45, 60, 0].map((m) => `<button data-v="${m}" ${m ? '' : 'aria-label="sem limite"'}>${m ? `${m} min` : '∞'}</button>`).join('')}</div>
      <button class="btn" id="kSave">Salvar</button>
      <button class="btn alt" id="kClose">Cancelar</button>`, (root, close) => {
      const paint = () => {
        root.querySelectorAll<HTMLElement>('#kOn button').forEach((b) => b.classList.toggle('on', (b.dataset.v === '1') === k.on));
        root.querySelectorAll<HTMLElement>('#kLim button').forEach((b) => b.classList.toggle('on', Number(b.dataset.v) === k.limit));
      };
      root.querySelectorAll<HTMLElement>('#kOn button').forEach((b) => b.addEventListener('click', () => { k.on = b.dataset.v === '1'; paint(); }));
      root.querySelectorAll<HTMLElement>('#kLim button').forEach((b) => b.addEventListener('click', () => { k.limit = Number(b.dataset.v); paint(); }));
      root.querySelector('#kSave')!.addEventListener('click', () => { this.kids.prefs = k; this.kids.save(); close(); });
      root.querySelector('#kClose')!.addEventListener('click', () => close());
      paint();
    });
    if (this.screen === 'menu') this.menu();
  }

  // ------------------------------------------------------------------ result, share, clip

  shareCtx(run: Run): ShareCtx {
    return { target: run.target ? { score: run.target.score } : null, practice: run.kind === 'practice' || !!run.practice };
  }

  /** the ladder of this panela: the pieces reached lit (the best one bigger), the rest still to reach */
  resultLadder(best: number): string {
    return `<div class="ladder result-ladder">${Array.from({ length: TOP + 1 }, (_, i) => {
      const cls = i === best ? 'best' : i < best ? '' : this.secret(i) ? 'secret' : 'dim';
      return `<img src="${pieceSrc(i)}" alt="${i <= best || !this.secret(i) ? NAMES[i] : '?'}" class="${cls}">`;
    }).join('<i>›</i>')}</div>`;
  }

  showResult(r: Result, run: Run, record: boolean): void {
    this.screen = 'result';
    this.run = run;
    $('hudTop').classList.add('hidden');
    this.audio.muffle(true);
    this.audio.setIntensity(0);
    const t = Math.max(0, r.tier);
    let body: string;
    if (r.kind === 'duo' && r.names && r.scores) {
      const loser = r.loser ?? -1;
      const winner = loser >= 0 ? 1 - loser : r.scores[0] >= r.scores[1] ? 0 : 1;
      body = `
        <h1 class="txt" style="color:${winner === 0 ? '#ffd23f' : '#ff6fb5'}">${esc(r.names[winner])} venceu!</h1>
        <div class="stats">
          <div><b style="color:#ffd23f">${fmt(r.scores[0])}</b><span>${esc(r.names[0])}</span></div>
          <div><b style="color:#ff6fb5">${fmt(r.scores[1])}</b><span>${esc(r.names[1])}</span></div>
        </div>`;
    } else {
      // the solo modes have the pressure lid: losing is the pressure cooker whistling. One word on
      // top; the piece, the score and the row of the panela say the rest.
      const head = r.abandoned ? 'Encerrada' : r.complete ? 'Completa!' : 'Apitou!';
      const sub = run.practice ? 'Treino' : subtitle(r, run.kind === 'practice');
      let vs = '';
      if (run.target) {
        const diff = r.score - run.target.score;
        vs = diff > 0 ? '<p class="win">🎯 Meta batida!</p>' : `<p class="lose">🎯 ${missing(1 - diff)}</p>`;
      }
      // the Panela do Dia: where it stopped, as a number (the row above shows it too)
      const at = !r.complete && stopAt(r) ? `<p class="status">${stopAt(r)}</p>` : '';
      body = `
        <h1 class="txt" style="color:${r.complete ? '#7dff9a' : r.abandoned ? '#ffffff' : '#ff8a8a'}">${head}</h1>
        <h2>${sub}</h2>
        <img class="piece" src="${pieceSrc(t)}" alt="">
        <p class="piece-name">${NAMES[t]}</p>
        <p class="score txt">${pts(r.score)}${record ? ' <small>🏆 recorde!</small>' : ''}</p>
        ${this.resultLadder(t)}
        ${at}
        ${vs}
        <div class="stats four">
          <div><b>${r.merges}</b><span>fusões</span></div>
          <div><b>x${Math.max(1, r.maxChain)}</b><span>combo</span></div>
          <div><b>${r.pops}</b><span><img src="${MAXIXE_IMG}" alt="Maxixes estourados"></span></div>
          <div><b>${r.golds}</b><span><img class="gold" src="${pieceSrc(0)}" alt="fusões douradas"></span></div>
        </div>`;
    }
    // play again only where it means something new: the Panela do Dia has one try (the Panela livre is
    // on the menu); a challenge too, after it only a practice; the tutorial's practice leads on to the real game
    const again = run.then ? (run.then.kind === 'daily' ? `Panela do Dia #${run.then.day}` : 'Desafio') : run.practice ? 'Panela livre'
      : r.kind === 'duo' ? 'Revanche' : r.kind === 'challenge' || r.kind === 'practice' ? 'Treinar' : r.kind === 'free' ? 'Jogar de novo' : '';
    this.showScreen(`
      <div class="card result">
        ${body}
        <div class="share">
          <button class="btn" id="bShare">Compartilhar</button>
          <div class="row">
            <button class="btn alt" id="bWa">WhatsApp</button>
            <button class="btn alt" id="bClip" ${this.recording ? '' : 'disabled'}>Vídeo</button>
          </div>
        </div>
        <div class="row">
          ${again ? `<button class="btn alt" id="bAgain">${again}</button>` : ''}
          <button class="btn alt" id="bMenu">Menu</button>
        </div>
      </div>`);
    this.on('#bShare', () => void this.share(r, run, 'native'));
    this.on('#bWa', () => void this.share(r, run, 'whatsapp'));
    this.on('#bClip', () => void this.clip(r, run));
    this.on('#bAgain', () => {
      if (run.then) this.begin(run.then);
      else if (run.practice) this.begin(this.freeRun());
      else if (r.kind === 'duo') this.begin({ ...run, seed: randomSeed() });
      else if (r.kind === 'free') this.begin(this.freeRun());
      else this.begin({ ...run, counted: false, kind: 'practice' });
    });
    this.on('#bMenu', () => this.menu());
  }

  /** the link a share carries: a challenge to beat this score, or (a practice) only the game */
  linkFor(r: Result, run: Run): string | null {
    if (r.kind === 'duo') return null;
    return this.shareCtx(run).practice ? baseUrl() : challengeUrl(r);
  }

  async share(r: Result, run: Run, how: 'native' | 'whatsapp'): Promise<void> {
    if (!(await this.kids.guard())) return;
    const link = this.linkFor(r, run);
    const text = shareText(r, this.shareCtx(run), link);
    if (how === 'whatsapp') { window.open(whatsappUrl(text), '_blank', 'noopener'); return; }
    let file: File | null = null;
    try {
      const blob = await cardImage(r, this.shareCtx(run), (link ?? location.host).replace(/^https?:\/\//, '').replace(/\?.*$/, ''));
      file = new File([blob], 'panela-do-quiabo.png', { type: 'image/png' });
    } catch { /* text only */ }
    if (await shareNative(text, file)) return;
    // desktop: copy the text, offer the image
    let copied = false;
    try { await navigator.clipboard.writeText(text); copied = true; } catch { /* no clipboard */ }
    const preview = file ? URL.createObjectURL(file) : '';
    await modal(`
      <h1 class="txt">Compartilhar</h1>
      ${copied ? '<p class="copied">Copiado! ✓</p>' : ''}
      <textarea class="share-text" readonly>${esc(text)}</textarea>
      ${file ? `<img class="card-preview" src="${preview}" alt="Imagem do cartão"><button class="btn alt" id="mImg">Baixar imagem</button>` : ''}
      <button class="btn" id="mOk">Fechar</button>`, (root, close) => {
      root.querySelector('#mImg')?.addEventListener('click', () => file && download(file, file.name));
      root.querySelector('#mOk')!.addEventListener('click', () => close());
    });
    if (preview) URL.revokeObjectURL(preview);
  }

  async clip(r: Result, run: Run): Promise<void> {
    const rec = this.recording;
    if (!rec) return;
    if (!(await this.kids.guard())) return;
    if (!ClipMaker.supported()) {
      await modal('<h1 class="txt">Vídeo</h1><p>Este navegador não grava vídeo. Tente o Chrome ou o Safari.</p><button class="btn" id="mOk">OK</button>',
        (root, close) => root.querySelector('#mOk')!.addEventListener('click', () => close()));
      return;
    }
    const link = (this.linkFor(r, run) ?? location.host).replace(/^https?:\/\//, '').replace(/\?.*$/, '');
    // the replay heats up like the game did (music, roar, countdown in the video's sound)
    const info: HudInfo = {
      label: this.labelFor(run), names: run.names, target: run.target ? { score: run.target.score } : null, brand: { link },
      kids: this.kids.on, cue: (c) => this.viewCue(c),
    };
    const outro = {
      score: r.kind === 'duo' && r.scores ? `${fmt(r.scores[0])} × ${fmt(r.scores[1])}` : pts(r.score),
      tier: r.tier,
      label: subtitle(r, this.shareCtx(run).practice),
      link,
      cta: this.shareCtx(run).practice ? 'Bora jogar?' : 'Consegue me superar?',
    };
    let result: { blob: Blob; mime: string; ext: string } | null = null;
    await modal(`
      <h1 class="txt">Vídeo</h1>
      <p id="cMsg">Gravando…</p>
      <div class="clip-box" id="cBox"></div>
      <div class="bar"><i id="cBar"></i></div>
      <div id="cDone" class="hidden">
        <button class="btn" id="cShare">Compartilhar</button>
        <button class="btn alt" id="cSave">Baixar</button>
      </div>
      <button class="btn alt hidden" id="cClose">Fechar</button>`, (root, close) => {
      const bar = root.querySelector<HTMLElement>('#cBar')!;
      this.audio.muffle(false);
      void this.clips.record(rec, info, outro, this.audio, (e) => this.sound(e), root.querySelector<HTMLElement>('#cBox')!,
        (f) => { bar.style.width = `${Math.round(f * 100)}%`; })
        .then((out) => {
          result = out;
          this.lastClip = out;
          root.querySelector('#cMsg')!.textContent = 'Pronto!';
          root.querySelector('#cDone')!.classList.remove('hidden');
        })
        .catch(() => { root.querySelector('#cMsg')!.textContent = 'Não deu para gravar.'; })
        .finally(() => { this.audio.setIntensity(0); this.audio.muffle(true); root.querySelector('#cClose')!.classList.remove('hidden'); });
      root.querySelector('#cShare')!.addEventListener('click', async () => {
        if (!result) return;
        const file = new File([result.blob], `panela-do-quiabo.${result.ext}`, { type: result.mime });
        if (!(await shareNative(shareText(r, this.shareCtx(run), this.linkFor(r, run)), file))) download(file, file.name);
      });
      root.querySelector('#cSave')!.addEventListener('click', () => { if (result) download(result.blob, `panela-do-quiabo.${result.ext}`); });
      root.querySelector('#cClose')!.addEventListener('click', () => close());
    });
  }
}

const game = new Game();
(window as unknown as { __game: Game }).__game = game;   // for debugging in the console
void game.start();
