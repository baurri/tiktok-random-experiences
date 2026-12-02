import { Assets, Rectangle, Sprite, Texture } from 'pixi.js';

/** Animation strips cut by tools/cut_all.py and the Panela art cut by tools/cut_merge.py. */
export interface Strip {
  frames: Texture[];
  /** ground point inside a frame (normalized) */
  ax: number;
  ay: number;
  /** standing height in frame px: scale = wanted height / stand */
  stand: number;
}

export const STRIPS = [
  'hero_run_nano', 'hero_walk', 'hero_run_front', 'hero_run_back', 'hero_actions',
  'mini_run', 'mini_run_front', 'mini_run_back', 'mini_actions',
  'maxixe_walk_side', 'maxixe_walk_front', 'maxixe_actions',
  'boss_walk', 'boss_roar', 'boss_actions',
] as const;
export type StripName = (typeof STRIPS)[number];

export interface StripMeta { img: string; frames: number; w: number; h: number }

export const ART = {
  s: {} as Record<StripName, Strip>,
  meta: {} as Record<StripName, StripMeta>,
  pieces: [] as Texture[],
  pot: Texture.EMPTY,
  /** scenery from tools/cut_scene.py (missing files fall back to drawn shapes) */
  scene: {} as Record<string, Texture>,
};

const SCENE = ['portal_good', 'portal_bad', 'portal_rand', 'cage', 'roller', 'finish', 'castle', 'kitchen.jpg',
  ...['roxo', 'noite', 'verde', 'vinho'].flatMap((t) => [`floor_${t}.jpg`, `wall_${t}.jpg`])];

const TEX = { autoGenerateMipmaps: true, scaleMode: 'linear' as const };

async function strip(name: StripName): Promise<Strip> {
  const meta = await (await fetch(`frames/${name}.json`)).json();
  ART.meta[name] = meta;
  const tex: Texture = await Assets.load({ src: `frames/${meta.img}`, data: TEX });
  const frames = Array.from({ length: meta.frames }, (_, i) =>
    new Texture({ source: tex.source, frame: new Rectangle(i * meta.w, 0, meta.w, meta.h) }));
  return { frames, ax: meta.ax, ay: meta.ay, stand: meta.stand };
}

export async function loadArt(onProgress?: (f: number) => void): Promise<void> {
  let done = 0;
  const total = STRIPS.length + 2;
  const tick = () => onProgress?.(++done / total);
  await Promise.all(STRIPS.map(async (n) => { ART.s[n] = await strip(n); tick(); }));
  const meta = await (await fetch('merge/merge.json')).json();
  ART.pieces = await Promise.all(meta.pieces.map((p: { img: string }) => Assets.load({ src: `merge/${p.img}`, data: TEX })));
  tick();
  ART.pot = await Assets.load({ src: `merge/${meta.pot.img}`, data: TEX });
  tick();
  await Promise.all(SCENE.map(async (f) => {
    const name = f.replace(/\.(jpg|png)$/, '');
    const src = `scene/${f.includes('.') ? f : f + '.png'}`;
    try { ART.scene[name] = await Assets.load({ src, data: { ...TEX, addressMode: 'repeat' as const } }); } catch { /* optional */ }
  }));
}

/** Show frame `i` of a strip on a sprite, `height` design px tall, facing right (1) or left (-1). */
export function frame(sp: Sprite, s: Strip, i: number, height: number, face = 1): void {
  const n = s.frames.length;
  sp.texture = s.frames[((i % n) + n) % n];
  sp.anchor.set(s.ax, s.ay);
  const k = height / s.stand;
  sp.scale.set(k * face, k);
}

/** CSS sprite of a strip frame for the DOM interface (icons, title art). */
export function cssFrame(el: HTMLElement, name: StripName, i: number): void {
  const m = ART.meta[name];
  el.style.backgroundImage = `url(frames/${m.img})`;
  el.style.backgroundSize = `${m.frames * 100}% 100%`;
  el.style.backgroundPosition = `${m.frames > 1 ? (i / (m.frames - 1)) * 100 : 0}% 0`;
  el.style.aspectRatio = `${m.w} / ${m.h}`;
}
