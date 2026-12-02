import { Application, Container } from 'pixi.js';
import { Audio } from './audio.ts';
import { ClipMaker, type Recording } from './clip.ts';
import { Kids } from './kids.ts';
import { cardImage, challengeUrl, download, shareNative, shareText, shortDate, statusLine, whatsappUrl, type ShareCtx } from './share.ts';
import { Bot } from './sim/bot.ts';
import { dailySeed, dayNumber, type DailyEntry, type DailyTable } from './sim/daily.ts';
import { CELLS, Pot, type PotEvent } from './sim/pot.ts';
import { H, MODES, NAMES, TOP, W, type ModeId } from './sim/rules.ts';
import { Seq } from './sim/seq.ts';
import { store, type Result } from './store.ts';
import { THEME, pickTheme, pieceSrc, surprise } from './themes.ts';
import { $, esc, fmt, missing, modal, pts } from './ui.ts';
import { ART, cssFrame, loadArt } from './view/assets.ts';
import { PotView, type HudInfo, type ViewCue } from './view/potView.ts';

/**
 * Panela do Quiabo — prototype 2. Screens: menu (the robot plays behind it) → Panela do Dia,
 * Panela livre or Panela a dois → result with share card, challenge link and 15 s clip. Every mode
 * wears the day's theme (themes.ts): scene, special pieces 6–8, a subtle accent, revealed on the menu.
 * URL: ?d=12&p=812&t=7&n=Lu (challenge on a daily), ?s=<seed>&p=… (challenge on a free panela),
 * ?bot=1 (autoplay; &mode=daily or &mode=duo), ?speed=3, ?tutorial=1 (show the hints again),
 * ?theme=<id> (force a theme; nothing about it is saved).
 */

const Q = new URLSearchParams(location.search);
const BOT = Q.has('bot');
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
  /** the one attempt that counts for today's Panela do Dia */
  counted: boolean;
  target: { name: string; score: number; tier: number } | null;
  names?: [string, string];
  robot: DailyEntry['robot'] | null;
}

interface Challenge { day: number | null; seed: number | null; score: number; tier: number; name: string }
interface SavedDay extends Result { rec?: Recording }
type Screen = 'loading' | 'menu' | 'play' | 'pause' | 'result';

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
  tutDrops = 0;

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
      // ?bot=1&mode=daily|duo: watch the robot play that mode (nothing is saved)
      const m = Q.get('mode');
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
  }

  toDesign(cx: number, cy: number): [number, number] {
    // the view is centered vertically inside vh: undo that offset too
    return [(cx - this.offX) / this.scale, (cy - this.offY) / this.scale - (this.vh - H) / 2];
  }

  human(): boolean {
    return this.screen === 'play' && !!this.pot && !this.bot && !this.demo;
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
      if (k === 'escape' || k === 'p') { if (this.screen === 'play') this.pause(); else if (this.screen === 'pause') this.resume(); }
    });
    window.addEventListener('keyup', (e) => this.keys.delete(e.key.toLowerCase()));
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

  dailyRun(day: number, kind: Result['kind']): Run {
    const e = this.table[String(day)];
    return { kind, mode: 'daily', seed: e?.seed ?? dailySeed(day), day, counted: kind === 'daily' && day === this.today, target: null, robot: e?.robot ?? null };
  }

  savedToday(): SavedDay | null {
    return store.get<SavedDay | null>(`day.${this.today}`, null);
  }

  labelFor(run: Run): string {
    if (run.kind === 'daily') return `PANELA DO DIA #${run.day}`;
    if (run.kind === 'practice') return `TREINO · DIA #${run.day}`;
    if (run.kind === 'challenge') return 'DESAFIO';
    return 'PANELA LIVRE';
  }

  /** start a panela; demo = the robot playing behind the menu (silent, never saved) */
  begin(run: Run, demo = false): void {
    if (!demo && this.kids.overLimit()) { this.limitScreen(); return; }
    this.run = run;
    this.demo = demo;
    this.pot = new Pot(new Seq(run.seed, MODES[run.mode]), run.mode === 'duo');
    this.root.removeChildren();
    this.view?.root.destroy({ children: true });
    const info: HudInfo = {
      label: this.labelFor(run), names: run.names, target: run.target ? { name: run.target.name, score: run.target.score } : null,
      calm: demo, kids: this.kids.on, cue: (c) => this.viewCue(c), secret: demo ? undefined : (t) => this.secret(t),
    };
    this.view = new PotView(this.app.renderer, info);
    this.view.setSize(this.vh);
    this.view.showHud(!demo);
    this.root.addChild(this.view.root);
    this.bot = demo ? new Bot('good', randomSeed() % 100000) : BOT ? new Bot('good', run.seed % 100000) : null;
    this.acc = 0;
    this.endT = 0;
    this.pending = false;
    this.drag = null;
    this.liveT = 0;
    this.tutDrops = 0;
    if (demo) return;
    this.screen = 'play';
    this.hideScreen();
    $('hudTop').classList.remove('hidden');
    this.audio.unlock();
    this.audio.setIntensity(0);
    this.audio.playMusic();
    this.audio.muffle(false);
  }

  /** sound for what the view shows: the heat stage (music), Jiló's roar, the last pieces counting down */
  viewCue(c: ViewCue): void {
    if (c.t === 'stage') this.audio.setIntensity(c.stage);
    else if (c.t === 'roar') this.audio.play('roar');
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
    if (!this.demo) for (const e of p.events) this.sound(e);
    v.consume(p.events, p);
    if (!this.demo) this.afterEvents(p, p.events, dt);
    p.events.length = 0;
    v.render(p, dt);
    if (p.done) {
      this.endT += dt;
      if (this.screen === 'play' && this.endT > 1.7) this.finish();
      else if (this.demo && this.endT > 3) this.showBackdrop();
    }
    if (this.screen === 'play' && p.danger > 0.5 && !p.done) this.audio.play('alarm');
    this.updateHint(p, dt);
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
      case 'danger': a.play('alarm'); break;
      case 'save': a.play('save'); break;
      case 'over': a.play('over'); break;
      case 'complete': a.play('win'); break;
    }
  }

  /** tutorial progress, the outfits of the day seen so far and the counted attempt's safety copy */
  afterEvents(p: Pot, evs: PotEvent[], dt: number): void {
    for (const e of evs) {
      if (e.t === 'drop') { this.tutDrops++; if (this.tut === 0) this.setTut(1); }
      if (e.t === 'merge' && this.tut === 1) this.setTut(2);
      if (e.t === 'merge' && e.tier >= 6) this.markSeen(e.tier);
      if (e.t === 'danger') this.flagHint('line');
    }
    if (this.tut === 1 && this.tutDrops >= 7) this.setTut(2);
    const run = this.run;
    if (run?.counted && p.index > 0 && !p.done) {
      this.liveT -= dt;
      if (this.liveT <= 0 || evs.some((e) => e.t === 'drop')) {
        this.liveT = 1;
        store.set('live', this.resultOf(p, run));
      }
    }
  }

  setTut(n: number): void {
    this.tut = n;
    if (n >= 2) store.set('tut', 2);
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

  /** the menu's announcement of the day's theme: it pops in the first time it is seen each day */
  themeTag(): string {
    const t = THEME;
    if (t.id !== t.planned) return '';   // the day's theme is not online yet: no announcement
    const fresh = t.forced || store.get('themeShown', 0) !== this.today;
    if (!t.forced) store.set('themeShown', this.today);
    const hint = this.secret(6) ? '<em>Roupa surpresa: faça um Mini Quiabo para ver!</em>' : '';
    return `<div class="theme-tag${fresh ? ' fresh' : ''}"><small>Tema de hoje</small><b>${esc(t.name)}</b><span>${esc(t.tagline)}</span>${hint}</div>`;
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
    let hand = '';
    if (this.screen === 'play' && !BOT && !p.done) {
      if (p.current?.tier === -1) this.flagHint('maxixe');
      if (p.current?.gold) this.flagHint('gold');
      if (this.tut === 0) { text = 'Segure e arraste, solte para jogar'; hand = 'aim'; }
      else if (this.tut === 1) text = 'Duas iguais encostadas viram a próxima da escada!';
      else if (this.hintT > 0) {
        this.hintT -= dt;
        text = { maxixe: 'Maxixe não se junta: estoure com uma fusão encostada nele!', gold: 'Peça dourada: as fusões com ela valem o dobro!', line: 'Nada pode ficar parado acima da linha tracejada!' }[this.pendingHint] ?? '';
      }
    }
    const id = text + hand;
    if (id === this.hintId) return;
    this.hintId = id;
    const box = $('hint');
    box.classList.toggle('hidden', !text);
    $('hand').className = hand ? `hand ${hand}` : 'hand hidden';
    if (text) {
      box.textContent = text;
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
    this.recording = { seed: run.seed, mode: run.mode, duo: run.mode === 'duo', log: [...p.log], end: p.steps, moments: [...p.moments] };
    let record = false;
    if (run.counted && run.day !== null) {
      store.set(`day.${run.day}`, { ...r, rec: this.recording } satisfies SavedDay);
      store.del('live');
    }
    if (run.kind === 'free') {
      const best = store.get('bestFree', 0);
      record = p.score > best && best > 0;
      if (p.score > best) store.set('bestFree', p.score);
    }
    if (p.maxTier > store.get('bestTier', -1)) store.set('bestTier', p.maxTier);
    this.kids.flush();
    this.result = r;
    this.showResult(r, run, record);
  }

  /** a counted attempt left in the middle (app closed, reload) keeps the points it had */
  closeAbandoned(): void {
    const live = store.get<Result | null>('live', null);
    if (!live || live.day === null) return;
    if (!store.get(`day.${live.day}`, null)) store.set(`day.${live.day}`, { ...live, abandoned: true });
    store.del('live');
  }

  // ------------------------------------------------------------------ screens

  showScreen(html: string, clear = false): HTMLElement {
    const sc = $('screen');
    sc.innerHTML = html;
    sc.classList.remove('hidden');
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

  toggles(): string {
    return `<div class="toggles">
      <button class="toggle ${this.audio.musicOn ? '' : 'off'}" id="tMusic">Música</button>
      <button class="toggle ${this.audio.sfxOn ? '' : 'off'}" id="tSfx">Sons</button>
    </div>`;
  }

  wireToggles(): void {
    $('tMusic')?.addEventListener('click', (e) => {
      this.audio.unlock();
      this.audio.setMusic(!this.audio.musicOn);
      store.set('music', this.audio.musicOn);
      (e.target as HTMLElement).classList.toggle('off', !this.audio.musicOn);
    });
    $('tSfx')?.addEventListener('click', (e) => {
      this.audio.unlock();
      this.audio.setSfx(!this.audio.sfxOn);
      store.set('sfx', this.audio.sfxOn);
      (e.target as HTMLElement).classList.toggle('off', !this.audio.sfxOn);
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
    const daily = done
      ? `<button class="btn daily done" id="bDaily">Panela do Dia #${this.today} ✓<small>${pts(done.score)} · ver resultado</small></button>`
      : `<button class="btn daily" id="bDaily">PANELA DO DIA #${this.today}<small>a mesma para todo mundo hoje · ${shortDate(this.today)}</small></button>`;
    this.showScreen(`
      <div class="title">
        <h1 class="logo txt">PANELA<small>do Quiabo</small></h1>
        ${this.ladderHtml()}
        ${this.themeTag()}
        <span class="spr hero" id="titleHero"></span>
        ${daily}
        <div class="row">
          <button class="btn alt" id="bFree">Panela livre${best ? `<small>recorde ${fmt(best)}</small>` : '<small>sem fim</small>'}</button>
          <button class="btn alt" id="bDuo">Panela a dois<small>no mesmo celular</small></button>
        </div>
        <div class="toggles">
          <button class="toggle ${this.audio.musicOn ? '' : 'off'}" id="tMusic">Música</button>
          <button class="toggle ${this.audio.sfxOn ? '' : 'off'}" id="tSfx">Sons</button>
          <button class="toggle" id="bHelp">Como jogar</button>
          <button class="toggle ${this.kids.on ? 'kid' : ''}" id="bKids">${this.kids.on ? 'Modo criança: ligado' : 'Modo criança'}</button>
        </div>
        <p class="foot">Protótipo 2 · sem anúncios, sem compras, nada sai do aparelho</p>
      </div>`, true);
    cssFrame($('titleHero'), ART.strips.hero, 3);
    this.on('#bDaily', () => {
      const s = this.savedToday();
      if (s) { this.recording = s.rec ?? null; this.result = s; this.showResult(s, this.dailyRun(this.today, 'daily'), false); }
      else this.begin(this.dailyRun(this.today, 'daily'));
    });
    this.on('#bFree', () => this.begin(this.freeRun()));
    this.on('#bDuo', () => this.duoSetup());
    this.on('#bHelp', () => this.help());
    this.on('#bKids', () => void this.kidsSettings());
    this.wireToggles();
  }

  help(): void {
    void modal(`
      <h1 class="txt">Como jogar</h1>
      ${this.ladderHtml()}
      <div class="help">
        <div><i>☝</i>Segure o dedo em qualquer lugar da tela e arraste para os lados: a peça anda junto. Solte para jogar. Um toque rápido solta a peça onde ela está.</div>
        <div><i>=</i>Duas peças iguais que se tocam viram a próxima da escada, até o Quiabo Lendário.</div>
        <div><i>×2</i>Cada degrau vale o dobro de pontos: montar peças grandes é o que faz pontuação.</div>
        <div><img src="merge/piece_09.png" alt="">O Maxixe não se junta com ninguém: ele estoura quando uma fusão acontece encostada nele.</div>
        <div><i>- -</i>Nada pode ficar parado acima da linha tracejada: se ficar, a panela transborda.</div>
        <div><i>✦</i>Peça dourada: as fusões com ela valem o dobro, e o ouro passa para a peça nova.</div>
        <div><i>+</i>Várias fusões seguidas depois de uma peça fazem combo.</div>
        <div><i>#</i>Panela do Dia: as mesmas 80 peças para todo mundo, uma tentativa valendo por dia.</div>
      </div>
      <button class="btn" id="mOk">Entendi</button>`, (root, close) => {
      root.querySelector('#mOk')!.addEventListener('click', () => close());
    });
  }

  pause(): void {
    if (this.screen !== 'play') return;
    this.screen = 'pause';
    this.endDrag();
    this.pending = false;
    this.audio.muffle(true);
    const counted = !!this.run?.counted;
    this.showScreen(`
      <div class="card">
        <h1 class="txt">Pausado</h1>
        <button class="btn" id="bResume">Continuar</button>
        ${this.toggles()}
        ${counted
          ? '<button class="btn alt" id="bQuit">Encerrar a tentativa</button><p class="small">A Panela do Dia vale uma tentativa: encerrar guarda os pontos que você tem agora.</p>'
          : `${this.run?.kind === 'duo' ? '' : '<button class="btn alt" id="bRestart">Recomeçar</button>'}<button class="btn alt" id="bMenu">Menu</button>`}
      </div>`);
    this.on('#bResume', () => this.resume());
    this.on('#bQuit', () => { this.pot!.done = true; this.finish(true); });
    this.on('#bRestart', () => this.begin(this.run!.kind === 'free' ? this.freeRun() : this.run!));
    this.on('#bMenu', () => this.menu());
    this.wireToggles();
  }

  resume(): void {
    this.screen = 'play';
    this.hideScreen();
    this.audio.muffle(false);
  }

  duoSetup(): void {
    const saved = store.get<[string, string]>('duoNames', ['Jogador 1', 'Jogador 2']);
    const kids = this.kids.on;
    this.showScreen(`
      <div class="card">
        <h1 class="txt">Panela a dois</h1>
        <p>Um celular, duas pessoas. Cada um solta uma peça na sua vez. <b>Quem fizer a panela transbordar perde!</b></p>
        ${kids ? '<p>Jogador Amarelo contra Jogador Rosa.</p>' : `
        <div class="names">
          <input id="n1" maxlength="12" value="${esc(saved[0])}" aria-label="Nome do jogador 1" style="border-color:#ffd23f">
          <input id="n2" maxlength="12" value="${esc(saved[1])}" aria-label="Nome do jogador 2" style="border-color:#ff6fb5">
        </div>`}
        <button class="btn" id="bGo">Começar</button>
        <button class="btn alt" id="bBack">Voltar</button>
      </div>`);
    this.on('#bGo', () => {
      const clean = (s: string, d: string) => s.replace(/[<>]/g, '').trim().slice(0, 12) || d;
      const names: [string, string] = kids ? ['Amarelo', 'Rosa']
        : [clean($<HTMLInputElement>('n1').value, 'Jogador 1'), clean($<HTMLInputElement>('n2').value, 'Jogador 2')];
      if (!kids) store.set('duoNames', names);
      this.begin({ kind: 'duo', mode: 'duo', seed: randomSeed(), day: null, counted: false, target: null, names, robot: null });
    });
    this.on('#bBack', () => this.menu());
  }

  readChallenge(): Challenge | null {
    const d = Number(Q.get('d'));
    const s = Number(Q.get('s'));
    const p = Number(Q.get('p'));
    if (!Q.has('p') || !Number.isFinite(p) || p < 0) return null;
    const day = Number.isInteger(d) && d >= 1 && d <= this.today ? d : null;
    const seed = !day && Number.isInteger(s) && s >= 0 && s < 4294967296 ? s : null;
    if (day === null && seed === null) return null;
    const name = (Q.get('n') ?? '').replace(/[^\p{L}\p{N} ._-]/gu, '').trim().slice(0, 16) || 'Alguém';
    const tier = Math.max(0, Math.min(TOP, Math.floor(Number(Q.get('t')) || 0)));
    history.replaceState(null, '', location.pathname);
    return { day, seed, score: Math.floor(p), tier, name };
  }

  challengeScreen(ch: Challenge): void {
    this.screen = 'menu';
    if (!this.demo) this.showBackdrop();
    this.audio.muffle(true);
    const today = ch.day === this.today;
    const counts = today && !this.savedToday();
    const where = ch.day ? `na Panela do Dia #${ch.day}` : 'numa Panela livre';
    this.showScreen(`
      <div class="card">
        <h1 class="txt">Desafio!</h1>
        <img class="piece" src="${pieceSrc(ch.tier)}" alt="">
        <p><b>${esc(ch.name)}</b> fez <b>${pts(ch.score)}</b> ${where} e chegou ao <b>${NAMES[ch.tier]}</b>.</p>
        <p>${counts ? 'Vale como a sua Panela do Dia de hoje: uma tentativa só.' : today ? 'Você já jogou a de hoje: esta é uma revanche, sem valer.' : 'São as mesmas peças, na mesma ordem.'}</p>
        <button class="btn" id="bGo">Bate?</button>
        <button class="btn alt" id="bMenu">Agora não</button>
      </div>`);
    this.on('#bGo', () => {
      const target = { name: ch.name, score: ch.score, tier: ch.tier };
      let run: Run;
      if (ch.day) run = { ...this.dailyRun(ch.day, counts ? 'daily' : 'challenge'), target };
      else run = { ...this.freeRun(ch.seed!), kind: 'challenge', target };
      this.begin(run);
    });
    this.on('#bMenu', () => this.menu());
  }

  limitScreen(): void {
    this.screen = 'menu';
    this.audio.muffle(true);
    this.showScreen(`
      <div class="card">
        <h1 class="txt">Hora de descansar!</h1>
        <span class="spr hero small" id="limitHero"></span>
        <p>O tempo de jogo de hoje acabou. A panela espera você amanhã!</p>
        <button class="btn" id="bMore">Um adulto libera mais 15 minutos</button>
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
      <p>Para a criança jogar com segurança: limite de tempo por dia e um portão de adulto antes de compartilhar, gravar vídeo ou abrir links. Este protótipo não tem anúncios, compras nem chat.</p>
      <div class="seg-row" id="kOn"><button data-v="1">Ligado</button><button data-v="0">Desligado</button></div>
      <p class="small">Tempo por dia</p>
      <div class="seg-row" id="kLim">${[15, 30, 45, 60, 0].map((m) => `<button data-v="${m}">${m ? `${m} min` : 'sem limite'}</button>`).join('')}</div>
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
    return {
      robot: run.robot && run.day !== null ? { score: run.robot.score } : null,
      target: run.target ? { name: run.target.name, score: run.target.score } : null,
      name: this.kids.on ? undefined : store.get('name', '') || undefined,
    };
  }

  cellsHtml(r: Result): string {
    const n = r.length === null ? TOP + 1 : CELLS;
    let s = '';
    for (let i = 0; i < n; i++) {
      let tier: number;
      if (r.length === null) tier = i <= r.tier ? i : -2;
      else if (r.overflow && i === r.overCell) tier = -3;
      else if (r.overflow && i > r.overCell) tier = -2;
      else tier = r.cells[i];
      s += tier >= 0 ? `<i><img src="${pieceSrc(tier)}" alt=""></i>` : tier === -3 ? '<i class="boom">!</i>' : '<i></i>';
    }
    return `<div class="cells">${s}</div>`;
  }

  showResult(r: Result, run: Run, record: boolean): void {
    this.screen = 'result';
    this.run = run;
    $('hudTop').classList.add('hidden');
    this.audio.muffle(true);
    this.audio.setIntensity(0);
    const t = Math.max(0, r.tier);
    const ctx = this.shareCtx(run);
    let body: string;
    if (r.kind === 'duo' && r.names && r.scores) {
      const loser = r.loser ?? -1;
      const winner = loser >= 0 ? 1 - loser : r.scores[0] >= r.scores[1] ? 0 : 1;
      body = `
        <h1 class="txt" style="color:${winner === 0 ? '#ffd23f' : '#ff6fb5'}">${esc(r.names[winner])} venceu!</h1>
        ${loser >= 0 ? `<p><b>${esc(r.names[loser])}</b> fez a panela transbordar na peça ${r.at}.</p>` : ''}
        <div class="stats">
          <div><b style="color:#ffd23f">${fmt(r.scores[0])}</b><span>${esc(r.names[0])}</span></div>
          <div><b style="color:#ff6fb5">${fmt(r.scores[1])}</b><span>${esc(r.names[1])}</span></div>
        </div>`;
    } else {
      const head = r.abandoned ? 'Tentativa encerrada' : r.complete ? 'Panela completa!' : 'Transbordou!';
      const sub = r.day !== null ? `${run.kind === 'practice' ? 'Treino · ' : run.kind === 'challenge' ? 'Desafio · ' : ''}Panela do Dia #${r.day}` : run.kind === 'challenge' ? 'Desafio · Panela livre' : 'Panela livre';
      let vs = '';
      if (run.target) {
        const diff = r.score - run.target.score;
        vs = diff > 0 ? `<p class="win">Você bateu ${esc(run.target.name)} (${fmt(run.target.score)})!</p>` : `<p class="lose">Para bater ${esc(run.target.name)}, ${missing(1 - diff)}.</p>`;
      } else if (ctx.robot) {
        const diff = r.score - ctx.robot.score;
        vs = diff > 0 ? `<p class="win">O Robô fez ${fmt(ctx.robot.score)} nesta panela. Você ganhou dele!</p>` : `<p class="lose">O Robô fez ${fmt(ctx.robot.score)}: ${missing(1 - diff)}.</p>`;
      }
      body = `
        <h1 class="txt" style="color:${r.complete ? '#7dff9a' : r.abandoned ? '#ffffff' : '#ff8a8a'}">${head}</h1>
        <h2>${sub}</h2>
        <img class="piece" src="${pieceSrc(t)}" alt="">
        <p class="piece-name">${NAMES[t]}</p>
        <p class="score txt">${pts(r.score)}${record ? ' <small>recorde!</small>' : ''}</p>
        ${this.cellsHtml(r)}
        <p class="status">${statusLine(r)}</p>
        ${vs}
        <div class="stats four">
          <div><b>${r.merges}</b><span>fusões</span></div>
          <div><b>x${Math.max(1, r.maxChain)}</b><span>maior combo</span></div>
          <div><b>${r.pops}</b><span>Maxixes estourados</span></div>
          <div><b>${r.golds}</b><span>fusões douradas</span></div>
        </div>`;
    }
    const again = r.kind === 'duo' ? 'Revanche' : r.kind === 'daily' ? 'Treinar esta panela' : r.kind === 'practice' ? 'Treinar de novo' : r.kind === 'challenge' ? 'Tentar de novo' : 'Jogar de novo';
    const nameField = !this.kids.on && r.kind !== 'duo'
      ? `<label class="nick">Seu nome no desafio (opcional) <input id="nick" maxlength="16" value="${esc(store.get('name', ''))}" placeholder="ex.: Lu"></label>` : '';
    this.showScreen(`
      <div class="card result">
        ${body}
        <div class="share">
          <button class="btn" id="bShare">Compartilhar</button>
          <div class="row">
            <button class="btn alt" id="bWa">WhatsApp</button>
            <button class="btn alt" id="bClip" ${this.recording ? '' : 'disabled'}>Clipe de 15 s</button>
          </div>
          ${nameField}
        </div>
        ${r.kind === 'daily' ? '<p class="small">Nova Panela do Dia amanhã, igual para todo mundo.</p>' : ''}
        <div class="row">
          <button class="btn alt" id="bAgain">${again}</button>
          <button class="btn alt" id="bMenu">Menu</button>
        </div>
      </div>`);
    $<HTMLInputElement>('nick')?.addEventListener('change', (e) => store.set('name', (e.target as HTMLInputElement).value.replace(/[^\p{L}\p{N} ._-]/gu, '').trim().slice(0, 16)));
    this.on('#bShare', () => void this.share(r, run, 'native'));
    this.on('#bWa', () => void this.share(r, run, 'whatsapp'));
    this.on('#bClip', () => void this.clip(r, run));
    this.on('#bAgain', () => {
      if (r.kind === 'duo') this.begin({ ...run, seed: randomSeed() });
      else if (r.kind === 'free') this.begin(this.freeRun());
      else if (r.kind === 'daily' || r.kind === 'practice') this.begin(this.dailyRun(r.day!, 'practice'));
      else this.begin({ ...run, counted: false, kind: 'challenge' });
    });
    this.on('#bMenu', () => this.menu());
  }

  linkFor(r: Result): string | null {
    if (r.kind === 'duo') return null;
    return challengeUrl(r, this.shareCtx(this.run!).name);
  }

  async share(r: Result, run: Run, how: 'native' | 'whatsapp'): Promise<void> {
    if (!(await this.kids.guard())) return;
    const link = this.linkFor(r);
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
      <p>${copied ? 'O texto com o link do desafio foi copiado. Cole onde quiser.' : 'Copie o texto abaixo.'}</p>
      <textarea class="share-text" readonly>${esc(text)}</textarea>
      ${file ? `<img class="card-preview" src="${preview}" alt="Imagem do cartão"><button class="btn alt" id="mImg">Baixar a imagem do cartão</button>` : ''}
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
      await modal('<h1 class="txt">Clipe</h1><p>Este navegador não consegue gravar vídeo. Tente no Chrome, no Edge ou no Safari.</p><button class="btn" id="mOk">OK</button>',
        (root, close) => root.querySelector('#mOk')!.addEventListener('click', () => close()));
      return;
    }
    const link = (this.linkFor(r) ?? location.host).replace(/^https?:\/\//, '').replace(/\?.*$/, '');
    // the replay heats up like the game did (music, roar, countdown in the video's sound)
    const info: HudInfo = {
      label: this.labelFor(run), names: run.names, target: run.target ? { name: run.target.name, score: run.target.score } : null, brand: { link },
      kids: this.kids.on, cue: (c) => this.viewCue(c),
    };
    const outro = {
      score: r.kind === 'duo' && r.scores ? `${fmt(r.scores[0])} × ${fmt(r.scores[1])}` : pts(r.score),
      tier: r.tier,
      label: r.day !== null ? `Panela do Dia #${r.day}` : r.kind === 'duo' ? 'Panela a dois' : 'Panela livre',
      link,
    };
    let result: { blob: Blob; mime: string; ext: string } | null = null;
    await modal(`
      <h1 class="txt">Clipe de 15 s</h1>
      <p id="cMsg">Gravando o melhor momento da sua panela…</p>
      <div class="clip-box" id="cBox"></div>
      <div class="bar"><i id="cBar"></i></div>
      <div id="cDone" class="hidden">
        <button class="btn" id="cShare">Compartilhar vídeo</button>
        <button class="btn alt" id="cSave">Baixar vídeo</button>
      </div>
      <button class="btn alt hidden" id="cClose">Fechar</button>`, (root, close) => {
      const bar = root.querySelector<HTMLElement>('#cBar')!;
      this.audio.muffle(false);
      void this.clips.record(rec, info, outro, this.audio, (e) => this.sound(e), root.querySelector<HTMLElement>('#cBox')!,
        (f) => { bar.style.width = `${Math.round(f * 100)}%`; })
        .then((out) => {
          result = out;
          this.lastClip = out;
          root.querySelector('#cMsg')!.textContent = `Pronto! Vídeo vertical (${out.ext.toUpperCase()}) para TikTok, Reels e Shorts.`;
          root.querySelector('#cDone')!.classList.remove('hidden');
        })
        .catch(() => { root.querySelector('#cMsg')!.textContent = 'Não deu para gravar neste navegador.'; })
        .finally(() => { this.audio.setIntensity(0); this.audio.muffle(true); root.querySelector('#cClose')!.classList.remove('hidden'); });
      root.querySelector('#cShare')!.addEventListener('click', async () => {
        if (!result) return;
        const file = new File([result.blob], `panela-do-quiabo.${result.ext}`, { type: result.mime });
        if (!(await shareNative(shareText(r, this.shareCtx(run), this.linkFor(r)), file))) download(file, file.name);
      });
      root.querySelector('#cSave')!.addEventListener('click', () => { if (result) download(result.blob, `panela-do-quiabo.${result.ext}`); });
      root.querySelector('#cClose')!.addEventListener('click', () => close());
    });
  }
}

const game = new Game();
(window as unknown as { __game: Game }).__game = game;   // for debugging in the console
void game.start();
