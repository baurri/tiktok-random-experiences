import { Pot } from './pot.ts';

/**
 * Automatic players for balance runs, the ?bot=1 demo and the daily "Robô":
 * - casual: an average person (looks for an equal piece, aims a bit off, sometimes just drops);
 * - good: the same idea without mistakes;
 * - robot: tries each spot in a copy of the pot for a second and keeps the best one. This is the
 *   rival printed on the result card ("bate o robô") and the tester that plays every Panela do Dia
 *   before it goes live.
 */

export type BotKind = 'casual' | 'good' | 'robot';

const DT = 1 / 60;

export class Bot {
  /** seconds until the next drop */
  private wait = 0.8;
  private seed: number;

  readonly kind: BotKind;

  constructor(kind: BotKind, seed = 1) {
    this.kind = kind;
    this.seed = (seed * 7919 + 13) % 2147483647 || 1;
  }

  private rnd(): number {
    this.seed = (this.seed * 16807) % 2147483647;
    return this.seed / 2147483647;
  }

  /** call once per fixed step; drops when it has "thought" long enough */
  update(p: Pot, dt = DT): boolean {
    if (!p.canDrop()) return false;
    this.wait -= dt;
    if (this.wait > 0) return false;
    // the robot waits (up to 1.5 s more) for the pot to settle before aiming
    if (this.kind === 'robot' && this.wait > -1.5 && moving(p)) return false;
    const x = this.kind === 'robot' ? lookahead(p) : this.heuristic(p);
    p.aim(x);
    const ok = p.drop();
    // people take a while to aim; the robot keeps a steady pace
    this.wait = this.kind === 'casual' ? 0.7 + this.rnd() * 1.6 : this.kind === 'good' ? 0.9 : 0.8;
    return ok;
  }

  private heuristic(p: Pot): number {
    const casual = this.kind === 'casual';
    if (casual && this.rnd() < 0.2) return p.box.x0 + this.rnd() * (p.box.x1 - p.box.x0);   // just drops
    let x = staticBest(p);
    if (casual) x += (this.rnd() * 2 - 1) * 36;
    return x;
  }
}

function moving(p: Pot): boolean {
  for (const q of p.pieces) if (Math.hypot(q.x - q.px, q.y - q.py) > 0.6) return true;
  return false;
}

/** where a piece of radius r dropped at x first rests (rough: straight fall, first contact) */
function landing(p: Pot, x: number, r: number): { y: number; hit: number } {
  let y = p.box.bottom - r;
  let hit = -1;
  for (let i = 0; i < p.pieces.length; i++) {
    const q = p.pieces[i];
    const dx = q.x - x;
    const rr = r + q.r;
    if (Math.abs(dx) >= rr) continue;
    const cy = q.y - Math.sqrt(rr * rr - dx * dx);
    if (cy < y) { y = cy; hit = i; }
  }
  return { y, hit };
}

/** one look at the pot, no simulation: equal neighbor first, otherwise the lowest safe spot */
export function staticBest(p: Pot): number {
  const it = p.current;
  if (!it) return p.dropX;
  const r = Pot.radius(it.tier);
  const mid = (p.box.x0 + p.box.x1) / 2;
  let best = mid;
  let bestV = -Infinity;
  for (let x = p.box.x0 + r + 2; x <= p.box.x1 - r - 2; x += 8) {
    const { y, hit } = landing(p, x, r);
    let v = y * 0.12;
    if (y - r < p.line + 40) v -= 300;
    if (it.tier < 0) {
      v += Math.abs(x - mid) * 0.25;   // Maxixe: out of the way, by a wall
    } else {
      const fuse = hit >= 0 && p.pieces[hit].tier === it.tier;
      if (fuse) v += 120 + it.tier * 8;
      for (const q of p.pieces) {
        const d = Math.hypot(q.x - x, q.y - y);
        if (d > r + q.r + 10) continue;
        if (q.tier === it.tier) v += 40;
        else if (q.tier === it.tier + 1) v += 10;
        else if (q.tier >= 0 && q.tier < it.tier - 1) v -= 12;   // burying a small one
        else if (q.tier < 0) v -= 6;
      }
      // a fusion right next to a Maxixe pops it: worth going for
      if (fuse) {
        const h = p.pieces[hit];
        for (const q of p.pieces) if (q.tier < 0 && Math.hypot(q.x - h.x, q.y - h.y) < Pot.radius(it.tier + 1) + q.r + 4) v += 70;
      }
    }
    if (v > bestV) { bestV = v; best = x; }
  }
  return best;
}

/** robot: simulate each candidate spot for a while and score the result */
export function lookahead(p: Pot): number {
  const it = p.current;
  if (!it) return p.dropX;
  const r = Pot.radius(it.tier);
  const xs: number[] = [];
  for (let k = 0; k <= 12; k++) xs.push(p.box.x0 + r + 2 + ((p.box.x1 - p.box.x0 - 2 * r - 4) * k) / 12);
  if (it.tier >= 0) for (const q of p.pieces) if (q.tier === it.tier) xs.push(q.x);
  const top0 = p.pileTop();
  let best = xs[0];
  let bestV = -Infinity;
  for (const x of xs) {
    const c = p.clone();
    c.aim(x);
    c.drop();
    for (let s = 0; s < 90 && !c.done; s++) c.step(DT);
    const v = evaluate(c, p.score, top0);
    if (v > bestV) { bestV = v; best = x; }
  }
  return best;
}

function evaluate(c: Pot, score0: number, top0: number): number {
  if (c.overflow) return -1e9;
  const b = c.box;
  const top = c.pileTop();
  let v = (c.score - score0) * 6;
  v -= c.danger * 600;
  v -= Math.max(0, c.line + 150 - top) * 4;   // close to the line (the lid, in the solo modes)
  v -= (b.bottom - top) * 0.25;                  // tall pile
  v += (top - top0) * 0.2;                       // the pile went down
  // equal pieces close together are fusions waiting to happen
  const ps = c.pieces;
  for (let i = 0; i < ps.length; i++) {
    const a = ps[i];
    if (a.tier < 0) {
      v -= (b.bottom - a.y) * 0.04;   // a Maxixe high up is in the way
      continue;
    }
    for (let j = i + 1; j < ps.length; j++) {
      const q = ps[j];
      if (q.tier < 0) continue;
      const d = Math.hypot(q.x - a.x, q.y - a.y);
      if (d > a.r + q.r + 14) continue;
      if (q.tier === a.tier) v += 6 + a.tier * 2;
      else if (Math.abs(q.tier - a.tier) === 1) v += 1.5;
      else if (Math.abs(q.tier - a.tier) >= 4) v -= 2;
    }
  }
  return v;
}
