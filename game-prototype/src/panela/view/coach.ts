import { BitmapText, Container, Graphics, Sprite } from 'pixi.js';
import { FONT } from '../../game/view/fx.ts';
import { Pot, type PotEvent } from '../sim/pot.ts';
import { BOX, MAXIXE_ART, R, TOP, W } from '../sim/rules.ts';
import { ART } from './assets.ts';
import { lessMotion } from './goo.ts';

/**
 * The first-run tutorial ("a mãozinha"), drawn over the game. The hand and the marks do the
 * explaining; each caption is one to three words. Steps, each short and moved on by play:
 *   aim    everything dims except the pot and the held piece; a cartoon hand presses the real piece,
 *          drags it left and right (the piece follows) and lifts (a ghost of the piece drops):
 *          "Arraste" → "Solte!". It loops until the player touches, then waits for the drop.
 *   merge  "Junte iguais": rings on the equal pieces in the pot; the first fusion: "Isso!".
 *   line   solo modes: "A tampa desce" (its underside blinks, arrows down), then "Fusões empurram"
 *          (arrows up). Two players (no lid): "Não passe da linha": the danger line flashes.
 *   wait   the hourglass is armed (the game turns the timer on from the next piece)...
 *   clock  ...and pointed out when it shows: "Seu tempo".
 * Whenever the player sits idle for IDLE seconds in a step that waits for them, the hand comes back and
 * shows the real gesture on the real piece (in the merge step: over an equal piece). Touching makes it
 * go at once. The hand only aims (the game calls Pot.aim with what update() returns, a thing any finger
 * does); the drop it shows is a ghost, so the Pot and the replays never see the tutorial.
 * With prefers-reduced-motion the hand moves at a steady pace, without easing, bounce or ripples.
 */

const INK = 0x1b0d26;
const GLOVE = 0xfff8ec;
const CUFF = 0xe2d4f4;
const YELLOW = 0xffd23f;
const RED = 0xff4d5e;
/** bottom of the caption (design px): above the pot's opening, clear of the held piece */
const CAP_Y = 380;
/** seconds without touching before the hand comes back */
const IDLE = 4;
/** the merge step gives up (on to the line) after this many drops or seconds */
const MERGE_DROPS = 4;
const MERGE_TIME = 12;
/** the lid step: "A tampa desce" for the first half, "Fusões empurram" for the second */
const LINE_TIME = 3.4;
const CLOCK_TIME = 3.4;

export type CoachStep = 'aim' | 'merge' | 'line' | 'wait' | 'clock' | 'done';
/** what the game does with the tutorial's frame: aim the piece there (null: leave it), holder alpha */
export interface CoachOut { aim: number | null; hold: number }

const easeOut = (u: number) => 1 - (1 - u) * (1 - u);
const easeInOut = (u: number) => (u < 0.5 ? 2 * u * u : 1 - 2 * (1 - u) * (1 - u));
const clamp01 = (u: number) => (u < 0 ? 0 : u > 1 ? 1 : u);

function label(size: number, color: number): BitmapText {
  const t = new BitmapText({ text: '', style: { fontFamily: FONT, fontSize: 64, fill: '#ffffff', stroke: { color: '#1b0d26', width: 10, join: 'round' } } });
  t.anchor.set(0.5);
  t.scale.set(size / 64);
  t.tint = color;
  return t;
}

/** a cartoon glove pointing up, fingertip at (0, 0), in the game's thick ink outline */
function drawHand(g: Graphics, shadow: boolean): void {
  const fill = shadow ? { color: INK, alpha: 0.32 } : { color: GLOVE };
  const line = shadow ? null : { width: 6, color: INK, join: 'round' as const };
  const shape = (draw: () => void, color = fill) => { draw(); g.fill(color); if (line) g.stroke(line); };
  shape(() => g.roundRect(-24, 50, 86, 80, 30));
  // the three folded fingers, knuckles up
  shape(() => g.roundRect(6, 44, 26, 42, 13));
  shape(() => g.roundRect(27, 51, 24, 38, 12));
  shape(() => g.roundRect(46, 60, 21, 32, 10.5));
  // thumb, folded across the palm's left side
  shape(() => g.moveTo(-14, 118).bezierCurveTo(-50, 110, -54, 74, -36, 66).bezierCurveTo(-22, 60, -14, 80, -2, 98).closePath());
  // the pointing finger
  shape(() => g.roundRect(-14, -1, 28, 86, 14));
  if (!shadow) {
    g.moveTo(-6, 42).quadraticCurveTo(0, 45, 6, 42).stroke({ width: 3, color: INK, cap: 'round' });
    g.moveTo(-7, 12).lineTo(-7, 26).stroke({ width: 4, color: 0xffffff, alpha: 0.9, cap: 'round' });
  }
  shape(() => g.roundRect(-22, 122, 88, 30, 12), shadow ? fill : { color: CUFF });
}

interface Phase { k: 'in' | 'press' | 'move' | 'lift' | 'rest'; d: number; x: number }

/** one demonstration: the hand comes, presses the piece, moves it, lifts (and a ghost of it drops) */
class Gesture {
  t = 0;
  readonly total: number;
  readonly phases: Phase[];
  readonly x0: number;
  /** time the hand lifts (the ghost drops) */
  readonly lift: number;
  constructor(x0: number, phases: Phase[]) {
    this.x0 = x0;
    this.phases = phases;
    this.total = phases.reduce((s, p) => s + p.d, 0);
    let s = 0;
    let lift = Infinity;
    for (const p of phases) { if (p.k === 'lift') { lift = s; break; } s += p.d; }
    this.lift = lift;
  }

  /** where the gesture is at time t */
  at(reduced: boolean): { k: Phase['k']; u: number; x: number } {
    let s = 0;
    let x = this.x0;
    for (const p of this.phases) {
      if (this.t < s + p.d) {
        const u = clamp01((this.t - s) / p.d);
        if (p.k === 'move') x += (p.x - x) * (reduced ? u : easeInOut(u));
        return { k: p.k, u, x };
      }
      s += p.d;
      if (p.k === 'move') x = p.x;
    }
    return { k: 'rest', u: 1, x };
  }
}

export class Coach {
  readonly layer = new Container();
  step: CoachStep = 'aim';
  /** the line step is over (or skipped): the game turns the hourglass on from the next piece */
  armClock = false;
  private dim = new Graphics();
  private marks = new Graphics();
  private ghost = new Sprite();
  private ripple = new Graphics();
  private hand = new Container();
  private cap = new Container();
  private capBg = new Graphics();
  private capMain = label(54, 0xffffff);
  private capKey = '';
  private capT = 1;
  private capA = 0;
  private dimA = 0;
  private oy = 0;
  private vh = 1280;
  private t = 0;
  private stepT = 0;
  private idle = 0;
  /** the player touched (the hand goes until they sit idle again) */
  private touched = false;
  private g: Gesture | null = null;
  private drops = 0;
  private celebrate: { x: number; y: number; r: number; t: number } | null = null;

  constructor() {
    const shadow = new Graphics();
    drawHand(shadow, true);
    shadow.position.set(7, 9);
    const glove = new Graphics();
    drawHand(glove, false);
    this.hand.addChild(shadow, glove);
    this.hand.rotation = -0.24;
    this.hand.visible = false;
    this.ghost.anchor.set(0.5);
    this.ghost.visible = false;
    this.cap.addChild(this.capBg, this.capMain);
    this.cap.position.set(W / 2, CAP_Y);
    this.cap.alpha = 0;
    this.layer.addChild(this.dim, this.marks, this.ghost, this.ripple, this.hand, this.cap);
  }

  get done(): boolean { return this.step === 'done'; }

  setSize(vh: number): void {
    this.vh = vh;
    this.oy = (vh - 1280) / 2;
  }

  /** any touch, drag or key: the hand goes at once and the idle clock restarts */
  poke(): void {
    this.idle = 0;
    this.touched = true;
    this.g = null;
  }

  skip(): void {
    this.armClock = true;
    this.step = 'done';
  }

  private go(s: CoachStep): void {
    this.step = s;
    this.stepT = 0;
    this.idle = 0;
    this.touched = false;
    this.g = null;
    if (s === 'wait' || s === 'clock') this.armClock = true;
  }

  event(e: PotEvent): void {
    if (e.t === 'drop') {
      this.idle = 0;
      this.touched = false;
      this.g = null;
      if (this.step === 'aim') this.go('merge');
      else if (this.step === 'merge' && !this.celebrate && ++this.drops >= MERGE_DROPS) this.go('line');
    } else if (e.t === 'merge' && this.step === 'merge' && !this.celebrate) {
      this.celebrate = { x: e.x, y: e.y, r: Pot.radius(e.tier), t: 0 };
      this.stepT = 0;
    }
  }

  /** hg: where the hourglass is; busy: a finger is down (holding still is not sitting idle) */
  update(dt: number, p: Pot, hg: { x: number; y: number; on: boolean }, busy: boolean): CoachOut {
    const reduced = lessMotion();
    this.t += dt;
    this.stepT += dt;
    this.idle = busy ? 0 : this.idle + dt;
    const out: CoachOut = { aim: null, hold: 1 };
    const m = this.marks.clear();
    const cur = p.current;
    const r = cur ? Pot.radius(cur.tier) : 21;
    const y0 = p.holdY(r);
    let main = '';
    /** the hand shows the gesture when the player has not touched yet, or sat idle */
    let want: 'aim' | 'merge' | null = null;

    switch (this.step) {
      case 'aim': {
        want = !this.touched || this.idle > IDLE ? 'aim' : null;
        const g = want ? this.g : null;
        main = g && g.t >= g.lift ? 'Solte!' : this.touched && !g ? 'Solte!' : 'Arraste';
        break;
      }
      case 'merge': {
        const c = this.celebrate;
        if (c) {
          c.t += dt;
          main = 'Isso!';
          const rings = reduced ? 1 : 2;
          for (let i = 0; i < rings; i++) {
            const u = (c.t - i * 0.22) / 0.7;
            if (u <= 0 || u >= 1) continue;
            const rr = c.r * (1 + 1.3 * (reduced ? u : easeOut(u)));
            m.circle(c.x, c.y, rr).stroke({ width: 8, color: INK, alpha: 0.4 * (1 - u) });
            m.circle(c.x, c.y, rr).stroke({ width: 5, color: YELLOW, alpha: 1 - u });
          }
          if (c.t > 1.6) this.go('line');
          break;
        }
        main = 'Junte iguais';
        // rings on the equal pieces already in the pot
        if (cur && cur.tier >= 0) {
          const grow = reduced ? 0 : 3 * Math.sin(this.t * 6);
          let n = 0;
          for (const q of p.pieces) {
            if (q.tier !== cur.tier || q.age < 0.5 || n >= 3) continue;
            n++;
            m.circle(q.x, q.y, q.r + 9 + grow).stroke({ width: 10, color: INK, alpha: 0.45 });
            m.circle(q.x, q.y, q.r + 9 + grow).stroke({ width: 6, color: YELLOW, alpha: 0.95 });
          }
        }
        if (this.stepT > MERGE_TIME) { this.go('line'); break; }
        want = this.idle > IDLE ? 'merge' : null;
        break;
      }
      case 'line': {
        const blink = reduced ? 0.9 : 0.6 + 0.4 * Math.sin(this.t * 11);
        if (p.lid) {
          // the solo modes: the pressure lid, one idea at a time. First its underside blinks and
          // arrows beside it point down (it comes down with every piece); then arrows under it point
          // up (fusions push it back)
          const down = this.stepT < LINE_TIME / 2;
          main = down ? 'A tampa desce' : 'Fusões empurram';
          const y = p.lidY;
          m.rect(BOX.x0 + 2, y - 8, BOX.x1 - BOX.x0 - 4, 18).fill({ color: down ? RED : 0x7dff9a, alpha: 0.32 * blink });
          const bob = reduced ? 0 : 7 * Math.sin(this.t * 6);
          const chevron = (x: number, cy: number, up: boolean, color: number, s = 15) => {
            const d = up ? -s * 0.8 : s * 0.8;
            m.moveTo(x - s, cy - d / 2).lineTo(x, cy + d / 2).lineTo(x + s, cy - d / 2).stroke({ width: 13, color: INK, alpha: 0.55, cap: 'round', join: 'round' });
            m.moveTo(x - s, cy - d / 2).lineTo(x, cy + d / 2).lineTo(x + s, cy - d / 2).stroke({ width: 7, color, cap: 'round', join: 'round' });
          };
          if (down) for (const x of [BOX.x0 + 34, BOX.x1 - 34]) { chevron(x, y + 30 + bob, false, YELLOW); chevron(x, y + 52 + bob, false, YELLOW); }
          else {
            chevron((BOX.x0 + BOX.x1) / 2, y + 62 - bob, true, 0x7dff9a, 22);
            chevron((BOX.x0 + BOX.x1) / 2, y + 90 - bob, true, 0x7dff9a, 22);
          }
          if (this.stepT > LINE_TIME) this.go('wait');
          break;
        }
        main = 'Não passe da linha';
        m.rect(BOX.x0 + 2, BOX.danger - 16, BOX.x1 - BOX.x0 - 4, 32).fill({ color: RED, alpha: 0.28 * blink });
        for (let x = BOX.x0 + 4; x < BOX.x1 - 4; x += 26) m.moveTo(x, BOX.danger).lineTo(Math.min(x + 14, BOX.x1 - 4), BOX.danger);
        m.stroke({ width: 13, color: INK, alpha: 0.55 * blink });
        for (let x = BOX.x0 + 4; x < BOX.x1 - 4; x += 26) m.moveTo(x, BOX.danger).lineTo(Math.min(x + 14, BOX.x1 - 4), BOX.danger);
        m.stroke({ width: 8, color: Math.floor(this.t * 4) % 2 && !reduced ? YELLOW : RED, alpha: blink });
        if (this.stepT > LINE_TIME) this.go('wait');
        break;
      }
      case 'wait':
        // the next piece is the first one with an hourglass
        if (p.limit > 0 && p.canDrop()) { this.go('clock'); break; }
        want = this.idle > IDLE ? 'aim' : null;
        if (want) { main = this.g && this.g.t >= this.g.lift ? 'Solte!' : 'Arraste'; }
        break;
      case 'clock': {
        main = 'Seu tempo';
        if (hg.on) {
          const rr = 46 + (reduced ? 0 : 3 * Math.sin(this.t * 6));
          m.circle(hg.x, hg.y, rr).stroke({ width: 10, color: INK, alpha: 0.45 });
          m.circle(hg.x, hg.y, rr).stroke({ width: 6, color: YELLOW, alpha: 0.95 });
        }
        if (this.stepT > CLOCK_TIME) this.go('done');
        break;
      }
      case 'done':
        break;
    }

    // the lid's step: the caption goes up a little, so the lid's handle and valve show under it
    this.cap.y = this.step === 'line' && p.lid ? CAP_Y - 46 : CAP_Y;
    this.gesture(dt, p, want, r, y0, reduced, out);
    this.caption(dt, main, reduced);
    this.drawDim(dt, r);
    return out;
  }

  /** the hand's demonstration (kept going in a loop while it is wanted) */
  private gesture(dt: number, p: Pot, want: 'aim' | 'merge' | null, r: number, y0: number, reduced: boolean, out: CoachOut): void {
    const cur = p.current;
    if (!want || !cur || p.done) {
      this.g = null;
      this.hand.visible = this.ghost.visible = false;
      this.ripple.clear();
      return;
    }
    const lo = BOX.x0 + r + 2;
    const hi = BOX.x1 - r - 2;
    const clampX = (x: number) => Math.min(hi, Math.max(lo, x));
    if (!this.g || this.g.t >= this.g.total) {
      const x0 = p.dropX;
      const mid = (BOX.x0 + BOX.x1) / 2;
      let target: number | null = null;
      if (want === 'merge' && cur.tier >= 0) {
        let best = Infinity;
        for (const q of p.pieces) if (q.tier === cur.tier && q.age > 0.5 && q.y - q.r < best) { best = q.y - q.r; target = q.x; }
      }
      const phases: Phase[] = [{ k: 'in', d: 0.45, x: x0 }, { k: 'press', d: 0.3, x: x0 }];
      if (target !== null) {
        const tx = clampX(target);
        phases.push({ k: 'move', d: 0.45 + Math.abs(tx - x0) / 300, x: tx }, { k: 'move', d: 0.25, x: tx });
      } else {
        phases.push({ k: 'move', d: 0.8, x: clampX(mid + 95) }, { k: 'move', d: 1.0, x: clampX(mid - 95) }, { k: 'move', d: 0.5, x: clampX(mid - 20) });
      }
      phases.push({ k: 'lift', d: 0.3, x: 0 }, { k: 'rest', d: 0.75, x: 0 });
      this.g = new Gesture(x0, phases);
    } else this.g.t += dt;
    const g = this.g;
    const s = g.at(reduced);
    // the fingertip presses the lower part of the piece, so the piece stays in sight
    const ty = y0 + r * 0.55;
    let hx = s.x;
    let hy = ty;
    let sc = 1;
    let a = 1;
    let press = -1;
    let held = false;
    out.aim = s.x;
    switch (s.k) {
      case 'in': {
        const e = reduced ? s.u : easeOut(s.u);
        hx = s.x + 50 * (1 - e);
        hy = ty + 110 * (1 - e);
        a = clamp01(s.u * 1.6);
        break;
      }
      case 'press':
        sc = reduced ? 0.9 : 1 - 0.1 * Math.min(1, s.u * 2);
        press = s.u;
        held = true;
        break;
      case 'move':
        sc = 0.9;
        held = true;
        break;
      case 'lift': {
        // the finger comes off the screen: a little bigger, aside, out of the falling piece's way
        const e = reduced ? s.u : easeOut(s.u);
        sc = 0.9 + 0.16 * e;
        hx = s.x + 38 * e;
        hy = ty + 22 * e;
        a = 1 - 0.45 * s.u;
        out.hold = 0;
        break;
      }
      case 'rest':
        sc = 1.06;
        hx = s.x + 38;
        hy = ty + 22;
        a = 0.55 * (1 - clamp01(s.u * 2));
        out.hold = clamp01((s.u - 0.55) / 0.45);
        break;
    }
    this.hand.visible = a > 0.01;
    this.hand.position.set(hx, hy);
    this.hand.scale.set(sc);
    this.hand.alpha = a;
    // the touch on the screen: a ripple when it presses, a ring while it holds
    const rp = this.ripple.clear();
    if (press >= 0 && !reduced) {
      rp.circle(s.x, ty, 16 + 26 * press).stroke({ width: 5, color: 0xffffff, alpha: 0.9 * (1 - press) });
    }
    if (held) {
      rp.circle(hx, ty, 24).stroke({ width: 9, color: INK, alpha: 0.35 });
      rp.circle(hx, ty, 24).stroke({ width: 5, color: 0xffffff, alpha: 0.85 });
    }
    // the ghost of the piece, dropping where the hand let go
    const gt = g.t - g.lift;
    if (gt >= 0 && cur) {
      const land = this.landing(p, s.x, r);
      const fall = reduced ? 900 * gt : 0.5 * R.gravity * gt * gt;
      const y = Math.min(land, y0 + fall);
      const tLand = reduced ? (land - y0) / 900 : Math.sqrt((2 * Math.max(0, land - y0)) / R.gravity);
      this.ghost.visible = true;
      this.ghost.texture = ART.pieces[cur.tier < 0 ? MAXIXE_ART : cur.tier];
      this.ghost.tint = cur.gold && cur.tier < TOP ? 0xffe7a0 : 0xffffff;
      this.ghost.width = this.ghost.height = r * 2.16;
      this.ghost.position.set(s.x, y);
      this.ghost.alpha = 0.85 * (1 - clamp01((gt - tLand) / 0.35));
    } else this.ghost.visible = false;
  }

  /** where a piece of radius r dropped at x first touches (straight fall) */
  private landing(p: Pot, x: number, r: number): number {
    let y = BOX.bottom - r;
    for (const q of p.pieces) {
      const dx = q.x - x;
      const rr = r + q.r;
      if (Math.abs(dx) >= rr) continue;
      y = Math.min(y, q.y - Math.sqrt(rr * rr - dx * dx));
    }
    return y;
  }

  /**
   * The big short caption above the pot (one to three words, one line); it pops in when its words
   * change. Never measure a BitmapText with no text: with Pixi 8.6 that garbles every other bitmap
   * text on screen (the HUD showed "Tpçoxiл" for "TREINO"), so there is no empty second line.
   */
  private caption(dt: number, main: string, reduced: boolean): void {
    if (main !== this.capKey && main) {
      this.capKey = main;
      this.capT = 0;
      this.capMain.text = main;
      this.capMain.scale.set(54 / 64);
      const maxW = W - 110;
      if (this.capMain.width > maxW) this.capMain.scale.set((54 / 64) * (maxW / this.capMain.width));
      const pad = 16;
      const mh = this.capMain.height;
      const h = pad + mh + pad;
      const w = Math.min(W - 36, this.capMain.width + 64);
      this.capBg.clear()
        .roundRect(-w / 2, -h, w, h, 30).fill({ color: INK, alpha: 0.92 }).stroke({ width: 6, color: YELLOW })
        .roundRect(-w / 2 + 14, -h + 8, w - 28, 12, 6).fill({ color: 0xffffff, alpha: 0.1 });
      this.capMain.position.set(0, -h + pad + mh / 2);
    }
    this.capA += ((main ? 1 : 0) - this.capA) * Math.min(1, dt * 10);
    this.capT += dt;
    const u = this.capT;
    const s = reduced ? 1 : u < 0.14 ? 0.86 + (u / 0.14) * 0.2 : u < 0.26 ? 1.06 - ((u - 0.14) / 0.12) * 0.06 : 1;
    this.cap.scale.set(s);
    this.cap.alpha = this.capA;
    this.cap.visible = this.capA > 0.01;
  }

  /** the first step dims everything but the pot's opening, its inside and the held piece */
  private drawDim(dt: number, r: number): void {
    this.dimA += ((this.step === 'aim' ? 1 : 0) - this.dimA) * Math.min(1, dt * 6);
    const d = this.dim.clear();
    if (this.dimA < 0.01) return;
    const top = BOX.top - 2 * r - 40;
    d.rect(-200, -this.oy - 10, W + 400, this.vh + 20).fill({ color: 0x0c0512, alpha: 0.66 * this.dimA })
      .roundRect(BOX.x0 - 26, top, BOX.x1 - BOX.x0 + 52, BOX.bottom + 18 - top, 44).cut();
    d.roundRect(BOX.x0 - 26, top, BOX.x1 - BOX.x0 + 52, BOX.bottom + 18 - top, 44).stroke({ width: 4, color: 0xffffff, alpha: 0.22 * this.dimA });
  }
}
