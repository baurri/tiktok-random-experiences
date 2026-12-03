import { Rng } from '../../game/sim/rng.ts';
import { Pot, type Piece, type PotEvent } from '../sim/pot.ts';
import { BOX, TOP, type SeqRules } from '../sim/rules.ts';
import { CARDS, COMBO, HAND, METER, dealWeights, level, type CardId, type Level, type Meter } from './cards.ts';
import { PartySeq } from './seq.ts';

/**
 * Panela da Galera: 2 to 6 people, one phone passed around, one shared pot. The rules (no drawing,
 * no DOM): the game, the autoplay and tools/panela_party.ts all run this same class, one fixed 60 Hz
 * step at a time, so the same seed and the same plays give the same match.
 *
 * A turn: the hand-off card (phase 'ready': answer attacks with Não! or by stacking a +2, or pass on
 * a skip), then the player may play one card and drops ONE piece under the hourglass ('aim', stage
 * 'own'). While the pile settles ('settle'), every fusion cancels one Maxixe owed by this player
 * (like garbage in Puyo Puyo); the Maxixes left go into the sequence and the player drops each one,
 * aiming it (stage 'maxixe'). Every fusion fills the player's tempero meter (a combo fills it at once,
 * cards.ts). When everything is still and nothing is above the line, the turn ends (a full meter and
 * an empty hand: a card) and the phone passes. A resting piece above the line for R.overTime burns the
 * pot ('burn'): +1 burn for this player, the Maxixes still owed blow away, the pot vents (its top
 * layer disappears) and play goes on. At PARTY.burns burns the match is over: fewest burns wins,
 * points from fusions made on your own turns break ties.
 */

const DT = 1 / 60;
/** px per physics substep → px/s (Pot.step runs 4 substeps per 1/60 s step) */
const PER_S = 240;

/** the shared pot's pieces: bigger than solo from the start (it has to fill up for burns to come),
 *  a natural Maxixe now and then (the attacks bring the rest) */
export const PARTY_SEQ: SeqRules = {
  length: null,
  weights: [18, 24, 26, 18, 14],
  late: [{ at: 34, weights: [14, 20, 26, 22, 18] }, { at: 54, weights: [10, 17, 26, 26, 21] }],
  start: [0, 0, 1, 1, 2],
  inv: { from: 16, block: 9, ramp: [{ at: 34, block: 8 }, { at: 54, block: 7 }, { at: 74, block: 6 }] },
  gold: { from: 16, block: 25, maxTier: 2 },
};

export const PARTY = {
  /** the pot starts with a refogado, so the first burn comes after a few rounds instead of ten: rows of
   *  pieces (-1: a Maxixe) dropped at the left, the middle and the right in a seeded order, bottom row
   *  first. Rows next to each other share no tier, so the refogado does not fuse away by itself */
  start: [[5, 3, 1], [4, 2, 0], [5, 3, -1], [4, 2, 1]],
  /** burns that end the match */
  burns: 3,
  /** the vent after a burn: every piece whose top is above the line + this many px leaves (by number
   *  of players: with more people the pot burns a little sooner, so the match keeps its length) */
  vent: [0, 0, 75, 65, 60, 55, 52],
  /** fixed steps the burn shows (the pot frozen) before it vents */
  burnSteps: 96,
  /** Colher de pau: the heavy piece's speed when it leaves the hand (px/s), its extra pull while it
   *  falls (px/s per step), and the stir when it lands (steps, strength in px/s; Pot.stir also draws
   *  equal neighbors together: measured on 29 messy piles, +1.6 fusions and the pile ~18 px lower) */
  heavyKick: 700,
  heavyPull: 30,
  stirSteps: 60,
  stirPower: 220,
  /** the turn ends after this many still steps (nothing moving, nothing above the line); never later
   *  than settleMax steps after the last drop */
  settleCalm: 15,
  settleMax: 600,
  /** the Coringa offers these tiers */
  coringa: [0, 1, 2, 3, 4],
};

/** the six piece colors (= tiers 0..5): each player is one of them */
export const PARTY_COLORS = [0x66d64b, 0xffd23f, 0xff9a2e, 0xff6fb5, 0xb47cff, 0x2fd6c6];
export const COLOR_CSS = ['#66d64b', '#ffd23f', '#ff9a2e', '#ff6fb5', '#b47cff', '#2fd6c6'];
export const COLOR_NAMES = ['Verde', 'Amarelo', 'Laranja', 'Rosa', 'Roxo', 'Turquesa'];

export interface PartySetup {
  names: string[];
  /** color (0..5) of each player */
  colors: number[];
  cards: boolean;
  /** "Vale empilhar +2?" */
  stack: boolean;
  seed: number;
  /** who starts (default: drawn from the seed) */
  first?: number;
}

/** attacks waiting for a player's next turn */
export interface Incoming {
  skip: number;
  /** Maxixes from a +2 (stackable) */
  chain: number;
  /** each +4 played on this player */
  plus4: number[];
}

export interface PlayerStats {
  /** biggest tier made by a fusion on this player's turns */
  best: number;
  /** Maxixes this player sent (+2, +4, stacking) */
  sent: number;
  /** biggest +2 pile this player passed on */
  stack: number;
  played: number;
  merges: number;
  /** Maxixes cancelled by fusions */
  cancels: number;
}

export interface Player {
  name: string;
  color: number;
  burns: number;
  hand: CardId[];
  /** the tempero meter: full at the end of a turn with an empty hand gives a card */
  meter: Meter;
  incoming: Incoming;
  stats: PlayerStats;
}

export type Phase = 'ready' | 'aim' | 'settle' | 'burn' | 'over';
/** own: the player's own piece; maxixe: dropping the Maxixes owed; last: the turn is winding down */
export type Stage = 'own' | 'maxixe' | 'last';

/** a card played (or used on the hand-off), for the effects */
export interface Play {
  card: CardId;
  who: number;
  /** who it hits (-1: nobody) */
  target: number;
  /** Maxixes sent (+2, +4, stacking) or cancelled (Não!) */
  n: number;
  /** Coringa: the tier chosen */
  tier: number;
  /** a +2 passed on from the hand-off */
  stacked: boolean;
  /** Não!: what it cancelled */
  cancelled: '' | 'skip' | 'maxixes';
}

/** what happened, for the effects and the screens (the game drains it every frame) */
export type Note =
  | { t: 'cancel'; who: number; left: number; x: number; y: number }
  | { t: 'maxixes'; who: number; n: number }
  | { t: 'heavy'; x: number; y: number }
  | { t: 'burn'; who: number; burns: number; lost: number }
  | { t: 'vent'; pieces: Piece[]; y: number }
  /** combo: the meter was filled by a combo (the card comes with a "COMBO!") */
  | { t: 'earn'; who: number; card: CardId; level: Level; combo: boolean }
  /** a fusion filled a notch of the meter (full: it just got full) */
  | { t: 'meter'; who: number; n: number; full: boolean; combo: boolean }
  | { t: 'pass'; who: number }
  | { t: 'turn'; who: number }
  | { t: 'over'; winner: number };

export class Match {
  readonly setup: PartySetup;
  readonly n: number;
  readonly seq: PartySeq;
  readonly pot: Pot;
  readonly players: Player[];
  /** whose turn it is (or whose hand-off card is up) and the direction of the round */
  cur: number;
  dir = 1;
  readonly first: number;
  phase: Phase = 'ready';
  stage: Stage = 'own';
  /** turns played (skips included) */
  turns = 0;
  /** fixed steps of play (not counting the hand-off cards) */
  steps = 0;
  /** Maxixes still owed this turn (fusions cancel them while the own piece settles) */
  pending = 0;
  /** Maxixes in the sequence still to drop this turn */
  toDrop = 0;
  /** a card was played this turn */
  cardUsed = false;
  /** Colher de pau armed: the own piece of this turn is heavy */
  heavy = false;
  /** the spoon is stirring (steps left) */
  stirT = 0;
  burned = false;
  turnMerges = 0;
  turnBest = 0;
  maxStack = { n: 0, who: -1 };
  notes: Note[] = [];
  private rng: Rng;
  private tStart = 0;
  private seen = 0;
  private heavyId = -1;
  private heavyVy = 0;
  private heavyN = 0;
  private stirN = 0;
  private calm = 0;
  private settleN = 0;
  private burnN = 0;

  /** clock: the hourglass (CLOCK in rules.ts) or null */
  constructor(setup: PartySetup, clock: readonly number[] | null) {
    this.setup = setup;
    this.n = setup.names.length;
    this.seq = new PartySeq(setup.seed, PARTY_SEQ);
    this.pot = new Pot(this.seq, false);
    this.pot.scores = Array(this.n).fill(0);
    this.pot.setClock(clock);
    this.rng = new Rng((setup.seed ^ 0x9a1e7a) >>> 0);
    this.players = setup.names.map((name, i) => ({
      name, color: setup.colors[i], burns: 0, hand: [], meter: emptyMeter(), incoming: { skip: 0, chain: 0, plus4: [] },
      stats: { best: 0, sent: 0, stack: 0, played: 0, merges: 0, cancels: 0 },
    }));
    this.cur = setup.first !== undefined ? setup.first : this.rng.int(this.n);
    this.first = this.cur;
    this.prefill();
    this.pot.turn = this.cur;
    this.pot.cooldown = 1;
  }

  /** the refogado (PARTY.start), settled before the first turn; nobody's points */
  private prefill(): void {
    const p = this.pot;
    const clock = p.clock;
    p.setClock(null);
    const items: number[] = [];
    const slots: number[] = [];
    for (const row of PARTY.start) {
      const order = [0, 1, 2];
      for (let i = 2; i > 0; i--) {
        const j = this.rng.int(i + 1);
        [order[i], order[j]] = [order[j], order[i]];
      }
      for (let k = 0; k < row.length; k++) { items.push(row[order[k]]); slots.push(k % 3); }
    }
    this.seq.insert(0, items.map((tier) => ({ tier, gold: false })));
    for (let i = 0; i < items.length; i++) {
      const r = Pot.radius(items[i]);
      const x = [BOX.x0 + r + 3, (BOX.x0 + BOX.x1) / 2 + (this.rng.next() - 0.5) * 16, BOX.x1 - r - 3][slots[i]];
      p.cooldown = 0;
      p.aim(x);
      p.drop();
      for (let s = 0; s < (slots[i] === 2 ? 50 : 14); s++) p.step(DT);
    }
    for (let s = 0; s < 150; s++) p.step(DT);
    p.setClock(clock);
    p.score = 0;
    p.scores = Array(this.n).fill(0);
    p.merges = p.pops = p.maxChain = p.goldMerges = 0;
    p.events.length = 0;
    p.moments.length = 0;
    p.log.length = 0;
    this.seen = p.index;
  }

  get me(): Player { return this.players[this.cur]; }

  /** the next player from `from` in the round's direction */
  next(from = this.cur): number {
    return (from + this.dir + this.n) % this.n;
  }

  points(i: number): number { return this.pot.scores[i] ?? 0; }

  /** a is ahead of b: fewer burns, or as many and more points */
  ahead(a: number, b: number): boolean {
    const A = this.players[a];
    const B = this.players[b];
    return A.burns < B.burns || (A.burns === B.burns && this.points(a) > this.points(b));
  }

  /** players from first to last */
  rank(): number[] {
    return [...Array(this.n).keys()].sort((a, b) => (this.players[a].burns - this.players[b].burns) || (this.points(b) - this.points(a)) || a - b);
  }

  /** nobody is ahead of i */
  leader(i: number): boolean {
    for (let j = 0; j < this.n; j++) if (j !== i && this.ahead(j, i)) return false;
    return true;
  }

  /** 0: in the lead .. 1: last (ties share the middle of their places) */
  standing(i: number): number {
    if (this.n < 2) return 0;
    let k = 0;
    for (let j = 0; j < this.n; j++) {
      if (j === i) continue;
      if (this.ahead(j, i)) k++;
      else if (!this.ahead(i, j)) k += 0.5;
    }
    return k / (this.n - 1);
  }

  incomingMaxixes(i = this.cur): number {
    const inc = this.players[i].incoming;
    return inc.chain + inc.plus4.reduce((s, v) => s + v, 0);
  }

  // ------------------------------------------------------------------ the hand-off card

  /** the player whose hand-off is up lost this turn (Pula!) */
  skipped(): boolean {
    return this.phase === 'ready' && this.me.incoming.skip > 0;
  }

  canNo(): boolean {
    return this.phase === 'ready' && this.setup.cards && this.me.hand.includes('nao') && (this.me.incoming.skip > 0 || this.incomingMaxixes() > 0);
  }

  /** Não!: cancels the skip, or else the biggest Maxixe attack */
  useNo(): Play | null {
    if (!this.canNo()) return null;
    const me = this.me;
    me.hand.splice(me.hand.indexOf('nao'), 1);
    me.stats.played++;
    const play = this.blank('nao');
    const inc = me.incoming;
    if (inc.skip > 0) {
      inc.skip--;
      play.cancelled = 'skip';
    } else {
      const big = inc.plus4.length ? Math.max(...inc.plus4) : 0;
      if (inc.chain >= big) { play.n = inc.chain; inc.chain = 0; } else { play.n = big; inc.plus4.splice(inc.plus4.indexOf(big), 1); }
      play.cancelled = 'maxixes';
    }
    return play;
  }

  canStack(): boolean {
    return this.phase === 'ready' && this.setup.cards && this.setup.stack && !this.skipped() && this.me.incoming.chain > 0 && this.me.hand.includes('mais2');
  }

  /** a +2 on a +2: the whole pile, plus 2, goes to the next player */
  stack(): Play | null {
    if (!this.canStack()) return null;
    const me = this.me;
    me.hand.splice(me.hand.indexOf('mais2'), 1);
    const t = this.next();
    const n = me.incoming.chain + 2;
    me.incoming.chain = 0;
    this.players[t].incoming.chain += n;
    me.stats.sent += 2;
    me.stats.played++;
    me.stats.stack = Math.max(me.stats.stack, n);
    if (n > this.maxStack.n) this.maxStack = { n, who: this.cur };
    return { ...this.blank('mais2'), target: t, n, stacked: true };
  }

  /** a skipped player passes the phone on */
  acceptSkip(): void {
    if (!this.skipped()) return;
    this.me.incoming.skip--;
    const who = this.cur;
    this.turns++;
    this.cur = this.next();
    this.notes.push({ t: 'pass', who });
  }

  /** "Tô pronto": the turn begins (the attacks still standing become Maxixes owed) */
  startTurn(): void {
    if (this.phase !== 'ready' || this.skipped()) return;
    const inc = this.me.incoming;
    this.pending = this.incomingMaxixes();
    inc.chain = 0;
    inc.plus4 = [];
    this.phase = 'aim';
    this.stage = 'own';
    this.cardUsed = false;
    this.heavy = false;
    this.heavyId = -1;
    this.stirT = 0;
    this.burned = false;
    this.turnMerges = 0;
    this.turnBest = 0;
    this.toDrop = 0;
    this.tStart = this.pot.index;
    this.seen = this.pot.index;
    this.pot.turn = this.cur;
    this.pot.cooldown = 0;
    this.pot.held = 0;
  }

  // ------------------------------------------------------------------ cards on your turn

  /** cards may be played now: your turn, before your piece drops, none played yet */
  cardsOpen(): boolean {
    return this.setup.cards && this.phase === 'aim' && this.stage === 'own' && !this.cardUsed && this.pot.index === this.tStart;
  }

  /** the card may be played now (on your turn, before your piece drops, one card per turn) */
  canPlay(card: CardId): boolean {
    if (!this.cardsOpen()) return false;
    if (card === 'nao') return false;
    if (card === 'mais4' && this.leader(this.cur)) return false;
    if (card === 'troca' && !this.targets().some((i) => this.players[i].hand.length > 0)) return false;
    return true;
  }

  /** why a card in hand cannot be played right now ('' if it can) */
  whyNot(card: CardId): string {
    // a few words on the card itself (it is greyed out)
    if (card === 'nao') return 'na hora do ataque';
    if (card === 'mais4' && this.leader(this.cur)) return 'líder não pode';
    if (card === 'troca' && this.cardsOpen() && !this.targets().some((i) => this.players[i].hand.length > 0)) return 'ninguém tem';
    if (this.cardUsed) return '1 por vez';
    return this.canPlay(card) ? '' : 'antes de soltar';
  }

  /** who a targeted card can hit */
  targets(): number[] {
    return [...Array(this.n).keys()].filter((i) => i !== this.cur);
  }

  /** play card k of your hand; target: for +4 and Troca; tier: for the Coringa */
  play(k: number, target = -1, tier = -1): Play | null {
    const me = this.me;
    const card = me.hand[k];
    if (!card || !this.canPlay(card)) return null;
    if (CARDS[card].target && (target < 0 || target >= this.n || target === this.cur)) return null;
    if (card === 'troca' && !this.players[target].hand.length) return null;
    me.hand.splice(k, 1);
    this.cardUsed = true;
    me.stats.played++;
    const play = this.blank(card);
    switch (card) {
      case 'pula':
      case 'inverte':
        if (card === 'inverte' && this.n > 2) {
          this.dir = -this.dir;
          play.target = this.next();
        } else {
          // with 2 players the Inverte works as a Pula (UNO's rule)
          const t = this.next();
          this.players[t].incoming.skip++;
          play.target = t;
        }
        break;
      case 'mais2': {
        const t = this.next();
        this.players[t].incoming.chain += 2;
        me.stats.sent += 2;
        play.target = t;
        play.n = 2;
        break;
      }
      case 'mais4':
        this.players[target].incoming.plus4.push(4);
        me.stats.sent += 4;
        play.target = target;
        play.n = 4;
        break;
      case 'coringa': {
        const t = PARTY.coringa.includes(tier) ? tier : PARTY.coringa[0];
        this.seq.replace(this.pot.index, { tier: t, gold: false });
        this.pot.aim(this.pot.dropX);
        play.tier = t;
        break;
      }
      case 'troca': {
        // Rouba!: their card comes to your (now empty) hand
        const o = this.players[target];
        me.hand.push(...o.hand.splice(0));
        play.target = target;
        break;
      }
      case 'colher':
        this.heavy = true;
        break;
      case 'nao':
        break;
    }
    return play;
  }

  private blank(card: CardId): Play {
    return { card, who: this.cur, target: -1, n: 0, tier: -1, stacked: false, cancelled: '' };
  }

  // ------------------------------------------------------------------ the fixed step

  /** one fixed step of play (nothing happens while a hand-off card is up or after the end) */
  step(): void {
    if (this.phase === 'ready' || this.phase === 'over') return;
    this.steps++;
    if (this.phase === 'burn') {
      if (++this.burnN >= PARTY.burnSteps) this.vent();
      return;
    }
    const p = this.pot;
    this.checkDrop();
    // between the drops of a turn and while it winds down nobody can drop (and the hourglass waits)
    if (this.phase === 'settle') p.cooldown = Math.max(p.cooldown, 2 * DT);
    this.spoon();
    const e0 = p.events.length;
    p.step(DT);
    for (let k = e0; k < p.events.length; k++) this.event(p.events[k]);
    this.checkDrop();
    if (p.overflow) { this.burn(); return; }
    if (this.phase === 'settle') this.settle();
  }

  private event(e: PotEvent): void {
    if (e.t !== 'merge' && e.t !== 'feast') return;
    const me = this.me;
    const tier = e.t === 'feast' ? TOP : e.tier;
    this.turnMerges++;
    this.turnBest = Math.max(this.turnBest, tier);
    me.stats.merges++;
    me.stats.best = Math.max(me.stats.best, tier);
    // the tempero meter: one notch per fusion, a combo (COMBO fusions from one drop) fills it at once
    const mt = me.meter;
    const was = mt.n;
    const chain = e.t === 'merge' ? e.chain : this.pot.chain;
    const combo = chain >= COMBO;
    if (combo && mt.n < METER) mt.combo = true;
    mt.n = combo ? METER : Math.min(METER, mt.n + 1);
    mt.best = Math.max(mt.best, tier);
    mt.chain = Math.max(mt.chain, chain);
    if (this.setup.cards && mt.n > was) this.notes.push({ t: 'meter', who: this.cur, n: mt.n, full: mt.n >= METER, combo });
    // while the own piece settles, each fusion cancels one Maxixe owed
    if (this.stage === 'own' && this.phase === 'settle' && this.pending > 0) {
      this.pending--;
      me.stats.cancels++;
      this.notes.push({ t: 'cancel', who: this.cur, left: this.pending, x: e.x, y: e.y });
    }
  }

  /** a piece left the hand (the player, a bot or the hourglass) */
  private checkDrop(): void {
    while (this.seen < this.pot.index) {
      this.seen++;
      if (this.phase !== 'aim') continue;
      if (this.stage === 'own') {
        if (this.heavy) this.throwHeavy();
        this.toSettle();
      } else if (this.stage === 'maxixe') {
        this.toDrop--;
        if (this.toDrop <= 0) { this.stage = 'last'; this.toSettle(); }
      }
    }
  }

  /** the Colher de pau's piece: it leaves the hand fast and keeps pulling down until it lands */
  private throwHeavy(): void {
    let q: Piece | null = null;
    for (const x of this.pot.pieces) if (!q || x.age < q.age) q = x;
    if (!q) return;
    q.py = q.y - PARTY.heavyKick / PER_S;
    this.heavyId = q.id;
    this.heavyVy = 0;
    this.heavyN = 0;
  }

  /** the heavy piece falling, its landing, then the stir */
  private spoon(): void {
    if (this.heavyId >= 0) {
      const q = this.pot.pieces.find((x) => x.id === this.heavyId);
      this.heavyN++;
      if (!q) {
        // it fused on the way down: the spoon stirs anyway
        this.heavyId = -1;
        this.stirT = PARTY.stirSteps;
        this.stirN = 0;
      } else {
        const vy = q.y - q.py;
        this.heavyVy = Math.max(this.heavyVy, vy);
        if ((this.heavyVy > 2 && vy < this.heavyVy * 0.35) || this.heavyN > 90) {
          this.notes.push({ t: 'heavy', x: q.x, y: q.y + q.r });
          this.heavyId = -1;
          this.stirT = PARTY.stirSteps;
          this.stirN = 0;
        } else q.py -= PARTY.heavyPull / PER_S;
      }
    }
    if (this.stirT > 0) {
      const u = this.stirT / PARTY.stirSteps;
      this.stirT--;
      this.pot.stir(PARTY.stirPower * Math.min(1, u * 3), this.stirN++);
    }
  }

  private toSettle(): void {
    this.phase = 'settle';
    this.calm = 0;
    this.settleN = 0;
  }

  /** the pile winding down: still for a moment and nothing above the line ends this part of the turn */
  private settle(): void {
    this.settleN++;
    let still = this.stirT <= 0 && this.heavyId < 0 && this.settleN > 20;
    if (still) {
      for (const q of this.pot.pieces) {
        if (Math.hypot(q.x - q.px, q.y - q.py) * PER_S > 30 || q.y - q.r < BOX.danger) { still = false; break; }
      }
    }
    this.calm = still ? this.calm + 1 : 0;
    if (this.calm >= PARTY.settleCalm || this.settleN > PARTY.settleMax) this.settled();
  }

  private settled(): void {
    if (this.stage === 'own' && this.pending > 0) {
      // the Maxixes left: the player drops each one, aiming it
      const n = this.pending;
      this.pending = 0;
      this.seq.insert(this.pot.index, Array.from({ length: n }, () => ({ tier: -1, gold: false })));
      this.toDrop = n;
      this.stage = 'maxixe';
      this.phase = 'aim';
      this.pot.cooldown = 0;
      this.pot.held = 0;
      this.pot.aim(this.pot.dropX);
      this.notes.push({ t: 'maxixes', who: this.cur, n });
      return;
    }
    this.endTurn();
  }

  private endTurn(): void {
    const me = this.me;
    // a full meter and an empty hand: a card, as strong as the best fusion since the last one
    if (this.setup.cards && me.meter.n >= METER && me.hand.length < HAND) {
      const lv = level(me.meter);
      const card = this.deal(this.cur, lv);
      me.hand.push(card);
      this.notes.push({ t: 'earn', who: this.cur, card, level: lv, combo: me.meter.combo });
      me.meter = emptyMeter();
    }
    const who = this.cur;
    this.turns++;
    this.cur = this.next();
    this.phase = 'ready';
    this.stage = 'own';
    this.heavy = false;
    this.pending = 0;
    this.toDrop = 0;
    this.pot.cooldown = 1;
    this.notes.push({ t: 'turn', who });
  }

  /** a card for player i of this level, by standing (Mario Kart): behind → stronger attacks, in the
   *  lead → defenses */
  private deal(i: number, lv: Level): CardId {
    return this.rng.pick(dealWeights(this.standing(i), this.n, lv));
  }

  private burn(): void {
    const me = this.me;
    me.burns++;
    this.burned = true;
    let lost = this.pending;
    if (this.toDrop > 0) {
      this.seq.remove(this.pot.index, this.toDrop);
      lost += this.toDrop;
    }
    this.pending = 0;
    this.toDrop = 0;
    this.stirT = 0;
    this.heavyId = -1;
    this.phase = 'burn';
    this.burnN = 0;
    this.notes.push({ t: 'burn', who: this.cur, burns: me.burns, lost });
  }

  /** after the burn: the top layer leaves in a puff of steam and play goes on (or the match ends) */
  private vent(): void {
    const y = BOX.danger + PARTY.vent[Math.min(PARTY.vent.length - 1, this.n)];
    const pieces = this.pot.vent(y);
    this.notes.push({ t: 'vent', pieces, y });
    if (this.me.burns >= PARTY.burns) {
      this.phase = 'over';
      this.notes.push({ t: 'over', winner: this.rank()[0] });
      return;
    }
    this.stage = 'last';
    this.toSettle();
  }
}

function emptyMeter(): Meter {
  return { n: 0, best: 0, chain: 0, combo: false };
}
