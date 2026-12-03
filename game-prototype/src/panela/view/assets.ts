import { Assets, Rectangle, Sprite, Texture } from 'pixi.js';
import { loadTheme, THEME, type ThemeId } from '../themes.ts';

/**
 * Art for the Panela: the merge pieces, the pot, the scene behind it and the character strips
 * (Quiabo Mocassim and the Maxixe, and Jiló Rei, who stands on the pot's rim and throws the Maxixes
 * in). The scene and the special pieces 6–8 come from the day's theme (themes.ts). The strips are the
 * v2 ones (frames/jilo_*, frames/maxixe2_actions), same frames and poses as the old boss_* and maxixe_*.
 * A theme can redraw the two rim characters in its outfit: themes/<id>/hero_actions and jilo_actions,
 * jilo_roar, jilo_walk (.png + .json), the default strips' format, frames and poses (tools/theme_chars.py
 * fits each frame onto the default one, so cast.ts places them the same way).
 */

export interface Strip {
  frames: Texture[];
  /** ground point inside a frame (normalized) */
  ax: number;
  ay: number;
  /** standing height in frame px */
  stand: number;
  img: string;
  /** the image's url (frames/<img> or themes/<id>/<img>) */
  url: string;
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
  /** whose outfits the rim characters wear: the day's theme when it has its own strips, else 'cozinha' */
  outfit: 'cozinha' as ThemeId,
};

const TEX = { autoGenerateMipmaps: true, scaleMode: 'linear' as const };

/** the strips a theme can redraw (the Maxixe never changes) */
const THEMED = ['hero_actions', 'jilo_actions', 'jilo_roar', 'jilo_walk'];

async function strip(name: string, dir = 'frames'): Promise<Strip> {
  const res = await fetch(`${dir}/${name}.json`);
  if (!res.ok) throw new Error(`${dir}/${name}.json: HTTP ${res.status}`);
  const meta = await res.json();
  if (!(meta.frames > 0 && meta.w > 0 && meta.h > 0 && meta.stand > 0 && typeof meta.img === 'string')) throw new Error(`${dir}/${name}.json: not a strip`);
  const url = `${dir}/${meta.img}`;
  const tex: Texture = await Assets.load({ src: url, data: TEX });
  const frames = Array.from({ length: meta.frames }, (_, i) =>
    new Texture({ source: tex.source, frame: new Rectangle(i * meta.w, 0, meta.w, meta.h) }));
  return { frames, ax: meta.ax, ay: meta.ay, stand: meta.stand, img: meta.img, url, w: meta.w, h: meta.h };
}

/** the theme's own strip, or null (the kitchen, a theme without one, a file that does not load) */
async function themedStrip(id: ThemeId, name: string): Promise<Strip | null> {
  if (id === 'cozinha' || !THEMED.includes(name)) return null;
  try {
    return await strip(name, `themes/${id}`);
  } catch {
    return null;
  }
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
  // v2 art (Jiló with the calyx crown, the pale bumpy Maxixe): the galera keeps its boss_*/maxixe_* strips
  const names = ['hero_actions', 'maxixe2_actions', 'jilo_actions', 'jilo_roar', 'jilo_walk'];
  const total = 2 + 5 + names.length;
  const tick = () => onProgress?.(++done / total);
  // the character strips and the theme (scene, special pieces, names) download while the pieces and the pot load;
  // each strip is the theme's when it has one (the default is only fetched when it has not)
  const strips = Promise.all(names.map(async (name) => {
    const own = await themedStrip(theme.id, name);
    const base = own ? null : await strip(name);
    tick();
    return { name, own, base };
  }));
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
  // the theme's outfits only while its look is on screen (loadTheme falls back to the kitchen when none of
  // its art is online), and Jiló's three strips all from the same place (no outfit change mid-animation)
  const got = await strips;
  const jilo = got.filter((g) => g.name.startsWith('jilo_'));
  const mine = (g: (typeof got)[number]) => THEME.id === theme.id && !!g.own && (!g.name.startsWith('jilo_') || jilo.every((j) => j.own));
  const [hero, maxixe, bossActions, bossRoar, bossWalk] = await Promise.all(got.map((g) => (mine(g) ? g.own! : g.base ?? strip(g.name))));
  ART.strips = { hero, maxixe, bossActions, bossRoar, bossWalk };
  ART.outfit = got.some(mine) ? theme.id : 'cozinha';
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
  el.style.backgroundImage = `url(${s.url})`;
  el.style.backgroundSize = `${s.frames.length * 100}% 100%`;
  el.style.backgroundPosition = `${s.frames.length > 1 ? (i / (s.frames.length - 1)) * 100 : 0}% 0`;
  el.style.aspectRatio = `${s.w} / ${s.h}`;
}
