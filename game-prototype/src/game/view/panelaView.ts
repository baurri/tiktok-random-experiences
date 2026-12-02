import { Container, Graphics, Sprite, TilingSprite, type Renderer } from 'pixi.js';
import { H, W } from '../sim/config.ts';
import { BOX, POT, Panela, type PanelaEvent } from '../sim/panela.ts';
import { ART } from './assets.ts';
import { Fx } from './fx.ts';

/** The Panela bonus round: pot on the stove, pieces with faces, aim line and next piece. */

const PIECE_COLORS = [0x7bd23f, 0xffd23f, 0xff9a2e, 0xff6fb5, 0xb07cff, 0x3fe0d0, 0x9be15d, 0xb46cff, 0xffd23f];

export class PanelaView {
  readonly root = new Container();
  readonly fx: Fx;
  private bg: TilingSprite;
  private pot = new Sprite();
  private back = new Graphics();
  private pieceLayer = new Container();
  private sprites = new Map<number, Sprite>();
  private aim = new Graphics();
  private holder = new Sprite();
  private nextSp = new Sprite();
  private flames = new Graphics();
  private time = 0;
  /** vertical offset that centers the 1280-tall layout on taller screens */
  private oy = 0;
  private kitchen: Sprite | null = null;

  constructor(renderer: Renderer) {
    this.fx = new Fx(renderer);
    const g = new Graphics().rect(0, 0, 128, 128).fill('#2a1028');
    for (let i = 0; i < 4; i++) g.rect((i % 2) * 64, Math.floor(i / 2) * 64, 64, 64).fill(i % 3 ? '#311431' : '#2a1028');
    this.bg = new TilingSprite({ texture: renderer.generateTexture(g), width: W, height: H });
    if (ART.scene.kitchen) {
      this.kitchen = new Sprite(ART.scene.kitchen);
      this.kitchen.width = W;
      this.kitchen.height = H;
    }
    this.pot.texture = ART.pot;
    this.pot.position.set(POT.x, POT.y);
    this.pot.scale.set(POT.scale);
    this.holder.anchor.set(0.5);
    this.nextSp.anchor.set(0.5);
    // the pot drawing already has its back wall: the pieces go between it and nothing in front
    this.root.addChild(this.bg, ...(this.kitchen ? [this.kitchen] : []), this.flames, this.pot, this.back, this.pieceLayer, this.aim, this.holder, this.nextSp, this.fx.layer, this.fx.textLayer);
  }

  setSize(vh: number): void {
    this.oy = (vh - H) / 2;
    this.bg.y = -this.oy;
    this.bg.height = vh;
    if (this.kitchen) {
      // cover the whole screen, keeping the picture's proportions
      const k = Math.max(1, vh / H);
      this.kitchen.width = W * k;
      this.kitchen.height = H * k;
      this.kitchen.position.set((W - W * k) / 2, -this.oy);
    }
  }

  consume(events: PanelaEvent[]): void {
    for (const e of events) {
      if (e.t === 'merge' || e.t === 'legend') {
        const r = Panela.radius(e.v);
        this.fx.ring(e.x, e.y, r * 0.6, r * 1.6, 0xffffff, 0.35, 1);
        this.fx.burst(e.x, e.y, 10 + e.v * 3, [PIECE_COLORS[e.v] ?? 0xffffff, 0xffffff], 200 + e.v * 40, 0.55, 7);
        if (e.v >= 5) this.fx.text(e.x, e.y - r - 20, ['', '', '', '', '', 'Turquesa!', 'MINI QUIABO!', 'QUIABO MOCASSIM!', 'LENDÁRIO!'][e.v], '#ffd23f', 40 + (e.v - 5) * 8, 1.1, -60);
        if (e.v >= 6) this.fx.shake(0.2 + (e.v - 6) * 0.15);
        if (e.t === 'legend') this.fx.burst(e.x, e.y, 60, [0xffd23f, 0xffffff, 0xff5fa8], 520, 1.2, 9);
      } else if (e.t === 'pop') {
        this.fx.puff(e.x, e.y, 8, 18);
        this.fx.text(e.x, e.y - 30, 'POF!', '#9be15d', 36, 0.7);
      }
    }
  }

  render(p: Panela, dt: number): void {
    this.time += dt;
    this.fx.update(dt);
    this.root.position.set(this.fx.shakeX, this.oy + this.fx.shakeY);
    // flames under the pot
    const f = this.flames.clear();
    const fy = POT.y + 912 * POT.scale;
    for (let i = 0; i < 9; i++) {
      const x = POT.x + (300 + i * 30) * POT.scale;
      const hh = 26 + Math.sin(this.time * 9 + i * 1.7) * 7;
      f.ellipse(x, fy - hh * 0.4, 10, hh * 0.6).fill({ color: 0x4fa8ff, alpha: 0.7 });
    }
    // pieces
    const seen = new Set<number>();
    for (const q of p.pieces) {
      seen.add(q.id);
      let sp = this.sprites.get(q.id);
      if (!sp) {
        sp = new Sprite(ART.pieces[q.tier < 0 ? 9 : q.tier]);
        sp.anchor.set(0.5);
        this.pieceLayer.addChild(sp);
        this.sprites.set(q.id, sp);
      }
      const born = Math.min(1, (p.pieces.length ? q.age : 1) / 0.18);
      const pop = q.age < 0.25 ? 1 + 0.25 * Math.sin((q.age / 0.25) * Math.PI) : 1;
      const d = q.r * 2 * 1.08 * pop * (0.6 + 0.4 * born);
      sp.width = sp.height = d;
      sp.position.set(q.x, q.y);
      sp.rotation = (q.x - q.px) * 0.02 + Math.sin(this.time * 2 + q.id) * 0.04;
    }
    for (const [id, sp] of this.sprites) if (!seen.has(id)) { sp.destroy(); this.sprites.delete(id); }
    // danger line and aim
    const a = this.aim.clear();
    const danger = p.pieces.some((q) => q.age > 1.2 && q.y - q.r < BOX.danger + 30);
    a.moveTo(BOX.x0, BOX.danger).lineTo(BOX.x1, BOX.danger).stroke({ width: 3, color: danger ? 0xff4d5e : 0xffffff, alpha: danger ? 0.5 + 0.5 * Math.sin(this.time * 12) : 0.18 });
    const cur = p.queue[0];
    this.holder.visible = cur !== undefined && !p.done;
    if (cur !== undefined && !p.done) {
      const r = Panela.radius(cur);
      const y = BOX.top - r - 6;
      for (let yy = y + r + 8; yy < BOX.bottom; yy += 22) a.moveTo(p.dropX, yy).lineTo(p.dropX, yy + 10);
      a.stroke({ width: 3, color: 0xffffff, alpha: 0.35 });
      this.holder.texture = ART.pieces[cur < 0 ? 9 : cur];
      this.holder.width = this.holder.height = r * 2.16;
      this.holder.position.set(p.dropX, y + Math.sin(this.time * 5) * 3);
      this.holder.alpha = p.cooldown > 0 ? 0.35 : 1;
    }
    const nx = p.queue[1];
    this.nextSp.visible = nx !== undefined && !p.done;
    if (nx !== undefined) {
      this.nextSp.texture = ART.pieces[nx < 0 ? 9 : nx];
      this.nextSp.width = this.nextSp.height = 64;
      this.nextSp.position.set(W - 80, 270);
    }
  }
}
