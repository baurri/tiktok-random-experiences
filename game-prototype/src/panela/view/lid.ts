import { Assets, Container, Graphics, Sprite, Texture } from 'pixi.js';
import type { Pot, PotEvent } from '../sim/pot.ts';
import { BOX, LID_SHAPE, POT } from '../sim/rules.ts';
import { THEME } from '../themes.ts';
import { ART } from './assets.ts';
import { lessMotion } from './goo.ts';

/**
 * The pressure-cooker lid of the solo modes ("a pilha sobe, a tampa desce"): our pot's own oval lid,
 * closing from the inside like a Brazilian pressure cooker ("fechamento interno"), drawn from
 * public/panela/lid.png and lid_valve.png (made from pot.png's own steel) at the pot's scale and with
 * the theme's pot tint. Its edge ellipse is the pot's inner rim: at the start it sits in the rim opening;
 * as it goes down into the pot it is hidden behind the pot's front walls and shows through the cut-away
 * window, like a real lid seen inside the pot. The Pot moves it (Pot.lidY, LidRules in rules.ts) and it
 * is solid: the held piece hangs just under it and nothing passes it. This only draws it, where the Pot
 * has it: a soft shadow on the pile below, the weighted valve ("pino") rocking faster as the pressure
 * builds, a jolt and a wisp from the valve at each notch down (the game plays a short hiss), a steam
 * puff scaled to the fusion that pushes it up, a jet of steam for a big push (the whistle, "piii") and a
 * long one when it whistles at the end. Its underside glows yellow when the pile is close and blinks red
 * in danger. With prefers-reduced-motion: no jolt, no rocking, fewer and slower puffs.
 */

/** lid.png (598×198, in pot.png px): center of its edge ellipse (seats on the pot's inner rim at
 *  (407, 101)), its underside at the center, the valve's place; lid_valve.png pivots at its bottom center */
const ART_W = 598;
const ART_H = 198;
const EDGE_X = 299;
const EDGE_Y = 100.4;
const UNDER_Y = 195.8;
const VALVE_Y = 86.5;
const PIVOT = { x: 34.5, y: 97, w: 69, h: 97 };
const S = POT.scale;
/** pot.png px → design px */
const px = (x: number) => POT.x + x * S;
const py = (y: number) => POT.y + y * S;
/** the pot's inner rim in pot.png px, and the inner edges of the front cut-away window */
const RIM = { x: 407, y: 101, a: 296, b: 73 };
const WIN_L = 229;
const WIN_R = 586;

const INK = 0x141414;
const RED = 0xff4d5e;
const YELLOW = 0xffd23f;
const MAX_PUFFS = 80;

let artLoad: Promise<void> | null = null;
const art = { lid: null as Texture | null, valve: null as Texture | null };
/** the lid's art, loaded once (the vector stand-in shows until it is there) */
function loadArt(): Promise<void> {
  artLoad ??= Promise.all([
    Assets.load<Texture>({ src: 'panela/lid.png', data: { autoGenerateMipmaps: true, scaleMode: 'linear' } }),
    Assets.load<Texture>({ src: 'panela/lid_valve.png', data: { autoGenerateMipmaps: true, scaleMode: 'linear' } }),
  ]).then(([l, v]) => { art.lid = l; art.valve = v; }).catch(() => { /* the vector stand-in stays */ });
  return artLoad;
}

/** a cartoon steam cloud: three white bubbles with a soft lavender outline, drawn once */
let puffTex: Texture | null = null;
function puffTexture(): Texture {
  if (puffTex) return puffTex;
  const c = document.createElement('canvas');
  c.width = 96;
  c.height = 80;
  const g = c.getContext('2d')!;
  const blobs: [number, number, number][] = [[34, 46, 22], [58, 42, 25], [47, 28, 18]];
  g.lineWidth = 7;
  g.strokeStyle = 'rgba(176,164,200,0.85)';
  for (const [x, y, r] of blobs) { g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.stroke(); }
  g.fillStyle = '#ffffff';
  for (const [x, y, r] of blobs) { g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill(); }
  g.fillStyle = 'rgba(214,206,232,0.9)';
  g.beginPath(); g.ellipse(58, 56, 16, 6, 0, 0, Math.PI * 2); g.fill();
  puffTex = Texture.from(c);
  return puffTex;
}

/** the vector stand-in (until the art loads), in lid.png px around the edge ellipse's center */
function drawStandIn(g: Graphics): void {
  const a = 296;
  const b = 73.4;
  const band = UNDER_Y - EDGE_Y - b;
  g.ellipse(0, band, a, b).fill(0x8c8c8c).stroke({ width: 6, color: INK });
  g.rect(-a, 0, 2 * a, band).fill(0x8c8c8c);
  g.moveTo(-a, 0).lineTo(-a, band).moveTo(a, 0).lineTo(a, band).stroke({ width: 6, color: INK });
  g.ellipse(0, 0, a, b).fill(0xc2c2c2).stroke({ width: 6, color: INK });
  g.ellipse(0, -8, a * 0.82, b * 0.78).fill(0xb4b4b4).stroke({ width: 4, color: INK });
  g.ellipse(0, VALVE_Y - EDGE_Y, 22, 8).fill(0x3a3a3a).stroke({ width: 3, color: INK });
  for (const x of [-120, 120]) g.roundRect(x - 9, -78, 18, 40, 6).fill(0x2a2a2a).stroke({ width: 4, color: INK });
  g.roundRect(-170, -96, 340, 26, 13).fill(0x2a2a2a).stroke({ width: 5, color: INK });
}

/** where the lid can be seen: everything but the pot's front walls (below the rim's front arc, outside
 *  the cut-away window), in design px */
function drawMask(g: Graphics): void {
  const arc = (x: number) => RIM.y + RIM.b * Math.sqrt(Math.max(0, 1 - ((x - RIM.x) / RIM.a) ** 2));
  const pts: number[] = [px(-300), py(-700), px(1116), py(-700), px(1116), py(RIM.y)];
  for (let x = RIM.x + RIM.a; x >= WIN_R; x -= 6) pts.push(px(x), py(arc(x)));
  pts.push(px(WIN_R), py(arc(WIN_R)), px(WIN_R), py(1300), px(WIN_L), py(1300), px(WIN_L), py(arc(WIN_L)));
  for (let x = WIN_L; x >= RIM.x - RIM.a; x -= 6) pts.push(px(x), py(arc(x)));
  pts.push(px(RIM.x - RIM.a), py(RIM.y), px(-300), py(RIM.y));
  g.poly(pts).fill(0xffffff);
}

interface Puff { sp: Sprite; x: number; y: number; vx: number; vy: number; life: number; max: number; s0: number; s1: number; spin: number; a: number }

export class LidView {
  /** behind the pieces, in front of the pot: the lid (masked by the pot's front walls) */
  readonly layer = new Container();
  /** over the pieces (under the held piece): the lid's soft shadow on the pile */
  readonly shadow = new Graphics();
  /** over everything in the pot: steam from the valve */
  readonly steam = new Container();
  /** the valve's tip, where the steam comes out (the 'PIII!' text, the boiling wisps) */
  readonly tip = { x: 0, y: 0 };
  private body = new Container();
  private lidSp = new Sprite();
  private valveSp = new Sprite();
  private standIn = new Graphics();
  private mask = new Graphics();
  private edge = new Graphics();
  private glow = new Sprite();
  private puffs: Puff[] = [];
  private spare: Sprite[] = [];
  /** a little jolt at each notch down (px, spring) */
  private bump = 0;
  private bumpV = 0;
  /** the valve jiggling after a push (decays) */
  private agit = 0;
  /** seconds of steam jet left (the whistle), its strength, its spawn clock */
  private jet = 0;
  private jetK = 1;
  private jetAcc = 0;
  private t = 0;

  constructor() {
    drawStandIn(this.standIn);
    drawMask(this.mask);
    this.lidSp.anchor.set(EDGE_X / ART_W, EDGE_Y / ART_H);
    this.valveSp.anchor.set(PIVOT.x / PIVOT.w, PIVOT.y / PIVOT.h);
    this.valveSp.position.set(0, VALVE_Y - EDGE_Y);
    this.body.scale.set(S);
    this.body.addChild(this.standIn, this.lidSp, this.valveSp);
    this.body.mask = this.mask;
    this.glow.texture = ART.glow;
    this.glow.anchor.set(0.5);
    this.glow.tint = RED;
    this.glow.blendMode = 'add';
    this.glow.visible = false;
    this.layer.addChild(this.mask, this.body, this.glow, this.edge);
    this.layer.visible = false;
    this.useArt();
    if (!art.lid) void loadArt().then(() => this.useArt());
    puffTexture();
  }

  /** the art is there: the sprites replace the stand-in (the theme's pot tint on the steel) */
  private useArt(): void {
    if (!art.lid || !art.valve || this.lidSp.destroyed) return;
    this.lidSp.texture = art.lid;
    this.valveSp.texture = art.valve;
    this.lidSp.tint = THEME.potTint ?? 0xffffff;
    this.standIn.visible = false;
  }

  /** a new panela (or a replay starting in the middle) */
  reset(): void {
    this.bump = this.bumpV = 0;
    this.agit = 0;
    this.jet = 0;
    for (const p of this.puffs) { p.sp.visible = false; this.spare.push(p.sp); }
    this.puffs.length = 0;
  }

  private puff(x: number, y: number, vx: number, vy: number, life: number, s0: number, s1: number, a = 0.95): void {
    let sp = this.spare.pop();
    if (!sp) {
      if (this.puffs.length >= MAX_PUFFS) return;
      sp = new Sprite(puffTexture());
      sp.anchor.set(0.5);
      this.steam.addChild(sp);
    }
    sp.visible = true;
    sp.rotation = Math.random() * 0.6 - 0.3;
    const q = { sp, x, y, vx, vy, life, max: life, s0, s1, spin: (Math.random() - 0.5) * 1.6, a };
    this.puffs.push(q);
    this.place(q);
  }

  private place(p: Puff): void {
    const u = 1 - p.life / p.max;
    p.sp.position.set(p.x, p.y);
    p.sp.scale.set((p.s0 + (p.s1 - p.s0) * Math.sqrt(u)) / 96);
    p.sp.alpha = p.a * Math.min(1, u * 8) * (u > 0.45 ? (1 - u) / 0.55 : 1);
  }

  /** the lid moved (a 'lid' event of the Pot) */
  event(e: Extract<PotEvent, { t: 'lid' }>): void {
    if (!this.layer.visible) return;
    const reduced = lessMotion();
    const x = this.tip.x;
    const y = this.tip.y;
    if (e.k === 'down') {
      // a notch down: a little jolt and a wisp
      if (!reduced) this.bumpV += 55;
      this.puff(x + 4, y, 10 + Math.random() * 20, -70, reduced ? 0.5 : 0.8, 16, 40, 0.75);
      this.agit = Math.max(this.agit, 0.25);
    } else if (e.k === 'push') {
      // pushed up: a puff of steam scaled to the fusion (a popped Maxixe: a small one)
      const t = Math.max(0, e.tier);
      const n = reduced ? Math.min(3, 1 + (t >> 2)) : Math.min(11, 2 + t);
      const size = 30 + t * 8;
      const speed = (reduced ? 0.4 : 1) * (120 + t * 28);
      for (let i = 0; i < n; i++) {
        const a = -Math.PI / 2 + (i / Math.max(1, n - 1) - 0.5) * (0.9 + t * 0.08) + (Math.random() - 0.5) * 0.25;
        this.puff(x, y, Math.cos(a) * speed, Math.sin(a) * speed, 0.75 + t * 0.06 + Math.random() * 0.2, size * 0.45, size * (1.2 + Math.random() * 0.5));
      }
      this.agit = Math.min(1.6, this.agit + 0.35 + t * 0.12);
      // a Mini Quiabo or more (and a banquet): the whistle, a jet of steam
      if (e.tier >= 6) { this.jet = Math.max(this.jet, 0.9 + (e.tier - 6) * 0.2); this.jetK = 1 + (e.tier - 6) * 0.25; }
    } else {
      // it whistled: game over
      this.jet = 2.4;
      this.jetK = 1.5;
      this.agit = 2;
    }
  }

  /** danger: 0..1 of the overflow time spent (the pile pressed against the lid); near: the pile is close */
  update(p: Pot, dt: number, danger: number, near: boolean): void {
    const on = !!p.lid;
    this.layer.visible = on;
    this.steam.visible = on;
    this.shadow.visible = on;
    if (!on) return;
    this.t += dt;
    const t = this.t;
    const reduced = lessMotion();
    if (reduced) { this.bump = this.bumpV = 0; } else {
      const h = Math.min(dt, 1 / 30);
      this.bumpV += (-this.bump * 520 - this.bumpV * 22) * h;
      this.bump += this.bumpV * h;
    }
    // the Pot's lid: lidY is the front of its underside at the center
    const y = p.lidY + this.bump;
    const cx = LID_SHAPE.cx;
    const ey = y - (UNDER_Y - EDGE_Y) * S;
    this.body.position.set(cx, ey);

    // the valve: rocks faster as the lid goes down (the pressure), after a push and in the whistle
    const press = Math.max(0, Math.min(1, (p.lidY - p.lidTop) / 160));
    this.agit = Math.max(0, this.agit - dt * 1.6);
    const jetOn = this.jet > 0;
    let rot = 0;
    if (!reduced) {
      const amp = 0.04 + 0.14 * press + 0.2 * Math.min(1, this.agit) + (jetOn ? 0.22 : 0) + (danger > 0 ? 0.1 : 0);
      rot = amp * Math.sin(t * (9 + 10 * press + 8 * Math.min(1, this.agit) + (jetOn ? 16 : 0)));
    }
    this.valveSp.rotation = rot;
    const vx = cx;
    const vy = ey + (VALVE_Y - EDGE_Y) * S;
    const L = PIVOT.h * 0.92 * S;
    this.tip.x = vx + Math.sin(rot) * L;
    this.tip.y = vy - Math.cos(rot) * L;

    // the soft shadow it casts on the pile, under the front of its underside (only in the window)
    const sh = this.shadow.clear();
    const x0 = BOX.x0;
    const x1 = BOX.x1;
    const under = (x: number) => y - LID_SHAPE.b + LID_SHAPE.b * Math.sqrt(Math.max(0, 1 - ((x - cx) / LID_SHAPE.a) ** 2));
    for (let k = 0; k < 7; k++) {
      const pts: number[] = [];
      for (let x = x0; x <= x1 + 0.1; x += (x1 - x0) / 12) pts.push(x, under(x) + k * 9);
      for (let x = x1; x >= x0 - 0.1; x -= (x1 - x0) / 12) pts.push(x, under(x) + (k + 1) * 9);
      sh.poly(pts).fill({ color: 0x1a0d22, alpha: 0.3 * (1 - k / 7) * (1 - k / 7) });
    }

    // the underside: yellow when the pile is close, blinking red in danger, and a red glow under it
    const e = this.edge.clear();
    if (danger > 0 || near) {
      const blink = danger > 0 ? (reduced ? 0.9 : 0.55 + 0.45 * Math.sin(t * 14)) : 0.85;
      const color = danger > 0 ? RED : YELLOW;
      const pts: number[] = [];
      for (let x = x0 + 4; x <= x1 - 4 + 0.1; x += (x1 - x0 - 8) / 16) pts.push(x, under(x) - 3);
      e.poly(pts, false).stroke({ width: 7, color: INK, alpha: 0.5 * blink, cap: 'round', join: 'round' });
      e.poly(pts, false).stroke({ width: 4.5, color, alpha: blink, cap: 'round', join: 'round' });
    }
    this.glow.visible = danger > 0;
    if (danger > 0) {
      this.glow.position.set(cx, y + 18);
      this.glow.width = x1 - x0 + 40;
      this.glow.height = 90 + 40 * danger;
      this.glow.alpha = (0.25 + 0.3 * danger) * (reduced ? 1 : 0.75 + 0.25 * Math.sin(t * 14));
    }

    // the whistle: a jet of steam out of the valve, rising out of the pot
    if (jetOn) {
      this.jet -= dt;
      this.jetAcc += dt * (reduced ? 8 : 34);
      while (this.jetAcc >= 1) {
        this.jetAcc -= 1;
        const sp = (reduced ? 160 : 540) * this.jetK * (0.8 + Math.random() * 0.4);
        const a = -Math.PI / 2 + rot * 0.6 + (Math.random() - 0.5) * 0.22;
        this.puff(this.tip.x, this.tip.y, Math.cos(a) * sp, Math.sin(a) * sp, 0.6 + Math.random() * 0.25, 14, 50 * this.jetK + Math.random() * 20, 0.9);
      }
    } else if (!reduced && danger > 0 && Math.random() < dt * 10) {
      // in danger the valve leaks little wisps
      this.puff(this.tip.x, this.tip.y, (Math.random() - 0.5) * 60, -130, 0.55, 12, 34, 0.75);
    }

    for (let i = this.puffs.length - 1; i >= 0; i--) {
      const q = this.puffs[i];
      q.life -= dt;
      if (q.life <= 0) {
        q.sp.visible = false;
        this.spare.push(q.sp);
        this.puffs[i] = this.puffs[this.puffs.length - 1];
        this.puffs.pop();
        continue;
      }
      const k = Math.max(0, 1 - 2.2 * dt);
      q.vx *= k;
      q.vy = q.vy * k - 30 * dt;
      q.x += q.vx * dt;
      q.y += q.vy * dt;
      q.sp.rotation += q.spin * dt;
      this.place(q);
    }
  }
}
