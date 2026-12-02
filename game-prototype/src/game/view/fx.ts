import { BitmapText, Container, Graphics, Sprite, type Renderer, type Texture } from 'pixi.js';

/** Particles, flying corpses, floating text, shock rings and screen shake. Pooled. */

interface P {
  sp: Sprite; vx: number; vy: number; g: number; life: number; max: number;
  spin: number; s0: number; s1: number; fade: boolean; ground: number;
}
interface F { t: BitmapText; vy: number; life: number; max: number; pop: number }
interface R { sp: Sprite; life: number; max: number; r0: number; r1: number }

export const FONT = 'Lilita One';

export class Fx {
  readonly layer = new Container();
  readonly textLayer = new Container();
  private dot: Texture;
  private ringTex: Texture;
  private ps: P[] = [];
  private free: Sprite[] = [];
  private fs: F[] = [];
  private freeText: BitmapText[] = [];
  private rings: R[] = [];
  trauma = 0;
  shakeX = 0;
  shakeY = 0;
  private t = 0;

  constructor(renderer: Renderer) {
    this.dot = renderer.generateTexture(new Graphics().circle(16, 16, 16).fill('#ffffff'));
    this.ringTex = renderer.generateTexture(new Graphics().circle(64, 64, 58).stroke({ width: 10, color: '#ffffff' }));
  }

  private sprite(tex: Texture): Sprite {
    const sp = this.free.pop() ?? new Sprite();
    sp.texture = tex;
    sp.visible = true;
    sp.alpha = 1;
    sp.rotation = 0;
    sp.tint = 0xffffff;
    sp.anchor.set(0.5);
    this.layer.addChild(sp);
    return sp;
  }

  burst(x: number, y: number, n: number, colors: number[], speed = 260, life = 0.6, size = 7, g = 600): void {
    for (let i = 0; i < n; i++) {
      if (this.ps.length > 900) return;
      const sp = this.sprite(this.dot);
      const a = Math.random() * Math.PI * 2;
      const v = speed * (0.35 + Math.random() * 0.8);
      sp.tint = colors[i % colors.length];
      sp.position.set(x, y);
      const s = (size / 16) * (0.6 + Math.random() * 0.7);
      sp.scale.set(s);
      this.ps.push({ sp, vx: Math.cos(a) * v, vy: Math.sin(a) * v - speed * 0.4, g, life, max: life, spin: 0, s0: s, s1: s * 0.2, fade: true, ground: 1e9 });
    }
  }

  puff(x: number, y: number, n = 6, size = 16): void {
    for (let i = 0; i < n; i++) {
      const sp = this.sprite(this.dot);
      sp.tint = 0xf4efe6;
      sp.alpha = 0.85;
      const a = Math.random() * Math.PI * 2;
      const v = 40 + Math.random() * 90;
      sp.position.set(x + Math.cos(a) * 6, y + Math.sin(a) * 4);
      const s = (size / 16) * (0.7 + Math.random() * 0.6);
      sp.scale.set(s * 0.6);
      this.ps.push({ sp, vx: Math.cos(a) * v, vy: Math.sin(a) * v * 0.5 - 30, g: -20, life: 0.45, max: 0.45, spin: 0, s0: s * 0.6, s1: s * 1.4, fade: true, ground: 1e9 });
    }
  }

  /** a character frame tossed in the air (knocked out mini, popped Maxixe) */
  corpse(tex: Texture, x: number, y: number, h: number, ax: number, ay: number, stand: number, vx: number, vy: number, spin: number, life = 0.8, ground = 1e9): void {
    const sp = this.sprite(tex);
    sp.anchor.set(ax, ay * 0.6 + 0.2);
    const k = h / stand;
    sp.scale.set(k * (vx < 0 ? -1 : 1), k);
    sp.position.set(x, y);
    this.ps.push({ sp, vx, vy, g: 1300, life, max: life, spin, s0: 0, s1: 0, fade: true, ground });
  }

  ring(x: number, y: number, r0: number, r1: number, color: number, life = 0.45, squash = 0.55): void {
    const sp = this.sprite(this.ringTex);
    sp.tint = color;
    sp.position.set(x, y);
    sp.scale.set((r0 / 58), (r0 / 58) * squash);
    this.rings.push({ sp, life, max: life, r0, r1 });
    (sp as Sprite & { squash?: number }).squash = squash;
  }

  text(x: number, y: number, s: string, color = '#ffffff', size = 44, life = 0.9, vy = -90): void {
    const t = this.freeText.pop() ?? new BitmapText({ text: '', style: { fontFamily: FONT, fontSize: 64, fill: '#ffffff', stroke: { color: '#1b0d26', width: 10, join: 'round' } } });
    t.text = s;
    t.tint = Number.parseInt(color.slice(1), 16);
    t.anchor.set(0.5);
    t.position.set(x, y);
    t.visible = true;
    t.alpha = 1;
    t.scale.set(size / 64);
    this.textLayer.addChild(t);
    this.fs.push({ t, vy, life, max: life, pop: size / 64 });
  }

  shake(v: number): void {
    this.trauma = Math.min(1, this.trauma + v);
  }

  update(dt: number): void {
    this.t += dt;
    for (let i = this.ps.length - 1; i >= 0; i--) {
      const p = this.ps[i];
      p.life -= dt;
      if (p.life <= 0) {
        p.sp.visible = false;
        this.layer.removeChild(p.sp);
        this.free.push(p.sp);
        this.ps.splice(i, 1);
        continue;
      }
      p.vy += p.g * dt;
      p.sp.x += p.vx * dt;
      p.sp.y += p.vy * dt;
      if (p.sp.y > p.ground) { p.sp.y = p.ground; p.vy *= -0.3; p.vx *= 0.6; p.spin *= 0.5; }
      p.sp.rotation += p.spin * dt;
      const u = 1 - p.life / p.max;
      if (p.s0) p.sp.scale.set(p.s0 + (p.s1 - p.s0) * u);
      if (p.fade) p.sp.alpha = Math.min(1, (p.life / p.max) * 2.2);
    }
    for (let i = this.rings.length - 1; i >= 0; i--) {
      const r = this.rings[i];
      r.life -= dt;
      if (r.life <= 0) {
        r.sp.visible = false;
        this.layer.removeChild(r.sp);
        this.free.push(r.sp);
        this.rings.splice(i, 1);
        continue;
      }
      const u = 1 - r.life / r.max;
      const e = 1 - (1 - u) * (1 - u);
      const s = (r.r0 + (r.r1 - r.r0) * e) / 58;
      const sq = (r.sp as Sprite & { squash?: number }).squash ?? 0.55;
      r.sp.scale.set(s, s * sq);
      r.sp.alpha = 1 - u;
    }
    for (let i = this.fs.length - 1; i >= 0; i--) {
      const f = this.fs[i];
      f.life -= dt;
      if (f.life <= 0) {
        f.t.visible = false;
        this.textLayer.removeChild(f.t);
        this.freeText.push(f.t);
        this.fs.splice(i, 1);
        continue;
      }
      const u = 1 - f.life / f.max;
      f.t.y += f.vy * dt * (1 - u * 0.7);
      const pop = u < 0.15 ? 0.6 + (u / 0.15) * 0.55 : u < 0.25 ? 1.15 - ((u - 0.15) / 0.1) * 0.15 : 1;
      f.t.scale.set(f.pop * pop);
      f.t.alpha = u > 0.7 ? 1 - (u - 0.7) / 0.3 : 1;
    }
    this.trauma = Math.max(0, this.trauma - dt * 1.6);
    const k = this.trauma * this.trauma * 26;
    this.shakeX = Math.sin(this.t * 73) * k;
    this.shakeY = Math.cos(this.t * 61) * k;
  }
}
