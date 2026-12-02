import { Assets, Rectangle, Sprite, Texture } from 'pixi.js';
import { loadTheme, type ThemeId } from '../themes.ts';

/**
 * Art for the Panela: the merge pieces, the pot, the scene behind it and the character strips
 * (Quiabo Mocassim and the Maxixe, and Jiló Rei, who stands on the pot's rim and throws the Maxixes
 * in). The scene and the special pieces 6–8 come from the day's theme (themes.ts).
 */

export interface Strip {
  frames: Texture[];
  /** ground point inside a frame (normalized) */
  ax: number;
  ay: number;
  /** standing height in frame px */
  stand: number;
  img: string;
  w: number;
  h: number;
}

export type StripName = 'hero' | 'maxixe' | 'bossActions' | 'bossRoar' | 'bossWalk';

export const ART = {
  pieces: [] as Texture[],
  pot: Texture.EMPTY,
  /** the theme's scene (the kitchen by default) */
  scene: null as Texture | null,
  glow: Texture.EMPTY,
  strips: {} as Record<StripName, Strip>,
};

const TEX = { autoGenerateMipmaps: true, scaleMode: 'linear' as const };

async function strip(name: string): Promise<Strip> {
  const meta = await (await fetch(`frames/${name}.json`)).json();
  const tex: Texture = await Assets.load({ src: `frames/${meta.img}`, data: TEX });
  const frames = Array.from({ length: meta.frames }, (_, i) =>
    new Texture({ source: tex.source, frame: new Rectangle(i * meta.w, 0, meta.w, meta.h) }));
  return { frames, ax: meta.ax, ay: meta.ay, stand: meta.stand, img: meta.img, w: meta.w, h: meta.h };
}

/** soft round light (for golden pieces), drawn once on a 2D canvas */
function glowTexture(): Texture {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d')!;
  const grad = g.createRadialGradient(64, 64, 4, 64, 64, 64);
  grad.addColorStop(0, 'rgba(255,255,255,1)');
  grad.addColorStop(0.45, 'rgba(255,255,255,0.45)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  return Texture.from(c);
}

/** loads everything; only the given theme's files are downloaded (each one falls back on its own) */
export async function loadArt(theme: { id: ThemeId; forced: boolean }, onProgress?: (f: number) => void): Promise<void> {
  let done = 0;
  const names = ['hero_actions', 'maxixe_actions', 'boss_actions', 'boss_roar', 'boss_walk'];
  const total = 2 + 5 + names.length;
  const tick = () => onProgress?.(++done / total);
  // the character strips and the theme (scene, special pieces, names) download while the pieces and the pot load
  const strips = Promise.all(names.map(async (n) => { const s = await strip(n); tick(); return s; }));
  const themed = loadTheme(theme.id, theme.forced, tick);
  const meta = await (await fetch('merge/merge.json')).json();
  const pieces: Promise<Texture | null>[] = meta.pieces.map((p: { img: string }, i: number) =>
    i >= 6 && i <= 8 ? Promise.resolve(null) : Assets.load({ src: `merge/${p.img}`, data: TEX }));
  const plain = await Promise.all(pieces);
  tick();
  ART.pot = await Assets.load({ src: `merge/${meta.pot.img}`, data: TEX });
  tick();
  const { bg, specials } = await themed;
  ART.pieces = plain.map((t, i) => (i >= 6 && i <= 8 ? specials[i - 6] : t ?? Texture.EMPTY));
  ART.scene = bg;
  const [hero, maxixe, bossActions, bossRoar, bossWalk] = await strips;
  ART.strips = { hero, maxixe, bossActions, bossRoar, bossWalk };
  ART.glow = glowTexture();
}

/** frame `i` of a strip on a sprite, `height` design px tall, facing right (1) or left (-1) */
export function frame(sp: Sprite, s: Strip, i: number, height: number, face = 1): void {
  const n = s.frames.length;
  sp.texture = s.frames[((i % n) + n) % n];
  sp.anchor.set(s.ax, s.ay);
  const k = height / s.stand;
  sp.scale.set(k * face, k);
}

/** CSS sprite of a strip frame for the HTML screens */
export function cssFrame(el: HTMLElement, s: Strip, i: number): void {
  el.style.backgroundImage = `url(frames/${s.img})`;
  el.style.backgroundSize = `${s.frames.length * 100}% 100%`;
  el.style.backgroundPosition = `${s.frames.length > 1 ? (i / (s.frames.length - 1)) * 100 : 0}% 0`;
  el.style.aspectRatio = `${s.w} / ${s.h}`;
}
