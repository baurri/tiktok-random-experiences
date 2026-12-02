import { Rng } from '../../game/sim/rng.ts';
import type { SeqRules } from './rules.ts';

/**
 * The order of the pieces. Same seed, same pieces, on any phone: this is what makes the Panela do
 * Dia fair (nobody blames luck) and a challenge link replayable. Items are made lazily, in order,
 * so an endless panela costs nothing up front.
 */

export interface Item {
  /** -1: Maxixe invader */
  tier: number;
  gold: boolean;
}

export class Seq {
  readonly length: number | null;
  private rng: Rng;
  private items: Item[] = [];
  private nextInv: number;
  private invPos = -1;
  private nextGold: number;
  private goldPos = -1;

  readonly seed: number;
  readonly rules: SeqRules;

  constructor(seed: number, rules: SeqRules) {
    this.seed = seed;
    this.rules = rules;
    this.length = rules.length;
    this.rng = new Rng((seed ^ 0x5eed1e55) >>> 0);
    this.nextInv = rules.inv.from;
    this.nextGold = rules.gold.from;
  }

  at(i: number): Item | null {
    if (i < 0 || (this.length !== null && i >= this.length)) return null;
    while (this.items.length <= i) this.items.push(this.make(this.items.length));
    return this.items[i];
  }

  private invBlock(k: number): number {
    let size = this.rules.inv.block;
    for (const r of this.rules.inv.ramp) if (k >= r.at) size = r.block;
    return size;
  }

  private make(k: number): Item {
    const r = this.rules;
    if (k === this.nextInv) {
      const size = this.invBlock(k);
      this.invPos = k + this.rng.int(size);
      this.nextInv = k + size;
    }
    if (k === this.nextGold) {
      this.goldPos = k + this.rng.int(r.gold.block);
      this.nextGold = k + r.gold.block;
    }
    let weights = r.weights;
    for (const l of r.late) if (k >= l.at) weights = l.weights;
    let tier = k < r.start.length ? r.start[k] : this.rng.pick(weights.map((w, t) => [t, w] as [number, number]));
    if (k === this.invPos) tier = -1;
    // a golden piece is a small one; when the spot is a Maxixe, the gold moves to the next piece
    let gold = false;
    if (k === this.goldPos) {
      if (tier >= 0) { gold = true; tier = Math.min(tier, r.gold.maxTier); } else this.goldPos = k + 1;
    }
    return { tier, gold };
  }
}

/** 32-bit hash of a number (for the daily seed) */
export function hash32(n: number): number {
  let h = (n ^ 0x2545f491) >>> 0;
  h = Math.imul(h ^ (h >>> 16), 0x7feb352d) >>> 0;
  h = Math.imul(h ^ (h >>> 15), 0x846ca68b) >>> 0;
  return (h ^ (h >>> 16)) >>> 0;
}
