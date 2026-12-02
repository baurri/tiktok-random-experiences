import { BOX, R, TOP } from './rules.ts';
import type { Item, Seq } from './seq.ts';

/**
 * The Panela: drop pieces, equal pieces that touch fuse into the next one, Maxixes take room and
 * only pop when a fusion happens next to them. A resting piece above the line for R.overTime
 * seconds overflows the pot. Pure rules (no drawing, no clock): the game, the bots, the clip
 * replay and the terminal balance runs all use this same class, stepped at a fixed 60 Hz.
 */

export interface Piece {
  id: number;
  /** -1: Maxixe invader */
  tier: number;
  gold: boolean;
  x: number; y: number; px: number; py: number; r: number;
  age: number; dead: boolean;
}

export type PotEvent =
  | { t: 'drop'; x: number; y: number; tier: number; gold: boolean; who: number }
  | { t: 'merge'; x: number; y: number; tier: number; gold: boolean; chain: number; pts: number; who: number }
  | { t: 'feast'; x: number; y: number; pts: number; who: number }
  | { t: 'pop'; x: number; y: number; pts: number; who: number }
  | { t: 'danger' }
  | { t: 'save' }
  | { t: 'over'; who: number }
  | { t: 'complete'; pts: number };

/** a highlight for the 15 s clip: when it happened and how good it was */
export interface Moment { step: number; w: number }

/** row of the result card: best fusion in each tenth of a numbered panela */
export const CELLS = 10;

/** physics substeps per fixed step and position passes per substep */
const SUB = 4;
const ITER = 3;
/** a pair this close (px beyond touching) after the position passes counts as a contact */
const SLOP = 0.25;
/** contact flags of a piece with the pot */
const FLOOR = 1;
const LEFT = 2;
const RIGHT = 4;

/** scratch shared by every pot (steps never interleave): velocity before each substep, the pairs
 *  that touched in it (listed once: `seen` holds the substep that listed each pair) and pot contacts */
let v0x = new Float64Array(64);
let v0y = new Float64Array(64);
let walls = new Uint8Array(64);
let pairs = new Int32Array(512);
let seen = new Int32Array(64 * 64);
let tick = 0;

/** new normal speed of a contact (per substep, + = apart) after the position passes, from the speed it
 *  had before them (vn0) and the one the corrections left (vn): a fast landing keeps a fraction of its
 *  speed as a small bounce, a slower one stops, and the corrections never part the two faster than
 *  they were parting before */
function contact(vn: number, vn0: number, e: number, vMin: number): number {
  const lo = vn0 < -vMin ? -e * vn0 : 0;
  const hi = vn0 > lo ? vn0 : lo;
  return vn < lo ? lo : vn > hi ? hi : vn;
}

export class Pot {
  readonly box = BOX;
  readonly length: number | null;
  pieces: Piece[] = [];
  /** index of the next piece of the sequence */
  index = 0;
  dropX = (BOX.x0 + BOX.x1) / 2;
  cooldown = 0;
  /** fixed steps simulated so far (the clock of replays) */
  steps = 0;
  score = 0;
  /** two-player mode: points of each player and whose turn it is */
  scores = [0, 0];
  turn = 0;
  lastDropper = 0;
  maxTier = -1;
  merges = 0;
  pops = 0;
  chain = 0;
  maxChain = 0;
  goldMerges = 0;
  /** seconds a resting piece has spent above the line */
  danger = 0;
  done = false;
  overflow = false;
  complete = false;
  /** two-player mode: who overflowed the pot */
  loser = -1;
  /** best tier fused in each tenth (numbered panelas); -1: none yet */
  cells: number[] = Array(CELLS).fill(-1);
  /** cell where it overflowed, or -1 */
  overCell = -1;
  events: PotEvent[] = [];
  moments: Moment[] = [];
  /** every drop (step and aim): replaying it on a fresh pot gives the same game (the clip) */
  log: { k: number; x: number }[] = [];
  private nextId = 1;
  private calm = 0;
  private dangerPeak = 0;
  private warned = false;

  readonly seq: Seq;
  readonly duo: boolean;

  constructor(seq: Seq, duo = false) {
    this.seq = seq;
    this.duo = duo;
    this.length = seq.length;
  }

  static radius(tier: number): number {
    return (tier < 0 ? R.invaderDiam : R.diam[tier]) / 2;
  }

  get current(): Item | null { return this.seq.at(this.index); }
  get next(): Item | null { return this.seq.at(this.index + 1); }
  /** pieces still to drop (null: endless) */
  get left(): number | null { return this.length === null ? null : this.length - this.index; }

  aim(x: number): void {
    const c = this.current;
    const r = Pot.radius(c ? c.tier : 0);
    this.dropX = Math.min(this.box.x1 - r - 2, Math.max(this.box.x0 + r + 2, x));
  }

  canDrop(): boolean {
    return !this.done && this.cooldown <= 0 && this.current !== null;
  }

  drop(): boolean {
    if (!this.canDrop()) return false;
    const it = this.current!;
    this.log.push({ k: this.steps, x: this.dropX });
    this.index++;
    const r = Pot.radius(it.tier);
    const y = this.box.top - r - 6;
    this.pieces.push({ id: this.nextId++, tier: it.tier, gold: it.gold, x: this.dropX, y, px: this.dropX, py: y - 2, r, age: 0, dead: false });
    this.cooldown = R.cooldown;
    this.chain = 0;
    this.lastDropper = this.turn;
    if (this.duo) this.turn = 1 - this.turn;
    if (it.tier > this.maxTier) this.maxTier = it.tier;
    this.events.push({ t: 'drop', x: this.dropX, y, tier: it.tier, gold: it.gold, who: this.lastDropper });
    this.aim(this.dropX);
    return true;
  }

  step(dt: number): void {
    if (this.done) return;
    this.steps++;
    this.cooldown = Math.max(0, this.cooldown - dt);
    const h = dt / SUB;
    const g = R.gravity * h * h;
    const e = R.bounce;
    const vMin = R.bounceMin * h;
    const ps = this.pieces;
    const n = ps.length;
    const b = this.box;
    if (v0x.length < n) { v0x = new Float64Array(n * 2); v0y = new Float64Array(n * 2); walls = new Uint8Array(n * 2); }
    if (seen.length < n * n) seen = new Int32Array(n * n * 2);
    for (let s = 0; s < SUB; s++) {
      if (++tick > 2e9) { seen.fill(0); tick = 1; }
      for (let i = 0; i < n; i++) {
        const p = ps[i];
        const vx = (p.x - p.px) * 0.996;
        const vy = (p.y - p.py) * 0.996 + g;
        v0x[i] = vx;
        v0y[i] = vy;
        walls[i] = 0;
        p.px = p.x;
        p.py = p.y;
        p.x += vx;
        p.y += vy;
      }
      // position passes: overlapping pieces are pushed apart (lighter one moves more), walls, floor;
      // every pair and wall that touched in any pass is listed for the velocity pass
      let np = 0;
      for (let it = 0; it < ITER; it++) {
        const lim = it === ITER - 1 ? SLOP : 0;
        for (let i = 0; i < n; i++) {
          const a = ps[i];
          for (let j = i + 1; j < n; j++) {
            const c = ps[j];
            const dx = c.x - a.x;
            const dy = c.y - a.y;
            const rr = a.r + c.r;
            if (Math.abs(dx) > rr + lim || Math.abs(dy) > rr + lim) continue;
            const d = Math.hypot(dx, dy) || 0.01;
            if (d >= rr + lim) continue;
            if (seen[i * n + j] !== tick) {
              seen[i * n + j] = tick;
              if (np * 2 + 2 > pairs.length) { const grown = new Int32Array(pairs.length * 2); grown.set(pairs); pairs = grown; }
              pairs[np * 2] = i;
              pairs[np * 2 + 1] = j;
              np++;
            }
            if (d >= rr) continue;
            const ma = a.r * a.r;
            const mc = c.r * c.r;
            const k = (rr - d) / (ma + mc);
            a.x -= (dx / d) * k * mc;
            a.y -= (dy / d) * k * mc;
            c.x += (dx / d) * k * ma;
            c.y += (dy / d) * k * ma;
          }
        }
        for (let i = 0; i < n; i++) {
          const p = ps[i];
          if (p.x <= b.x0 + p.r + lim) { walls[i] |= LEFT; if (p.x < b.x0 + p.r) p.x = b.x0 + p.r; }
          if (p.x >= b.x1 - p.r - lim) { walls[i] |= RIGHT; if (p.x > b.x1 - p.r) p.x = b.x1 - p.r; }
          if (p.y >= b.bottom - p.r - lim) {
            walls[i] |= FLOOR;
            if (p.y > b.bottom - p.r) {
              p.y = b.bottom - p.r;
              p.px = p.x - (p.x - p.px) * 0.6;   // floor friction
            }
          }
        }
      }
      // Verlet turns every correction into speed: a piece squeezed by a new bigger piece, or by a
      // landing on a pile, would be launched. Corrections may stop or turn a piece, not speed it up...
      for (let i = 0; i < n; i++) {
        const p = ps[i];
        const vx = p.x - p.px;
        const vy = p.y - p.py;
        const v2 = vx * vx + vy * vy;
        const u2 = v0x[i] * v0x[i] + v0y[i] * v0y[i];
        if (v2 > u2) {
          const k = Math.sqrt(u2 / v2);
          p.px = p.x - vx * k;
          p.py = p.y - vy * k;
        }
      }
      // ...and each contact gets its normal speed set: a fast landing keeps a small bounce (R.bounce),
      // a slower one stops, and nothing parts faster than it was parting before
      for (let k = 0; k < np; k++) {
        const i = pairs[k * 2];
        const j = pairs[k * 2 + 1];
        const a = ps[i];
        const c = ps[j];
        const dx = c.x - a.x;
        const dy = c.y - a.y;
        const d = Math.hypot(dx, dy) || 0.01;
        const nx = dx / d;
        const ny = dy / d;
        const vn = ((c.x - c.px) - (a.x - a.px)) * nx + ((c.y - c.py) - (a.y - a.py)) * ny;
        const vn0 = (v0x[j] - v0x[i]) * nx + (v0y[j] - v0y[i]) * ny;
        const dv = contact(vn, vn0, e, vMin) - vn;
        if (dv === 0) continue;
        const ma = a.r * a.r;
        const mc = c.r * c.r;
        const ka = (dv * mc) / (ma + mc);
        const kc = (dv * ma) / (ma + mc);
        a.px += nx * ka;
        a.py += ny * ka;
        c.px -= nx * kc;
        c.py -= ny * kc;
      }
      for (let i = 0; i < n; i++) {
        const w = walls[i];
        if (!w) continue;
        const p = ps[i];
        if (w & FLOOR) p.py = p.y + contact(p.py - p.y, -v0y[i], e, vMin);
        if (w & LEFT) p.px = p.x - contact(p.x - p.px, v0x[i], e, vMin);
        if (w & RIGHT) p.px = p.x + contact(p.px - p.x, -v0x[i], e, vMin);
      }
    }
    this.merge(h);
    let fast = 0;
    let over = false;
    for (const p of this.pieces) {
      p.age += dt;
      const v = Math.hypot(p.x - p.px, p.y - p.py) / h;
      fast = Math.max(fast, v);
      if (p.age > 1.2 && p.y - p.r < b.danger && v < 60) over = true;
    }
    if (over) {
      this.danger += dt;
      this.dangerPeak = Math.max(this.dangerPeak, this.danger);
      if (!this.warned && this.danger > 0.3) { this.warned = true; this.events.push({ t: 'danger' }); }
    } else {
      if (this.dangerPeak > 1) {
        this.events.push({ t: 'save' });
        this.moments.push({ step: this.steps, w: 40 });
      }
      this.danger = 0;
      this.dangerPeak = 0;
      this.warned = false;
    }
    if (this.danger > R.overTime) {
      this.overflow = true;
      this.loser = this.lastDropper;
      this.overCell = this.cellOf(this.index - 1);
      this.events.push({ t: 'over', who: this.lastDropper });
      this.moments.push({ step: this.steps, w: 30 });
      this.done = true;
      return;
    }
    if (this.current === null && this.cooldown <= 0) {
      this.calm = fast < 25 && this.danger === 0 ? this.calm + dt : 0;
      if (this.calm > 0.9) {
        this.complete = true;
        this.score += R.complete;
        this.events.push({ t: 'complete', pts: R.complete });
        this.done = true;
      }
    }
  }

  private cellOf(i: number): number {
    if (this.length === null) return -1;
    return Math.max(0, Math.min(CELLS - 1, Math.floor((Math.max(0, i) / this.length) * CELLS)));
  }

  private credit(pts: number): void {
    this.score += pts;
    this.scores[this.lastDropper] += pts;
  }

  /** h: substep length (s), for the hop of a new piece */
  private merge(h: number): void {
    const ps = this.pieces;
    const used = new Set<number>();
    const born: Piece[] = [];
    for (let i = 0; i < ps.length; i++) {
      const a = ps[i];
      if (a.dead || a.tier < 0 || used.has(a.id)) continue;
      for (let j = i + 1; j < ps.length; j++) {
        const c = ps[j];
        if (c.dead || c.tier !== a.tier || used.has(c.id)) continue;
        if (Math.hypot(c.x - a.x, c.y - a.y) > a.r + c.r + R.mergeSlack) continue;
        used.add(a.id);
        used.add(c.id);
        a.dead = c.dead = true;
        const x = (a.x + c.x) / 2;
        const y = (a.y + c.y) / 2;
        this.chain++;
        this.maxChain = Math.max(this.maxChain, this.chain);
        this.merges++;
        const gold = a.gold || c.gold;
        const gmul = a.gold && c.gold ? 4 : gold ? 2 : 1;
        if (gold) this.goldMerges++;
        const mult = 1 + R.combo * (this.chain - 1);
        let r: number;
        if (a.tier >= TOP) {
          // two Lendários: a banquet, both leave the pot
          const pts = Math.round(R.feast * mult * gmul);
          this.credit(pts);
          this.events.push({ t: 'feast', x, y, pts, who: this.lastDropper });
          this.moments.push({ step: this.steps, w: 500 });
          r = Pot.radius(TOP);
        } else {
          const tier = a.tier + 1;
          r = Pot.radius(tier);
          const vx = ((a.x - a.px) + (c.x - c.px)) / 2;
          const vy = ((a.y - a.py) + (c.y - c.py)) / 2 - R.mergeHop * h;
          born.push({ id: this.nextId++, tier, gold, x, y, px: x - vx, py: y - vy, r, age: 0.6, dead: false });
          const pts = Math.round(R.points[tier] * mult * gmul);
          this.credit(pts);
          if (tier > this.maxTier) this.maxTier = tier;
          const cell = this.cellOf(this.index - 1);
          if (cell >= 0 && tier > this.cells[cell]) this.cells[cell] = tier;
          this.events.push({ t: 'merge', x, y, tier, gold, chain: this.chain, pts, who: this.lastDropper });
          this.moments.push({ step: this.steps, w: tier * tier * (gold ? 2 : 1) * (1 + 0.5 * (this.chain - 1)) + (tier === TOP ? 250 : 0) });
        }
        // Maxixes touching the fusion pop
        for (const q of ps) {
          if (q.dead || q.tier >= 0) continue;
          if (Math.hypot(q.x - x, q.y - y) < r + q.r + R.popSlack) {
            q.dead = true;
            this.pops++;
            this.credit(R.pop);
            this.events.push({ t: 'pop', x: q.x, y: q.y, pts: R.pop, who: this.lastDropper });
            this.moments.push({ step: this.steps, w: 8 });
          }
        }
        break;
      }
    }
    if (used.size || ps.some((p) => p.dead)) this.pieces = ps.filter((p) => !p.dead).concat(born);
  }

  /** copy for the bot's look-ahead (no events, same sequence) */
  clone(): Pot {
    const c = new Pot(this.seq, this.duo);
    c.pieces = this.pieces.map((p) => ({ ...p }));
    c.index = this.index;
    c.dropX = this.dropX;
    c.cooldown = this.cooldown;
    c.steps = this.steps;
    c.score = this.score;
    c.scores = [...this.scores];
    c.turn = this.turn;
    c.lastDropper = this.lastDropper;
    c.maxTier = this.maxTier;
    c.danger = this.danger;
    c.nextId = this.nextId;
    return c;
  }

  /** height of the pile: y of the highest resting piece top (bigger = lower = safer) */
  pileTop(): number {
    let top = this.box.bottom;
    for (const p of this.pieces) if (p.age > 0.4) top = Math.min(top, p.y - p.r);
    return top;
  }
}
