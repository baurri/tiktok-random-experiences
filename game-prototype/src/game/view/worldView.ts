import { BitmapText, Container, Graphics, Rectangle, Sprite, TilingSprite, type Renderer, type Texture } from 'pixi.js';
import { CORRIDOR, H, T, W } from '../sim/config.ts';
import type { FaseDef, Op } from '../sim/config.ts';
import { CLIMB, FIGHT, FLY, type Cage, type GameEvent, type Portal, type Roller, type World } from '../sim/world.ts';
import { ART, frame } from './assets.ts';
import { FONT, Fx } from './fx.ts';

/** Draws a World. Reads state only; turns game events into particles and shake. */

type Theme = FaseDef['theme'];
const THEMES: Record<Theme, { base: string; shape: string; accents: string[]; wall: string; wallHi: string }> = {
  roxo: { base: '#2a1440', shape: '#3a1d58', accents: ['#ffd23f', '#ff5fa8', '#3fe0d0'], wall: '#170a26', wallHi: '#5a2f86' },
  noite: { base: '#0f1838', shape: '#1a2a58', accents: ['#ff4fa8', '#3fe0d0', '#8a7dff'], wall: '#080d22', wallHi: '#2f4c96' },
  verde: { base: '#0f2c1c', shape: '#1a4229', accents: ['#ffd23f', '#ff9a2e', '#b6e000'], wall: '#06170d', wallHi: '#2f6b40' },
  vinho: { base: '#360d1c', shape: '#4d1729', accents: ['#ffd23f', '#ff7a4f', '#ff4fa8'], wall: '#1c050d', wallHi: '#7a2440' },
};

export function opLabel(op: Op): string {
  if (op.op === 'add') return `+${op.v}`;
  if (op.op === 'mul') return `×${String(op.v).replace('.', ',')}`;
  if (op.op === 'pct') return `${op.v}%`;
  return '?';
}
function opColor(op: Op): number {
  if (op.op === 'rand') return 0xb46cff;
  if (op.op === 'pct' && op.v < 0) return 0xff4d5e;
  return op.op === 'mul' ? 0x2fd6ff : 0x47e07a;
}

function floorTile(r: Renderer, th: Theme): Texture {
  const t = THEMES[th];
  const g = new Graphics();
  g.rect(0, 0, 256, 256).fill(t.base);
  let seed = th.length * 97;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 7; i++) {
    const x = rnd() * 256;
    const y = rnd() * 256;
    const kind = i % 4;
    if (kind === 0) g.poly([x, y, x + 16, y + 26, x - 16, y + 26]).stroke({ width: 3, color: t.shape });
    else if (kind === 1) g.circle(x, y, 9).stroke({ width: 3, color: t.shape });
    else if (kind === 2) g.moveTo(x, y).lineTo(x + 10, y - 9).lineTo(x + 20, y).lineTo(x + 30, y - 9).stroke({ width: 3, color: t.shape });
    else g.circle(x, y, 3.5).fill(t.shape);
  }
  for (let i = 0; i < 3; i++) g.circle(rnd() * 256, rnd() * 256, 2.5).fill({ color: t.accents[i], alpha: 0.35 });
  return r.generateTexture({ target: g, frame: new Rectangle(0, 0, 256, 256) });
}

function wallTile(r: Renderer, th: Theme): Texture {
  const t = THEMES[th];
  const g = new Graphics();
  g.rect(0, 0, 70, 120).fill(t.wall);
  g.rect(0, 0, 70, 58).stroke({ width: 2, color: t.wallHi, alpha: 0.35 });
  g.rect(-35, 60, 70, 58).stroke({ width: 2, color: t.wallHi, alpha: 0.35 });
  g.rect(35, 60, 70, 58).stroke({ width: 2, color: t.wallHi, alpha: 0.35 });
  return r.generateTexture({ target: g, frame: new Rectangle(0, 0, 70, 120) });
}

export class WorldView {
  readonly root = new Container();
  readonly fx: Fx;
  private floor: TilingSprite;
  private wallL: TilingSprite;
  private wallR: TilingSprite;
  private edges = new Graphics();
  private world = new Container();
  private groundLayer = new Container();
  private shadowLayer = new Container();
  private units = new Container();
  private overlay = new Graphics();
  private shadowTex: Texture;
  private miniSp: Sprite[] = [];
  private miniSh: Sprite[] = [];
  private enemySp: Sprite[] = [];
  private enemySh: Sprite[] = [];
  private hero = new Sprite();
  private heroSh = new Sprite();
  private ring = new Graphics();
  private boss = new Sprite();
  private bossSh = new Sprite();
  private portals = new Map<Portal, { c: Container; g: Graphics; labels: BitmapText[]; gates: Sprite[] }>();
  private cages = new Map<Cage, Container>();
  private rollers = new Map<Roller, Graphics>();
  private endLine = new Container();
  private hintG = new Graphics();
  /** tutorial arrows (world points) */
  hints: { x: number; y: number }[] = [];
  private arena = new Graphics();
  private theme: Theme | null = null;
  private tiles = new Map<Theme, [Texture, Texture]>();
  camY = 0;
  private time = 0;
  /** visible height in design px (taller than 1280 on tall phones) */
  vh = H;

  constructor(private renderer: Renderer) {
    this.fx = new Fx(renderer);
    this.floor = new TilingSprite({ texture: floorTile(renderer, 'roxo'), width: W, height: H });
    this.camY = 0;
    this.wallL = new TilingSprite({ texture: wallTile(renderer, 'roxo'), width: CORRIDOR.x0, height: H });
    this.wallR = new TilingSprite({ texture: wallTile(renderer, 'roxo'), width: W - CORRIDOR.x1, height: H });
    this.wallR.x = CORRIDOR.x1;
    this.shadowTex = renderer.generateTexture(new Graphics().ellipse(32, 12, 32, 12).fill({ color: 0x000000, alpha: 0.32 }));
    this.units.sortableChildren = true;
    this.world.addChild(this.groundLayer, this.shadowLayer, this.ring, this.units, this.overlay, this.fx.layer, this.fx.textLayer, this.hintG);
    this.root.addChild(this.floor, this.world, this.wallL, this.wallR, this.edges);
    for (const s of [this.heroSh, this.bossSh]) { s.texture = this.shadowTex; s.anchor.set(0.5); this.shadowLayer.addChild(s); }
    this.units.addChild(this.hero, this.boss);
    this.groundLayer.addChild(this.endLine, this.arena);
    this.buildEndLine();
    this.buildArena();
  }

  private buildEndLine(): void {
    const g = new Graphics();
    const w = CORRIDOR.x1 - CORRIDOR.x0;
    for (let i = 0; i < w / 24; i++) for (let j = 0; j < 2; j++) g.rect(CORRIDOR.x0 + i * 24, j * 24 - 48, 24, 24).fill((i + j) % 2 ? '#ffffff' : '#1b0d26');
    const t = new BitmapText({ text: 'FIM DA FASE', style: { fontFamily: FONT, fontSize: 64, fill: '#ffd23f', stroke: { color: '#1b0d26', width: 10 } } });
    t.anchor.set(0.5, 1);
    t.scale.set(0.7);
    t.position.set(W / 2, -60);
    this.endLine.addChild(g, t);
  }

  private buildArena(): void {
    const g = this.arena;
    const half = T.boss.arenaHalf;
    const x0 = CORRIDOR.x0;
    const w = CORRIDOR.x1 - CORRIDOR.x0;
    const top = -half + 70;
    const tex = ART.scene.castle;
    if (tex) {
      const gb = half - 30;
      for (let x = x0 + 10; x < x0 + w; x += 34) g.roundRect(x, gb, 12, 60, 5).fill('#3a1d58').stroke({ width: 3, color: '#1b0d26' });
      g.rect(x0, gb + 8, w, 10).fill('#5a2f86');
      g.rect(x0, top - 600, w, 520).fill('#1c050d');
      const sp = new Sprite(tex);
      sp.anchor.set(0.5, 1);
      sp.width = w + 40;
      sp.height = (w + 40) * (tex.height / tex.width);
      sp.position.set(W / 2, top + 26);
      g.addChild(sp);
      return;
    }
    g.rect(x0, top - 240, w, 240).fill('#1c050d');
    for (let x = x0; x < x0 + w; x += 58) g.rect(x + 6, top - 34, 40, 34).fill('#4d1729').stroke({ width: 4, color: '#1b0d26' });
    g.rect(x0, top - 10, w, 22).fill('#7a2440').stroke({ width: 4, color: '#1b0d26' });
    for (let i = 0; i < 3; i++) {
      const fx = x0 + w * (0.2 + i * 0.3);
      g.rect(fx - 4, top - 130, 8, 70).fill('#c9a227');
      g.poly([fx, top - 168, fx + 52, top - 152, fx, top - 136]).fill(i === 1 ? '#ffd23f' : '#ff4d5e').stroke({ width: 3, color: '#1b0d26' });
    }
    const bot = half - 30;
    for (let x = x0 + 10; x < x0 + w; x += 34) g.roundRect(x, bot, 12, 60, 5).fill('#3a1d58').stroke({ width: 3, color: '#1b0d26' });
    g.rect(x0, bot + 8, w, 10).fill('#5a2f86');
  }

  setSize(vh: number): void {
    this.vh = vh;
    this.floor.height = this.wallL.height = this.wallR.height = vh;
    const th = this.theme;
    this.theme = null;
    if (th) this.setTheme(th);
  }

  setTheme(th: Theme): void {
    if (this.theme === th) return;
    this.theme = th;
    let t = this.tiles.get(th);
    if (!t) {
      t = [ART.scene[`floor_${th}`] ?? floorTile(this.renderer, th), ART.scene[`wall_${th}`] ?? wallTile(this.renderer, th)];
      this.tiles.set(th, t);
    }
    this.floor.texture = t[0];
    this.wallL.texture = t[1];
    this.wallR.texture = t[1];
    this.floor.tileScale.set(ART.scene[`floor_${th}`] ? 0.42 : 1);
    const wt = ART.scene[`wall_${th}`];
    const ws = wt ? CORRIDOR.x0 / wt.width : 1;
    this.wallL.tileScale.set(ws);
    this.wallR.tileScale.set(-ws, ws);   // mirrored on the right side
    const c = THEMES[th];
    this.edges.clear()
      .rect(CORRIDOR.x0 - 4, 0, 4, this.vh).fill(c.wallHi)
      .rect(CORRIDOR.x1, 0, 4, this.vh).fill(c.wallHi)
      .rect(CORRIDOR.x0, 0, 14, this.vh).fill({ color: 0x000000, alpha: 0.25 })
      .rect(CORRIDOR.x1 - 14, 0, 14, this.vh).fill({ color: 0x000000, alpha: 0.25 });
  }

  /** forget per-fase objects (new track) */
  reset(): void {
    for (const v of this.portals.values()) v.c.destroy({ children: true });
    for (const v of this.cages.values()) v.destroy({ children: true });
    for (const v of this.rollers.values()) v.destroy();
    this.portals.clear();
    this.cages.clear();
    this.rollers.clear();
  }

  // ------------------------------------------------------------------ events → effects

  consume(w: World, events: GameEvent[]): void {
    const S = ART.s;
    for (const e of events) {
      const x = e.x ?? 0;
      const y = e.y ?? 0;
      switch (e.t) {
        case 'pop': {
          const big = e.kind === 'big';
          const h = big ? T.enemy.big.h : e.kind === 'fast' ? T.enemy.fast.h : T.enemy.n.h;
          const s = S.maxixe_actions;
          this.fx.corpse(s.frames[6], x, y, h, s.ax, s.ay, s.stand, (Math.random() - 0.5) * 260, -380 - Math.random() * 200, (Math.random() - 0.5) * 14, 0.7);
          this.fx.burst(x, y - h * 0.5, big ? 18 : 8, [0x4f8f12, 0x9be15d, 0x2e5a0a], big ? 320 : 220, 0.5, big ? 9 : 6);
          if (big) this.fx.shake(0.15);
          break;
        }
        case 'miniDie': {
          const s = S.mini_actions;
          if (e.s === 'roller' || e.s === 'stomp') this.fx.puff(x, y - 10, 3, 12);
          this.fx.corpse(s.frames[6], x, y, T.mini.h, s.ax, s.ay, s.stand, (Math.random() - 0.5) * 300, -420 - Math.random() * 180, (Math.random() - 0.5) * 18, 0.65);
          break;
        }
        case 'portal':
          this.fx.text(x, y - 60, `${e.good ? '+' : ''}${e.v}`, e.good ? '#7dff9a' : '#ff6b6b', 78, 1.1, -70);
          if (e.good) this.fx.burst(x, y - 60, 30, [0xffd23f, 0xff5fa8, 0x3fe0d0, 0xffffff], 420, 0.9, 8, 700);
          else this.fx.shake(0.25);
          break;
        case 'cage':
          this.fx.text(x, y - 70, `+${e.v}`, '#7dff9a', 64, 1.0);
          this.fx.burst(x, y - 30, 22, [0xffd23f, 0xb6e000, 0xffffff], 340, 0.7, 7);
          break;
        case 'recruit':
          this.fx.text(x, y - 40, '+1', '#9cff7a', 30, 0.6, -60);
          break;
        case 'dodge':
          this.fx.text(x, y - 30, 'ufa!', '#ffffff', 24, 0.5, -50);
          break;
        case 'skill':
          this.fx.ring(x, y, 40, 70, 0xffd23f, 0.6, 0.5);
          break;
        case 'skillLand':
          this.fx.ring(x, y, 30, T.skill.radius + 20, 0xffffff, 0.45);
          this.fx.ring(x, y, 20, T.skill.radius, 0xffd23f, 0.55);
          this.fx.burst(x, y, 26, [0xffd23f, 0xff9a2e, 0xffffff], 420, 0.6, 9);
          this.fx.text(x, y - 90, 'BUM!', '#ffd23f', 70, 0.8, -60);
          this.fx.shake(0.35);
          break;
        case 'heroHit':
          if ((e.v ?? 0) >= 15) this.fx.shake(0.3);
          break;
        case 'stomp':
          this.fx.ring(x, y, 40, (e.v ?? 170) + 30, 0xffffff, 0.5);
          this.fx.ring(x, y, 30, e.v ?? 170, 0xff9a2e, 0.6);
          this.fx.puff(x - 60, y, 6, 26);
          this.fx.puff(x + 60, y, 6, 26);
          this.fx.shake(0.7);
          break;
        case 'roar':
          this.fx.text(x, y - 300, 'GRRRR!', '#ff6b6b', 80, 1.0, -40);
          this.fx.shake(0.4);
          break;
        case 'shake':
          this.fx.text(x, y - 310, 'SACUDIU A GALERA!', '#ffd23f', 54, 1.1, -40);
          this.fx.shake(0.35);
          break;
        case 'bossHurt':
          this.fx.burst(x, y - 140, 12, [0xd3db0d, 0xffffff], 300, 0.5, 8);
          break;
        case 'bossDie':
          this.fx.shake(1);
          for (let i = 0; i < 4; i++) this.fx.ring(x, y - 100, 40 + i * 20, 320 + i * 60, [0xffd23f, 0xff5fa8, 0x3fe0d0, 0xffffff][i], 0.7 + i * 0.15, 0.8);
          this.fx.burst(x, y - 130, 80, [0xffd23f, 0xff5fa8, 0x3fe0d0, 0xb6e000, 0xffffff], 650, 1.4, 10, 500);
          this.fx.text(x, y - 330, 'O JILÓ CAIU!', '#ffd23f', 76, 2.0, -30);
          break;
        case 'enemyIn':
          this.fx.puff(x, y, 4, 14);
          break;
      }
    }
    void w;
  }

  // ------------------------------------------------------------------ frame

  render(w: World, dt: number): void {
    this.time += dt;
    this.setTheme(w.def.theme);
    const h = w.hero;
    let target = h.y - this.vh * 0.15;
    if (w.isBoss) {
      // follow the fight: halfway between the hero and the boss, a little low so the HUD covers nothing
      const half = T.boss.arenaHalf;
      const mid = w.boss && w.boss.state !== 'dead' ? (h.y + w.boss.y - 130) / 2 - 40 : h.y - 120;
      target = Math.min(w.arenaY + half - this.vh / 2 + 160, Math.max(w.arenaY - half - 60, mid));
    }
    this.camY += (target - this.camY) * (1 - Math.exp(-dt * (w.isBoss ? 3 : 7)));
    this.fx.update(dt);
    const ox = this.fx.shakeX;
    const oy = this.vh / 2 - this.camY + this.fx.shakeY;
    this.world.position.set(ox, oy);
    this.floor.tilePosition.set(ox, oy);
    this.wallL.tilePosition.set(0, oy);
    this.wallR.tilePosition.set(W - CORRIDOR.x1, oy);
    const top = this.camY - this.vh / 2 - 200;
    const bottom = this.camY + this.vh / 2 + 200;
    this.drawTrack(w, top, bottom);
    this.drawMinis(w, dt, top, bottom);
    this.drawEnemies(w, top, bottom);
    this.drawHero(w);
    this.drawBoss(w);
    const g = this.hintG.clear();
    const bob = Math.abs(Math.sin(this.time * 5)) * 22;
    for (const p of this.hints) {
      const y = p.y - bob;
      g.poly([p.x - 30, y - 56, p.x + 30, y - 56, p.x + 30, y - 22, p.x + 46, y - 22, p.x, y + 20, p.x - 46, y - 22, p.x - 30, y - 22])
        .fill('#ffd23f').stroke({ width: 6, color: '#1b0d26', join: 'round' });
    }
  }

  private drawTrack(w: World, top: number, bottom: number): void {
    // portals
    for (const p of w.portals) {
      let v = this.portals.get(p);
      if (!v) {
        const c = new Container();
        const g = new Graphics();
        const gates = [0, 1].map(() => { const sp = new Sprite(); sp.anchor.set(0.5, 1); c.addChild(sp); return sp; });
        const labels = [p.left, p.right].map((op) => {
          const t = new BitmapText({ text: opLabel(op), style: { fontFamily: FONT, fontSize: 64, fill: '#ffffff', stroke: { color: '#1b0d26', width: 10 } } });
          t.anchor.set(0.5);
          c.addChild(t);
          return t;
        });
        c.addChildAt(g, 0);
        if (ART.scene.portal_good) this.units.addChild(c);
        else this.groundLayer.addChild(c);
        v = { c, g, labels, gates };
        this.portals.set(p, v);
      }
      v.c.visible = p.y > top && p.y < bottom + 200 && p.fade < 0.7;
      v.c.zIndex = p.y;
      if (!v.c.visible) continue;
      if (ART.scene.portal_good) { this.drawGate(p, v); continue; }
      const g = v.g.clear();
      const half = (CORRIDOR.x1 - CORRIDOR.x0) / 2;
      const ph = 120;
      [p.left, p.right].forEach((op, i) => {
        const x0 = CORRIDOR.x0 + i * half + 10;
        const pw = half - 20;
        const chosen = p.used && p.chosen === i;
        const shown = p.used && chosen && p.result ? p.result : op;
        const col = opColor(shown);
        const pulse = 0.5 + 0.08 * Math.sin(this.time * 5 + i);
        const a = p.used ? (chosen ? Math.max(0, 0.9 - p.fade * 1.4) : Math.max(0, 0.35 - p.fade)) : pulse;
        g.roundRect(x0, p.y - ph, pw, ph, 18).fill({ color: col, alpha: a * 0.75 });
        g.roundRect(x0, p.y - ph, pw, ph, 18).stroke({ width: 6, color: 0xffffff, alpha: Math.min(1, a + 0.3) });
        g.roundRect(x0 + 8, p.y - ph + 8, pw - 16, 18, 9).fill({ color: 0xffffff, alpha: a * 0.35 });
        const t = v!.labels[i];
        t.text = opLabel(shown);
        t.position.set(x0 + pw / 2, p.y - ph / 2);
        t.scale.set(chosen ? 1.1 + p.fade : 0.95);
        t.alpha = p.used ? (chosen ? 1 - p.fade : 0.3) : 1;
      });
      for (const px of [CORRIDOR.x0, (CORRIDOR.x0 + CORRIDOR.x1) / 2, CORRIDOR.x1]) {
        g.roundRect(px - 9, p.y - ph - 26, 18, ph + 34, 6).fill('#1b0d26').stroke({ width: 3, color: '#ffd23f' });
      }
    }
    // cages
    for (const c of w.cages) {
      let v = this.cages.get(c);
      if (!v) {
        v = new Container();
        const s = ART.s.mini_actions;
        for (let i = 0; i < 3; i++) {
          const sp = new Sprite();
          frame(sp, s, i === 1 ? 1 : 0, 36, i === 2 ? -1 : 1);
          sp.position.set((i - 1) * 24, -4 - (i === 1 ? 4 : 0));
          v.addChild(sp);
        }
        if (ART.scene.cage) {
          const cg = new Sprite(ART.scene.cage);
          cg.anchor.set(0.5, 0.92);
          cg.width = 124;
          cg.height = 124 * (ART.scene.cage.height / ART.scene.cage.width);
          cg.y = 14;
          v.addChild(cg);
        } else {
          const g = new Graphics();
          g.roundRect(-52, -58, 104, 62, 10).stroke({ width: 5, color: '#c9c3d6' });
          for (let i = 0; i < 6; i++) g.rect(-46 + i * 18, -58, 5, 62).fill('#c9c3d6');
          g.rect(-58, 0, 116, 12).fill('#6b4a2b').stroke({ width: 3, color: '#2a1b10' });
          g.rect(-58, -66, 116, 10).fill('#6b4a2b').stroke({ width: 3, color: '#2a1b10' });
          v.addChild(g);
        }
        const t = new BitmapText({ text: `+${c.n}`, style: { fontFamily: FONT, fontSize: 64, fill: '#7dff9a', stroke: { color: '#1b0d26', width: 10 } } });
        t.anchor.set(0.5);
        t.scale.set(0.6);
        t.position.set(0, ART.scene.cage ? -130 : -92);
        v.addChild(t);
        v.position.set(c.x, c.y);
        this.units.addChild(v);
        this.cages.set(c, v);
      }
      v.visible = !c.open && c.y > top && c.y < bottom;
      v.zIndex = c.y;
      if (v.visible) (v.children[v.children.length - 1] as BitmapText).y = (ART.scene.cage ? -130 : -92) + Math.sin(this.time * 4) * 5;
    }
    // rollers
    for (const r of w.rollers) {
      let g = this.rollers.get(r);
      if (!g) {
        g = new Graphics();
        if (ART.scene.roller) { const sp = new Sprite(ART.scene.roller); sp.anchor.set(0.5, 0.62); g.addChild(sp); }
        this.units.addChild(g);
        this.rollers.set(r, g);
      }
      g.visible = r.y > top && r.y < bottom;
      g.zIndex = r.y + r.h / 2;
      if (!g.visible) continue;
      g.clear();
      const art = g.children[0] as Sprite | undefined;
      if (art) {
        g.ellipse(r.x, r.y + r.h / 2 + 4, r.w * 0.5, 14).fill({ color: 0x000000, alpha: 0.3 });
        art.position.set(r.x, r.y + Math.sin(r.spin * 0.05) * 3);
        const k = (r.w + 50) / art.texture.width;
        art.scale.set(k * (r.vx >= 0 ? 1 : -1), k * 0.62);
        art.rotation = Math.sin(r.spin * 0.04) * 0.04;
        continue;
      }
      const x0 = r.x - r.w / 2;
      const y0 = r.y - r.h / 2;
      const n = 9;
      for (let i = 0; i < n; i++) {
        const sx = x0 + 8 + (i + 0.5) * ((r.w - 16) / n);
        g.poly([sx - 9, y0 + 2, sx, y0 - 16, sx + 9, y0 + 2]).fill('#e8e6ee').stroke({ width: 3, color: '#1b0d26' });
        g.poly([sx - 9, y0 + r.h - 2, sx, y0 + r.h + 16, sx + 9, y0 + r.h - 2]).fill('#e8e6ee').stroke({ width: 3, color: '#1b0d26' });
      }
      g.roundRect(x0, y0, r.w, r.h, r.h / 2).fill('#9a6332').stroke({ width: 5, color: '#1b0d26' });
      const off = ((r.spin % 28) + 28) % 28;
      for (let sx = x0 + 10 - 28 + off; sx < x0 + r.w - 10; sx += 28) {
        if (sx < x0 + 8) continue;
        g.rect(sx, y0 + 6, 8, r.h - 12).fill({ color: '#5c3518', alpha: 0.8 });
      }
      g.roundRect(x0 + 10, y0 + 6, r.w - 20, 8, 4).fill({ color: '#ffffff', alpha: 0.18 });
    }
    // finish line
    this.endLine.visible = !w.isBoss && w.endY > top - 200 && w.endY < bottom;
    this.endLine.y = w.endY;
    // boss arena: castle wall on top, gate at the bottom
    this.arena.visible = w.isBoss;
    if (w.isBoss) this.arena.y = w.arenaY;
  }

  private drawGate(p: Portal, v: { g: Graphics; labels: BitmapText[]; gates: Sprite[] }): void {
    const half = (CORRIDOR.x1 - CORRIDOR.x0) / 2;
    const g = v.g.clear();
    [p.left, p.right].forEach((op, i) => {
      const chosen = p.used && p.chosen === i;
      const shown = chosen && p.result ? p.result : op;
      const kind = shown.op === 'rand' ? 'portal_rand' : shown.op === 'pct' && shown.v < 0 ? 'portal_bad' : 'portal_good';
      const sp = v.gates[i];
      sp.texture = ART.scene[kind];
      const cx = CORRIDOR.x0 + half * (i + 0.5);
      const gw = half - 14;
      const gh = 215;
      const pulse = p.used ? 1 : 1 + 0.025 * Math.sin(this.time * 4 + i * 1.7);
      sp.width = gw * pulse;
      sp.height = gh * pulse;
      sp.position.set(cx, p.y + 18);
      sp.alpha = p.used ? (chosen ? Math.max(0, 1 - p.fade * 1.3) : Math.max(0, 0.45 - p.fade)) : 0.94;
      sp.tint = p.used && !chosen ? 0x888888 : 0xffffff;
      g.ellipse(cx, p.y + 12, gw * 0.45, 16).fill({ color: 0x000000, alpha: 0.25 * sp.alpha });
      const t = v.labels[i];
      t.text = opLabel(shown);
      t.position.set(cx, p.y + 18 - gh * 0.53);
      t.scale.set(chosen ? 1.15 + p.fade : 1);
      t.alpha = p.used ? (chosen ? 1 - p.fade : 0.3) : 1;
    });
  }

  private pooled(list: Sprite[], shadows: Sprite[], n: number): void {
    while (list.length < n) {
      const sp = new Sprite();
      this.units.addChild(sp);
      list.push(sp);
      const sh = new Sprite(this.shadowTex);
      sh.anchor.set(0.5);
      this.shadowLayer.addChild(sh);
      shadows.push(sh);
    }
    for (let i = n; i < list.length; i++) { list[i].visible = false; shadows[i].visible = false; }
  }

  private drawMinis(w: World, dt: number, top: number, bottom: number): void {
    const S = ART.s;
    const ms = w.minis;
    this.pooled(this.miniSp, this.miniSh, ms.length);
    const mh = T.mini.h;
    const celebrating = w.mode === 'won' || (w.boss?.state === 'dead');
    const b = w.boss;
    for (let i = 0; i < ms.length; i++) {
      const m = ms[i];
      const sp = this.miniSp[i];
      const sh = this.miniSh[i];
      const on = m.y > top && m.y < bottom;
      sp.visible = on;
      sh.visible = on && m.state !== FLY && m.state !== CLIMB;
      if (!on) continue;
      sp.rotation = 0;
      sp.tint = 0xffffff;
      sp.position.set(m.x, m.y);
      sp.zIndex = m.y;
      sh.position.set(m.x, m.y);
      sh.scale.set(0.42, 0.42);
      const v = Math.hypot(m.vx, m.vy);
      if (m.state === FLY) {
        frame(sp, S.mini_actions, 6, mh, m.vx >= 0 ? 1 : -1);
        sp.rotation = (this.time * 10 + m.ph * 6) * (m.vx >= 0 ? 1 : -1);
        sp.zIndex = m.y + 2000;
      } else if (m.state === CLIMB && b) {
        frame(sp, S.mini_actions, 4 + (Math.floor(this.time * 6 + m.ph * 2) % 2), mh, m.x < b.x ? 1 : -1);
        sp.zIndex = b.y + 5 + (m.y - b.y) * 0.01;
      } else if (celebrating) {
        frame(sp, S.mini_actions, 1, mh, m.face);
        sp.y -= Math.abs(Math.sin(this.time * 7 + m.ph * 6)) * 16;
      } else if (m.hitting) {
        frame(sp, S.mini_actions, 2 + (Math.floor(this.time * 7 + m.ph * 2) % 2), mh, m.face);
      } else if (v < 28) {
        frame(sp, S.mini_actions, 0, mh, m.face);
        sp.y -= Math.abs(Math.sin(this.time * 3 + m.ph * 6)) * 2;
      } else {
        m.ph = (m.ph + (dt * v) / (mh * 1.7)) % 1;
        if (m.vy < -Math.abs(m.vx) * 0.8) frame(sp, S.mini_run_back, Math.floor(m.ph * 4), mh);
        else if (m.vy > Math.abs(m.vx) * 0.8) frame(sp, S.mini_run_front, Math.floor(m.ph * 4), mh);
        else frame(sp, S.mini_run, Math.floor(m.ph * 7), mh, m.vx >= 0 ? 1 : -1);
      }
      if (m.state === FIGHT && m.onBoss) sp.zIndex = Math.max(sp.zIndex, (b?.y ?? 0) + 1);
    }
  }

  private drawEnemies(w: World, top: number, bottom: number): void {
    const S = ART.s;
    const es = w.enemies;
    this.pooled(this.enemySp, this.enemySh, es.length);
    const o = this.overlay.clear();
    for (let i = 0; i < es.length; i++) {
      const e = es[i];
      const sp = this.enemySp[i];
      const sh = this.enemySh[i];
      const on = e.y > top && e.y < bottom;
      sp.visible = sh.visible = on;
      if (!on) continue;
      sp.position.set(e.x, e.y);
      sp.zIndex = e.y;
      sh.position.set(e.x, e.y);
      sh.scale.set(e.r / 30, e.r / 30);
      const v = Math.hypot(e.vx, e.vy);
      const fr = Math.floor(this.time * (6 + v / 25) + e.ph * 8);
      if (e.biting > 0) frame(sp, S.maxixe_actions, e.biting > 0.15 ? 0 : 1, e.h, e.face);
      else if (v < 14) frame(sp, S.maxixe_walk_front, Math.floor(this.time * 3 + e.ph * 4), e.h);
      else if (e.vy > Math.abs(e.vx)) frame(sp, S.maxixe_walk_front, fr, e.h);
      else frame(sp, S.maxixe_walk_side, fr, e.h, e.vx >= 0 ? 1 : -1);
      sp.tint = e.flash > 0 ? 0xff9a9a : e.kind === 'fast' ? 0xd9ff8a : 0xffffff;
      if (e.kind === 'big' && e.hp < e.max) {
        const bw = 56;
        o.roundRect(e.x - bw / 2, e.y - e.h - 16, bw, 8, 4).fill({ color: 0x1b0d26, alpha: 0.8 });
        o.roundRect(e.x - bw / 2 + 1, e.y - e.h - 15, (bw - 2) * Math.max(0, e.hp / e.max), 6, 3).fill(0xff5d5d);
      }
    }
  }

  private drawHero(w: World): void {
    const S = ART.s;
    const h = w.hero;
    const sp = this.hero;
    const hh = T.hero.h;
    sp.position.set(h.x, h.y);
    sp.zIndex = h.y + 400;   // the player reads on top of the galera around them
    sp.tint = 0xffffff;
    sp.rotation = 0;
    const v = Math.hypot(h.vx, h.vy);
    if (w.mode === 'dead') frame(sp, S.hero_actions, 7, hh);
    else if (w.mode === 'won' || w.boss?.state === 'dead') {
      frame(sp, S.hero_actions, 3, hh);
      sp.y -= Math.abs(Math.sin(this.time * 6)) * 26;
    } else if (h.hurt < 0.22) {
      frame(sp, S.hero_actions, 5, hh, h.face);
      sp.tint = 0xffb0b0;
    } else if (v < 30) frame(sp, S.hero_actions, Math.floor(this.time * 1.4) % 2, hh);
    else {
      h.ph = (h.ph + (v / 60) * (1 / 60) * (v > 150 ? 0.9 : 1.1)) % 1;
      if (h.vy < -Math.abs(h.vx) * 0.9) frame(sp, S.hero_run_back, Math.floor(h.ph * 4), hh);
      else if (h.vy > Math.abs(h.vx) * 0.9) frame(sp, S.hero_run_front, Math.floor(h.ph * 4), hh);
      else if (v > 150) frame(sp, S.hero_run_nano, Math.floor(h.ph * 8), hh, h.face);
      else frame(sp, S.hero_walk, Math.floor(h.ph * 8), hh, h.face);
    }
    if (h.inv > 0) sp.alpha = Math.floor(this.time * 20) % 2 ? 0.45 : 1;
    else sp.alpha = 1;
    this.heroSh.position.set(h.x, h.y);
    this.heroSh.scale.set(0.9, 0.9);
    const pulse = 1 + 0.07 * Math.sin(this.time * 5);
    const r = this.ring.clear();
    r.ellipse(h.x, h.y, 46 * pulse, 16 * pulse).stroke({ width: 4, color: 0xffd23f, alpha: 0.95 });
    if (h.hp < h.max && w.mode !== 'dead') {
      const bw = 70;
      r.roundRect(h.x - bw / 2, h.y - hh - 22, bw, 10, 5).fill({ color: 0x1b0d26, alpha: 0.85 });
      r.roundRect(h.x - bw / 2 + 2, h.y - hh - 20, (bw - 4) * Math.max(0, h.hp / h.max), 6, 3).fill(h.hp / h.max < 0.35 ? 0xff4d5e : 0x7dff9a);
    }
  }

  private drawBoss(w: World): void {
    const b = w.boss;
    this.boss.visible = this.bossSh.visible = !!b;
    if (!b) return;
    const S = ART.s;
    const sp = this.boss;
    const bh = T.boss.h;
    sp.position.set(b.x, b.y - b.jump);
    sp.zIndex = b.y;
    sp.tint = b.hurt > 0 ? 0xffb0b0 : 0xffffff;
    sp.alpha = 1;
    const face = b.face;
    switch (b.state) {
      case 'enter': frame(sp, S.boss_roar, Math.min(3, Math.floor(b.t * 2.2)), bh, face); break;
      case 'walk': frame(sp, S.boss_walk, Math.floor(b.ph * 5), bh, face); break;
      case 'stomp':
        if (b.t < 0.75) { frame(sp, S.boss_actions, 0, bh, face); sp.x += Math.sin(this.time * 60) * 3; }
        else if (b.t < 1.2) frame(sp, S.boss_actions, 1, bh, face);
        else frame(sp, S.boss_actions, b.t < 1.45 ? 2 : 3, bh, face);
        break;
      case 'roar': frame(sp, S.boss_roar, Math.min(3, Math.floor(b.t * 3)), bh, face); break;
      case 'shake': frame(sp, S.boss_actions, 4 + (Math.floor(this.time * 12) % 2), bh, face); break;
      case 'dead':
        frame(sp, S.boss_actions, 7, bh, face);
        sp.alpha = Math.max(0, 1 - Math.max(0, b.t - 1.6));
        break;
    }
    if (b.hurt > 0 && b.state === 'walk') frame(sp, S.boss_actions, 6, bh, face);
    this.bossSh.position.set(b.x, b.y);
    const k = 1 - Math.min(0.5, b.jump / 200);
    this.bossSh.scale.set(3.2 * k, 3.2 * k);
    if (b.state === 'stomp' && b.t < 1.2) {
      const u = b.t / 1.2;
      this.overlay.ellipse(b.x, b.y, T.boss.stompR, T.boss.stompR * 0.8).fill({ color: 0xff4d5e, alpha: 0.12 + 0.18 * u })
        .ellipse(b.x, b.y, T.boss.stompR, T.boss.stompR * 0.8).stroke({ width: 4, color: 0xff4d5e, alpha: 0.5 + 0.5 * Math.sin(this.time * 20) });
    }
  }
}
