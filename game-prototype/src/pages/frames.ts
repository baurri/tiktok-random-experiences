import { Application, Assets, Container, Graphics, Rectangle, Sprite, Text, Texture } from 'pixi.js';

/**
 * Preview of the hand-drawn animation strips cut by tools/cut_frames.py. Every strip is scaled
 * by its standing height, so the character must look the same size in all panels; side cycles
 * run on a treadmill moving exactly as fast as the planted foot, so sliding feet show at once.
 */

interface StripMeta {
  img: string; frames: number; w: number; h: number; ax: number; ay: number;
  source: string; groundPerFrame: number; stand: number;
}

interface StripDef { name: string; label: string; fps: number; treadmill: boolean; hold?: number }

const GROUPS: Record<string, StripDef[]> = {
  'Quiabo Mocassim': [
    { name: 'hero_run_nano', label: 'Correndo (novo)', fps: 12, treadmill: true },
    { name: 'hero_walk', label: 'Andando', fps: 10, treadmill: true },
    { name: 'hero_run_front', label: 'Correndo (frente)', fps: 8, treadmill: false },
    { name: 'hero_run_back', label: 'Correndo (costas)', fps: 8, treadmill: false },
    { name: 'hero_actions', label: 'Reações', fps: 5, treadmill: false, hold: 1.2 },
  ],
  'Mini Quiabo': [
    { name: 'mini_run', label: 'Correndo (3/4)', fps: 12, treadmill: false },
    { name: 'mini_run_front', label: 'Correndo (frente)', fps: 9, treadmill: false },
    { name: 'mini_run_back', label: 'Correndo (costas)', fps: 9, treadmill: false },
    { name: 'mini_actions', label: 'Ações', fps: 4, treadmill: false, hold: 1.2 },
  ],
  'Maxixe': [
    { name: 'maxixe_walk_side', label: 'Andando (lado)', fps: 10, treadmill: true },
    { name: 'maxixe_walk_front', label: 'Andando (frente)', fps: 8, treadmill: false },
    { name: 'maxixe_actions', label: 'Ações', fps: 4, treadmill: false, hold: 1.2 },
  ],
  'Jiló Rei': [
    { name: 'boss_walk', label: 'Andando', fps: 6, treadmill: false },
    { name: 'boss_roar', label: 'Rugido', fps: 5, treadmill: false, hold: 0.8 },
    { name: 'boss_actions', label: 'Ataques e dano', fps: 4, treadmill: false, hold: 1.2 },
  ],
};
const group = new URLSearchParams(location.search).get('g') ?? 'Quiabo Mocassim';
const STRIPS: StripDef[] = GROUPS[group] ?? GROUPS['Quiabo Mocassim'];
const FONT = 'system-ui, -apple-system, Segoe UI, Roboto, sans-serif';

async function load(name: string) {
  const meta: StripMeta = await (await fetch(`frames/${name}.json`)).json();
  const tex: Texture = await Assets.load(`frames/${meta.img}`);
  const frames = Array.from({ length: meta.frames }, (_, i) =>
    new Texture({ source: tex.source, frame: new Rectangle(i * meta.w, 0, meta.w, meta.h) }));
  return { meta, frames };
}

async function main() {
  const stage = document.getElementById('stage')!;
  const app = new Application();
  await app.init({
    width: stage.clientWidth, height: stage.clientHeight, background: '#170a24', antialias: true,
    resolution: Math.min(window.devicePixelRatio || 1, 2.5), autoDensity: true,
  });
  stage.appendChild(app.canvas);

  const strips = await Promise.all(STRIPS.map(async (s) => ({ ...s, ...(await load(s.name)) })));
  let speed = 1;

  const panels = strips.map((s) => {
    const root = new Container();
    const bg = new Graphics();
    const floor = new Graphics();
    const big = new Sprite(s.frames[0]);
    const small = new Sprite(s.frames[0]);
    const thumbs = s.frames.map((f) => new Sprite(f));
    big.anchor.set(s.meta.ax, s.meta.ay);
    small.anchor.set(s.meta.ax, s.meta.ay);
    const title = new Text({ text: s.label, style: { fontFamily: FONT, fontSize: 13, fontWeight: '800', fill: '#b6e000' } });
    const info = new Text({
      text: `${s.meta.frames} quadros · ${s.fps}/s · ${s.meta.source}`,
      style: { fontFamily: FONT, fontSize: 10, fill: '#a893c8' },
    });
    root.addChild(bg, floor, big, small, title, info, ...thumbs);
    app.stage.addChild(root);
    return { s, root, bg, floor, big, small, thumbs, title, info, w: 0, h: 0, ground: 0, scale: 1 };
  });

  function layout() {
    const W = app.screen.width;
    const H = app.screen.height;
    const gap = 10;
    const cols = W >= 1100 ? Math.max(3, panels.length) : W >= 760 ? 3 : 2;
    const rows = Math.ceil(panels.length / cols);
    const pw = (W - gap * (cols + 1)) / cols;
    const ph = (H - gap * (rows + 1)) / rows;
    // one character height for every panel (the point of the check)
    const fitW = Math.min(...panels.map((p) => (pw * 0.72 / p.s.meta.w) * p.s.meta.stand));
    const charH = Math.min(ph * 0.6, fitW);
    panels.forEach((p, i) => {
      p.w = pw;
      p.h = ph;
      p.root.position.set(gap + (i % cols) * (pw + gap), gap + Math.floor(i / cols) * (ph + gap));
      p.bg.clear().roundRect(0, 0, pw, ph, 16).fill('#220f33').stroke({ width: 1, color: '#3a1d55' });
      p.title.position.set(12, 10);
      p.info.position.set(12, 28);
      p.scale = charH / p.s.meta.stand;
      p.ground = 52 + charH * 1.08;
      p.big.scale.set(p.scale);
      p.big.position.set(8 + p.s.meta.w * p.scale * p.s.meta.ax, p.ground);
      const smallH = Math.min(64, charH * 0.3);
      p.small.scale.set(smallH / p.s.meta.stand);
      p.small.position.set(pw * 0.86, p.ground);
      const thumbH = Math.max(28, Math.min(64, ph - p.ground - 26));
      const tw = (pw - 16) / p.thumbs.length;
      p.thumbs.forEach((t, k) => {
        const sc = Math.min(thumbH / p.s.meta.h, tw / p.s.meta.w);
        t.scale.set(sc);
        t.position.set(8 + k * tw + (tw - p.s.meta.w * sc) / 2, Math.min(ph - p.s.meta.h * sc - 8, p.ground + 26));
      });
    });
  }
  new ResizeObserver(() => { app.renderer.resize(stage.clientWidth, stage.clientHeight); layout(); }).observe(stage);
  layout();

  const bar = document.getElementById('controls')!;
  const tabs = document.getElementById('groups')!;
  tabs.replaceChildren(...Object.keys(GROUPS).map((g) => {
    const b = document.createElement('a');
    b.className = 'chip' + (g === group ? ' on' : '');
    b.textContent = g;
    b.href = '?g=' + encodeURIComponent(g);
    return b;
  }), Object.assign(document.createElement('a'), { className: 'chip', textContent: 'Panela', href: './panela.html' }));
  const box = document.createElement('div');
  box.className = 'seg';
  const drawSeg = () => box.replaceChildren(...([[1, '1×'], [0.5, '½×'], [0.25, '¼×']] as [number, string][]).map(([v, l]) => {
    const b = document.createElement('button');
    b.textContent = l;
    b.className = speed === v ? 'on' : '';
    b.onclick = () => { speed = v; drawSeg(); };
    return b;
  }));
  drawSeg();
  bar.append(box);

  let t = 0;
  app.ticker.add((tk) => {
    const dt = Math.min(0.05, tk.deltaMS / 1000) * speed;
    t += dt;
    for (const p of panels) {
      const n = p.s.frames.length;
      let f: number;
      if (p.s.hold) {
        // one-off sequence: play once, hold the last pose, start again
        const period = n / p.s.fps + p.s.hold;
        f = Math.min(n - 1, Math.floor((t % period) * p.s.fps));
      } else {
        f = Math.floor(t * p.s.fps) % n;
      }
      p.big.texture = p.s.frames[f];
      p.small.texture = p.s.frames[f];
      p.thumbs.forEach((th, k) => { th.alpha = k === f ? 1 : 0.3; });
      const g = p.floor.clear();
      g.rect(8, p.ground - 2, p.w - 16, 18).fill('#2e1645');
      if (p.s.treadmill) {
        const v = p.s.meta.groundPerFrame * p.s.fps * p.scale;
        const off = (t * v) % 44;
        for (let x = -off; x < p.w; x += 44) if (x > 10 && x < p.w - 14) g.rect(x, p.ground - 2, 3, 18).fill('#5b3085');
      }
      g.rect(8, p.ground - 3, p.w - 16, 3).fill('#6b3a99');
    }
  });
}

main();
