import { BABA, BOX, LID_KIDS, LID_SHAPE, R, TOP, type LidRules, type SeqRules } from './rules.ts';
import { Seq, type Item } from './seq.ts';

/**
 * The Panela: drop pieces, equal pieces that touch fuse into the next one, Maxixes take room and
 * only pop when a fusion happens next to them. A resting piece above the line for R.overTime
 * seconds overflows the pot. In the solo modes the line is a pressure-cooker lid (LidRules in
 * rules.ts) that goes down with every drop and is pushed back up by fusions. Optional experiment:
 * the baba do quiabo (BABA in rules.ts), where equal pieces tie by strands and groups of 3+ fuse.
 * Pure rules (no drawing, no clock): the game, the bots, the clip replay and the terminal balance
 * runs all use this same class, stepped at a fixed 60 Hz.
 */

export interface Piece {
  id: number;
  /** -1: Maxixe invader */
  tier: number;
  gold: boolean;
  x: number; y: number; px: number; py: number; r: number;
  age: number; dead: boolean;
  /** baba: fixed steps its group of 3+ has been cooking (it fuses at BABA.wait) */
  bt?: number;
}

export type PotEvent =
  | { t: 'drop'; x: number; y: number; tier: number; gold: boolean; who: number }
  /** the hourglass ran out: the piece dropped by itself (the 'drop' event follows) */
  | { t: 'timeout'; x: number; y: number; who: number }
  /** a fusion; baba: `n` pieces of tier `from` fused at once (from = tier - 1 when missing) */
  | { t: 'merge'; x: number; y: number; tier: number; gold: boolean; chain: number; pts: number; who: number; from?: number; n?: number }
  /** the pressure lid moved: down a notch (a drop), pushed up (a fusion of `tier`; -1: a Maxixe popped),
   *  or burst (it whistled: game over). y: its underside now; dy: how much it actually moved */
  | { t: 'lid'; k: 'down' | 'push' | 'burst'; y: number; dy: number; tier: number }
  /** baba: two equal pieces were tied by a strand (x, y: between them) / a strand snapped */
  | { t: 'link'; x: number; y: number; tier: number }
  | { t: 'snap'; x: number; y: number; tier: number }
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

/** one drop of the log: fixed step, aim, and a: 1 when the hourglass dropped it */
export interface Drop { k: number; x: number; a?: 1 }

/**
 * Pieces dropped at which heat stages 1, 2 and 3 begin: where the rules start sending Maxixes more
 * often and, in a numbered panela, the last 10 pieces. The view heats up there (heat.ts) and the
 * hourglass gets shorter (CLOCK in rules.ts).
 */
export function stageMarks(rules: SeqRules, duo: boolean): [number, number, number] {
  const ramp = rules.inv.ramp.map((r) => r.at).filter((a) => a > 0).sort((a, b) => a - b);
  if (rules.length !== null) {
    // numbered panela: the rule ramps, then the final countdown
    const last = Math.max(3, rules.length - 10);
    const early = ramp.filter((a) => a < last - 2);
    const m1 = early[0] ?? Math.round(last * 0.5);
    const m2 = Math.max(m1 + 1, early[1] ?? Math.round((m1 + last) / 2));
    return [m1, m2, Math.max(m2 + 1, last)];
  }
  // endless (free, two players): the rule ramps, spaced on if there are fewer than three
  const m1 = ramp[0] ?? (duo ? 20 : 60);
  const m2 = ramp[1] ?? m1 * 2;
  return [m1, m2, ramp[2] ?? m2 + (m2 - m1)];
}

/** physics substeps per fixed step and position passes per substep */
const SUB = 4;
const ITER = 3;
/** a pair this close (px beyond touching) after the position passes counts as a contact */
const SLOP = 0.25;
/** contact flags of a piece with the pot */
const FLOOR = 1;
const LEFT = 2;
const RIGHT = 4;
/** pressed against the lid (its underside is the ceiling) */
const CEIL = 8;

/** scratch shared by every pot (steps never interleave): velocity before each substep, the pairs
 *  that touched in it (listed once: `seen` holds the substep that listed each pair) and pot contacts */
let v0x = new Float64Array(64);
let v0y = new Float64Array(64);
let walls = new Uint8Array(64);
let pairs = new Int32Array(512);
let seen = new Int32Array(64 * 64);
let tick = 0;
/** baba: the strands of this step as pairs of piece indices */
let lk = new Int32Array(128);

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
  /** every drop (step and aim, timeouts included): replaying it on a fresh pot gives the same game (the clip) */
  log: Drop[] = [];
  /**
   * The hourglass of the held piece (CLOCK in rules.ts): seconds at the start and at heat stages
   * 1-3, or null (no timer: the menu robot, old recordings). Pieces before clockFrom are not timed
   * (the first-run tutorial). Counted in fixed steps inside step(), so pausing stops it and a replay
   * counts exactly the same. clockDrops false: the hourglass only shows (a replay whose log already
   * holds every drop the hourglass made).
   */
  clock: readonly number[] | null = null;
  clockFrom = 0;
  clockDrops = true;
  /** fixed steps the current piece has been held (counted only while it can be dropped) */
  held = 0;
  /** pieces the hourglass dropped */
  timeouts = 0;
  /** pieces dropped at which heat stages 1, 2 and 3 begin */
  marks: [number, number, number];
  /**
   * The pressure lid (LidRules in rules.ts; null: the fixed danger line, as in the two-player mode).
   * It is solid: a ceiling the pieces cannot pass, shaped like the front of its underside (LID_SHAPE),
   * and the held piece hangs just under it. lidY: the front of its underside now, at the pot's center
   * (it glides toward lidGoal, l.move px a step); lidGoal: where drops and fusions sent it; lidTop:
   * where it started (it never rises above).
   */
  lid: LidRules | null = null;
  lidY: number = BOX.danger;
  lidGoal: number = BOX.danger;
  lidTop: number = BOX.danger;
  /** baba do quiabo (BABA in rules.ts): equal pieces tie by strands and groups of 3+ fuse at once */
  baba = false;
  /** the strands: pairs of piece ids (smaller first), in the order they were tied */
  links: [number, number][] = [];
  private nextId = 1;
  private calm = 0;
  private dangerPeak = 0;
  private warned = false;

  seq: Seq;
  readonly duo: boolean;

  constructor(seq: Seq, duo = false) {
    this.seq = seq;
    this.duo = duo;
    this.length = seq.length;
    this.marks = stageMarks(seq.rules, duo);
    this.setLid(seq.rules.lid ?? null);
  }

  /** turn the hourglass on (secs: CLOCK[...]) from piece `from` on, or off (null) */
  setClock(secs: readonly number[] | null, from = 0): void {
    this.clock = secs;
    this.clockFrom = from;
  }

  /** the pressure lid (the sequence's own by default; null: the fixed line); before the first drop */
  setLid(l: LidRules | null): void {
    this.lid = l;
    this.lidTop = l ? this.box.top + l.start : this.box.danger;
    this.lidY = this.lidGoal = this.lidTop;
  }

  /** the lid's underside seen from the front at x (its ellipse: lower at the center): the ceiling */
  ceilAt(x: number): number {
    const u = (x - LID_SHAPE.cx) / LID_SHAPE.a;
    return this.lidY - LID_SHAPE.b + LID_SHAPE.b * Math.sqrt(Math.max(0, 1 - u * u));
  }

  /** y of a held piece of radius r at x: just under the lid, or above the rim (no lid) */
  holdY(r: number, x = this.dropX): number {
    return this.lid ? this.ceilAt(x) + r * 1.08 + 4 : this.box.top - r - 6;
  }

  /** this resting piece counts as over the line: pressed against the lid (its art, drawn 8% bigger than
   *  its body, touches the underside), or above the fixed line */
  overLine(p: Piece): boolean {
    return this.lid ? p.y - p.r < this.ceilAt(p.x) + p.r * 0.08 + this.lid.touch : p.y - p.r < this.box.danger;
  }

  /** kid mode: the same lid, gentler (LID_KIDS) */
  static kidsLid(l: LidRules | null): LidRules | null {
    if (!l) return null;
    return { ...l, down: l.down.map((d) => d * LID_KIDS.down) as LidRules['down'], push: l.push.map((p) => p * LID_KIDS.push),
      pop: l.pop * LID_KIDS.push, feast: l.feast * LID_KIDS.push };
  }

  /** turn the baba do quiabo on (its own spawn weights: BABA.seq); before the first drop */
  setBaba(on: boolean): void {
    if (!on || this.baba || this.index > 0) return;
    this.baba = true;
    this.seq = new Seq(this.seq.seed, { ...this.seq.rules, ...BABA.seq });
    this.marks = stageMarks(this.seq.rules, this.duo);
  }

  /** y nothing may rest above: the lid's underside, or the fixed danger line */
  get line(): number { return this.lid ? this.lidY : this.box.danger; }

  /** a value set at the first piece and heat stages 1-3 (vals), linear in between, at piece i */
  private atStage(vals: readonly number[], i: number): number {
    const knots = [0, ...this.marks];
    for (let k = 0; k < knots.length - 1; k++) {
      if (i < knots[k + 1]) return vals[k] + ((vals[k + 1] - vals[k]) * (i - knots[k])) / (knots[k + 1] - knots[k]);
    }
    return vals[vals.length - 1];
  }

  /** fixed steps piece i may be held before it drops by itself (0: not timed) */
  limitAt(i: number): number {
    const c = this.clock;
    if (!c || i < this.clockFrom) return 0;
    return Math.round(this.atStage(c, i) * 60);
  }

  /** send the lid dy px (+ = down) from where it is going, within its limits, and tell the view */
  private moveLid(dy: number, k: 'down' | 'push' | 'burst', tier: number): void {
    const l = this.lid;
    if (!l) return;
    const y = Math.min(this.box.top + l.low, Math.max(this.lidTop, this.lidGoal + dy));
    const moved = y - this.lidGoal;
    this.lidGoal = y;
    this.events.push({ t: 'lid', k, y, dy: moved, tier });
  }

  /** the current piece's limit in fixed steps (0: not timed) */
  get limit(): number { return this.current ? this.limitAt(this.index) : 0; }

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

  /** drop the current piece where it is aimed; auto: the hourglass ran out (logged as such) */
  drop(auto = false): boolean {
    if (!this.canDrop()) return false;
    const it = this.current!;
    this.log.push(auto ? { k: this.steps, x: this.dropX, a: 1 } : { k: this.steps, x: this.dropX });
    this.held = 0;
    const r = Pot.radius(it.tier);
    const y = this.holdY(r);
    if (auto) {
      this.timeouts++;
      this.events.push({ t: 'timeout', x: this.dropX, y, who: this.turn });
    }
    this.index++;
    this.pieces.push({ id: this.nextId++, tier: it.tier, gold: it.gold, x: this.dropX, y, px: this.dropX, py: y - 2, r, age: 0, dead: false });
    this.cooldown = R.cooldown;
    this.chain = 0;
    this.lastDropper = this.turn;
    if (this.duo) this.turn = 1 - this.turn;
    if (it.tier > this.maxTier) this.maxTier = it.tier;
    this.events.push({ t: 'drop', x: this.dropX, y, tier: it.tier, gold: it.gold, who: this.lastDropper });
    // the pressure lid goes down a notch with every piece
    if (this.lid) this.moveLid(this.atStage(this.lid.down, this.index - 1), 'down', it.tier);
    this.aim(this.dropX);
    return true;
  }

  /**
   * The hourglass, at the start of each fixed step (where a drop made just before the step lands in
   * the log too, so a replay puts it at the same moment): one more step held; at the limit the piece
   * drops where it is aimed right now.
   */
  private tickClock(): void {
    const lim = this.limit;
    if (!lim || !this.canDrop()) return;
    if (this.held < lim) this.held++;
    if (this.held >= lim && this.clockDrops) this.drop(true);
  }

  step(dt: number): void {
    if (this.done) return;
    this.tickClock();
    this.steps++;
    this.cooldown = Math.max(0, this.cooldown - dt);
    // the lid glides toward where it was sent (slow down, quick up), but it never crushes the food: it
    // rests on the pile when the pile is in the way (and a pile holding it up is the danger)
    const lid = this.lid;
    if (lid) {
      let goal = this.lidGoal;
      const { cx, a, b: lb } = LID_SHAPE;
      for (const p of this.pieces) {
        const u = (p.x - cx) / a;
        const cap = p.y - p.r + lb - lb * Math.sqrt(Math.max(0, 1 - u * u));
        if (cap < goal) goal = cap;
      }
      if (goal > this.lidY) this.lidY = Math.min(goal, this.lidY + lid.move[0]);
      else if (goal < this.lidY) this.lidY = Math.max(this.lidTop, goal, this.lidY - lid.move[1]);
    }
    const h = dt / SUB;
    const g = R.gravity * h * h;
    const e = R.bounce;
    const vMin = R.bounceMin * h;
    const ps = this.pieces;
    const n = ps.length;
    const b = this.box;
    if (v0x.length < n) { v0x = new Float64Array(n * 2); v0y = new Float64Array(n * 2); walls = new Uint8Array(n * 2); }
    if (seen.length < n * n) seen = new Int32Array(n * n * 2);
    /** deepest any piece was pushed into the lid in this step */
    let pen = 0;
    // baba: the strands as pairs of indices (the pieces array only changes in merge(), after the physics)
    let nl = 0;
    if (this.baba && this.links.length) {
      if (lk.length < this.links.length * 2) lk = new Int32Array(this.links.length * 4);
      const at = new Map<number, number>();
      for (let i = 0; i < n; i++) at.set(ps[i].id, i);
      for (const [a, c] of this.links) {
        const ia = at.get(a);
        const ic = at.get(c);
        if (ia === undefined || ic === undefined) continue;
        lk[nl * 2] = ia;
        lk[nl * 2 + 1] = ic;
        nl++;
      }
    }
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
        // baba: each strand pulls its two pieces (equal, so equally) a little toward touching
        for (let k = 0; k < nl; k++) {
          const a = ps[lk[k * 2]];
          const c = ps[lk[k * 2 + 1]];
          const dx = c.x - a.x;
          const dy = c.y - a.y;
          const d = Math.hypot(dx, dy) || 0.01;
          const gap = d - a.r - c.r;
          if (gap <= 0) continue;
          const m = (BABA.pull * gap) / d / 2;
          a.x += dx * m;
          a.y += dy * m;
          c.x -= dx * m;
          c.y -= dy * m;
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
          if (lid) {
            // the lid is solid: nothing passes its underside (how far the pile pushed into it lifts it)
            const c = this.ceilAt(p.x) + p.r;
            if (p.y <= c + lim) { walls[i] |= CEIL; if (p.y < c) { if (c - p.y > pen) pen = c - p.y; p.y = c; } }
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
        if (w & CEIL) p.py = p.y - contact(p.y - p.py, v0y[i], e, vMin);
      }
    }
    // a jammed pile pushing into the lid lifts it (it rests on the food, it never crushes it)
    if (lid && pen > 0.25) this.lidY = Math.max(this.lidTop, this.lidY - Math.min(pen, lid.move[1]));
    if (this.baba) this.babaMerge(h); else this.merge(h);
    let fast = 0;
    let over = false;
    for (const p of this.pieces) {
      p.age += dt;
      const v = Math.hypot(p.x - p.px, p.y - p.py) / h;
      fast = Math.max(fast, v);
      if (p.age > 1.2 && v < 60 && this.overLine(p)) over = true;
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
      // with the lid: the panela whistles
      if (this.lid) this.moveLid(0, 'burst', TOP);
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
        this.fuse([a, c], 1, born, h);
        break;
      }
    }
    if (used.size || ps.some((p) => p.dead)) this.pieces = ps.filter((p) => !p.dead).concat(born);
  }

  /**
   * Equal pieces fuse into one `up` steps higher (two Lendários or more: a banquet, they all leave the
   * pot). A pair is the normal fusion; the baba fuses groups of 3+ (points and lid push × pieces / 2).
   */
  private fuse(g: Piece[], up: number, born: Piece[], h: number): void {
    const n = g.length;
    let sx = 0, sy = 0, svx = 0, svy = 0, golds = 0;
    for (const p of g) {
      p.dead = true;
      sx += p.x;
      sy += p.y;
      svx += p.x - p.px;
      svy += p.y - p.py;
      if (p.gold) golds++;
    }
    const from = g[0].tier;
    const x = sx / n;
    const y = sy / n;
    this.chain++;
    this.maxChain = Math.max(this.maxChain, this.chain);
    this.merges++;
    const gold = golds > 0;
    const gmul = golds >= 2 ? 4 : gold ? 2 : 1;
    if (gold) this.goldMerges++;
    const mult = 1 + R.combo * (this.chain - 1);
    const size = n / 2;
    const l = this.lid;
    const lk = this.baba ? BABA.lidK * size : 1;
    let r: number;
    if (from >= TOP) {
      // two Lendários: a banquet, both leave the pot
      const pts = Math.round(R.feast * mult * gmul * size);
      this.credit(pts);
      this.events.push({ t: 'feast', x, y, pts, who: this.lastDropper });
      this.moments.push({ step: this.steps, w: 500 });
      if (l) this.moveLid(-l.feast * lk, 'push', TOP);
      r = Pot.radius(TOP);
    } else {
      const tier = Math.min(TOP, from + up);
      r = Pot.radius(tier);
      const vx = svx / n;
      const vy = svy / n - R.mergeHop * h;
      born.push({ id: this.nextId++, tier, gold, x, y, px: x - vx, py: y - vy, r, age: 0.6, dead: false });
      const pts = Math.round(R.points[tier] * mult * gmul * size);
      this.credit(pts);
      if (tier > this.maxTier) this.maxTier = tier;
      const cell = this.cellOf(this.index - 1);
      if (cell >= 0 && tier > this.cells[cell]) this.cells[cell] = tier;
      this.events.push(n > 2 ? { t: 'merge', x, y, tier, gold, chain: this.chain, pts, who: this.lastDropper, from, n }
        : { t: 'merge', x, y, tier, gold, chain: this.chain, pts, who: this.lastDropper });
      this.moments.push({ step: this.steps, w: tier * tier * (gold ? 2 : 1) * (1 + 0.5 * (this.chain - 1)) * size + (tier === TOP ? 250 : 0) });
      if (l) this.moveLid(-l.push[tier] * lk, 'push', tier);
    }
    // Maxixes touching the fusion pop
    for (const q of this.pieces) {
      if (q.dead || q.tier >= 0) continue;
      if (Math.hypot(q.x - x, q.y - y) < r + q.r + R.popSlack) {
        q.dead = true;
        this.pops++;
        this.credit(R.pop);
        this.events.push({ t: 'pop', x: q.x, y: q.y, pts: R.pop, who: this.lastDropper });
        this.moments.push({ step: this.steps, w: 8 });
        if (l) this.moveLid(-l.pop, 'push', -1);
      }
    }
  }

  /**
   * Baba do quiabo, after the physics of each step: strands pulled too far snap, equal pieces that touch
   * get tied, and every connected group of BABA.group or more equal pieces fuses at once (BABA.combo or
   * more: two steps up).
   */
  private babaMerge(h: number): void {
    const ps = this.pieces;
    const n = ps.length;
    const at = new Map<number, number>();
    for (let i = 0; i < n; i++) at.set(ps[i].id, i);
    const key = (a: number, b: number) => a * 2097152 + b;
    const tied = new Set<number>();
    // strands of pieces that left, and strands pulled too far, go
    const kept: [number, number][] = [];
    for (const lnk of this.links) {
      const ia = at.get(lnk[0]);
      const ib = at.get(lnk[1]);
      if (ia === undefined || ib === undefined) continue;
      const a = ps[ia];
      const c = ps[ib];
      if (a.dead || c.dead) continue;
      if (Math.hypot(c.x - a.x, c.y - a.y) > (a.r + c.r) * BABA.snap) {
        this.events.push({ t: 'snap', x: (a.x + c.x) / 2, y: (a.y + c.y) / 2, tier: a.tier });
        continue;
      }
      kept.push(lnk);
      tied.add(key(lnk[0], lnk[1]));
    }
    // equal pieces that touch get tied
    for (let i = 0; i < n; i++) {
      const a = ps[i];
      if (a.dead || a.tier < 0) continue;
      for (let j = i + 1; j < n; j++) {
        const c = ps[j];
        if (c.dead || c.tier !== a.tier) continue;
        if (Math.hypot(c.x - a.x, c.y - a.y) > a.r + c.r + R.mergeSlack) continue;
        const k = key(a.id, c.id);
        if (tied.has(k)) continue;
        tied.add(k);
        kept.push([a.id, c.id]);
        this.events.push({ t: 'link', x: (a.x + c.x) / 2, y: (a.y + c.y) / 2, tier: a.tier });
      }
    }
    // connected groups (union-find over the strands)
    const up = new Int32Array(n);
    for (let i = 0; i < n; i++) up[i] = i;
    const root = (i: number): number => { while (up[i] !== i) { up[i] = up[up[i]]; i = up[i]; } return i; };
    for (const [a, c] of kept) {
      const ra = root(at.get(a)!);
      const rc = root(at.get(c)!);
      if (ra !== rc) up[Math.max(ra, rc)] = Math.min(ra, rc);
    }
    const groups = new Map<number, Piece[]>();
    for (let i = 0; i < n; i++) {
      const r = root(i);
      if (r === i && !groups.has(r)) continue;
      let g = groups.get(r);
      if (!g) { g = [ps[r]]; groups.set(r, g); }
      if (r !== i) g.push(ps[i]);
    }
    // a group of 3+ cooks for BABA.wait seconds (more equal pieces may join it), then fuses at once;
    // a piece out of such a group (a snapped strand) starts over
    const born: Piece[] = [];
    const cooking = new Set<Piece>();
    const wait = Math.round(BABA.wait * 60);
    for (const g of groups.values()) {
      if (g.length < BABA.group) continue;
      let t = 0;
      for (const q of g) if ((q.bt ?? 0) > t) t = q.bt!;
      t++;
      for (const q of g) { q.bt = t; cooking.add(q); }
      if (t < wait) continue;
      g.sort((a, b) => a.id - b.id);
      this.fuse(g, g.length >= BABA.combo ? 2 : 1, born, h);
    }
    for (const q of ps) if (q.bt && !cooking.has(q)) q.bt = 0;
    this.links = kept.filter(([a, c]) => !ps[at.get(a)!].dead && !ps[at.get(c)!].dead);
    if (born.length || ps.some((p) => p.dead)) this.pieces = ps.filter((p) => !p.dead).concat(born);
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
    c.lid = this.lid;
    c.lidY = this.lidY;
    c.lidTop = this.lidTop;
    c.lidGoal = this.lidGoal;
    c.baba = this.baba;
    c.marks = this.marks;
    c.links = this.links.map(([a, b]) => [a, b] as [number, number]);
    return c;
  }

  /** height of the pile: y of the highest resting piece top (bigger = lower = safer) */
  pileTop(): number {
    let top = this.box.bottom;
    for (const p of this.pieces) if (p.age > 0.4) top = Math.min(top, p.y - p.r);
    return top;
  }

  // --- Panela da Galera ---

  /** the pot vents after a burn (party/match.ts): every piece whose top is above y leaves (returned,
   *  for the puff of steam), the overflow is forgotten and play goes on */
  vent(y: number): Piece[] {
    const gone = this.pieces.filter((p) => p.y - p.r < y);
    this.pieces = this.pieces.filter((p) => p.y - p.r >= y);
    this.done = false;
    this.overflow = false;
    this.loser = -1;
    this.danger = 0;
    this.dangerPeak = 0;
    this.warned = false;
    return gone;
  }

  /** the wooden spoon stirs (Colher de pau): every piece gets a push of k px/s to a side that changes
   *  with the piece and with s (the stir's step), and half of it down, so the pile settles into its gaps;
   *  equal pieces within `reach` (x their touching distance) are drawn together at `pull` x k, so the
   *  stir makes fusions (what really lowers a pile) */
  stir(k: number, s: number, reach = 1.7, pull = 1.2): void {
    const h = 1 / 60 / SUB;
    const ps = this.pieces;
    for (const p of ps) {
      const side = ((Math.imul(p.id, 2654435761) + Math.imul(s >> 2, 40503)) >>> 0) % 3 - 1;
      p.px -= side * k * h;
      p.py -= k * 0.5 * h;
    }
    for (let i = 0; i < ps.length; i++) {
      const a = ps[i];
      if (a.tier < 0) continue;
      for (let j = i + 1; j < ps.length; j++) {
        const c = ps[j];
        if (c.tier !== a.tier) continue;
        const dx = c.x - a.x;
        const dy = c.y - a.y;
        const d = Math.hypot(dx, dy) || 0.01;
        if (d > (a.r + c.r) * reach) continue;
        const v = (k * pull * h) / d;
        a.px -= dx * v;
        a.py -= dy * v;
        c.px += dx * v;
        c.py += dy * v;
      }
    }
  }
}
