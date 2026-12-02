import { T } from './config.ts';
import { Rng } from './rng.ts';

/**
 * Panela da Galera: the bonus round after the boss. The surviving minis become pieces (one per
 * T.panela.perPiece minis); equal pieces that touch fuse into the next one. Maxixes that slipped
 * in are invaders: they don't fuse and pop when a fusion happens next to them. It only rewards:
 * the highest piece reached gives a head start on the next map.
 */

export interface Piece {
  id: number; tier: number; // tier -1: Maxixe invader
  x: number; y: number; px: number; py: number; r: number;
  age: number; dead: boolean; born: number;
}

export interface PanelaEvent { t: string; x: number; y: number; v: number }

const P = T.panela;
const POT_X = (720 - 816 * P.potScale) / 2;
/** physics box = the pot's interior on screen (design px) */
export const BOX = {
  x0: Math.round(POT_X + P.potInner.x0 * P.potScale),
  x1: Math.round(POT_X + P.potInner.x1 * P.potScale),
  top: Math.round(P.potTop + P.potInner.top * P.potScale),
  bottom: Math.round(P.potTop + P.potInner.bottom * P.potScale),
  danger: Math.round(P.potTop + P.potInner.top * P.potScale) + 44,
};
export const POT = { x: POT_X, y: P.potTop, scale: P.potScale };

export class Panela {
  rng: Rng;
  box = BOX;
  pieces: Piece[] = [];
  queue: number[] = [];
  total: number;
  dropX = (BOX.x0 + BOX.x1) / 2;
  cooldown = 0;
  score = 0;
  maxTier = 0;
  merges = 0;
  popped = 0;
  done = false;
  overflow = false;
  events: PanelaEvent[] = [];
  private nextId = 1;
  private calm = 0;
  private over = 0;
  private time = 0;

  constructor(seed: number, survivors: number, invaders: number) {
    this.rng = new Rng(seed ^ 0x9e3779b9);
    const P = T.panela;
    const n = Math.max(P.minPieces, Math.min(P.maxPieces, Math.round(survivors / P.perPiece)));
    for (let i = 0; i < n; i++) this.queue.push(this.rng.pick(P.weights.map((w, t) => [t, w] as [number, number])));
    for (let i = 0; i < invaders; i++) this.queue.splice(3 + this.rng.int(Math.max(1, this.queue.length - 3)), 0, -1);
    this.total = this.queue.length;
  }

  static radius(tier: number): number {
    return (tier < 0 ? T.panela.invaderDiam : T.panela.diam[tier]) / 2;
  }

  aim(x: number): void {
    const r = Panela.radius(this.queue[0] ?? 0);
    this.dropX = Math.min(this.box.x1 - r - 2, Math.max(this.box.x0 + r + 2, x));
  }

  drop(): boolean {
    if (this.done || this.cooldown > 0 || this.queue.length === 0) return false;
    const tier = this.queue.shift()!;
    const r = Panela.radius(tier);
    const y = this.box.top - r - 6;
    this.pieces.push({ id: this.nextId++, tier, x: this.dropX, y, px: this.dropX, py: y - 2, r, age: 0, dead: false, born: this.time });
    this.cooldown = 0.5;
    this.events.push({ t: 'drop', x: this.dropX, y, v: tier });
    this.aim(this.dropX);
    return true;
  }

  step(dt: number): void {
    if (this.done) return;
    this.time += dt;
    this.cooldown = Math.max(0, this.cooldown - dt);
    const SUB = 4;
    const h = dt / SUB;
    const g = T.panela.gravity;
    const ps = this.pieces;
    const b = this.box;
    for (let s = 0; s < SUB; s++) {
      for (const p of ps) {
        const vx = (p.x - p.px) * 0.996;
        const vy = (p.y - p.py) * 0.996;
        p.px = p.x;
        p.py = p.y;
        p.x += vx;
        p.y += vy + g * h * h;
      }
      for (let it = 0; it < 3; it++) {
        for (let i = 0; i < ps.length; i++) {
          const a = ps[i];
          for (let j = i + 1; j < ps.length; j++) {
            const c = ps[j];
            const dx = c.x - a.x;
            const dy = c.y - a.y;
            const rr = a.r + c.r;
            if (Math.abs(dx) > rr || Math.abs(dy) > rr) continue;
            const d = Math.hypot(dx, dy) || 0.01;
            if (d >= rr) continue;
            const ma = a.r * a.r;
            const mc = c.r * c.r;
            const push = (rr - d) / (ma + mc);
            a.x -= (dx / d) * push * mc;
            a.y -= (dy / d) * push * mc;
            c.x += (dx / d) * push * ma;
            c.y += (dy / d) * push * ma;
          }
        }
        for (const p of ps) {
          if (p.x < b.x0 + p.r) p.x = b.x0 + p.r;
          if (p.x > b.x1 - p.r) p.x = b.x1 - p.r;
          if (p.y > b.bottom - p.r) {
            p.y = b.bottom - p.r;
            p.px = p.x - (p.x - p.px) * 0.6;   // floor friction
          }
        }
      }
    }
    this.merge();
    let fast = 0;
    let over = false;
    for (const p of ps) {
      p.age += dt;
      const v = Math.hypot(p.x - p.px, p.y - p.py) / h;
      fast = Math.max(fast, v);
      if (p.age > 1.2 && p.y - p.r < b.danger && v < 60) over = true;
    }
    this.over = over ? this.over + dt : 0;
    if (this.over > 2.2) {
      this.overflow = true;
      this.finish();
      return;
    }
    if (this.queue.length === 0 && this.cooldown === 0) {
      this.calm = fast < 25 ? this.calm + dt : 0;
      if (this.calm > 0.9) this.finish();
    }
  }

  private merge(): void {
    const ps = this.pieces;
    const used = new Set<number>();
    const born: Piece[] = [];
    for (let i = 0; i < ps.length; i++) {
      const a = ps[i];
      if (a.dead || a.tier < 0 || used.has(a.id)) continue;
      for (let j = i + 1; j < ps.length; j++) {
        const c = ps[j];
        if (c.dead || c.tier !== a.tier || used.has(c.id)) continue;
        if (Math.hypot(c.x - a.x, c.y - a.y) > a.r + c.r + 1.5) continue;
        used.add(a.id);
        used.add(c.id);
        a.dead = c.dead = true;
        const top = a.tier >= T.panela.diam.length - 1;
        const tier = top ? a.tier : a.tier + 1;
        const r = Panela.radius(tier);
        const x = (a.x + c.x) / 2;
        const y = (a.y + c.y) / 2;
        const vx = ((a.x - a.px) + (c.x - c.px)) / 2;
        const vy = ((a.y - a.py) + (c.y - c.py)) / 2 - 1.5;
        if (!top) born.push({ id: this.nextId++, tier, x, y, px: x - vx, py: y - vy, r, age: 0.6, dead: false, born: this.time });
        this.score += top ? 100 : T.panela.points[tier];
        this.maxTier = Math.max(this.maxTier, tier);
        this.merges++;
        this.events.push({ t: top ? 'legend' : 'merge', x, y, v: tier });
        for (const q of ps) {
          if (q.dead || q.tier >= 0) continue;
          if (Math.hypot(q.x - x, q.y - y) < r + q.r + 10) {
            q.dead = true;
            this.popped++;
            this.score += 5;
            this.events.push({ t: 'pop', x: q.x, y: q.y, v: -1 });
          }
        }
        break;
      }
    }
    if (used.size || ps.some((p) => p.dead)) this.pieces = ps.filter((p) => !p.dead).concat(born);
  }

  private finish(): void {
    this.done = true;
    this.events.push({ t: 'done', x: 0, y: 0, v: this.maxTier });
  }

  get bonus(): number {
    return T.panela.bonus[this.maxTier] ?? 0;
  }
}
