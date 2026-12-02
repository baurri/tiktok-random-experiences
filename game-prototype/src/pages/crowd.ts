import { Container, Graphics, Sprite, TilingSprite, type Renderer, type Texture } from 'pixi.js';
import { art } from '../art';
import { bake, type Baked } from '../bake';
import { heroClips, miniClips, type ClipSet } from '../clips';
import { HERO, MINI } from '../defs';
import { RigView, standHeight } from '../rig';

/**
 * Crowd test at game scale: the hero follows the finger (or wanders on its own) and the
 * galera follows in formation. "new" uses the baked rig frames with per-unit phase and
 * speed-driven walk/run; "old" swaps the two original frames at 7 Hz like the videos.
 */
export class CrowdScene {
  readonly root = new Container();
  private floor: TilingSprite;
  private world = new Container();
  private units = new Container();
  private hero: RigView;
  private heroShadow = new Graphics();
  private heroClips: ClipSet;
  private baked: Baked;
  private sprites: Sprite[] = [];
  private shadows = new Graphics();
  private n = 0;
  private x = new Float32Array(0);
  private y = new Float32Array(0);
  private vx = new Float32Array(0);
  private vy = new Float32Array(0);
  private ph = new Float32Array(0);
  private k = new Float32Array(0);
  private face = new Int8Array(0);
  private jx = new Float32Array(0);
  private jy = new Float32Array(0);
  private ring = new Graphics();
  private hx = 0;
  private hy = 0;
  private hvx = 0;
  private hvy = 0;
  private hph = 0;
  private hface = 1;
  private t = 0;
  private w = 1;
  private h = 1;
  private target: { x: number; y: number } | null = null;
  mode: 'new' | 'old' = 'new';
  /** on-screen height of one mini, css px */
  miniH = 44;

  constructor(renderer: Renderer, count: number) {
    const tile = new Graphics();
    tile.rect(0, 0, 160, 160).fill('#2a1440');
    tile.rect(0, 0, 160, 2).fill({ color: '#3b1e58', alpha: 1 }).rect(0, 0, 2, 160).fill('#3b1e58');
    tile.circle(80, 80, 5).fill('#4a2870');
    tile.poly([30, 120, 44, 104, 58, 120]).fill('#3d2160');
    const tex = renderer.generateTexture(tile);
    this.floor = new TilingSprite({ texture: tex, width: 100, height: 100 });
    this.root.addChild(this.floor, this.world);
    this.world.addChild(this.shadows, this.ring, this.heroShadow, this.units);
    this.units.sortableChildren = true;
    const dpr = renderer.resolution;
    const clips = miniClips(MINI);
    this.baked = bake(renderer, MINI, clips, Math.min(0.6, (this.miniH * dpr * 1.25) / standHeight(MINI, 'F')));
    this.heroClips = heroClips(HERO);
    this.hero = new RigView(HERO);
    this.units.addChild(this.hero);
    this.setCount(count);
  }

  setCount(count: number) {
    for (const s of this.sprites) s.destroy();
    this.sprites = [];
    this.n = count;
    this.x = new Float32Array(count);
    this.y = new Float32Array(count);
    this.vx = new Float32Array(count);
    this.vy = new Float32Array(count);
    this.ph = new Float32Array(count);
    this.k = new Float32Array(count);
    this.face = new Int8Array(count);
    this.jx = new Float32Array(count);
    this.jy = new Float32Array(count);
    let seed = 7;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < count; i++) {
      const s = new Sprite(this.baked.frames.idle[0]);
      s.anchor.set(this.baked.ax, this.baked.ay);
      this.units.addChild(s);
      this.sprites.push(s);
      this.jx[i] = (rnd() - 0.5) * this.miniH * 0.5;
      this.jy[i] = (rnd() - 0.5) * this.miniH * 0.4;
      const [ox, oy] = this.slot(i);
      this.x[i] = this.hx + ox + (rnd() - 0.5) * 20;
      this.y[i] = this.hy + oy + 60 + (rnd() - 0.5) * 20;
      this.ph[i] = rnd();
      this.k[i] = 2.2 + rnd() * 1.8;
      this.face[i] = rnd() < 0.5 ? -1 : 1;
    }
  }

  /** Formation slot (phyllotaxis disc) behind the hero. */
  private slot(i: number): [number, number] {
    const sp = this.miniH * 0.36;
    const r = sp * Math.sqrt(i + 2.5);
    const a = i * 2.39996;
    return [Math.cos(a) * r + this.jx[i], Math.sin(a) * r * 0.72 + this.jy[i]];
  }

  resize(w: number, h: number) {
    this.w = w;
    this.h = h;
    this.floor.width = w;
    this.floor.height = h;
  }

  pointer(p: { x: number; y: number } | null) {
    this.target = p;
  }

  update(dt: number) {
    this.t += dt;
    const mh = this.miniH;
    const heroH = mh * 1.8;
    // hero: follow the finger, otherwise wander on a lazy figure eight
    let tx: number;
    let ty: number;
    if (this.target) {
      tx = this.target.x - this.w / 2 + this.hx;
      ty = this.target.y - this.h / 2 + this.hy;
    } else {
      const a = this.t * 0.35;
      tx = Math.sin(a) * 420 + Math.sin(a * 2.3) * 120;
      ty = Math.sin(a * 2) * 260;
    }
    const maxV = mh * 6.2;
    let dx = tx - this.hx;
    let dy = ty - this.hy;
    const d = Math.hypot(dx, dy);
    const want = d > 6 ? Math.min(maxV, d * 3) : 0;
    dx = d > 0 ? (dx / d) * want : 0;
    dy = d > 0 ? (dy / d) * want : 0;
    const acc = 1 - Math.exp(-dt * 8);
    this.hvx += (dx - this.hvx) * acc;
    this.hvy += (dy - this.hvy) * acc;
    this.hx += this.hvx * dt;
    this.hy += this.hvy * dt;
    const hv = Math.hypot(this.hvx, this.hvy);
    if (Math.abs(this.hvx) > 8) this.hface = this.hvx > 0 ? 1 : -1;
    // hero rig
    const hs = heroH / standHeight(HERO, 'F');
    let clip = this.heroClips.idle;
    let cyc = clip.hz;
    if (hv > mh * 0.4) {
      clip = hv > mh * 3.6 ? this.heroClips.run : this.heroClips.walk;
      cyc = hv / ((clip.travel?.perCycle ?? 100) * hs);
    }
    this.hph = (this.hph + dt * cyc) % 1;
    this.hero.set(clip.fn(this.hph));
    this.hero.scale.set(hs * (clip.view === 'S' ? this.hface : 1), hs);
    this.hero.position.set(this.hx, this.hy);
    this.hero.zIndex = 1e9;          // the player always reads on top of the galera
    // galera
    const sh = this.shadows.clear();
    const bk = this.baked;
    const sc = mh / bk.stand / bk.px;
    const lagX = -this.hvx * 0.18;
    const lagY = -this.hvy * 0.18;
    for (let i = 0; i < this.n; i++) {
      const [ox, oy] = this.slot(i);
      const gx = this.hx + ox + lagX;
      const gy = this.hy + oy + lagY;
      const ex = gx - this.x[i];
      const ey = gy - this.y[i];
      const kk = this.k[i];
      let wx = ex * kk;
      let wy = ey * kk;
      const wv = Math.hypot(wx, wy);
      const cap = maxV * 1.25;
      if (wv > cap) { wx *= cap / wv; wy *= cap / wv; }
      const a2 = 1 - Math.exp(-dt * 6);
      this.vx[i] += (wx - this.vx[i]) * a2;
      this.vy[i] += (wy - this.vy[i]) * a2;
      this.x[i] += this.vx[i] * dt;
      this.y[i] += this.vy[i] * dt;
      const v = Math.hypot(this.vx[i], this.vy[i]);
      if (Math.abs(this.vx[i]) > 10) this.face[i] = this.vx[i] > 0 ? 1 : -1;
      const s = this.sprites[i];
      const up = this.vy[i] < -Math.abs(this.vx[i]) * 0.7 && v > 20;
      if (this.mode === 'new') {
        let name = 'idle';
        let rate = 0.6;
        if (v > mh * 0.35) {
          const run = v > mh * 3.4;
          name = (run ? 'run' : 'walk') + (up ? 'B' : '');
          rate = v / (mh * (run ? 1.15 : 0.8));
        }
        this.ph[i] = (this.ph[i] + dt * rate) % 1;
        const fr = bk.frames[name];
        s.texture = fr[Math.floor(this.ph[i] * fr.length) % fr.length];
        s.anchor.set(bk.ax, bk.ay);
        s.scale.set(sc * this.face[i], sc);
        s.rotation = 0;
      } else {
        const moving = v > mh * 0.35;
        const f = moving ? Math.floor(this.t * 7 + this.ph[i] * 2) % 2 : 0;
        const key = 'whole_mini_' + (up ? 'back' : 'front') + (f ? '_b' : '_a');
        const tex: Texture = art.tex[key];
        s.texture = tex;
        s.anchor.set(0.5, 1);
        const os = mh / tex.height * 1.05;
        s.scale.set(os * this.face[i], os);
        s.rotation = 0.12 * Math.sin(this.t * 2.3 + this.ph[i] * 6.28) * 0.5;
      }
      s.position.set(this.x[i], this.y[i]);
      s.zIndex = this.y[i];
      sh.ellipse(this.x[i], this.y[i], mh * 0.26, mh * 0.08);
    }
    sh.fill({ color: 0x000000, alpha: 0.28 });
    this.heroShadow.clear().ellipse(this.hx, this.hy, heroH * 0.22, heroH * 0.06).fill({ color: 0, alpha: 0.32 });
    const pulse = 1 + 0.06 * Math.sin(this.t * 5);
    this.ring.clear().ellipse(this.hx, this.hy, heroH * 0.42 * pulse, heroH * 0.13 * pulse)
      .stroke({ width: 3, color: '#ffd23f', alpha: 0.9 });
    // camera
    this.world.position.set(this.w / 2 - this.hx, this.h / 2 - this.hy);
    this.floor.tilePosition.set(this.w / 2 - this.hx, this.h / 2 - this.hy);
  }
}
