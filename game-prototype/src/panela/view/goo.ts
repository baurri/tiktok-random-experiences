import { Container, Graphics, Sprite, Texture } from 'pixi.js';
import type { Pot } from '../sim/pot.ts';
import { BABA, R, TOP } from '../sim/rules.ts';
import { THEME, hexColor } from '../themes.ts';
import { ART } from './assets.ts';
import { mix } from './heat.ts';

/**
 * Okra slime ("baba de quiabo") and okra seeds. Presentation only: the Pot has already fused the
 * two pieces (instantly, same rules and timing as always); this replays the moment in about 0.35 s.
 *
 * A fusion of two quiabinhos (tiers 0-5):
 *   1. 0.00-0.09 s  each token bursts as slime in its own color: a breaking skin, gooey blobs (one of
 *                   them pulls a stretchy strand that snaps), drips that fall and fade;
 *   2. 0.04-0.17 s  the two bare okras slide together and fuse;
 *   3. 0.17-0.45 s  the new piece forms as a slime bubble in the new color around the fused okra,
 *                   turns into the real piece at 0.27-0.33 s and settles with a jelly wobble.
 * The specials (6-8) are okras already: two of them squash together and splash; a new special hatches
 * from its bubble (the bubble pops). Two Lendários (the feast) splash gold slime and seeds. Explosions
 * (Maxixe pops, the feast, overflow, a Lendário, a full panela) throw seeds that spin, fall and fade.
 *
 * Cheap on phones: every particle, okra and bubble is pooled and reused (no allocation after warm-up),
 * the textures are drawn once on 2D canvases (shared by the game and the clip renderers), and the
 * only Graphics redrawn each frame holds the skins and strands of the last 0.13 s. With
 * prefers-reduced-motion the old pieces just fade into the new one, with a few slow seeds.
 *
 * The baba do quiabo experiment (Pot.baba): the strands that tie equal pieces (Pot.links) are drawn
 * every frame over the pieces: a glossy bead of slime gluing them where they touch, stretching into a
 * thinner, sagging strand as they part, with a drop hanging from it when it is about to snap; a group
 * cooking before it fuses swells and pulses. A group that fuses: the two
 * nearest pieces make the normal fusion, the others burst as slime (groupBurst).
 */

/** slime of each tier: the token's own color (0-5, a little brighter), then the specials (6-8) */
export const SLIME = [0x3f9a4c, 0xffd83a, 0xff8f3a, 0xff83b8, 0xa457c4, 0x36d6d2, 0x9fd23a, 0x8cc63f, 0xffcc1a];
export const MAXIXE_SLIME = 0x4f8a1c;
/** the okra's own slime: clear, a little green */
export const OKRA_SLIME = 0xc4e47e;
const GOLD = 0xffd23f;
const INK = 0x1b0d26;

/** the okra inside a token (measured on merge/piece_00..05.png): tilt, length and offset as a fraction of the drawn token */
const OKRA_TILT = 0.424;
const OKRA_LEN = 0.86;
const OKRA_DX = -0.027;
const OKRA_DY = -0.029;
/** pieces are drawn 8% bigger than their body (potView) */
const ART_K = 1.08;

/** timeline of a fusion (s) */
const SKIN = 0.09;
const STRAND = 0.13;
const SLIDE0 = 0.04;
const SLIDE1 = 0.17;
const GROW = 0.09;
const SHOW0 = 0.27;
const SHOW1 = 0.33;
const END = 0.46;
const END_REDUCED = 0.2;

const MAX_BITS = 260;
const MAX_FUSIONS = 16;

const RM = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : null;
/** the system asks for less motion: a lighter version of every effect (read live) */
export const lessMotion = (): boolean => !!RM?.matches;

const clamp01 = (u: number) => (u < 0 ? 0 : u > 1 ? 1 : u);
const backOut = (u: number) => { const c = 1.9; const v = u - 1; return 1 + (c + 1) * v * v * v + c * v * v; };
const rnd = (a: number, b: number) => a + Math.random() * (b - a);

// ------------------------------------------------------------------------------------- textures

const cache = new Map<string, Texture>();
const css = (c: number, a = 1) => `rgba(${(c >> 16) & 255},${(c >> 8) & 255},${c & 255},${a})`;
const INK_CSS = css(INK);

function canvasTex(key: string, w: number, h: number, draw: (g: CanvasRenderingContext2D) => void): Texture {
  let t = cache.get(key);
  if (!t) {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const g = c.getContext('2d')!;
    g.lineJoin = 'round';
    g.lineCap = 'round';
    draw(g);
    t = Texture.from(c);
    cache.set(key, t);
  }
  return t;
}

/** glossy body: lighter toward the top left, darker at the rim */
function gloss(g: CanvasRenderingContext2D, color: number, cx: number, cy: number, r: number): CanvasGradient {
  const grad = g.createRadialGradient(cx - r * 0.35, cy - r * 0.4, r * 0.1, cx, cy, r * 1.05);
  grad.addColorStop(0, css(mix(color, 0xffffff, 0.45)));
  grad.addColorStop(0.55, css(color));
  grad.addColorStop(1, css(mix(color, 0x000000, 0.28)));
  return grad;
}

/** a round slime drop (radius 27 in a 64 px canvas) */
function blobTex(color: number): Texture {
  return canvasTex(`blob${color}`, 64, 64, (g) => {
    g.beginPath();
    g.arc(32, 32, 26, 0, Math.PI * 2);
    g.fillStyle = gloss(g, color, 32, 32, 26);
    g.fill();
    g.lineWidth = 3.5;
    g.strokeStyle = INK_CSS;
    g.stroke();
    g.fillStyle = 'rgba(255,255,255,0.92)';
    g.beginPath();
    g.ellipse(23, 22, 8, 4.5, -0.65, 0, Math.PI * 2);
    g.fill();
    g.beginPath();
    g.arc(35, 16, 2.4, 0, Math.PI * 2);
    g.fill();
  });
}

/** a falling drip: a drop with a pointed top (round part: radius 17 around (24, 50)) */
function dripTex(color: number): Texture {
  return canvasTex(`drip${color}`, 48, 72, (g) => {
    const p = new Path2D();
    p.moveTo(24, 3);
    p.bezierCurveTo(28, 18, 41, 32, 41, 50);
    p.arc(24, 50, 17, 0, Math.PI, false);
    p.bezierCurveTo(7, 32, 20, 18, 24, 3);
    p.closePath();
    g.fillStyle = gloss(g, color, 24, 48, 20);
    g.fill(p);
    g.lineWidth = 3.5;
    g.strokeStyle = INK_CSS;
    g.stroke(p);
    g.fillStyle = 'rgba(255,255,255,0.9)';
    g.beginPath();
    g.ellipse(18, 45, 3.5, 6.5, 0.3, 0, Math.PI * 2);
    g.fill();
  });
}

/** an okra seed: a small oval, cream or pale green, with the dark dot where it held on to the pod */
function seedTex(green: boolean): Texture {
  return canvasTex(`seed${green ? 1 : 0}`, 40, 52, (g) => {
    const grad = g.createRadialGradient(15, 19, 2, 20, 26, 20);
    grad.addColorStop(0, green ? '#f4fbe0' : '#fffbea');
    grad.addColorStop(0.6, green ? '#d6ebaa' : '#f1e6c0');
    grad.addColorStop(1, green ? '#a9c96e' : '#d2c08a');
    g.beginPath();
    g.ellipse(20, 26, 14, 19, 0, 0, Math.PI * 2);
    g.fillStyle = grad;
    g.fill();
    g.lineWidth = 3;
    g.strokeStyle = 'rgba(27,13,38,0.85)';
    g.stroke();
    g.fillStyle = 'rgba(110,86,40,0.85)';
    g.beginPath();
    g.ellipse(20, 11, 3.2, 2.2, 0, 0, Math.PI * 2);
    g.fill();
    g.fillStyle = 'rgba(255,255,255,0.85)';
    g.beginPath();
    g.ellipse(14, 22, 3, 5, 0.25, 0, Math.PI * 2);
    g.fill();
  });
}

/** the bare okra (no token): a ridged pod with its cap and a face, drawn upright (cap on top), 1:3 */
function okraTex(): Texture {
  return canvasTex('okra', 84, 252, (g) => {
    const pod = new Path2D();
    pod.moveTo(20, 62);
    pod.bezierCurveTo(7, 98, 9, 152, 29, 200);
    pod.bezierCurveTo(35, 216, 39, 234, 45, 247);
    pod.bezierCurveTo(53, 233, 57, 215, 61, 199);
    pod.bezierCurveTo(77, 150, 78, 98, 64, 62);
    pod.bezierCurveTo(52, 54, 32, 54, 20, 62);
    pod.closePath();
    const body = g.createLinearGradient(8, 0, 78, 0);
    body.addColorStop(0, '#84a813');
    body.addColorStop(0.42, '#bdd83c');
    body.addColorStop(1, '#8fb21a');
    g.fillStyle = body;
    g.fill(pod);
    g.save();
    g.clip(pod);
    g.strokeStyle = 'rgba(92,124,12,0.9)';
    g.lineWidth = 3.2;
    g.beginPath(); g.moveTo(31, 64); g.bezierCurveTo(22, 120, 29, 182, 45, 244); g.stroke();
    g.beginPath(); g.moveTo(53, 64); g.bezierCurveTo(62, 120, 59, 182, 46, 244); g.stroke();
    g.strokeStyle = 'rgba(236,248,160,0.8)';
    g.lineWidth = 6;
    g.beginPath(); g.moveTo(21, 88); g.bezierCurveTo(16, 126, 19, 158, 28, 186); g.stroke();
    g.restore();
    g.strokeStyle = '#1d2a0a';
    g.lineWidth = 5;
    g.stroke(pod);
    // the cap: a green collar and the cream stem
    const collar = new Path2D();
    collar.moveTo(19, 52); collar.quadraticCurveTo(42, 40, 65, 52); collar.lineTo(63, 64);
    collar.quadraticCurveTo(42, 56, 21, 64); collar.closePath();
    g.fillStyle = '#3f7e2c';
    g.fill(collar);
    g.lineWidth = 4;
    g.stroke(collar);
    const stem = new Path2D();
    stem.moveTo(31, 49); stem.lineTo(29, 16); stem.quadraticCurveTo(42, 7, 55, 16); stem.lineTo(53, 49);
    stem.quadraticCurveTo(42, 44, 31, 49); stem.closePath();
    g.fillStyle = '#efe2b0';
    g.fill(stem);
    g.stroke(stem);
    g.fillStyle = '#fbf4d6';
    g.beginPath(); g.ellipse(42, 15, 10, 4.5, 0, 0, Math.PI * 2); g.fill();
    // face
    g.lineWidth = 3;
    for (const x of [31, 53]) {
      g.fillStyle = '#ffffff';
      g.beginPath(); g.ellipse(x, 104, 8.5, 10, 0, 0, Math.PI * 2); g.fill(); g.stroke();
      g.fillStyle = INK_CSS;
      g.beginPath(); g.arc(x + 2, 106, 4.8, 0, Math.PI * 2); g.fill();
      g.fillStyle = '#ffffff';
      g.beginPath(); g.arc(x, 103, 1.8, 0, Math.PI * 2); g.fill();
    }
    g.lineWidth = 3.5;
    g.beginPath(); g.arc(42, 117, 8, 0.2 * Math.PI, 0.8 * Math.PI); g.stroke();
  });
}

// ------------------------------------------------------------------------------------- pieces of goo

/** 0: slime drop (stretches along its speed), 1: drip (stretches as it falls), 2: seed (spins and tumbles) */
type Kind = 0 | 1 | 2;

interface Bit {
  sp: Sprite; kind: Kind;
  x: number; y: number; vx: number; vy: number;
  g: number; drag: number; life: number; max: number; s: number;
  spin: number; ph: number; alpha: number;
}

export interface FusionSpec {
  /** the two pieces that fused, where they were last drawn, and their rotation */
  ax: number; ay: number; ra: number; goldA: boolean;
  bx: number; by: number; rb: number; goldB: boolean;
  /** their tier (TOP for a feast) */
  from: number;
  /** the tier born from them; -1: a feast (both leave the pot) */
  to: number;
  gold: boolean;
  /** where the new piece is born */
  x: number; y: number;
}

/** one fusion being shown; the new piece's sprite reads sa/sx/sy (alpha, squash and stretch) */
export class Fusion {
  on = false;
  /** changes every time this pooled object is reused (a sprite keeps it to know the fusion is still its own) */
  serial = 0;
  t = 0;
  reduced = false;
  /** 0: two quiabinhos (tokens), 1: two specials, 2: a feast */
  kind = 0;
  from = 0;
  to = 0;
  gold = false;
  ax = 0; ay = 0; ra = 0;
  bx = 0; by = 0; rb = 0;
  r0 = 0; r1 = 0;
  colA = 0; colB = 0; colNew = 0;
  /** the new piece (updated by the view every frame) */
  tx = 0; ty = 0; tr = 0;
  /** the new piece's sprite is following this fusion */
  bound = false;
  sa = 1; sx = 1; sy = 1;
  popped = false;
  hatched = false;
  tetherA: Bit | null = null;
  tetherB: Bit | null = null;
  angA = 0; angB = 0;
  readonly okA = new Sprite();
  readonly okB = new Sprite();
  readonly okC = new Sprite();
  readonly bubble = new Graphics();

  /** the new piece moved (it hops after a fusion): the fused okra and the bubble follow it */
  track(x: number, y: number, rot: number): void {
    this.tx = x;
    this.ty = y;
    this.tr = rot;
  }
}

export class Goo {
  readonly layer = new Container();
  /** the baba strands (under the flying slime) */
  private strandG = new Graphics();
  private shapes = new Container();
  private lines = new Graphics();
  private bitLayer = new Container();
  private bits: Bit[] = [];
  private spare: Bit[] = [];
  private fusions: Fusion[] = [];
  private idle: Fusion[] = [];
  private linesOn = false;
  private serials = 0;

  constructor() {
    this.layer.addChild(this.strandG, this.shapes, this.lines, this.bitLayer);
    // draw the common textures now, not in the middle of the first fusion
    okraTex();
    seedTex(false);
    seedTex(true);
    for (const c of SLIME) { blobTex(c); dripTex(c); }
  }

  // ----------------------------------------------------------------------------------- particles

  private bit(kind: Kind, tex: Texture, x: number, y: number, vx: number, vy: number, g: number, drag: number, life: number, s: number, spin = 0, alpha = 1): Bit | null {
    let b = this.spare.pop();
    if (!b) {
      if (this.bits.length >= MAX_BITS) return null;
      const sp = new Sprite(tex);
      sp.anchor.set(0.5);
      this.bitLayer.addChild(sp);
      b = { sp, kind, x, y, vx, vy, g, drag, life, max: life, s, spin, ph: 0, alpha };
    }
    b.kind = kind;
    b.sp.texture = tex;
    b.sp.visible = true;
    b.sp.rotation = Math.random() * Math.PI * 2;
    b.x = x; b.y = y; b.vx = vx; b.vy = vy;
    b.g = g; b.drag = drag; b.life = life; b.max = life; b.s = s;
    b.spin = spin; b.ph = Math.random() * Math.PI; b.alpha = alpha;
    this.place(b);
    this.bits.push(b);
    return b;
  }

  private place(b: Bit): void {
    const u = 1 - b.life / b.max;
    const sp = b.sp;
    sp.position.set(b.x, b.y);
    if (b.kind === 2) {
      // a seed fades in its last 40%
      sp.scale.set(b.s, b.s * (0.45 + 0.55 * Math.abs(Math.cos(b.ph))));
      sp.alpha = b.alpha * (u > 0.6 ? (1 - u) / 0.4 : 1);
      return;
    }
    // slime shrinks and fades in its last 35-40%
    const s = b.s * (u < 0.62 ? 1 : 1 - ((u - 0.62) / 0.38) * 0.75);
    sp.alpha = b.alpha * (u > 0.6 ? (1 - u) / 0.4 : 1);
    if (b.kind === 0) {
      const v = Math.hypot(b.vx, b.vy);
      const k = Math.min(0.85, v / 420);
      sp.rotation = Math.atan2(b.vy, b.vx);
      sp.scale.set(s * (1 + k), s * (1 - k * 0.35));
    } else {
      const k = Math.min(1.1, Math.max(0, b.vy) / 520);
      sp.rotation = Math.max(-0.5, Math.min(0.5, -b.vx / 300));
      sp.scale.set(s * (1 - k * 0.22), s * (1 + k));
    }
  }

  /** slime flying out of a point (or out of a ring of radius `ring` around it): n drops (radius ~size px) and about a third as many drips */
  splash(x: number, y: number, n: number, color: number, speed = 240, size = 6, up = 0.35, ring = 0): void {
    const reduced = lessMotion();
    if (reduced) { n = Math.min(2, n); speed *= 0.15; }
    const tex = blobTex(color);
    const a0 = Math.random() * Math.PI * 2;
    for (let i = 0; i < n; i++) {
      const a = a0 + (i / n) * Math.PI * 2 + rnd(-0.3, 0.3);
      const v = speed * rnd(0.55, 1.15);
      const r = size * rnd(0.7, 1.25);
      const k = ring || size;
      this.bit(0, tex, x + Math.cos(a) * k, y + Math.sin(a) * k, Math.cos(a) * v, Math.sin(a) * v - speed * up,
        reduced ? 0 : 820, 4.5, rnd(0.32, 0.5), r / 26, 0, 0.94);
    }
    if (reduced) return;
    const drip = dripTex(color);
    for (let i = Math.round(n / 3); i > 0; i--) {
      const dx = ring ? rnd(-0.5, 0.5) * ring : rnd(-size, size) * 1.5;
      this.bit(1, drip, x + dx, y + (ring ? Math.sqrt(ring * ring - dx * dx) * 0.9 : rnd(0, size)), rnd(-40, 40), rnd(-60, 30), 1300, 0.6, rnd(0.42, 0.55),
        (size * rnd(0.55, 0.8)) / 17, 0, 0.94);
    }
  }

  /** okra seeds bursting from a point: they spin, fall and fade */
  seeds(x: number, y: number, n: number, speed = 360, up = 0.55, size = 5.4): void {
    const reduced = lessMotion();
    if (reduced) { n = Math.ceil(n / 4); speed *= 0.3; }
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2;
      const v = speed * rnd(0.35, 1);
      const s = (size * rnd(0.8, 1.2)) / 14;
      this.bit(2, seedTex(Math.random() < 0.4), x + Math.cos(a) * 6, y + Math.sin(a) * 6, Math.cos(a) * v, Math.sin(a) * v - speed * up,
        reduced ? 260 : 1150, 1.2, rnd(0.6, 0.95), s, reduced ? 0 : rnd(-14, 14));
    }
  }

  // ----------------------------------------------------------------------------------- fusions

  /** show a fusion (or a feast); null when too many are on screen (the new piece then just appears) */
  fusion(s: FusionSpec): Fusion | null {
    let f = this.idle.pop();
    if (!f) {
      if (this.fusions.length >= MAX_FUSIONS) return null;
      f = new Fusion();
      for (const sp of [f.okA, f.okB, f.okC]) { sp.anchor.set(0.5); sp.visible = false; }
      f.bubble.visible = false;
      this.shapes.addChild(f.okA, f.okB, f.bubble, f.okC);
    }
    this.fusions.push(f);
    f.on = true;
    f.serial = ++this.serials;
    f.t = 0;
    f.reduced = lessMotion();
    f.from = s.from;
    f.to = s.to;
    f.gold = s.gold;
    f.kind = s.to < 0 ? 2 : s.from >= 6 ? 1 : 0;
    f.ax = s.ax; f.ay = s.ay; f.ra = s.ra;
    f.bx = s.bx; f.by = s.by; f.rb = s.rb;
    f.tx = s.x; f.ty = s.y; f.tr = 0;
    f.r0 = radiusOf(s.from);
    f.r1 = s.to >= 0 ? radiusOf(s.to) : 0;
    const col = (t: number, gold: boolean) => (gold ? mix(SLIME[t], GOLD, 0.5) : SLIME[t]);
    f.colA = col(s.from, s.goldA);
    f.colB = col(s.from, s.goldB);
    f.colNew = s.to >= 0 ? col(s.to, s.gold) : GOLD;
    f.bound = false;
    f.sa = 0; f.sx = 1; f.sy = 1;
    f.popped = false;
    f.hatched = false;
    f.tetherA = f.tetherB = null;
    f.okA.alpha = f.okB.alpha = f.okC.alpha = 1;
    f.okC.visible = false;
    f.bubble.visible = false;
    f.bubble.alpha = 1;

    // the old pieces: bare okras (tokens) or the pieces themselves (specials; and everything with less motion)
    const ghost = f.kind !== 0 || f.reduced;
    for (const sp of [f.okA, f.okB]) {
      sp.texture = ghost ? ART.pieces[s.from] : okraTex();
      sp.tint = ghost && s.from < TOP && (sp === f.okA ? s.goldA : s.goldB) ? 0xffe7a0 : 0xffffff;
      sp.visible = true;
    }
    if (f.reduced) {
      // just a couple of slime drops that fade where the pieces were
      this.splash(s.ax, s.ay, 2, f.colA, 0, f.r0 * 0.22);
      this.splash(s.bx, s.by, 2, f.colB, 0, f.r0 * 0.22);
    } else if (f.kind === 0) {
      f.tetherA = this.burst(s.ax, s.ay, f.r0, f.colA, s.x, s.y);
      f.angA = this.lastAngle;
      f.tetherB = this.burst(s.bx, s.by, f.r0, f.colB, s.x, s.y);
      f.angB = this.lastAngle;
      this.linesOn = true;
    }
    if (s.to >= 0 && !f.reduced) {
      // the new piece's bubble, drawn once at its full size (it grows by scale)
      const R = f.r1 * ART_K;
      const c = f.colNew;
      f.bubble.clear()
        .circle(0, 0, R).fill({ color: c, alpha: 0.5 })
        .circle(0, 0, R * 0.9).stroke({ width: R * 0.16, color: mix(c, 0xffffff, 0.25), alpha: 0.6 })
        .circle(0, 0, R).stroke({ width: 3, color: INK, alpha: 0.85 })
        .arc(0, 0, R * 0.72, Math.PI * 1.08, Math.PI * 1.42).stroke({ width: Math.max(2.5, R * 0.11), color: 0xffffff, alpha: 0.85, cap: 'round' })
        .circle(R * 0.08 - R * 0.42, -R * 0.66, Math.max(1.5, R * 0.05)).fill({ color: 0xffffff, alpha: 0.85 });
      f.okC.texture = okraTex();
      f.okC.tint = 0xffffff;
    }
    this.step(f);
    return f;
  }

  /** the new piece's sprite follows this fusion (when it is not bound, only the burst is shown) */
  bind(f: Fusion): void {
    f.bound = true;
  }

  /** stop a fusion now (its new piece fused again or left the pot); flying slime stays */
  end(f: Fusion): void {
    if (!f.on) return;
    this.release(f);
  }

  private release(f: Fusion): void {
    f.on = false;
    f.okA.visible = f.okB.visible = f.okC.visible = false;
    f.bubble.visible = false;
    f.tetherA = f.tetherB = null;
    f.sa = f.sx = f.sy = 1;
  }

  private lastAngle = 0;

  /** a token bursts as slime: a few gooey drops flying away from the fusion (the biggest one is returned:
   *  it pulls a strand) and a drip or two */
  private burst(x: number, y: number, r: number, color: number, cx: number, cy: number): Bit | null {
    const tex = blobTex(color);
    const drip = dripTex(color);
    const n = r < 30 ? 4 : r < 45 ? 5 : 6;
    // the drops leave the side facing the fusion free: the bubble forms there
    const away = Math.atan2(y - cy, x - cx);
    const arc = Math.PI * 1.45;
    const speed = 130 + r * 2.4;
    let tether: Bit | null = null;
    for (let i = 0; i < n; i++) {
      const a = away - arc / 2 + ((i + 0.5) / n) * arc + rnd(-0.2, 0.2);
      const big = i === (n >> 1);
      const v = speed * (big ? 0.8 : rnd(0.7, 1.2));
      const size = Math.max(big ? 5 : 3.5, r * (big ? 0.24 : rnd(0.13, 0.2)));
      const b = this.bit(0, tex, x + Math.cos(a) * r * 0.85, y + Math.sin(a) * r * 0.85, Math.cos(a) * v, Math.sin(a) * v - 50,
        760, 5.5, big ? 0.4 : rnd(0.26, 0.38), size / 26, 0, 0.9);
      if (big) { tether = b; this.lastAngle = a; }
    }
    for (let i = r < 40 ? 1 : 2; i > 0; i--) {
      const a = Math.PI / 2 + rnd(-0.7, 0.7);
      this.bit(1, drip, x + Math.cos(a) * r * 0.8, y + Math.sin(a) * r * 0.8, Math.cos(a) * 30, rnd(30, 80), 1300, 0.5, rnd(0.36, 0.46),
        Math.max(3, r * rnd(0.1, 0.14)) / 17, 0, 0.9);
    }
    return tether;
  }

  /** less motion: an old piece fades where it was */
  private fadeOld(f: Fusion, sp: Sprite, x: number, y: number, r: number, fade: number): void {
    sp.visible = fade > 0;
    sp.position.set(x, y);
    sp.rotation = r;
    sp.width = sp.height = f.r0 * 2 * ART_K;
    sp.alpha = fade;
  }

  /** an old piece pulled toward the new one (e: 0..1 of the way), fading out at the end (old: 1..0) */
  private slideOld(f: Fusion, sp: Sprite, x0: number, y0: number, r: number, side: number, e: number, old: number): void {
    sp.visible = old > 0;
    if (!sp.visible) return;
    const x = x0 + (f.tx - x0) * e;
    const y = y0 + (f.ty - y0) * e;
    const d0 = f.r0 * 2 * ART_K;
    sp.alpha = old;
    if (f.kind === 0) {
      // a bare okra, free of its bubble: a little boing, then a squish as the two meet, turning to the new piece's angle
      const boing = 1 + 0.14 * Math.sin(clamp01(f.t / 0.07) * Math.PI);
      const len = d0 * OKRA_LEN * boing * (1 - 0.1 * e);
      sp.rotation = r + (f.tr - r) * e + OKRA_TILT + side * 0.12 * e * (1 - e);
      sp.height = len * (1 - 0.1 * e);
      sp.width = (len / 3) * (1 + 0.25 * e);
      const ox = OKRA_DX * d0;
      const oy = OKRA_DY * d0;
      sp.position.set(x + ox * Math.cos(r) - oy * Math.sin(r), y + ox * Math.sin(r) + oy * Math.cos(r));
    } else {
      // a special squashes toward the other one
      const d = d0 * (1 - 0.12 * e);
      sp.rotation = r;
      sp.width = d * (1 - 0.16 * e);
      sp.height = d * (1 + 0.06 * e);
      sp.position.set(x, y);
    }
  }

  /** advance one fusion */
  private step(f: Fusion): void {
    const t = f.t;
    if (f.reduced) {
      // the old pieces fade where they were and the new one fades in: no flying goo, no wobble
      const fade = 1 - clamp01(t / 0.12);
      this.fadeOld(f, f.okA, f.ax, f.ay, f.ra, fade);
      this.fadeOld(f, f.okB, f.bx, f.by, f.rb, fade);
      f.sa = clamp01((t - 0.03) / 0.12);
      f.sx = f.sy = 0.94 + 0.06 * f.sa;
      if (t >= END_REDUCED) this.release(f);
      return;
    }

    // 1-2: the old okras (or specials) are pulled together, slowly at first
    const u = clamp01((t - SLIDE0) / (SLIDE1 - SLIDE0));
    const e = u * u;
    const old = 1 - clamp01((t - SLIDE1) / 0.035);
    this.slideOld(f, f.okA, f.ax, f.ay, f.ra, 1, e, old);
    this.slideOld(f, f.okB, f.bx, f.by, f.rb, -1, e, old);
    if (t >= SLIDE1 && !f.popped) {
      f.popped = true;
      if (f.kind === 1) this.splash(f.tx, f.ty, 6, f.colA, 230 + f.r0, Math.max(5, f.r0 * 0.14), 0.35, f.r0 * 0.8);
      else if (f.kind === 2) {
        this.splash(f.tx, f.ty, 16, GOLD, 430, 11);
        this.seeds(f.tx, f.ty, 36, 560, 0.5, 5.2);
      }
    }

    if (f.to < 0 || !f.bound) {
      f.sa = 1;
      if (t >= SLIDE1 + 0.05) this.release(f);
      return;
    }

    // 3: the new piece forms as a slime bubble around the fused okra, then becomes the real piece
    const hatch = f.to >= 6;
    const v = t - SLIDE1;
    const ox = OKRA_DX * f.r1 * 2 * ART_K;
    const oy = OKRA_DY * f.r1 * 2 * ART_K;
    if (t < SHOW0) {
      f.sa = 0;
    } else {
      // the real piece: fades in over the bubble (SHOW0-SHOW1) and settles with a jelly wobble
      const w = t - SHOW0;
      f.sa = clamp01(w / (hatch ? 0.04 : SHOW1 - SHOW0));
      const j = 0.13 * Math.exp(-w / 0.09) * Math.cos(w * Math.PI * 2 * 6);
      const grow = hatch ? 0.75 + 0.25 * backOut(clamp01(w / 0.12)) : 1;
      f.sx = grow * (1 + j);
      f.sy = grow * (1 - j);
    }
    if (v >= 0) {
      let base = 0.3 + 0.7 * backOut(clamp01(v / GROW));
      const wob = 0.12 * Math.exp(-v / 0.1) * Math.sin(v * Math.PI * 2 * 6);
      let sx = base * (1 + wob);
      let sy = base * (1 - wob);
      // the bubble and the fused okra give way to the real piece as it fades in, squashing with it
      let fade = 1 - f.sa;
      if (t >= SHOW0) { sx = f.sx; sy = f.sy; }
      if (hatch && t >= SHOW0) {
        // a special hatches: its bubble pops
        const w = clamp01((t - SHOW0) / 0.05);
        base = 1 + 0.2 * w;
        sx = sy = base;
        fade = 1 - w;
        if (!f.hatched) {
          f.hatched = true;
          const R = f.r1 * ART_K;
          this.splash(f.tx, f.ty, 7, f.colNew, 250 + R, Math.max(5, R * 0.13), 0.35, R * 0.95);
          if (THEME.id !== 'cozinha') this.splash(f.tx, f.ty, 3, hexColor(THEME.accent), 300, 5, 0.35, R * 0.95);
        }
      }
      f.bubble.visible = fade > 0;
      f.bubble.alpha = fade;
      f.bubble.position.set(f.tx, f.ty);
      f.bubble.scale.set(sx, sy);
      const c = f.okC;
      c.visible = fade > 0;
      c.alpha = fade * clamp01(v / 0.03);
      const len = f.r1 * 2 * ART_K * OKRA_LEN * (hatch ? 0.72 : 1) * (0.8 + 0.2 * clamp01(v / 0.06));
      c.rotation = f.tr + OKRA_TILT;
      c.height = len * (sy / base);
      c.width = (len / 3) * (sx / base);
      const cx = hatch ? 0 : ox * Math.cos(f.tr) - oy * Math.sin(f.tr);
      const cy = hatch ? 0 : ox * Math.sin(f.tr) + oy * Math.cos(f.tr);
      c.position.set(f.tx + cx, f.ty + cy);
    }
    if (t >= END) this.release(f);
  }

  // ----------------------------------------------------------------------------------- frame

  update(dt: number): void {
    for (let i = this.fusions.length - 1; i >= 0; i--) {
      const f = this.fusions[i];
      if (f.on) {
        f.t += dt;
        this.step(f);
      }
      if (!f.on) {
        this.fusions[i] = this.fusions[this.fusions.length - 1];
        this.fusions.pop();
        this.idle.push(f);
      }
    }
    for (let i = this.bits.length - 1; i >= 0; i--) {
      const b = this.bits[i];
      b.life -= dt;
      if (b.life <= 0) {
        b.sp.visible = false;
        this.bits[i] = this.bits[this.bits.length - 1];
        this.bits.pop();
        this.spare.push(b);
        continue;
      }
      const k = Math.max(0, 1 - b.drag * dt);
      b.vx *= k;
      b.vy = b.vy * k + b.g * dt;
      b.x += b.vx * dt;
      b.y += b.vy * dt;
      if (b.kind === 2) { b.sp.rotation += b.spin * dt; b.ph += b.spin * 0.7 * dt; }
      this.place(b);
    }
    this.drawLines();
  }

  /** the skins breaking and the strands of the last 0.13 s (the only Graphics redrawn every frame) */
  private drawLines(): void {
    if (!this.linesOn) return;
    const g = this.lines.clear();
    let any = false;
    for (const f of this.fusions) {
      if (!f.on || f.reduced || f.kind !== 0 || f.t >= STRAND) continue;
      any = true;
      if (f.t < SKIN) {
        this.skin(g, f, f.ax, f.ay, f.ra, f.colA);
        this.skin(g, f, f.bx, f.by, f.rb, f.colB);
      }
      this.strand(g, f, f.tetherA, f.angA, f.okA, f.colA);
      this.strand(g, f, f.tetherB, f.angB, f.okB, f.colB);
    }
    this.linesOn = any;
  }

  /** the token's skin tears into four pieces that fly apart and thin out */
  private skin(g: Graphics, f: Fusion, x: number, y: number, r: number, c: number): void {
    const u = f.t / SKIN;
    const gap = 0.25 + 0.9 * u;
    const rr = f.r0 * ART_K * (1 + 0.3 * u);
    for (let k = 0; k < 4; k++) {
      const s = r + (k * Math.PI) / 2 + gap / 2;
      g.moveTo(x + Math.cos(s) * rr, y + Math.sin(s) * rr).arc(x, y, rr, s, s + Math.PI / 2 - gap);
    }
    g.stroke({ width: Math.max(1, f.r0 * 0.2 * (1 - u)), color: c, alpha: 1 - u * 0.8, cap: 'round' });
  }

  /** a stretchy strand from an okra to its biggest drop: it thins as it stretches and snaps */
  private strand(g: Graphics, f: Fusion, b: Bit | null, ang: number, sp: Sprite, c: number): void {
    if (!b || b.life <= 0 || !sp.visible) return;
    const u = f.t / STRAND;
    const x0 = sp.x + Math.cos(ang) * f.r0 * 0.35;
    const y0 = sp.y + Math.sin(ang) * f.r0 * 0.35;
    const dx = b.x - x0;
    const dy = b.y - y0;
    const len = Math.hypot(dx, dy);
    const max = f.r0 * 2.6;
    if (len > max) return;
    const w = Math.max(1.2, f.r0 * 0.15 * (1 - u) * (1 - len / max));
    const mx = x0 + dx / 2;
    const my = y0 + dy / 2 + len * 0.22;
    g.moveTo(x0, y0).quadraticCurveTo(mx, my, b.x, b.y).stroke({ width: w + 2.5, color: INK, alpha: 0.55 * (1 - u), cap: 'round' });
    g.moveTo(x0, y0).quadraticCurveTo(mx, my, b.x, b.y).stroke({ width: w, color: c, alpha: 0.95 * (1 - u * 0.5), cap: 'round' });
  }

  // ----------------------------------------------------------------------------------- baba do quiabo

  /** the strands between tied pieces (Pot.links), redrawn every frame behind the pieces */
  strands(p: Pot): void {
    const g = this.strandG;
    g.clear();
    if (!p.baba || !p.links.length) return;
    const at = new Map<number, Pot['pieces'][number]>();
    for (const q of p.pieces) at.set(q.id, q);
    for (const [ia, ib] of p.links) {
      const a = at.get(ia);
      const b = at.get(ib);
      if (!a || !b || a.tier < 0) continue;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const d = Math.hypot(dx, dy) || 0.01;
      const ux = dx / d;
      const uy = dy / d;
      const nx = -uy;
      const ny = ux;
      const rr = a.r + b.r;
      // 0: touching .. 1: about to snap
      const s = clamp01((d - rr) / (rr * (BABA.snap - 1)));
      const r = Math.min(a.r, b.r);
      // a group of 3+ cooking before it fuses: the strands swell and pulse (in the Pot's steps)
      const cook = Math.min(1, Math.min(a.bt ?? 0, b.bt ?? 0) / Math.max(1, BABA.wait * 60));
      const beat = cook > 0 && !lessMotion() ? 0.5 + 0.5 * Math.sin(p.steps * 0.7) : 0.5;
      const w0 = Math.max(4, r * 0.3 * (1 - 0.35 * s) * (1 + 0.35 * cook));
      const wm = Math.max(1.8, r * (0.22 - 0.2 * s), cook > 0 ? r * (0.16 + 0.12 * cook) * (0.85 + 0.3 * beat) : 0);
      // from just inside each piece's outline: a bead where they touch, sagging as it stretches
      const ax = a.x + ux * a.r * 0.78;
      const ay = a.y + uy * a.r * 0.78;
      const bx = b.x - ux * b.r * 0.78;
      const by = b.y - uy * b.r * 0.78;
      const sx = (ax + bx) / 2;
      const sy = (ay + by) / 2;
      const mx = sx;
      const my = sy + s * d * 0.14;
      // quadratic controls that put the middle of each edge at the middle ± wm
      const c1x = 2 * mx - sx + nx * (2 * wm - w0);
      const c1y = 2 * my - sy + ny * (2 * wm - w0);
      const c2x = 2 * mx - sx - nx * (2 * wm - w0);
      const c2y = 2 * my - sy - ny * (2 * wm - w0);
      const col = SLIME[a.tier] ?? OKRA_SLIME;
      const fill = { color: mix(col, 0xffffff, 0.22 + 0.35 * cook * beat), alpha: 0.9 };
      // a round glob melting onto each piece, the neck between them, an outline only along its sides
      g.circle(ax, ay, w0 * 1.08).fill(fill);
      g.circle(bx, by, w0 * 1.08).fill(fill);
      g.moveTo(ax + nx * w0, ay + ny * w0)
        .quadraticCurveTo(c1x, c1y, bx + nx * w0, by + ny * w0)
        .lineTo(bx - nx * w0, by - ny * w0)
        .quadraticCurveTo(c2x, c2y, ax - nx * w0, ay - ny * w0)
        .closePath()
        .fill(fill);
      const ink = { width: 2.5 + 1.5 * cook, color: INK, alpha: 0.7, cap: 'round' as const };
      g.moveTo(ax + nx * w0, ay + ny * w0).quadraticCurveTo(c1x, c1y, bx + nx * w0, by + ny * w0).stroke(ink);
      g.moveTo(ax - nx * w0, ay - ny * w0).quadraticCurveTo(c2x, c2y, bx - nx * w0, by - ny * w0).stroke(ink);
      // shine along the upper edge
      const top = ny < 0 ? 1 : -1;
      g.moveTo(ax + nx * w0 * 0.45 * top, ay + ny * w0 * 0.45 * top)
        .quadraticCurveTo((c1x + c2x) / 2 + nx * wm * 0.45 * top, (c1y + c2y) / 2 + ny * wm * 0.45 * top, bx + nx * w0 * 0.45 * top, by + ny * w0 * 0.45 * top)
        .stroke({ width: Math.max(1.5, wm * 0.5), color: 0xffffff, alpha: 0.55, cap: 'round' });
      // about to snap: a drop hangs from the middle
      if (s > 0.5) {
        const k = (s - 0.5) / 0.5;
        g.circle(mx, my + wm + 2 + 5 * k, 2.5 + 3 * k).fill(col).stroke({ width: 2.5, color: INK, alpha: 0.8 });
      }
    }
  }

  /** a baba group fused: a piece other than the two nearest bursts as slime where it was */
  groupBurst(x: number, y: number, r: number, tier: number, gold: boolean, cx: number, cy: number): void {
    const col = gold ? mix(SLIME[tier], GOLD, 0.5) : SLIME[tier];
    if (lessMotion()) { this.splash(x, y, 2, col, 0, r * 0.22); return; }
    this.burst(x, y, r, col, cx, cy);
    this.splash(x + (cx - x) * 0.35, y + (cy - y) * 0.35, 3, col, 110, Math.max(4, r * 0.18), 0.2);
  }

  clear(): void {
    this.strandG.clear();
    for (const f of this.fusions) { this.release(f); this.idle.push(f); }
    this.fusions.length = 0;
    for (const b of this.bits) { b.sp.visible = false; this.spare.push(b); }
    this.bits.length = 0;
    this.lines.clear();
    this.linesOn = false;
  }
}

/** body radius of a tier (as Pot.radius) */
function radiusOf(tier: number): number {
  return R.diam[tier] / 2;
}
