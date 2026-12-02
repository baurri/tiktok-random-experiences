import { Container, Sprite, Texture } from 'pixi.js';
import type { Pot } from '../sim/pot.ts';
import { BOX, POT } from '../sim/rules.ts';
import type { FlameFit } from '../themes.ts';
import { ART } from './assets.ts';

/**
 * How hot the panela is: the stove flames, a glow on the burner, steam out of the pot and bubbles
 * inside it. A match goes through 4 heat stages (0..3), counted in pieces dropped: the points where
 * the rules start sending Maxixes more often, and in the Panela do Dia the last 10 pieces.
 * The flames sit on the gas burner painted at the bottom of pot.png, which is drawn over every
 * theme's scene; a theme can still move, resize or hide them (FlameFit in themes.ts).
 * Presentation only: nothing here feeds back into the Pot, so replays stay identical.
 */

/** pieces dropped at which stages 1, 2 and 3 start */
export function heatMarks(p: Pot): [number, number, number] {
  const ramp = p.seq.rules.inv.ramp.map((r) => r.at).filter((a) => a > 0).sort((a, b) => a - b);
  if (p.length !== null) {
    // numbered panela: the rule ramps, then the final countdown
    const last = Math.max(3, p.length - 10);
    const early = ramp.filter((a) => a < last - 2);
    const m1 = early[0] ?? Math.round(last * 0.5);
    const m2 = Math.max(m1 + 1, early[1] ?? Math.round((m1 + last) / 2));
    return [m1, m2, Math.max(m2 + 1, last)];
  }
  // endless (free, two players): the rule ramps, spaced on if there are fewer than three
  const m1 = ramp[0] ?? (p.duo ? 20 : 60);
  const m2 = ramp[1] ?? m1 * 2;
  return [m1, m2, ramp[2] ?? m2 + (m2 - m1)];
}

export function heatStage(p: Pot, marks: [number, number, number]): number {
  return (p.index >= marks[0] ? 1 : 0) + (p.index >= marks[1] ? 1 : 0) + (p.index >= marks[2] ? 1 : 0);
}

/** the burner flames painted in pot.png: center x, base y, height (image px) */
const PAINTED: [number, number, number][] = [
  [166, 832, 40], [232, 864, 55], [278, 875, 57], [326, 883, 51], [374, 888, 58],
  [452, 889, 59], [499, 882, 50], [546, 875, 56], [587, 861, 51], [652, 834, 48],
];
/** center of the painted burner (image px): the flame fit of a theme scales around it */
const BURNER = { x: 410, y: 872 };

/**
 * The burner painted at the bottom of pot.png, below the pot's bottom outline (image px, a polygon
 * that runs inside the black outline): a theme's pot tint leaves this part with its own colors.
 */
export const BURNER_AREA = [
  136, 931, 140, 770, 160, 782, 180, 792, 200, 801, 220, 807, 240, 813, 260, 818, 280, 822, 300, 827,
  320, 830, 340, 832, 360, 833, 380, 834, 400, 836, 420, 835, 440, 834, 460, 833, 480, 831, 500, 829,
  520, 825, 540, 821, 560, 817, 580, 811, 600, 805, 620, 798, 640, 789, 660, 778, 680, 765, 684, 931,
];

let flameTex: Texture | null = null;
let bubbleTex: Texture | null = null;

/** a soft white teardrop (tinted per layer), drawn once on a 2D canvas */
function flameTexture(): Texture {
  if (flameTex) return flameTex;
  const c = document.createElement('canvas');
  c.width = 64;
  c.height = 128;
  const g = c.getContext('2d')!;
  // draw the shape off the canvas and keep only its blurred shadow: soft edges on every browser
  g.shadowColor = '#ffffff';
  g.shadowBlur = 9;
  g.shadowOffsetX = 200;
  g.translate(-200, 0);
  g.fillStyle = '#ffffff';
  g.beginPath();
  g.moveTo(32, 12);
  g.bezierCurveTo(40, 46, 53, 68, 51, 94);
  g.arc(32, 94, 19, 0, Math.PI);
  g.bezierCurveTo(11, 68, 24, 46, 32, 12);
  g.fill();
  flameTex = Texture.from(c);
  return flameTex;
}

function bubbleTexture(): Texture {
  if (bubbleTex) return bubbleTex;
  const c = document.createElement('canvas');
  c.width = c.height = 32;
  const g = c.getContext('2d')!;
  g.strokeStyle = 'rgba(255,255,255,0.9)';
  g.lineWidth = 3;
  g.beginPath();
  g.arc(16, 16, 12, 0, Math.PI * 2);
  g.stroke();
  g.fillStyle = 'rgba(255,255,255,0.85)';
  g.beginPath();
  g.arc(11, 11, 3, 0, Math.PI * 2);
  g.fill();
  bubbleTex = Texture.from(c);
  return bubbleTex;
}

/** blend two 0xRRGGBB colors */
export function mix(a: number, b: number, u: number): number {
  const k = Math.max(0, Math.min(1, u));
  const ch = (s: number) => Math.round(((a >> s) & 255) * (1 - k) + ((b >> s) & 255) * k) << s;
  return ch(16) | ch(8) | ch(0);
}

interface Flame { outer: Sprite; core: Sprite; h: number; ph: number }
interface Wisp { sp: Sprite; life: number; max: number; x: number; y: number; vy: number; amp: number; ph: number; s0: number; s1: number; peak: number }
interface Bubble { sp: Sprite; x: number; y: number; vy: number; ph: number; top: number }

export class Heat {
  /** over the pot sprite and behind the pieces: burner glow, flames, the hot bottom, bubbles */
  readonly under = new Container();
  /** over the pieces: steam */
  readonly steam = new Container();
  /** 0 = calm .. 1 = full heat (a little more in danger), smoothed; the flames' height */
  heat = 0;
  private danger = 0;
  private flames: Flame[] = [];
  private burner = new Sprite();
  private bottom = new Sprite();
  private wisps: Wisp[] = [];
  private freeW: Sprite[] = [];
  private bubbles: Bubble[] = [];
  private freeB: Sprite[] = [];
  private bubbleLayer = new Container();
  private spawnW = 0;
  private spawnB = 0;
  private t = 0;
  private fit: FlameFit;

  /** fit: where the theme wants the flames (default: on the burner painted in pot.png) */
  constructor(fit: FlameFit = { dx: 0, dy: 0, scale: 1, show: true }) {
    this.fit = fit;
    const ft = flameTexture();
    const k = fit.scale;
    const bx = POT.x + BURNER.x * POT.scale + fit.dx;
    const by = POT.y + BURNER.y * POT.scale + fit.dy;
    this.burner.texture = ART.glow;
    this.burner.anchor.set(0.5);
    this.burner.blendMode = 'add';
    this.burner.position.set(bx, by);
    this.burner.visible = fit.show;
    this.bottom.texture = ART.glow;
    this.bottom.anchor.set(0.5);
    this.bottom.blendMode = 'add';
    this.bottom.position.set((BOX.x0 + BOX.x1) / 2, BOX.bottom - 6);
    this.bottom.alpha = 0;
    this.under.addChild(this.burner, this.bottom, this.bubbleLayer);
    PAINTED.forEach(([cx, fy, h], i) => {
      const outer = new Sprite(ft);
      const core = new Sprite(ft);
      for (const s of [outer, core]) {
        s.anchor.set(0.5, 0.9);
        s.blendMode = 'add';
        s.position.set(bx + (cx - BURNER.x) * POT.scale * k, by + (fy - 2 - BURNER.y) * POT.scale * k);
        s.visible = fit.show;
        this.under.addChild(s);
      }
      this.flames.push({ outer, core, h: h * POT.scale * k, ph: i * 1.7 + (i % 3) * 0.9 });
    });
  }

  /**
   * target: 0..1 heat of the stage; danger: 0..1 (the pile at the line); bubbles: per second
   */
  update(dt: number, target: number, danger: number, bubbles: number): void {
    this.t += dt;
    const t = this.t;
    this.heat += (target - this.heat) * Math.min(1, dt * 1.1);
    this.danger += (danger - this.danger) * Math.min(1, dt * 4);
    const h = this.heat;
    const d = this.danger;

    // flames: flicker over the painted ones, taller and brighter with the heat, orange in danger
    const outerTint = mix(mix(0x2a64ff, 0x3f8cff, h), 0xff6a2a, d);
    const coreTint = mix(0x7fd0ff, 0xffd98a, d);
    for (const f of this.flames) {
      const fl = 1 + 0.12 * Math.sin(t * 13 + f.ph) + 0.07 * Math.sin(t * 29 + f.ph * 2.3) + 0.04 * Math.sin(t * 47 + f.ph * 0.7);
      const hh = f.h * (0.95 + 0.85 * h + 0.25 * d) * fl;
      f.outer.width = f.h * (0.6 + 0.1 * h);
      f.outer.height = hh * 1.1;
      f.outer.tint = outerTint;
      f.outer.alpha = 0.34 + 0.24 * h;
      f.core.width = f.h * 0.28;
      f.core.height = hh * 0.58;
      f.core.tint = coreTint;
      f.core.alpha = 0.26 + 0.18 * h;
    }
    const pulse = 1 + 0.06 * Math.sin(t * 9) + 0.04 * Math.sin(t * 21);
    this.burner.tint = outerTint;
    this.burner.width = 560 * this.fit.scale * (1 + 0.06 * h);
    this.burner.height = 84 * this.fit.scale * (1 + 0.45 * h) * pulse;
    this.burner.alpha = (0.12 + 0.2 * h + 0.12 * d) * pulse;
    // the bottom of the pot glows when it boils
    this.bottom.tint = mix(0xff9a3a, 0xff3a2a, d);
    this.bottom.width = 440;
    this.bottom.height = 150 * pulse;
    this.bottom.alpha = Math.max(0, h - 0.35) * 0.5 + d * 0.25;

    // steam out of the pot
    this.spawnW += dt * (0.25 + 2.6 * h + d);
    while (this.spawnW >= 1) { this.spawnW -= 1; this.wisp(0.05 + 0.12 * h + 0.05 * d); }
    for (let i = this.wisps.length - 1; i >= 0; i--) {
      const w = this.wisps[i];
      w.life -= dt;
      if (w.life <= 0) {
        w.sp.visible = false;
        this.freeW.push(w.sp);
        this.wisps.splice(i, 1);
        continue;
      }
      const u = 1 - w.life / w.max;
      w.sp.position.set(w.x + Math.sin(t * 1.3 + w.ph) * w.amp * u, w.y + w.vy * (w.max - w.life));
      w.sp.width = w.sp.height = w.s0 + (w.s1 - w.s0) * u;
      w.sp.alpha = w.peak * Math.sin(Math.PI * u);
    }

    // bubbles boiling up between the pieces (they sit behind them)
    this.spawnB += dt * bubbles;
    while (this.spawnB >= 1) { this.spawnB -= 1; this.bubble(); }
    for (let i = this.bubbles.length - 1; i >= 0; i--) {
      const b = this.bubbles[i];
      b.y += b.vy * dt;
      if (b.y <= b.top) {
        b.sp.visible = false;
        this.freeB.push(b.sp);
        this.bubbles.splice(i, 1);
        continue;
      }
      b.sp.position.set(b.x + Math.sin(t * 6 + b.ph) * 4, b.y);
      b.sp.alpha = Math.min(0.5, (b.y - b.top) / 60, (BOX.bottom - 8 - b.y) / 30);
    }
  }

  private wisp(peak: number): void {
    if (this.wisps.length > 24) return;
    const sp = this.freeW.pop() ?? new Sprite(ART.glow);
    sp.anchor.set(0.5);
    sp.tint = 0xf6f0ff;
    sp.visible = true;
    this.steam.addChild(sp);
    const max = 2.4 + Math.random() * 1.2;
    const s0 = 40 + Math.random() * 24;
    this.wisps.push({
      sp, life: max, max, peak, x: BOX.x0 + 34 + Math.random() * (BOX.x1 - BOX.x0 - 68), y: BOX.top + 26,
      vy: -(42 + Math.random() * 34), amp: 10 + Math.random() * 18, ph: Math.random() * 6, s0, s1: s0 + 90 + Math.random() * 70,
    });
  }

  private bubble(): void {
    if (this.bubbles.length > 30) return;
    const sp = this.freeB.pop() ?? new Sprite(bubbleTexture());
    sp.anchor.set(0.5);
    sp.visible = true;
    sp.width = sp.height = 7 + Math.random() * 9;
    this.bubbleLayer.addChild(sp);
    const y = BOX.bottom - 8;
    this.bubbles.push({ sp, x: BOX.x0 + 14 + Math.random() * (BOX.x1 - BOX.x0 - 28), y, vy: -(70 + Math.random() * 70), ph: Math.random() * 6, top: y - 200 - Math.random() * 300 });
  }
}
