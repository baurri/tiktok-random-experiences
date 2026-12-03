import { Container, Graphics, Sprite } from 'pixi.js';
import { Pot } from '../sim/pot.ts';
import { BOX, MAXIXE_ART, W } from '../sim/rules.ts';
import { ART } from '../view/assets.ts';
import { lessMotion } from '../view/goo.ts';
import type { PotView } from '../view/potView.ts';
import type { CardId } from './cards.ts';
import { PARTY_COLORS, type Match, type Note } from './match.ts';

/**
 * What the Panela da Galera draws over the pot (on top of PotView, which it never changes): a ring in
 * the color of whoever holds the piece, the steam and the red flash of a burn, the puff of the vent,
 * a Maxixe popping off when a fusion cancels it, and the Colher de pau stirring the pot. Big and
 * simple on purpose: someone may be filming the screen with another phone.
 */

const INK = 0x1b0d26;
const WOOD = 0xc98a4b;
const WOOD_DARK = 0x8f5a2a;

interface Cloud { sp: Sprite; vx: number; vy: number; life: number; max: number; s0: number; s1: number; a: number }
interface Pop { sp: Sprite; t: number; x: number; y: number; vx: number; vy: number }

/** a wooden spoon, handle up, the bowl's center at (0, 0) */
function drawSpoon(g: Graphics, len: number): void {
  g.roundRect(-13, -len, 26, len - 30, 13).fill(WOOD).stroke({ width: 6, color: INK });
  g.ellipse(0, 0, 44, 58).fill(WOOD).stroke({ width: 6, color: INK });
  g.ellipse(0, 6, 28, 38).fill(WOOD_DARK);
  g.moveTo(-5, -len + 18).lineTo(-5, -50).stroke({ width: 4, color: 0xffffff, alpha: 0.35, cap: 'round' });
  g.ellipse(-14, -18, 8, 14).fill({ color: 0xffffff, alpha: 0.35 });
}

export class PartyView {
  readonly layer = new Container();
  private ring = new Graphics();
  private clouds: Cloud[] = [];
  private cloudLayer = new Container();
  private popLayer = new Container();
  private pops: Pop[] = [];
  private spoon = new Container();
  private mini = new Container();
  private flash = new Graphics();
  private flashT = 0;
  private flashLen = 0.6;
  private flashColor = 0xff3b30;
  private spoonA = 0;
  private t = 0;
  private view: PotView;

  constructor(view: PotView) {
    this.view = view;
    const big = new Graphics();
    drawSpoon(big, 330);
    this.spoon.addChild(big);
    this.spoon.visible = false;
    const small = new Graphics();
    drawSpoon(small, 120);
    small.scale.set(0.42);
    this.mini.addChild(small);
    this.mini.visible = false;
    this.layer.addChild(this.ring, this.mini, this.popLayer, this.cloudLayer, this.spoon, this.flash);
    view.root.addChild(this.layer);
  }

  destroy(): void {
    this.layer.destroy({ children: true });
  }

  /** a burst of steam: n clouds between x0 and x1 at about y */
  steam(n: number, x0: number, x1: number, y: number, power = 1): void {
    const calm = lessMotion();
    for (let i = 0; i < (calm ? Math.ceil(n / 2) : n); i++) {
      const sp = new Sprite(ART.glow);
      sp.anchor.set(0.5);
      sp.tint = i % 3 === 0 ? 0xe9e2f2 : 0xffffff;
      sp.position.set(x0 + Math.random() * (x1 - x0), y + (Math.random() - 0.5) * 40);
      const max = 1.1 + Math.random() * 0.9;
      const s0 = (70 + Math.random() * 70) * power;
      this.clouds.push({ sp, vx: (Math.random() - 0.5) * 80, vy: -(90 + Math.random() * 170) * power, life: max, max, s0, s1: s0 * (2 + Math.random()), a: 0.75 + Math.random() * 0.2 });
      this.cloudLayer.addChild(sp);
    }
  }

  private flashOn(color: number, len: number): void {
    this.flashColor = color;
    this.flashLen = len;
    this.flashT = len;
  }

  /** a played card: a flash of its color and a little shake */
  card(card: CardId, color: string): void {
    this.flashOn(Number.parseInt(color.slice(1), 16), 0.35);
    this.view.fx.shake(card === 'mais4' ? 0.45 : 0.25);
    this.view.fx.burst(W / 2, BOX.top + 40, 36, [Number.parseInt(color.slice(1), 16), 0xffffff], 520, 0.9, 9);
  }

  /** the effects of what the match just did */
  note(e: Note, m: Match): void {
    const fx = this.view.fx;
    const calm = lessMotion() ? 0.3 : 1;
    switch (e.t) {
      case 'cancel': {
        // a Maxixe owed pops off: it flies up out of the pot
        const sp = new Sprite(ART.pieces[MAXIXE_ART]);
        sp.anchor.set(0.5);
        sp.width = sp.height = 66;
        this.popLayer.addChild(sp);
        this.pops.push({ sp, t: 0, x: e.x, y: e.y, vx: (e.x < W / 2 ? -1 : 1) * 160, vy: -620 });
        // how many are left shows in the Maxixes panel over the pot
        fx.text(e.x, e.y - 50, e.left > 0 ? '-1 MAXIXE!' : 'SEM MAXIXES!', '#9be15d', 38, 1.1, -70);
        fx.burst(e.x, e.y, 16, [0x9be15d, 0xffffff], 300, 0.6, 6);
        break;
      }
      case 'maxixes':
        fx.text(W / 2, BOX.top + 44, e.n === 1 ? 'SOLTE 1 MAXIXE!' : `SOLTE ${e.n} MAXIXES!`, '#9be15d', 60, 1.5, -20);
        break;
      case 'heavy':
        fx.text(e.x, e.y - 90, 'TUM!', '#ffd23f', 70, 0.9, -40);
        fx.shake(0.55 * calm);
        fx.ring(e.x, e.y, 30, 190, 0xffd23f, 0.5, 0.45);
        this.spoonA = 0.01;
        break;
      case 'burn': {
        // red flash, a column of steam from the pile, the pot shakes
        this.flashOn(0xff3b30, 0.9);
        fx.shake(0.8 * calm);
        let top = BOX.danger;
        for (const q of m.pot.pieces) top = Math.min(top, q.y - q.r);
        this.steam(26, BOX.x0 + 10, BOX.x1 - 10, top, 1.25);
        this.steam(10, BOX.x0 - 60, BOX.x1 + 60, BOX.top - 20, 1);
        fx.burst(W / 2, top, 50, [0xff6a2a, 0xffd23f, 0xff3b30], 560, 1.2, 9);
        break;
      }
      case 'vent':
        for (const q of e.pieces) {
          this.steam(2, q.x - q.r, q.x + q.r, q.y, 0.9);
          fx.puff(q.x, q.y, 8, 22);
        }
        this.steam(14, BOX.x0, BOX.x1, e.y - 60, 1.1);
        fx.text(W / 2, BOX.top + 90, 'PSSSHHH!', '#ffffff', 64, 1.2, -60);
        break;
      default:
        break;
    }
  }

  /** every frame: the ring around the held piece, steam, the flash, the spoon */
  frame(m: Match, dt: number): void {
    this.t += dt;
    const p = m.pot;
    const g = this.ring.clear();
    const cur = p.current;
    const aiming = m.phase === 'aim' && !!cur;
    // between drops the piece in hand (the next player's) and its hourglass stay out of sight
    this.view.holdAlpha = m.phase === 'aim' ? 1 : 0;
    this.view.hourglass.layer.alpha = m.phase === 'aim' ? 1 : 0;
    this.mini.visible = false;
    if (aiming && cur) {
      const r = Pot.radius(cur.tier);
      const y = BOX.top - r - 6;
      const color = PARTY_COLORS[m.me.color];
      const a = p.cooldown > 0 ? 0.35 : 1;
      g.circle(p.dropX, y, r + 24).stroke({ width: 10, color: INK, alpha: 0.55 * a });
      g.circle(p.dropX, y, r + 24).stroke({ width: 6, color, alpha: 0.95 * a });
      if (m.heavy && m.stage === 'own') {
        // the Colher de pau's piece: a heavier ring and the little spoon on it
        g.circle(p.dropX, y, r + 4).stroke({ width: 8, color: WOOD_DARK, alpha: 0.9 * a });
        this.mini.visible = true;
        this.mini.position.set(p.dropX + r + 6, y - r + 10);
        this.mini.rotation = 0.5 + Math.sin(this.t * 6) * 0.15;
      }
    }

    // steam
    for (let i = this.clouds.length - 1; i >= 0; i--) {
      const c = this.clouds[i];
      c.life -= dt;
      if (c.life <= 0) { c.sp.destroy(); this.clouds.splice(i, 1); continue; }
      const u = 1 - c.life / c.max;
      c.sp.x += c.vx * dt;
      c.sp.y += c.vy * dt;
      c.vy *= 1 - dt * 0.6;
      c.sp.width = c.sp.height = c.s0 + (c.s1 - c.s0) * u;
      c.sp.alpha = c.a * (u < 0.15 ? u / 0.15 : 1 - (u - 0.15) / 0.85);
    }
    // Maxixes popping off
    for (let i = this.pops.length - 1; i >= 0; i--) {
      const q = this.pops[i];
      q.t += dt;
      if (q.t > 0.9) { q.sp.destroy(); this.pops.splice(i, 1); continue; }
      q.x += q.vx * dt;
      q.vy += 1500 * dt;
      q.y += q.vy * dt;
      q.sp.position.set(q.x, q.y);
      q.sp.rotation += dt * 9;
      q.sp.alpha = Math.min(1, (0.9 - q.t) / 0.3);
    }
    // the flash
    this.flash.clear();
    if (this.flashT > 0) {
      this.flashT -= dt;
      const a = Math.max(0, this.flashT / this.flashLen) * (lessMotion() ? 0.25 : 0.45);
      this.flash.rect(-600, -900, W + 1200, 3200).fill({ color: this.flashColor, alpha: a });
    }
    // the spoon stirs while the match says so
    const stir = m.stirT > 0;
    this.spoonA += ((stir ? 1 : 0) - this.spoonA) * Math.min(1, dt * (stir ? 12 : 5));
    this.spoon.visible = this.spoonA > 0.02;
    if (this.spoon.visible) {
      let top = BOX.bottom;
      for (const q of p.pieces) if (q.age > 0.4) top = Math.min(top, q.y - q.r);
      const sway = lessMotion() ? 0 : Math.sin(this.t * 11);
      this.spoon.position.set(W / 2 + sway * 70, Math.max(BOX.top + 30, top - 10) + Math.abs(sway) * 10);
      this.spoon.rotation = sway * 0.35;
      this.spoon.alpha = Math.min(1, this.spoonA * 1.2);
      this.spoon.scale.set(0.9 + 0.1 * this.spoonA);
    }
  }
}
