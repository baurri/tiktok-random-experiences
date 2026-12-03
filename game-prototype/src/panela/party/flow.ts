import type { Audio } from '../audio.ts';
import type { Kids } from '../kids.ts';
import { baseUrl, download, galeraCardImage, galeraText, shareNative, whatsappUrl, type GaleraSummary } from '../share.ts';
import { NAMES } from '../sim/rules.ts';
import { store } from '../store.ts';
import { pieceSrc } from '../themes.ts';
import { $, esc, fmt, modal } from '../ui.ts';
import type { PotView } from '../view/potView.ts';
import { PartyBots } from './bots.ts';
import { CARDS, METER, SELF_NAMED, type CardId } from './cards.ts';
import { COLOR_CSS, COLOR_NAMES, PARTY, type Match, type Note, type PartySetup, type Play } from './match.ts';
import { PartyView } from './view.ts';

/**
 * The screens and the flow of the Panela da Galera around a Match (party/match.ts): the first-time
 * explainer (four pictures, a few words each), the setup (2 to 6 players, names, colors, "Cartas",
 * "Empilhar +2"), the hand-off card between turns (full screen in the next player's color: what is
 * coming at them, the Não! and the stacking, their cards, "Tô pronto"), the HUD over the pot (whose turn, burns, cards),
 * the card tray, the big effect of every card played (someone may be filming), the burn, and the end
 * screen with the ranking, the fun stats, "Revanche" and "Compartilhar". The Game (main.ts) owns the
 * pot's view and the frame loop and asks this class when the match may step.
 */

export interface Host {
  audio: Audio;
  kids: Kids;
  showScreen(html: string, clear?: boolean): HTMLElement;
  hideScreen(): void;
  on(sel: string, fn: () => void): void;
  menu(): void;
  /** start a match with this setup (the Game makes the pot's view and calls attach) */
  playGalera(setup: PartySetup): void;
  /** the end screen is up (the game stops counting it as play) */
  ended(): void;
}

/** handoff: the hand-off card is up; turn: playing; fx: a card's effect (the match waits); pick: a
 *  target or the Coringa's piece is being chosen; wait: the turn ended, the next card comes soon */
type Mode = 'off' | 'handoff' | 'turn' | 'fx' | 'pick' | 'wait' | 'end';

const MAXIXE_IMG = 'merge/piece_09.png';
const SPOON_SVG = `<svg viewBox="-30 -70 60 140" class="spoon" aria-hidden="true"><rect x="-7" y="-68" width="14" height="80" rx="7" fill="#c98a4b" stroke="#1b0d26" stroke-width="5"/><ellipse cx="0" cy="34" rx="22" ry="30" fill="#c98a4b" stroke="#1b0d26" stroke-width="5"/><ellipse cx="0" cy="38" rx="13" ry="19" fill="#8f5a2a"/></svg>`;
/** a name left empty is the player's color ("Verde", "Roxo"...): nobody's gender is guessed */
const OLD_DEFAULT = /^Jogador \d$/;

const randomSeed = () => Math.floor(Math.random() * 4294967295) >>> 0;
const burnsHtml = (n: number) => `${'<i class="on">🔥</i>'.repeat(n)}${'<i>🔥</i>'.repeat(Math.max(0, PARTY.burns - n))}`;

/** the tempero meter as METER notches, n of them filled (full: it glows, a card is waiting) */
function meterHtml(n: number): string {
  return `<span class="meter ${n >= METER ? 'full' : ''}" aria-label="${n} de ${METER}">${Array.from({ length: METER }, (_, i) => `<b class="${i < n ? 'on' : ''}"></b>`).join('')}</span>`;
}

/** a card as HTML: k: its index in the hand (a button); off: why it cannot be played now. A big
 *  symbol and a one-word name (none when the symbol is the name: +2, +4, NÃO!) */
function cardHtml(c: CardId, k = -1, off = '', size = ''): string {
  const d = CARDS[c];
  const sym = c === 'mais2' || c === 'mais4' ? `<img src="${MAXIXE_IMG}" alt=""><b>${d.sym}</b>`
    : c === 'coringa' ? `<img src="${pieceSrc(0)}" alt="" class="wild"><b>?</b>`
      : c === 'colher' ? SPOON_SVG : `<b>${d.sym}</b>`;
  const tag = k >= 0 ? 'button' : 'div';
  const named = !SELF_NAMED.has(c);
  return `<${tag} class="gcard ${size} ${off ? 'off' : ''} ${named ? '' : 'bare'} c-${c}" style="--cc:${d.color}" ${k >= 0 ? `data-k="${k}" aria-label="${d.name}: ${d.text}${off ? ` (${off})` : ''}"` : ''}>
    <span class="g-sym">${sym}</span>${named ? `<span class="g-name">${d.name}</span>` : ''}${off ? `<small>${off}</small>` : ''}</${tag}>`;
}

export class Galera {
  match: Match | null = null;
  mode: Mode = 'off';
  private host: Host;
  private pv: PartyView | null = null;
  /** autoplay (?bot=1&mode=galera): robots play every seat */
  private bots: PartyBots | null = null;
  private botT = 0;
  private waitT = 0;
  private fxT = 0;
  private fxThen: (() => void) | null = null;
  private hudKey = '';
  private trayKey = '';
  private pendKey = '';
  private t0 = 0;
  private earned: { who: number; card: CardId; combo: boolean } | null = null;
  /** a notch of the current player's meter just filled (the chip's meter pops once) */
  private meterPop: '' | 'one' | 'full' = '';
  private setupState: { n: number; cards: boolean; stack: boolean; colors: number[]; names: string[] } | null = null;

  constructor(host: Host) {
    this.host = host;
  }

  // ------------------------------------------------------------------ menu, explainer, setup

  /** "Panela da Galera" on the menu: the explainer the first time, then the setup */
  entry(): void {
    if (!store.get('galeraIntro', false)) this.explainer(() => { store.set('galeraIntro', true); this.setup(); });
    else this.setup();
  }

  /** the whole game in four pictures and a few words each (it is a party game, not an RPG) */
  private bullets(): string {
    return `<ul class="g-bullets">
        <li><i>📱</i><span>1 peça e passa</span></li>
        <li><i>🔥</i><span>Passou da linha: queimou!</span></li>
        <li><i>🏆</i><span>Quem queimar menos vence</span></li>
        <li>${cardHtml('mais2', -1, '', 'tiny')}<span>Combo ou ${METER} fusões: carta</span></li>
      </ul>`;
  }

  explainer(then: () => void): void {
    this.host.showScreen(`
      <div class="card galera-intro">
        <h1 class="txt">Panela da Galera</h1>
        ${this.bullets()}
        <button class="btn" id="gBora">Bora!</button>
      </div>`);
    this.host.on('#gBora', then);
  }

  /** the rules with every card ("Como jogar"): each card and its 2–4 word hint */
  rules(): Promise<unknown> {
    return modal(`
      <h1 class="txt">Panela da Galera</h1>
      ${this.bullets()}
      <div class="g-rules">${(Object.keys(CARDS) as CardId[]).map((c) => `<div>${cardHtml(c, -1, '', 'tiny')}<p><b>${CARDS[c].name}</b>${CARDS[c].text}</p></div>`).join('')}</div>
      <p class="small">1 carta na mão · use pra ganhar outra</p>
      <button class="btn" id="mOk">Entendi</button>`, (root, close) => root.querySelector('#mOk')!.addEventListener('click', () => close()));
  }

  setup(): void {
    const kids = this.host.kids.on;
    const o = store.get('galeraOpts', { n: 4, cards: true, stack: true, colors: [0, 1, 2, 3, 4, 5] });
    const saved = store.get<string[]>('galeraNames', []);
    const colors = Array.isArray(o.colors) && o.colors.length === 6 && new Set(o.colors).size === 6 ? [...o.colors] : [0, 1, 2, 3, 4, 5];
    this.setupState ??= {
      n: Math.max(2, Math.min(6, Number(o.n) || 4)), cards: o.cards !== false, stack: o.stack !== false, colors,
      names: Array.from({ length: 6 }, (_, i) => (kids ? COLOR_NAMES[colors[i]] : typeof saved[i] === 'string' && !OLD_DEFAULT.test(saved[i]) ? saved[i] : '')),
    };
    this.renderSetup();
  }

  private renderSetup(): void {
    const s = this.setupState!;
    const kids = this.host.kids.on;
    const rows = Array.from({ length: s.n }, (_, i) => {
      const c = s.colors[i];
      // the avatar is a button (its ↻ badge says it changes); the name is typed in place
      return `<div class="g-player" style="--pc:${COLOR_CSS[c]}">
        <button class="g-avatar" data-i="${i}" aria-label="Trocar a cor"><img src="${pieceSrc(c)}" alt="${COLOR_NAMES[c]}"><i aria-hidden="true">↻</i></button>
        ${kids ? `<b class="g-kidname">${COLOR_NAMES[c]}</b>` : `<input data-i="${i}" maxlength="12" value="${esc(s.names[i])}" placeholder="${COLOR_NAMES[c]}" aria-label="Nome ${i + 1}">`}
      </div>`;
    }).join('');
    this.host.showScreen(`
      <div class="card galera-setup">
        <h1 class="txt">Panela da Galera</h1>
        <div class="seg-row g-count" aria-label="Quantas pessoas"><i class="seg-ico" aria-hidden="true">👥</i>${[2, 3, 4, 5, 6].map((n) => `<button data-n="${n}" class="${n === s.n ? 'on' : ''}">${n}</button>`).join('')}</div>
        <div class="g-players">${rows}</div>
        <div class="g-switches">
          <button class="g-switch ${s.cards ? 'on' : ''}" id="gCards" aria-pressed="${s.cards}"><i></i>Cartas</button>
          <button class="g-switch ${s.cards && s.stack ? 'on' : ''}" id="gStack" aria-pressed="${s.cards && s.stack}" ${s.cards ? '' : 'disabled'}><i></i>Empilhar +2</button>
        </div>
        <button class="btn" id="gGo">Começar</button>
        <div class="row">
          <button class="btn alt" id="gRules">Regras</button>
          <button class="btn alt" id="gBack">Voltar</button>
        </div>
      </div>`);
    const root = $('screen');
    const keep = () => root.querySelectorAll<HTMLInputElement>('.g-player input').forEach((el) => { s.names[Number(el.dataset.i)] = el.value; });
    root.querySelectorAll<HTMLElement>('.g-count button').forEach((b) => b.addEventListener('click', () => {
      keep();
      this.host.audio.play('card');
      s.n = Number(b.dataset.n);
      this.renderSetup();
    }));
    root.querySelectorAll<HTMLElement>('.g-avatar').forEach((b) => b.addEventListener('click', () => {
      keep();
      this.host.audio.play('tap');
      // the next color nobody in the round is using (the unused ones wait at the end of the list)
      const i = Number(b.dataset.i);
      const used = new Set(s.colors.slice(0, s.n));
      let c = s.colors[i];
      for (let k = 1; k <= 6; k++) { const t = (s.colors[i] + k) % 6; if (!used.has(t)) { c = t; break; } }
      const j = s.colors.indexOf(c);
      s.colors[j] = s.colors[i];
      s.colors[i] = c;
      if (kids) s.names = s.colors.map((x) => COLOR_NAMES[x]);
      this.renderSetup();
    }));
    root.querySelectorAll<HTMLInputElement>('.g-player input').forEach((el) => el.addEventListener('input', () => { s.names[Number(el.dataset.i)] = el.value; }));
    this.host.on('#gCards', () => { keep(); s.cards = !s.cards; this.renderSetup(); });
    this.host.on('#gStack', () => { keep(); s.stack = !s.stack; this.renderSetup(); });
    this.host.on('#gRules', () => { keep(); void this.rules(); });
    this.host.on('#gBack', () => { keep(); this.host.menu(); });
    this.host.on('#gGo', () => {
      keep();
      const clean = (v: string, d: string) => v.replace(/[<>]/g, '').trim().slice(0, 12) || d;
      const names = Array.from({ length: s.n }, (_, i) => (kids ? COLOR_NAMES[s.colors[i]] : clean(s.names[i], COLOR_NAMES[s.colors[i]])));
      store.set('galeraOpts', { n: s.n, cards: s.cards, stack: s.stack, colors: s.colors });
      if (!kids) store.set('galeraNames', s.names.map((v) => clean(v, '')));
      this.host.playGalera({ names, colors: s.colors.slice(0, s.n), cards: s.cards, stack: s.cards && s.stack, seed: randomSeed() });
    });
  }

  // ------------------------------------------------------------------ a match

  /** a match begins on this view (bots: robots play every seat) */
  attach(m: Match, view: PotView, bots: boolean): void {
    this.detach();
    this.match = m;
    this.pv = new PartyView(view);
    this.bots = bots ? new PartyBots('good', m.setup.seed) : null;
    this.t0 = performance.now();
    this.hudKey = this.trayKey = this.pendKey = '';
    this.earned = null;
    $('party').classList.remove('hidden');
    $('partyFx').classList.remove('hidden');
    this.renderHud();
    this.showHandoff();
  }

  /** leaving the match (menu, a new game) */
  detach(): void {
    this.match = null;
    this.mode = 'off';
    this.pv?.destroy();
    this.pv = null;
    this.fxThen = null;
    $('party')?.classList.add('hidden');
    const fx = $('partyFx');
    if (fx) fx.innerHTML = '';
    $('screen').classList.remove('galera');
  }

  /** the match may step now (a turn is on: not a hand-off card, an effect or a picker) */
  live(): boolean {
    const p = this.match?.phase;
    return this.mode === 'turn' && (p === 'aim' || p === 'settle' || p === 'burn');
  }

  /** a person may aim and drop now */
  canAim(): boolean {
    return this.live() && this.match!.phase === 'aim' && !this.bots;
  }

  /** the game came back from the pause menu: the hand-off card again, if it was up */
  resumed(): void {
    if (this.mode === 'handoff') this.showHandoff();
    else if (this.mode === 'end') this.showEnd();
    else if (this.mode === 'pick') this.mode = 'turn';
  }

  /** autoplay, every fixed step of a turn: the robot may play a card (the match waits for its effect) */
  botStep(): void {
    if (!this.bots || !this.match || !this.live()) return;
    const play = this.bots.step(this.match);
    if (play) this.showPlay(play, () => { this.mode = 'turn'; });
  }

  /** every frame, after the match stepped: effects, the HUD, the next screen */
  frame(dt: number): void {
    const m = this.match;
    if (!m) return;
    for (const e of m.notes) this.note(e, m);
    m.notes.length = 0;
    this.pv?.frame(m, dt);
    this.renderHud();
    this.renderPending();
    this.renderTray();
    if (this.mode === 'fx') {
      this.fxT -= dt;
      if (this.fxT <= 0) {
        $('partyFx').innerHTML = '';
        const then = this.fxThen;
        this.fxThen = null;
        if (then) then(); else this.mode = 'turn';
      }
    } else if (this.mode === 'turn' && (m.phase === 'ready' || m.phase === 'over')) {
      // the turn ended: the card earned shows, then the hand-off (or the end screen)
      this.mode = 'wait';
      this.waitT = m.phase === 'over' ? 2.6 : this.earned ? 1.6 : 0.7;
      if (this.earned) this.showEarned(this.earned.who, this.earned.card, this.earned.combo);
      this.earned = null;
    } else if (this.mode === 'wait') {
      this.waitT -= dt;
      if (this.waitT <= 0) {
        $('partyFx').innerHTML = '';
        if (m.phase === 'over') this.showEnd(); else this.showHandoff();
      }
    } else if (this.mode === 'handoff' && this.bots) {
      // autoplay: the robot answers the hand-off card after a moment
      this.botT -= dt;
      if (this.botT <= 0) {
        this.botT = 1.1;
        const r = this.bots.react(m);
        if (r === 'start') this.beginTurn();
        else if (r === 'pass') this.showHandoff();
        else this.showPlay(r, () => this.showHandoff());
      }
    }
  }

  /** what the match did: sounds, effects, the burn overlay */
  private note(e: Note, m: Match): void {
    const a = this.host.audio;
    this.pv?.note(e, m);
    switch (e.t) {
      case 'cancel': a.play('pop'); a.play('coin', 4); break;
      case 'maxixes': a.play('roar'); break;
      case 'heavy': a.play('feast'); break;
      case 'earn': this.earned = { who: e.who, card: e.card, combo: e.combo }; break;
      case 'meter': this.meterPop = e.full ? 'full' : 'one'; if (e.full) a.play('coin', 6); break;
      case 'burn': {
        a.play('over');
        a.play('feast');
        const p = m.players[e.who];
        // one word, who, and the burns lighting up one by one (the third one ends the match)
        this.overlay(`<div class="gfx burn" style="--pc:${COLOR_CSS[p.color]}">
          <div class="gfx-big">QUEIMOU!</div>
          <div class="gfx-who"><img src="${pieceSrc(p.color)}" alt="">${esc(p.name)}</div>
          <div class="gfx-burns" aria-label="${e.burns} de ${PARTY.burns}">${Array.from({ length: PARTY.burns }, (_, i) => `<i class="${i < e.burns ? 'on' : ''} ${i === e.burns - 1 ? 'new' : ''}"><b>🔥</b></i>`).join('')}</div>
        </div>`);
        break;
      }
      case 'vent': {
        a.play('save');
        const g = $('partyFx').querySelector('.gfx.burn');
        if (g && m.phase !== 'over') {
          g.classList.add('out');
          setTimeout(() => { if (this.mode === 'turn' && $('partyFx').querySelector('.gfx.burn.out')) $('partyFx').innerHTML = ''; }, 380);
        }
        break;
      }
      default: break;
    }
  }

  // ------------------------------------------------------------------ the hand-off card

  private showHandoff(): void {
    const m = this.match;
    if (!m) return;
    this.mode = 'handoff';
    this.botT = 1.4;
    $('partyFx').innerHTML = '';
    const me = m.me;
    const color = COLOR_CSS[me.color];
    const first = m.turns === 0 && m.cur === m.first;
    const next = m.players[m.next()];
    // what is coming at you: the card that did it, the Maxixes as pictures, the answers as buttons
    let attack = '';
    if (m.skipped()) {
      attack = `<div class="h-attack skipped">
          <div class="h-what">${cardHtml('pula', -1, '', 'mid')}<b class="h-big">PULOU A VEZ!</b></div>
          <div class="row">
            ${m.canNo() ? '<button class="btn no" id="hNo">Não!</button>' : ''}
            <button class="btn alt" id="hPass">Passar</button>
          </div>
        </div>`;
    } else {
      const n = m.incomingMaxixes();
      if (n > 0) {
        const icons = Array.from({ length: Math.min(n, 10) }, () => `<img src="${MAXIXE_IMG}" alt="">`).join('');
        attack = `<div class="h-attack">
          <b class="h-big">+${n} ${n === 1 ? 'Maxixe' : 'Maxixes'}!</b>
          <div class="h-icons">${icons}</div>
          <p class="h-tip">Fusão cancela 1</p>
          ${m.canNo() || m.canStack() ? `<div class="row">
            ${m.canNo() ? '<button class="btn no" id="hNo" aria-label="Não! Cancela o ataque">Não!</button>' : ''}
            ${m.canStack() ? `<button class="btn stack" id="hStack">Empilhar +2<small>+${me.incoming.chain + 2} → ${esc(next.name)}</small></button>` : ''}
          </div>` : ''}
        </div>`;
      }
    }
    // your cards, when you have any (no cards: nothing to show)
    const hand = m.setup.cards && me.hand.length
      ? `<div class="h-hand"><div class="h-cards">${me.hand.map((c) => cardHtml(c, -1, '', 'mid')).join('')}</div></div>` : '';
    const sc = this.host.showScreen(`
      <div class="handoff">
        <div class="h-chips">${this.chipsHtml(true)}</div>
        <img class="h-avatar" src="${pieceSrc(me.color)}" alt="">
        <h1 class="txt">${first ? `${esc(me.name)} começa!` : `Vez de ${esc(me.name)}!`}</h1>
        ${attack}
        ${hand}
        ${m.skipped() ? '' : '<button class="btn go" id="hGo">Tô pronto</button>'}
      </div>`);
    sc.classList.add('galera');
    sc.style.setProperty('--pc', color);
    this.host.audio.play('turn');
    this.host.on('#hGo', () => this.beginTurn());
    this.host.on('#hNo', () => { const p = m.useNo(); if (p) this.showPlay(p, () => this.showHandoff()); });
    this.host.on('#hStack', () => { const p = m.stack(); if (p) this.showPlay(p, () => this.showHandoff()); });
    this.host.on('#hPass', () => { m.acceptSkip(); this.showHandoff(); });
  }

  private beginTurn(): void {
    const m = this.match;
    if (!m) return;
    m.startTurn();
    if (m.phase !== 'aim') { this.showHandoff(); return; }
    this.mode = 'turn';
    const sc = $('screen');
    sc.classList.remove('galera');
    this.host.hideScreen();
    this.trayKey = '';
  }

  // ------------------------------------------------------------------ the HUD over the pot

  private chipsHtml(small = false): string {
    const m = this.match!;
    return m.players.map((p, i) => `<div class="chip ${i === m.cur ? 'cur' : ''} ${small ? 'sm' : ''}" style="--pc:${COLOR_CSS[p.color]}">
        <img src="${pieceSrc(p.color)}" alt=""><b>${esc(p.name)}</b>
        <span class="burns">${burnsHtml(p.burns)}</span>
        ${m.setup.cards ? `<span class="hand">${p.hand.map((c) => `<i style="--cc:${CARDS[c].color}"></i>`).join('')}${meterHtml(p.meter.n)}</span>` : ''}
      </div>`).join('');
  }

  private renderHud(): void {
    const m = this.match;
    if (!m) return;
    const nx = m.pot.next;
    const key = `${m.cur}|${m.dir}|${m.players.map((p) => `${p.burns}.${p.hand.join('+')}.${p.meter.n}`).join(',')}|${nx ? nx.tier : 'x'}|${this.mode}`;
    if (key === this.hudKey) return;
    this.hudKey = key;
    const me = m.me;
    $('pTop').innerHTML = `
      <div class="p-turn txt" style="color:${COLOR_CSS[me.color]}">VEZ DE ${esc(me.name.toUpperCase())}${m.n > 2 ? ` <span class="dir">${m.dir > 0 ? '↻' : '↺'}</span>` : ''}</div>
      <div class="p-row"><div class="p-chips">${this.chipsHtml()}</div>
      ${nx ? `<div class="p-next"><img src="${nx.tier < 0 ? MAXIXE_IMG : pieceSrc(nx.tier)}" alt=""><small>próxima</small></div>` : ''}</div>`;
    // a notch just filled on this turn: the current player's meter pops (full: a bigger pop)
    if (this.meterPop) $('pTop').querySelector('.chip.cur .meter')?.classList.add(this.meterPop === 'full' ? 'pop-full' : 'pop');
    this.meterPop = '';
  }

  /** the Maxixes owed this turn (they pop off as fusions cancel them) */
  private renderPending(): void {
    const m = this.match;
    if (!m) return;
    const show = this.mode !== 'handoff' && this.mode !== 'end' && (m.phase === 'aim' || m.phase === 'settle') && (m.pending > 0 || m.stage === 'maxixe');
    const n = m.stage === 'maxixe' ? m.toDrop : m.pending;
    const key = show ? `${m.stage}|${n}` : '';
    if (key === this.pendKey) return;
    const el = $('pPend');
    const fewer = this.pendKey && key && this.pendKey.split('|')[0] === m.stage && Number(this.pendKey.split('|')[1]) > n;
    this.pendKey = key;
    el.classList.toggle('hidden', !show);
    if (!show) return;
    const icons = Array.from({ length: Math.min(n, 10) }, () => `<img src="${MAXIXE_IMG}" alt="">`).join('');
    // the Maxixes as pictures; one short line each (they pop off as fusions cancel them)
    el.innerHTML = m.stage === 'maxixe'
      ? `<b>Solte ${n}</b><div class="p-icons">${icons}</div>`
      : `<b>+${n} depois</b><div class="p-icons">${icons}</div><small>fusão cancela 1</small>`;
    if (fewer) { el.classList.remove('bump'); void el.offsetWidth; el.classList.add('bump'); }
  }

  /** the player's cards at the bottom, playable before the piece drops */
  private renderTray(): void {
    const m = this.match;
    if (!m) return;
    const show = !this.bots && m.setup.cards && (this.mode === 'turn' || this.mode === 'pick') && m.cardsOpen() && m.me.hand.length > 0;
    const key = show ? `${m.cur}|${m.me.hand.join(',')}|${m.players.map((p) => p.burns).join(',')}|${m.pot.scores.join(',')}` : '';
    if (key === this.trayKey) return;
    this.trayKey = key;
    const el = $('pTray');
    el.classList.toggle('hidden', !show);
    if (!show) { el.innerHTML = ''; return; }
    // no caption: the cards wiggle in when the turn starts (they are buttons) and go away once the piece drops
    el.innerHTML = `<div class="t-cards">${m.me.hand.map((c, k) => cardHtml(c, k, m.canPlay(c) ? '' : m.whyNot(c))).join('')}</div>`;
    el.querySelectorAll<HTMLElement>('.gcard').forEach((b) => b.addEventListener('click', () => {
      this.host.audio.unlock();
      this.playCard(Number(b.dataset.k));
    }));
  }

  // ------------------------------------------------------------------ playing a card

  private playCard(k: number): void {
    const m = this.match;
    if (!m || this.mode !== 'turn' || m.phase !== 'aim') return;
    const card = m.me.hand[k];
    if (!card) return;
    if (!m.canPlay(card)) {
      this.host.audio.play('tap');
      this.toast(m.whyNot(card));
      return;
    }
    this.host.audio.play('card');
    if (card === 'coringa') { void this.pickPiece(k); return; }
    if (CARDS[card].target) { void this.pickTarget(k, card); return; }
    this.doPlay(k, -1, -1);
  }

  private doPlay(k: number, target: number, tier: number): void {
    const m = this.match;
    if (!m) return;
    const p = m.play(k, target, tier);
    if (p) this.showPlay(p, () => { this.mode = 'turn'; });
    else this.mode = 'turn';
  }

  private async pickTarget(k: number, card: CardId): Promise<void> {
    const m = this.match!;
    this.mode = 'pick';
    // each player with what matters for this card, as pictures: the card they hold (Rouba!) or burns and
    // the lead (+4); nothing to steal: that player can't be picked
    const opts = m.targets().map((i) => {
      const p = m.players[i];
      const empty = card === 'troca' && !p.hand.length;
      const info = card === 'troca' ? `<span class="hand">${p.hand.length ? cardHtml(p.hand[0], -1, '', 'tiny') : '–'}</span>`
        : `<span class="burns">${burnsHtml(p.burns)}</span>${m.leader(i) ? '<span class="lead">👑</span>' : ''}`;
      return `<button class="g-target" data-t="${i}" style="--pc:${COLOR_CSS[p.color]}" ${empty ? 'disabled' : ''}><img src="${pieceSrc(p.color)}" alt=""><b>${esc(p.name)}</b>${info}</button>`;
    }).join('');
    let chosen = -1;
    await modal(`
      <div class="g-pick">${cardHtml(card, -1, '', 'mid')}<h1 class="txt">${card === 'troca' ? 'De quem?' : 'Pra quem?'}</h1></div>
      <div class="g-targets">${opts}</div>
      <button class="btn alt" id="mCancel">Cancelar</button>`, (root, close) => {
      root.querySelectorAll<HTMLElement>('.g-target').forEach((b) => b.addEventListener('click', () => { chosen = Number(b.dataset.t); close(); }));
      root.querySelector('#mCancel')!.addEventListener('click', () => close());
    });
    if (!this.match || this.mode !== 'pick') return;
    if (chosen >= 0) { this.host.audio.play('card'); this.doPlay(k, chosen, -1); } else this.mode = 'turn';
  }

  private async pickPiece(k: number): Promise<void> {
    this.mode = 'pick';
    let chosen = -1;
    await modal(`
      <div class="g-pick">${cardHtml('coringa', -1, '', 'mid')}<h1 class="txt">Escolha a peça</h1></div>
      <div class="g-pieces">${PARTY.coringa.map((t) => `<button data-t="${t}" aria-label="${NAMES[t]}"><img src="${pieceSrc(t)}" alt=""></button>`).join('')}</div>
      <button class="btn alt" id="mCancel">Cancelar</button>`, (root, close) => {
      root.querySelectorAll<HTMLElement>('.g-pieces button').forEach((b) => b.addEventListener('click', () => { chosen = Number(b.dataset.t); close(); }));
      root.querySelector('#mCancel')!.addEventListener('click', () => close());
    });
    if (!this.match || this.mode !== 'pick') return;
    if (chosen >= 0) { this.host.audio.play('card'); this.doPlay(k, -1, chosen); } else this.mode = 'turn';
  }

  /** the big effect of a card (the match waits for it): then `then` */
  private showPlay(p: Play, then: () => void): void {
    const m = this.match!;
    const d = CARDS[p.card];
    const who = m.players[p.who];
    const tg = p.target >= 0 ? m.players[p.target] : null;
    const name = (pl: { name: string; color: number }) => `<b style="color:${COLOR_CSS[pl.color]}">${esc(pl.name)}</b>`;
    // the card, one big word and who → whom; the effect itself shows on the pot and the next hand-off
    let big = d.name.toUpperCase();
    let line = '';
    let sub = '';
    const arrow = `${name(who)} → ${tg ? name(tg) : ''}`;
    switch (p.card) {
      case 'pula': big = 'PULA!'; line = arrow; break;
      case 'inverte':
        if (m.n === 2) { big = 'INVERTE = PULA!'; line = arrow; } else { big = 'INVERTE!'; line = `<span class="gfx-dir">${m.dir > 0 ? '↻' : '↺'}</span>`; }
        break;
      case 'mais2': big = p.stacked ? `EMPILHOU! +${p.n}` : '+2 MAXIXES!'; line = arrow; break;
      case 'mais4': big = '+4 MAXIXES!'; line = arrow; break;
      case 'coringa': big = 'CORINGA!'; line = name(who); sub = `<img class="gfx-piece" src="${pieceSrc(p.tier)}" alt="${NAMES[p.tier]}">`; break;
      case 'nao': big = 'NÃO!'; line = name(who); break;
      case 'troca': big = 'ROUBOU!'; line = `${name(who)} ← ${tg ? name(tg) : ''}`; break;
      case 'colher': big = 'COLHER DE PAU!'; line = name(who); break;
    }
    // over the hand-off card the effect gets a solid backdrop (the card behind would show through)
    const solid = !$('screen').classList.contains('hidden');
    this.overlay(`<div class="gfx play ${p.stacked ? 'stacked' : ''} ${solid ? 'solid' : ''}" style="--cc:${d.color}">
        <div class="gfx-card">${cardHtml(p.card, -1, '', 'huge')}${p.stacked ? `<div class="gfx-stack">${cardHtml('mais2', -1, '', 'huge')}</div>` : ''}</div>
        <div class="gfx-big">${big}</div>
        <div class="gfx-line">${line}</div>
        ${sub ? `<div class="gfx-sub pic">${sub}</div>` : ''}
      </div>`);
    const a = this.host.audio;
    a.play(p.card === 'mais2' || p.card === 'mais4' ? 'roar' : p.card === 'nao' || p.card === 'pula' || p.card === 'inverte' ? 'save' : p.card === 'coringa' ? 'gold' : 'combo');
    a.play('legend');
    this.pv?.card(p.card, d.color);
    this.mode = 'fx';
    this.fxT = p.stacked ? 2.1 : 1.8;
    this.fxThen = then;
  }

  private showEarned(who: number, card: CardId, combo: boolean): void {
    const p = this.match!.players[who];
    // the moment a card is new to someone is when its 2–4 word hint is worth showing
    this.overlay(`<div class="gfx earn" style="--cc:${CARDS[card].color}">
        ${combo ? '<div class="gfx-combo txt">COMBO!</div>' : ''}
        <div class="gfx-line"><b style="color:${COLOR_CSS[p.color]}">${esc(p.name)}</b> +1 carta!</div>
        <div class="gfx-card">${cardHtml(card, -1, '', 'mid')}</div>
        <div class="gfx-sub">${CARDS[card].text}</div>
      </div>`);
    this.host.audio.play('gold');
  }

  private overlay(html: string): void {
    const fx = $('partyFx');
    fx.innerHTML = html;
  }

  private toast(text: string): void {
    const fx = $('partyFx');
    if (fx.querySelector('.gfx')) return;
    fx.innerHTML = `<div class="g-toast">${esc(text)}</div>`;
    setTimeout(() => { const t = fx.querySelector('.g-toast'); if (t) fx.innerHTML = ''; }, 1400);
  }

  // ------------------------------------------------------------------ the end

  summary(): GaleraSummary {
    const m = this.match!;
    const rank = m.rank();
    let best: GaleraSummary['best'] = null;
    let sent: GaleraSummary['sent'] = null;
    let stack: GaleraSummary['stack'] = null;
    for (const i of rank) {
      const p = m.players[i];
      if (p.stats.best >= 1 && (!best || p.stats.best > best.tier)) best = { tier: p.stats.best, name: p.name };
      if (p.stats.sent > 0 && (!sent || p.stats.sent > sent.n)) sent = { n: p.stats.sent, name: p.name };
    }
    if (m.maxStack.n > 0) stack = { n: m.maxStack.n, name: m.players[m.maxStack.who].name };
    return {
      players: rank.map((i) => ({ name: m.players[i].name, color: m.players[i].color, burns: m.players[i].burns, points: m.points(i) })),
      best, sent, stack, minutes: (performance.now() - this.t0) / 60000,
    };
  }

  private showEnd(): void {
    const m = this.match;
    if (!m) return;
    this.mode = 'end';
    this.host.ended();
    $('partyFx').innerHTML = '';
    $('party').classList.add('hidden');
    const s = this.summary();
    const win = s.players[0];
    this.host.audio.play('win');
    this.host.audio.muffle(true);
    // the ranking is the burns (🔥); the points (fusions on your own turns) only break a tie, so
    // they show only next to players tied on burns
    const tied = (b: number) => s.players.filter((q) => q.burns === b).length > 1;
    const rows = s.players.map((p, i) => `<li style="--pc:${COLOR_CSS[p.color]}">
        <span class="pos">${i + 1}º</span><img src="${pieceSrc(p.color)}" alt=""><b>${esc(p.name)}</b>
        <span class="burns" aria-label="${p.burns} queimadas">${p.burns ? '🔥'.repeat(p.burns) : '✨'}</span>${tied(p.burns) ? `<span class="pts">${fmt(p.points)} pts</span>` : ''}
      </li>`).join('');
    // the fun awards: a picture or a number, who, and one or two words (only the ones that happened)
    const awards = [
      s.best ? `<div><img src="${pieceSrc(s.best.tier)}" alt="${NAMES[s.best.tier]}"><b class="nm">${esc(s.best.name)}</b><span>maior fusão</span></div>` : '',
      s.sent ? `<div><b>${s.sent.n}<img class="mx" src="${MAXIXE_IMG}" alt="Maxixes"></b><b class="nm">${esc(s.sent.name)}</b><span>mandou mais</span></div>` : '',
      s.stack ? `<div><b>+${s.stack.n}</b><b class="nm">${esc(s.stack.name)}</b><span>maior pilha</span></div>` : '',
    ].filter(Boolean);
    const sc = this.host.showScreen(`
      <div class="card result galera-end">
        <img class="piece win" src="${pieceSrc(win.color)}" alt="">
        <h1 class="txt" style="color:${COLOR_CSS[win.color]}">${esc(win.name)} venceu!</h1>
        <ol class="g-rank">${rows}</ol>
        ${awards.length ? `<div class="stats awards n${awards.length}">${awards.join('')}</div>` : ''}
        <div class="share">
          <button class="btn" id="gShare">Compartilhar</button>
        </div>
        <div class="row">
          <button class="btn alt" id="gWa">WhatsApp</button>
          <button class="btn alt" id="gAgain">Revanche</button>
        </div>
        <button class="btn alt" id="gMenu">Menu</button>
      </div>`);
    sc.classList.remove('galera');
    this.host.on('#gShare', () => void this.share('native'));
    this.host.on('#gWa', () => void this.share('whatsapp'));
    this.host.on('#gAgain', () => {
      // revanche: same round, a new pot; whoever came last starts
      const st = m.setup;
      this.host.playGalera({ ...st, seed: randomSeed(), first: m.rank()[m.n - 1] });
    });
    this.host.on('#gMenu', () => this.host.menu());
  }

  private async share(how: 'native' | 'whatsapp'): Promise<void> {
    if (!this.match || !(await this.host.kids.guard())) return;
    const s = this.summary();
    const link = baseUrl();
    const text = galeraText(s, link);
    if (how === 'whatsapp') { window.open(whatsappUrl(text), '_blank', 'noopener'); return; }
    let file: File | null = null;
    try {
      const blob = await galeraCardImage(s, COLOR_CSS, link.replace(/^https?:\/\//, '').replace(/\/$/, ''));
      file = new File([blob], 'panela-da-galera.png', { type: 'image/png' });
    } catch { /* text only */ }
    if (await shareNative(text, file)) return;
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
}
