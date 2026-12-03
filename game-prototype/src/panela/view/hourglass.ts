import { Container, Graphics, Sprite } from 'pixi.js';
import type { Pot } from '../sim/pot.ts';
import { BOX } from '../sim/rules.ts';
import { ART } from './assets.ts';
import { lessMotion } from './goo.ts';
import { mix } from './heat.ts';

/**
 * The hourglass ("ampulheta") of the held piece: a small glass beside it whose sand runs out with the
 * piece's time (Pot.held of Pot.limit fixed steps). Quiet while there is time: cool blue sand. In the
 * last 30% the sand turns warm (yellow, then red), the glass wobbles a little and glows, and a fuse
 * lights around the piece and burns down to the moment it drops; in the last heat stage a soft tick
 * plays in the last 1.5 s (the game plays it, through a view cue). When the next piece is ready the
 * glass flips over. It stands beside the piece (above the pot's opening, or under the pressure lid
 * with the piece), on the side away from the right wall: never over the aim guide or the pile. Presentation only: the Pot counts the time.
 * With prefers-reduced-motion: no wobble, no flip, a steady spark.
 */

const INK = 0x1b0d26;
const WOOD = 0xb5713a;
/** cool blue sand while there is time (like the calm gas flames), then warm: yellow, orange, red */
const CALM = 0x8fd4ff;
const WARM = 0xffd23f;
const ORANGE = 0xff9a2e;
const HOT = 0xff4d5e;
/** the last fraction of a piece's time: warm sand, wobble, the fuse */
export const WARN = 0.3;
/** in the last heat stage: a soft tick at these seconds left */
const TICKS = [1.5, 1.0, 0.5];
/** seconds of the flip when a new piece is ready */
const FLIP = 0.24;
/** the glass (design px): half height of the glass, half width of a bulb and of the neck */
const GH = 22;
const BW = 15;
const NW = 2.6;
/** from the piece's edge to the glass's center */
const GAP = 39;
/** the glass is drawn this much bigger than the sizes above */
const SIZE = 1.15;

/** half width of the glass at height a (0: the neck .. GH: the cap) */
const hw = (a: number) => NW + (BW - NW) * Math.pow(Math.sin((Math.min(GH, Math.max(0, a)) / GH) * (Math.PI / 2)), 0.8);
const ease = (u: number) => u * u * (3 - 2 * u);

/** color of the sand: calm blue, then (k = 0 at 30% of the time left .. 1 at none) straight to warm
 *  yellow, orange and red (no muddy blend of blue into yellow) */
export function sandColor(k: number): number {
  return k <= 0 ? CALM : k < 0.5 ? mix(WARM, ORANGE, k / 0.5) : mix(ORANGE, HOT, (k - 0.5) / 0.5);
}

/** draw the glass with u of its sand still on top (0..1), centered on (0, 0); stream: sand falling */
export function drawGlass(g: Graphics, u: number, sand: number, stream: boolean): void {
  // the glass, behind the sand
  const side: number[] = [];
  for (let y = -GH; y <= GH; y += 2) side.push(hw(Math.abs(y)), y);
  const glass: number[] = [...side];
  for (let i = side.length - 2; i >= 0; i -= 2) glass.push(-side[i], side[i + 1]);
  g.poly(glass).fill({ color: 0xeaf6ff, alpha: 0.4 });
  // sand left on top: sits in the lower part of the top bulb, with a dip where it drains
  const top = u * (GH - 3);
  if (top > 0.6) {
    const pts: number[] = [-hw(top), -top, 0, -top + Math.min(2.5, top * 0.35), hw(top), -top];
    for (let y = -top + 2; y < 0; y += 2) pts.push(hw(-y), y);
    pts.push(NW, 0, -NW, 0);
    for (let y = -2; y > -top; y -= 2) pts.push(-hw(-y), y);
    g.poly(pts).fill(sand);
  }
  // sand that fell: a mound in the bottom bulb
  const pb = (1 - u) * (GH - 4);
  if (pb > 0.6) {
    const ys = GH - pb * 0.55;
    const pts: number[] = [-hw(GH) + 0.5, GH];
    for (let y = GH - 2; y > ys; y -= 2) pts.push(-hw(y), y);
    pts.push(-hw(ys), ys, -0.45 * hw(ys), ys - pb * 0.33, 0, GH - pb, 0.45 * hw(ys), ys - pb * 0.33, hw(ys), ys);
    for (let y = Math.ceil(ys + 0.01); y < GH; y += 2) pts.push(hw(y), y);
    pts.push(hw(GH) - 0.5, GH);
    g.poly(pts).fill(sand);
  }
  if (stream && u > 0.01) g.moveTo(0, -1).lineTo(0, GH - pb).stroke({ width: 2.4, color: sand });
  g.poly(glass).stroke({ width: 3.2, color: INK, join: 'round' });
  // shine on the glass
  g.moveTo(-BW + 5, -GH + 4).lineTo(-BW + 6.5, -GH + 11).stroke({ width: 3, color: 0xffffff, alpha: 0.7, cap: 'round' });
  g.moveTo(-BW + 4.5, GH - 11).lineTo(-BW + 5, GH - 6).stroke({ width: 3, color: 0xffffff, alpha: 0.5, cap: 'round' });
  // wooden frame: two posts and the caps
  g.roundRect(-BW - 5, -GH - 1, 5, 2 * GH + 2, 2.5).fill(WOOD).stroke({ width: 3, color: INK });
  g.roundRect(BW, -GH - 1, 5, 2 * GH + 2, 2.5).fill(WOOD).stroke({ width: 3, color: INK });
  g.roundRect(-BW - 7, -GH - 8, 2 * BW + 14, 8, 4).fill(WOOD).stroke({ width: 3.2, color: INK });
  g.roundRect(-BW - 7, GH, 2 * BW + 14, 8, 4).fill(WOOD).stroke({ width: 3.2, color: INK });
}

export class Hourglass {
  readonly layer = new Container();
  /** where the glass is (the tutorial points at it) and whether it shows */
  readonly spot = { x: 0, y: 0, on: false };
  private glow = new Sprite();
  private fuse = new Graphics();
  private spark = new Sprite();
  private core = new Sprite();
  private box = new Container();
  private g = new Graphics();
  private alpha = 0;
  private t = 0;
  private idx = -1;
  private waiting = true;
  private flipT = -1;
  private side = 1;
  private hx = NaN;
  private hy = NaN;
  private tickN = 0;

  constructor() {
    for (const s of [this.glow, this.spark, this.core]) {
      s.texture = ART.glow;
      s.anchor.set(0.5);
      s.blendMode = 'add';
      s.visible = false;
    }
    this.glow.tint = 0xff7a2a;
    this.core.tint = 0xffffff;
    this.box.addChild(this.g);
    this.layer.addChild(this.glow, this.fuse, this.spark, this.core, this.box);
    this.layer.visible = false;
  }

  /** the game was restarted in the middle (a replay): start fresh */
  reset(): void {
    this.idx = -1;
    this.alpha = 0;
    this.hx = this.hy = NaN;
  }

  /**
   * px, py, r: the held piece; show: the piece is on screen; stage: heat stage (ticks only in the
   * last); ringR: radius of the fuse. Returns the tick to play this frame (0, 1, 2) or -1.
   */
  update(p: Pot, dt: number, px: number, py: number, r: number, show: boolean, stage: number, ringR: number): number {
    this.t += dt;
    const lim = p.limit;
    const on = show && lim > 0;
    this.alpha += ((on ? 1 : 0) - this.alpha) * Math.min(1, dt * 10);
    this.spot.on = on && this.alpha > 0.5;
    if (!on && this.alpha < 0.02) {
      this.layer.visible = false;
      this.fuse.clear();
      this.idx = -1;
      this.hx = this.hy = NaN;
      return -1;
    }
    this.layer.visible = true;
    const calm = lessMotion();
    const ready = on && p.canDrop();
    // a new piece: the glass shows the spent sand until the piece is ready, then flips over
    if (p.index !== this.idx) { this.idx = p.index; this.waiting = true; this.tickN = 0; }
    if (this.waiting && ready) { this.waiting = false; this.flipT = calm ? FLIP : 0; }
    const frac = ready ? Math.max(0, 1 - p.held / lim) : 1;
    let u = frac;
    let rot = 0;
    let k = 0;
    if (this.waiting) u = 0;
    else if (this.flipT >= 0 && this.flipT < FLIP) {
      this.flipT += dt;
      u = 0;
      rot = Math.PI * ease(Math.min(1, this.flipT / FLIP));
    } else if (frac < WARN) k = (WARN - frac) / WARN;
    const sand = sandColor(k);
    let sc = 1;
    if (k > 0 && !calm) {
      rot += Math.sin(this.t * 19) * 0.13 * Math.pow(k, 0.7);
      sc = 1 + 0.07 * k * Math.abs(Math.sin(this.t * 9.5));
    }

    // beside the piece, on the side away from the right wall (it changes side with some slack)
    if (this.side > 0 && px > BOX.x1 - r - 64) this.side = -1;
    else if (this.side < 0 && px < BOX.x1 - r - 104) this.side = 1;
    const tx = px + this.side * (r + GAP);
    // with the pressure lid the piece hangs under it, inside the pot: the glass stays level with it
    const ty = p.lid ? py : Math.min(py, BOX.top - (GH + 8) * SIZE - 4);
    if (Number.isNaN(this.hx)) { this.hx = tx; this.hy = ty; }
    const f = Math.min(1, dt * 14);
    this.hx += (tx - this.hx) * f;
    this.hy += (ty - this.hy) * f;
    this.spot.x = this.hx;
    this.spot.y = this.hy;

    this.g.clear();
    drawGlass(this.g, u, sand, ready && !this.waiting && u > 0);
    this.box.position.set(this.hx, this.hy);
    this.box.rotation = rot;
    this.box.scale.set(sc * SIZE);
    this.box.alpha = this.alpha * (ready ? 1 : 0.55);

    // warm: a glow behind the glass and the fuse around the piece, burning down to the drop
    this.glow.visible = k > 0;
    this.fuse.clear();
    this.spark.visible = this.core.visible = k > 0;
    if (k > 0) {
      this.glow.position.set(this.hx, this.hy);
      this.glow.width = this.glow.height = 104 + 20 * k;
      this.glow.alpha = 0.32 * Math.min(1, k * 2) * this.alpha;
      const left = frac / WARN;
      const a = Math.min(1, k * 6) * this.alpha;
      const a0 = -Math.PI / 2 + Math.PI * 2 * (1 - left);
      const a1 = Math.PI * 1.5;
      if (left > 0.002) {
        this.fuse.arc(px, py, ringR, a0, a1).stroke({ width: 8, color: INK, alpha: 0.5 * a, cap: 'round' });
        this.fuse.arc(px, py, ringR, a0, a1).stroke({ width: 4.5, color: sand, alpha: a, cap: 'round' });
      }
      const sx = px + Math.cos(a0) * ringR;
      const sy = py + Math.sin(a0) * ringR;
      const fl = calm ? 1 : 0.85 + 0.3 * Math.random();
      this.spark.position.set(sx, sy);
      this.spark.tint = sand;
      this.spark.width = this.spark.height = 30 * fl;
      this.spark.alpha = a;
      this.core.position.set(sx, sy);
      this.core.width = this.core.height = 11 * fl;
      this.core.alpha = a;
    }

    // the soft ticks of the final stretch
    if (stage >= 3 && ready && this.tickN < TICKS.length) {
      const secs = (lim - p.held) / 60;
      if (secs <= TICKS[this.tickN]) {
        const n = this.tickN;
        while (this.tickN < TICKS.length && secs <= TICKS[this.tickN]) this.tickN++;
        return n;
      }
    }
    return -1;
  }
}
