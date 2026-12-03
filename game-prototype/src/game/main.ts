import { Application, Container } from 'pixi.js';
import { Audio } from './audio.ts';
import { Bot } from './sim/bot.ts';
import { H, MAP, T, W } from './sim/config.ts';
import { Panela } from './sim/panela.ts';
import { World, type GameEvent } from './sim/world.ts';
import { ART, cssFrame, loadArt } from './view/assets.ts';
import { PanelaView } from './view/panelaView.ts';
import { WorldView } from './view/worldView.ts';
import { Tutorial, type Hint } from './tutorial.ts';

/**
 * Quiabo: A Galera — playable prototype. Screens: title → 3 fases → Jiló Rei → Panela → result.
 * URL options: ?bot=1 (autoplay), ?speed=3 (time scale), ?seed=42 (same run every time).
 */

const Q = new URLSearchParams(location.search);
const BOT = Q.has('bot');
const SPEED = Math.max(0.25, Math.min(8, Number(Q.get('speed')) || 1));
const FIXED_SEED = Q.get('seed') ? Number(Q.get('seed')) : null;
/** test shortcuts: ?fase=4 jumps to the boss, ?minis=400 sets the galera size */
const JUMP_FASE = Number(Q.get('fase')) || 1;
const JUMP_MINIS = Number(Q.get('minis')) || 0;
const DT = 1 / 60;
// same art as the Panela (public/merge): the okra life cycle, then the specials
const PIECE_NAMES = ['Semente', 'Broto', 'Muda', 'Flor do Quiabo', 'Quiabinho', 'Vagem', 'Mini Quiabo', 'Quiabo Mocassim', 'Quiabo Lendário'];

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

function load(key: string, def: number): number {
  try { const v = localStorage.getItem('galera.' + key); return v === null ? def : Number(v); } catch { return def; }
}
function save(key: string, v: number): void {
  if (BOT) return;   // autoplay runs never change the player's bonus, record or tutorial
  try { localStorage.setItem('galera.' + key, String(v)); } catch { /* private mode: keep it in memory */ }
}

type State = 'loading' | 'title' | 'play' | 'pause' | 'cards' | 'faseDone' | 'dead' | 'won' | 'panelaIntro' | 'panela' | 'result';

class Game {
  app = new Application();
  root = new Container();
  audio = new Audio();
  wv!: WorldView;
  pv: PanelaView | null = null;
  world: World | null = null;
  panela: Panela | null = null;
  bot = BOT ? new Bot() : null;
  state: State = 'loading';
  acc = 0;
  scale = 1;
  offX = 0;
  offY = 0;
  vh = H;
  bonus = load('bonus', 0);
  best = load('best', 0);
  runs = load('runs', 0);
  stick: { id: number; sx: number; sy: number; x: number; y: number } | null = null;
  keys = new Set<string>();
  lastGalera = 0;
  faseKills = 0;
  faseStartTime = 0;
  waitT = 0;
  panelaAim: number | null = null;
  tut = new Tutorial(false);
  hintId = '';

  async start(): Promise<void> {
    await this.app.init({ resizeTo: window, background: '#120819', antialias: true, resolution: Math.min(window.devicePixelRatio || 1, 2), autoDensity: true });
    $('stage').appendChild(this.app.canvas);
    this.app.stage.addChild(this.root);
    const font = new FontFace('Lilita One', 'url(fonts/LilitaOne-Regular.ttf)');
    document.fonts.add(await font.load());
    await loadArt((f) => { $('loadBar').style.width = `${Math.round(f * 100)}%`; });
    this.wv = new WorldView(this.app.renderer);
    cssFrame(document.querySelector('.mini-icon')!, 'mini_actions', 1);
    cssFrame(document.querySelector('.fly-icon')!, 'mini_actions', 6);
    this.bindInput();
    window.addEventListener('resize', () => this.resize());
    this.resize();
    this.app.ticker.add((t) => this.tick(t.deltaMS / 1000));
    document.addEventListener('visibilitychange', () => { if (document.hidden && this.state === 'play') this.pause(); });
    if (Q.has('panela')) { this.startRun(); this.startPanela(); }   // test shortcut
    else if (BOT) this.startRun(); else this.title();
  }

  // ------------------------------------------------------------------ layout

  resize(): void {
    const w = window.innerWidth;
    const h = window.innerHeight;
    const s = Math.min(w / W, h / H);
    this.scale = s;
    this.vh = Math.max(H, h / s);
    this.offX = (w - W * s) / 2;
    this.offY = Math.max(0, (h - this.vh * s) / 2);
    this.root.scale.set(s);
    this.root.position.set(this.offX, this.offY);
    const ui = $('ui');
    ui.style.height = `${this.vh}px`;
    ui.style.transform = `translate(${this.offX}px, ${this.offY}px) scale(${s})`;
    this.wv?.setSize(this.vh);
    this.pv?.setSize(this.vh);
  }

  toDesign(cx: number, cy: number): [number, number] {
    return [(cx - this.offX) / this.scale, (cy - this.offY) / this.scale];
  }

  // ------------------------------------------------------------------ input

  bindInput(): void {
    const stage = $('stage');
    stage.addEventListener('pointerdown', (e) => {
      this.audio.unlock();
      const [x, y] = this.toDesign(e.clientX, e.clientY);
      if (this.state === 'play' && !this.stick) {
        this.stick = { id: e.pointerId, sx: x, sy: y, x, y };
        const st = $('stick');
        st.classList.remove('hidden');
        st.style.left = `${x}px`;
        st.style.top = `${y}px`;
      } else if (this.state === 'panela') {
        this.panelaAim = x;
      }
    });
    window.addEventListener('pointermove', (e) => {
      const [x, y] = this.toDesign(e.clientX, e.clientY);
      if (this.stick && e.pointerId === this.stick.id) { this.stick.x = x; this.stick.y = y; }
      if (this.state === 'panela' && this.panelaAim !== null) this.panelaAim = x;
    });
    const up = (e: PointerEvent) => {
      if (this.stick && e.pointerId === this.stick.id) {
        this.stick = null;
        $('stick').classList.add('hidden');
      }
      if (this.state === 'panela' && this.panelaAim !== null && this.panela) {
        this.panela.aim(this.panelaAim);
        if (this.panela.drop()) this.audio.play('drop');
        this.panelaAim = null;
      }
    };
    window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', up);
    $('skillBtn').addEventListener('pointerdown', (e) => {
      e.stopPropagation();
      this.audio.unlock();
      this.world?.useSkill();
    });
    $('pauseBtn').addEventListener('click', () => this.pause());
    window.addEventListener('keydown', (e) => {
      this.keys.add(e.key.toLowerCase());
      if (e.key === ' ') { e.preventDefault(); this.audio.unlock(); if (this.state === 'play') this.world?.useSkill(); else if (this.state === 'panela' && this.panela?.drop()) this.audio.play('drop'); }
      if (e.key === 'Escape' || e.key.toLowerCase() === 'p') { if (this.state === 'play') this.pause(); else if (this.state === 'pause') this.resume(); }
    });
    window.addEventListener('keyup', (e) => this.keys.delete(e.key.toLowerCase()));
  }

  applyInput(w: World): void {
    if (this.bot) return;
    let x = 0;
    let y = 0;
    const k = this.keys;
    if (k.has('arrowleft') || k.has('a')) x -= 1;
    if (k.has('arrowright') || k.has('d')) x += 1;
    if (k.has('arrowup') || k.has('w')) y -= 1;
    if (k.has('arrowdown') || k.has('s')) y += 1;
    if (this.stick) {
      const dx = this.stick.x - this.stick.sx;
      const dy = this.stick.y - this.stick.sy;
      const d = Math.hypot(dx, dy);
      const R = 70;
      if (d > R) {
        // the base follows a finger that goes past the edge (no dead stick)
        this.stick.sx = this.stick.x - (dx / d) * R;
        this.stick.sy = this.stick.y - (dy / d) * R;
        const st = $('stick');
        st.style.left = `${this.stick.sx}px`;
        st.style.top = `${this.stick.sy}px`;
      }
      const m = Math.min(1, d / R);
      if (d > 6) { x = (dx / d) * m; y = (dy / d) * m; }
      const kn = $('knob');
      const kx = d > 0 ? (dx / d) * Math.min(d, R) : 0;
      const ky = d > 0 ? (dy / d) * Math.min(d, R) : 0;
      kn.style.transform = `translate(${kx}px, ${ky}px)`;
    }
    w.input.x = x;
    w.input.y = y;
  }

  // ------------------------------------------------------------------ flow

  startRun(): void {
    const seed = FIXED_SEED ?? Math.floor(Math.random() * 1e9);
    const start = T.mini.start + this.bonus;
    this.tut = new Tutorial(!BOT && (Q.has('tutorial') || !load('tutorialDone', 0)));
    this.world = new World(seed, JUMP_MINIS || start);
    for (let f = 1; f < JUMP_FASE; f++) this.world.nextFase();
    this.panela = null;
    if (this.pv) { this.pv.root.destroy({ children: true }); this.pv = null; }
    this.root.removeChildren();
    this.wv.reset();
    this.wv.camY = this.world.isBoss ? this.world.arenaY + 60 : this.world.hero.y - this.vh * 0.15;
    this.root.addChild(this.wv.root);
    this.lastGalera = start;
    this.faseKills = 0;
    this.faseStartTime = 0;
    this.runs++;
    save('runs', this.runs);
    this.setState('play');
  }

  setState(s: State): void {
    this.state = s;
    this.music();
    const playing = s === 'play' || s === 'pause' || s === 'cards' || s === 'faseDone' || s === 'dead' || s === 'won';
    $('hud').classList.toggle('hidden', !playing);
    $('skillBtn').classList.toggle('hidden', s !== 'play');
    if (s !== 'play') { this.stick = null; $('stick').classList.add('hidden'); }
    if (s !== 'play' && s !== 'panela') this.showHint(null);
    if (s === 'play' || s === 'panela') this.hideScreen();
  }

  /** pick the music for the current screen; overlays muffle it */
  music(): void {
    const s = this.state;
    const w = this.world;
    if (s === 'title' || s === 'loading') this.audio.track('f1');
    else if (s === 'panela' || s === 'result' || s === 'panelaIntro') this.audio.track('panela');
    else if (w) this.audio.track(w.isBoss ? 'boss' : (['f1', 'f2', 'f3'] as const)[Math.min(2, w.fase)]);
    this.audio.muffle(s !== 'play' && s !== 'panela');
  }

  screen(html: string, clear = false): HTMLElement {
    const sc = $('screen');
    sc.innerHTML = html;
    sc.classList.remove('hidden');
    sc.classList.toggle('clear', clear);
    return sc;
  }

  hideScreen(): void {
    $('screen').classList.add('hidden');
  }

  on(sel: string, fn: () => void): void {
    document.querySelectorAll<HTMLElement>(sel).forEach((el) => el.addEventListener('click', () => { this.audio.unlock(); this.audio.play('card'); fn(); }));
  }

  title(): void {
    this.state = 'title';
    this.music();
    $('hud').classList.add('hidden');
    $('skillBtn').classList.add('hidden');
    const bonus = this.bonus > 0 ? `<p>Bônus da última Panela: <b style="color:#7dff9a">+${this.bonus} Mini Quiabos</b></p>` : '';
    this.screen(`
      <div class="title">
        <h1 class="logo txt">QUIABO<small>a galera</small></h1>
        <span class="spr hero" id="titleHero"></span>
        <div class="help">
          <div><i>☝</i>Arraste o dedo para guiar o Quiabo Mocassim.</div>
          <div><i>⚔</i>A galera de Mini Quiabos briga sozinha: ela é sua arma e sua vida.</div>
          <div><i>×2</i>Escolha portais e abra gaiolas para a galera crescer.</div>
          <div><i>!</i>Toque LANÇAR para arremessar minis nos Maxixes.</div>
        </div>
        ${bonus}
        <button class="btn" id="play">JOGAR</button>
        <div class="toggles">
          <button class="toggle ${this.audio.musicOn ? '' : 'off'}" id="tMusic">Música</button>
          <button class="toggle ${this.audio.sfxOn ? '' : 'off'}" id="tSfx">Sons</button>
        </div>
        ${this.best > 0 ? `<p style="margin-top:14px">Melhor Panela: ${PIECE_NAMES[this.best]}</p>` : ''}
        ${load('tutorialDone', 0) ? '<button class="again" id="tutAgain">Rever as dicas na próxima partida</button>' : ''}
      </div>`, true);
    cssFrame($('titleHero'), 'hero_actions', 3);
    this.on('#play', () => this.startRun());
    this.on('#tutAgain', () => { save('tutorialDone', 0); this.startRun(); });
    this.toggles();
  }

  toggles(): void {
    $('tMusic')?.addEventListener('click', (e) => { this.audio.unlock(); this.audio.setMusic(!this.audio.musicOn); (e.target as HTMLElement).classList.toggle('off', !this.audio.musicOn); });
    $('tSfx')?.addEventListener('click', (e) => { this.audio.unlock(); this.audio.setSfx(!this.audio.sfxOn); (e.target as HTMLElement).classList.toggle('off', !this.audio.sfxOn); });
  }

  pause(): void {
    if (this.state !== 'play') return;
    this.setState('pause');
    this.screen(`
      <div class="card">
        <h1 class="txt">Pausado</h1>
        <button class="btn" id="resume">Continuar</button>
        <div class="toggles">
          <button class="toggle ${this.audio.musicOn ? '' : 'off'}" id="tMusic">Música</button>
          <button class="toggle ${this.audio.sfxOn ? '' : 'off'}" id="tSfx">Sons</button>
        </div>
        <button class="btn alt" id="restart">Recomeçar o mapa</button>
        <button class="btn alt" id="menu">Menu</button>
      </div>`);
    this.on('#resume', () => this.resume());
    this.on('#restart', () => this.startRun());
    this.on('#menu', () => this.title());
    this.toggles();
  }

  resume(): void {
    this.setState('play');
  }

  showCards(w: World): void {
    this.setState('cards');
    const cards = w.cards!;
    this.screen(`
      <div class="card cards">
        <h1 class="txt">Subiu de nível!</h1>
        <p>Nível ${w.level}. Escolha um poder para a galera:</p>
        ${cards.map((c, i) => `
          <button class="pick" data-i="${i}">
            <span class="dot" style="background:${c.color}">${['✊', '+', '»', '✸', '◆', '↟', '⊕', '~'][['socao', 'reforco', 'vento', 'abraco', 'blindado', 'turbo', 'ima', 'gingado'].indexOf(c.id)] ?? '★'}</span>
            <div><b>${c.name}${w.picked[c.id] ? ` <small>nível ${w.picked[c.id] + 1}</small>` : ''}</b><span>${c.desc}</span></div>
          </button>`).join('')}
      </div>`);
    document.querySelectorAll<HTMLElement>('.pick').forEach((el) => el.addEventListener('click', () => {
      this.audio.play('card');
      w.pickCard(Number(el.dataset.i));
      this.setState('play');
    }));
  }

  showFaseDone(w: World): void {
    this.setState('faseDone');
    const next = w.fase + 1 < MAP.length ? `Próxima: ${MAP[w.fase + 1].name}` : 'Próxima: o chefão, Jiló Rei!';
    const kills = w.stats.kills - this.faseKills;
    const time = w.faseTime;
    this.screen(`
      <div class="card">
        <h1 class="txt">Fase ${w.fase + 1} completa!</h1>
        <h2>${w.def.name}</h2>
        <div class="stats">
          <div><b>${w.minis.length}</b><span>Mini Quiabos na galera</span></div>
          <div><b>${kills}</b><span>Maxixes derrotados</span></div>
          <div><b>${Math.floor(time / 60)}:${String(Math.floor(time % 60)).padStart(2, '0')}</b><span>tempo da fase</span></div>
          <div><b>${w.level}</b><span>nível da galera</span></div>
        </div>
        <p>${next}</p>
        <button class="btn" id="next">Continuar</button>
      </div>`);
    const go = () => {
      this.faseKills = w.stats.kills;
      w.nextFase();
      this.wv.reset();
      this.wv.camY = w.isBoss ? w.arenaY + 60 : w.hero.y - this.vh * 0.15;
      this.setState('play');
    };
    this.on('#next', go);
    if (this.bot) this.waitT = 1.2;
  }

  showDead(w: World): void {
    this.setState('dead');
    this.screen(`
      <div class="card">
        <h1 class="txt" style="color:#ff6b6b">A galera caiu!</h1>
        <h2>Fase ${w.fase + 1} · ${w.def.name}</h2>
        <div class="stats">
          <div><b>${w.stats.peak}</b><span>maior galera</span></div>
          <div><b>${w.stats.kills}</b><span>Maxixes derrotados</span></div>
        </div>
        <p>Dica: deixe a galera na frente e use o LANÇAR nos grupos grandes.</p>
        <button class="btn" id="again">Tentar de novo</button>
        <button class="btn alt" id="menu">Menu</button>
      </div>`);
    this.on('#again', () => this.startRun());
    this.on('#menu', () => this.title());
  }

  showWon(w: World): void {
    this.setState('won');
    const n = w.minis.length;
    const pieces = Math.max(T.panela.minPieces, Math.min(T.panela.maxPieces, Math.round(n / T.panela.perPiece)));
    this.screen(`
      <div class="card">
        <h1 class="txt">Vitória!</h1>
        <h2>O Jiló Rei caiu</h2>
        <div class="stats">
          <div><b>${n}</b><span>sobreviventes</span></div>
          <div><b>${w.stats.kills}</b><span>Maxixes derrotados</span></div>
          <div><b>${Math.floor(w.time / 60)}:${String(Math.floor(w.time % 60)).padStart(2, '0')}</b><span>tempo total</span></div>
          <div><b>${w.level}</b><span>nível da galera</span></div>
        </div>
        <p><b style="color:#ffd23f">Hora da Panela da Galera!</b> Os ${n} Mini Quiabos que sobraram viram <b>${pieces} peças</b>. Solte peças iguais juntas para elas se fundirem e evoluírem. Cuidado com os Maxixes infiltrados.</p>
        <p>A maior peça que você fizer vira bônus de galera no próximo mapa.</p>
        <button class="btn" id="cook">Cozinhar!</button>
      </div>`);
    this.on('#cook', () => this.startPanela());
    if (this.bot) this.waitT = 1.5;
  }

  startPanela(): void {
    const w = this.world!;
    this.panela = new Panela(w.seed, w.minis.length, 3);
    this.root.removeChildren();
    this.pv = new PanelaView(this.app.renderer);
    this.pv.setSize(this.vh);
    this.root.addChild(this.pv.root);
    this.setState('panela');
    this.screen(`<div class="panela-hud"><b id="pScore">0 pontos</b><span id="pLeft"></span></div><div class="next-label txt" style="top:${(this.vh - H) / 2 + 200}px">próxima</div>`, true);
    $('screen').style.pointerEvents = 'none';
  }

  showResult(p: Panela): void {
    this.setState('result');
    $('screen').style.pointerEvents = '';
    const t = p.maxTier;
    this.bonus = p.bonus;
    save('bonus', this.bonus);
    const record = t > this.best;
    if (record) { this.best = t; save('best', t); }
    this.screen(`
      <div class="card">
        <h1 class="txt">${p.overflow ? 'Transbordou!' : 'Panela pronta!'}</h1>
        <p>Maior peça${record ? ' (novo recorde!)' : ''}:</p>
        <img class="piece" src="merge/piece_0${t}.png" alt="">
        <h2>${PIECE_NAMES[t]}</h2>
        <div class="stats">
          <div><b>${p.score}</b><span>pontos</span></div>
          <div><b>${p.merges}</b><span>fusões</span></div>
        </div>
        <p class="bonus txt">${p.bonus > 0 ? `+${p.bonus} Mini Quiabos no próximo mapa` : 'Sem bônus desta vez'}</p>
        <button class="btn" id="again">Jogar de novo (${T.mini.start + p.bonus} minis)</button>
        <button class="btn alt" id="menu">Menu</button>
      </div>`);
    this.on('#again', () => this.startRun());
    this.on('#menu', () => this.title());
  }

  // ------------------------------------------------------------------ frame

  tick(dtReal: number): void {
    const dt = Math.min(0.1, dtReal);
    const w = this.world;
    if (w && this.state !== 'panela' && this.state !== 'result' && this.state !== 'panelaIntro' && this.state !== 'title') {
      if (this.state === 'play') {
        this.applyInput(w);
        this.acc += dt * SPEED;
        let n = 0;
        while (this.acc >= DT && n < 40) {
          if (this.bot) this.bot.update(w);
          w.step(DT);
          this.acc -= DT;
          n++;
          if (w.mode !== 'play') {
            if (this.bot && w.mode === 'cards') { this.bot.update(w); continue; }
            this.acc = 0;
            break;
          }
        }
      }
      this.events(w, w.events);
      w.events.length = 0;
      if (this.state === 'play' && this.tut.update(w, dt) && !load('tutorialDone', 0)) save('tutorialDone', 1);
      this.showHint(this.state === 'play' ? this.tut.hint : null);
      this.wv.render(w, dt);
      this.hud(w);
      if (this.state === 'play') {
        if (w.mode === 'cards') this.showCards(w);
        else if (w.mode === 'faseDone') this.showFaseDone(w);
        else if (w.mode === 'dead') this.showDead(w);
        else if (w.mode === 'won') this.showWon(w);
      }
      if (this.bot && this.waitT > 0) {
        this.waitT -= dt;
        if (this.waitT <= 0) document.querySelector<HTMLElement>('#next, #cook')?.click();
      }
    } else if (this.state === 'panela' && this.panela && this.pv) {
      const p = this.panela;
      if (this.bot) this.bot.panela(p);
      if (this.panelaAim !== null) p.aim(this.panelaAim);
      this.acc += dt * SPEED;
      let n = 0;
      while (this.acc >= DT && n < 40) { p.step(DT); this.acc -= DT; n++; }
      for (const e of p.events) {
        if (e.t === 'merge') this.audio.play('merge', [0, 2, 4, 7, 9, 12, 14, 16, 19][e.v] ?? 0);
        else if (e.t === 'legend') this.audio.play('legend');
        else if (e.t === 'pop') this.audio.play('pop');
      }
      this.pv.consume(p.events);
      p.events.length = 0;
      this.pv.render(p, dt);
      this.showHint(this.tut.panela(p, dt));
      const sc = $('pScore');
      if (sc) { sc.textContent = `${p.score} pontos`; $('pLeft').textContent = `${p.queue.length} peças restantes · maior: ${PIECE_NAMES[p.maxTier]}`; }
      if (p.done) {
        this.waitT += dt;
        if (this.waitT > 1.3) { this.waitT = 0; this.showResult(p); }
      }
    }
  }

  events(w: World, evs: GameEvent[]): void {
    this.wv.consume(w, evs);
    const a = this.audio;
    for (const e of evs) {
      switch (e.t) {
        case 'pop': a.play(e.kind === 'big' ? 'popBig' : 'pop'); break;
        case 'miniDie': a.play('mini'); break;
        case 'recruit': a.play('recruit'); break;
        case 'portal': a.play(e.good ? 'portalGood' : 'portalBad'); break;
        case 'cage': a.play('cage'); break;
        case 'levelUp': a.play('level'); break;
        case 'skill': a.play('skill'); break;
        case 'skillLand': a.play('boom'); break;
        case 'stomp': a.play('stomp'); break;
        case 'roar': a.play('roar'); break;
        case 'heroHit': a.play('hurt'); break;
        case 'ambush': a.play('alarm'); this.banner('EMBOSCADA!', 'Maxixes por todos os lados', true); break;
        case 'bossIntro': a.play('roar'); this.banner('JILÓ REI', 'Derrube o rei com a galera!', true); break;
        case 'bossDie': a.play('boom'); a.play('win'); break;
        case 'faseStart': this.banner(`FASE ${e.v}`, e.s ?? ''); break;
        case 'faseDone': a.play('coin'); break;
        case 'lose': a.play('lose'); break;
      }
    }
    const near = w.enemies.filter((e) => e.aggro && Math.abs(e.y - w.hero.y) < 600).length;
    a.intensity += (Math.min(1, near / 14) - a.intensity) * 0.04;
    a.update();
  }

  showHint(h: Hint | null): void {
    const id = h ? h.id + h.text : '';
    this.wv.hints = h ? [h.target, h.target2].filter((t): t is { x: number; y: number } => !!t) : [];
    if (id === this.hintId) return;
    this.hintId = id;
    const box = $('hint');
    const hand = $('hand');
    box.classList.toggle('hidden', !h);
    hand.className = h?.hand ? `hand ${h.hand}` : 'hand hidden';
    $('skillBtn').classList.toggle('pulse', !!h?.pulseSkill);
    if (h) {
      box.textContent = h.text;
      box.style.animation = 'none';
      void box.offsetWidth;
      box.style.animation = '';
    }
  }

  banner(title: string, sub: string, danger = false): void {
    const b = $('banner');
    b.classList.remove('hidden', 'danger');
    void b.offsetWidth;
    b.classList.toggle('danger', danger);
    b.querySelector('b')!.textContent = title;
    b.querySelector('span')!.textContent = sub;
    b.style.animation = 'none';
    void b.offsetWidth;
    b.style.animation = '';
    b.querySelector('b')!.className = 'txt';
    b.querySelector('span')!.className = 'txt';
  }

  hud(w: World): void {
    const g = $('galera');
    const n = w.minis.length;
    if (n !== this.lastGalera) {
      g.textContent = String(n);
      if (n > this.lastGalera) { g.classList.remove('bump'); void g.offsetWidth; g.classList.add('bump'); }
      this.lastGalera = n;
    }
    $('faseBox').classList.toggle('hidden', w.isBoss);
    $('bossBox').classList.toggle('hidden', !w.isBoss);
    if (w.isBoss && w.boss) $('bossHp').style.width = `${(w.boss.hp / w.boss.max) * 100}%`;
    else {
      $('faseName').textContent = `Fase ${w.fase + 1} · ${w.def.name}`;
      $('faseProg').style.width = `${Math.min(100, (w.progress / w.faseLength) * 100)}%`;
    }
    $('xpBar').style.width = `${(w.xp / w.xpNext) * 100}%`;
    $('lvl').textContent = `Nv ${w.level}`;
    const cd = w.skillT / (T.skill.cooldown * w.mods.skillCd);
    const btn = $('skillBtn');
    btn.classList.toggle('cooldown', cd > 0 || n < T.skill.min);
    $('skillRing').style.background = cd > 0 ? `conic-gradient(rgba(27,13,38,.65) ${cd * 360}deg, transparent 0)` : 'none';
  }
}

const game = new Game();
(window as unknown as { __game: Game }).__game = game;   // for debugging in the console
game.start();
void ART;
