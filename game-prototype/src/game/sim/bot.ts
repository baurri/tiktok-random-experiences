import { CORRIDOR, T } from './config.ts';
import type { Op } from './config.ts';
import type { Panela } from './panela.ts';
import type { World } from './world.ts';

/**
 * A reasonable (not perfect) player, for balance runs and the ?bot=1 demo: walks up the
 * corridor, takes the better portal, grabs cages, slows down so the galera can fight, waits
 * for rollers, throws the galera at clusters and keeps its distance from the boss.
 */

const PRIORITY = ['reforco', 'socao', 'ima', 'turbo', 'gingado', 'abraco', 'blindado', 'vento'];

function value(op: Op, n: number): number {
  if (op.op === 'add') return n + op.v;
  if (op.op === 'mul') return n * op.v;
  if (op.op === 'pct') return n * (1 + op.v / 100);
  return n * 1.2;
}

export class Bot {
  skill = true;
  /** casual: imitates an average player (slower reactions, imperfect choices) */
  casual: boolean;
  private seed: number;
  private react = 0;
  private portalPick = new Map<object, number>();
  private rollerGreedy = new Map<object, boolean>();
  private dodgeStomp = true;
  private lastState = '';

  constructor(opts: { casual?: boolean; seed?: number } = {}) {
    this.casual = !!opts.casual;
    this.seed = (opts.seed ?? 1) * 7919 + 13;
  }

  private rnd(): number {
    this.seed = (this.seed * 16807) % 2147483647;
    return this.seed / 2147483647;
  }

  update(w: World): void {
    if (w.mode === 'cards' && w.cards && this.casual) {
      w.pickCard(Math.floor(this.rnd() * w.cards.length));
      return;
    }
    if (w.mode === 'cards' && w.cards) {
      let best = 0;
      let rank = 99;
      w.cards.forEach((c, i) => {
        const r = PRIORITY.indexOf(c.id);
        if (r >= 0 && r < rank) { rank = r; best = i; }
      });
      w.pickCard(best);
      return;
    }
    if (w.mode !== 'play') return;
    const h = w.hero;
    const mid = (CORRIDOR.x0 + CORRIDOR.x1) / 2;
    let tx = mid;
    let ty = h.y - 400;
    let speed = 1;
    const n = w.minis.length;
    const near = w.enemies.filter((e) => e.aggro && Math.hypot(e.x - h.x, e.y - h.y) < 300);
    if (w.boss) {
      const b = w.boss;
      if (b.state === 'dead') { w.input.x = w.input.y = 0; return; }
      const dx = h.x - b.x;
      const dy = h.y - b.y;
      const d = Math.hypot(dx, dy) || 1;
      if (b.state !== this.lastState) {
        this.lastState = b.state;
        if (b.state === 'stomp') this.dodgeStomp = !this.casual || this.rnd() < 0.5;
      }
      const keep = b.state === 'stomp' && b.t < 1.25 && this.dodgeStomp ? T.boss.stompR + 120 : this.casual ? 200 : 240;
      const a = Math.atan2(dy, dx) + 0.35;
      tx = b.x + Math.cos(a) * keep;
      ty = b.y + Math.sin(a) * keep;
      if (d > keep + 60) speed = 0.8;
      if (this.skill && w.skillT <= 0) this.trySkill(w);
    } else {
      const portal = w.portals.find((p) => !p.used && p.y < h.y && h.y - p.y < 650);
      const cage = w.cages.find((c) => !c.open && c.y < h.y + 40 && h.y - c.y < 520);
      if (portal) {
        const l = value(portal.left, n);
        const r = value(portal.right, n);
        let side = l >= r ? 0 : 1;
        if (this.casual) {
          if (!this.portalPick.has(portal)) this.portalPick.set(portal, this.rnd() < 0.3 ? 1 - side : side);
          side = this.portalPick.get(portal)!;
        }
        tx = side === 0 ? CORRIDOR.x0 + 120 : CORRIDOR.x1 - 120;
      } else if (cage) {
        tx = cage.x;
        ty = cage.y;
      }
      if (near.length > 0) {
        speed = this.casual ? 0.6 : n > near.length * 2.5 ? 0.45 : 0.15;
        if (h.hp < (this.casual ? 30 : 45)) { ty = h.y + 250; speed = 0.8; }
        if (this.skill && w.skillT <= 0 && near.length >= 6) this.trySkill(w);
      } else this.react = 0;
      for (const r of w.rollers) {
        const ahead = h.y - r.y;
        if (ahead < 25 || ahead > 320) continue;   // already past its lane: keep going
        if (this.casual) {
          if (!this.rollerGreedy.has(r)) this.rollerGreedy.set(r, this.rnd() < 0.4);
          if (this.rollerGreedy.get(r)) continue;   // runs through without waiting
        }
        const dx = r.x - h.x;
        const leaving = dx * r.vx > 0 && Math.abs(dx) > r.w / 2 + 40;
        const wall = h.x < mid ? CORRIDOR.x0 + 30 : CORRIDOR.x1 - 30;
        if (leaving) { tx = h.x; ty = r.y - 220; speed = 1; }          // it moves away: dash through
        else if (ahead > 90) { tx = wall; ty = r.y + 160; speed = 0.8; } // wait by the wall, below its lane
        else { tx = h.x; ty = h.y + 200; speed = 1; }                  // too close: back off
      }
    }
    const dx = tx - h.x;
    const dy = ty - h.y;
    const d = Math.hypot(dx, dy);
    if (d < 8) { w.input.x = w.input.y = 0; return; }
    const s = speed === 0 ? 0.6 : speed;
    w.input.x = (dx / d) * s;
    w.input.y = speed === 0 ? (dy / d) * 0.6 : (dy / d) * s;
  }

  /** casual players notice the button late */
  private trySkill(w: World): void {
    if (!this.casual) { w.useSkill(); return; }
    this.react += 1 / 60;
    if (this.react > 1.5) { w.useSkill(); this.react = 0; }
  }

  /** Panela: drop next to a piece of the same tier, otherwise in the lowest spot. */
  panela(p: Panela): void {
    if (p.done || p.cooldown > 0 || p.queue.length === 0) return;
    const t = p.queue[0];
    let x = (p.box.x0 + p.box.x1) / 2;
    const same = p.pieces.filter((q) => !q.dead && q.tier === t);
    if (t >= 0 && same.length) {
      same.sort((a, b) => a.y - a.r - (b.y - b.r));
      x = same[0].x;
    } else {
      let lowest = -1;
      for (let gx = p.box.x0 + 30; gx <= p.box.x1 - 30; gx += 20) {
        let top = p.box.bottom;
        for (const q of p.pieces) if (!q.dead && Math.abs(q.x - gx) < q.r) top = Math.min(top, q.y - q.r);
        if (top > lowest) { lowest = top; x = gx; }
      }
    }
    p.aim(x);
    p.drop();
  }
}
