import { Container, Rectangle, RenderTexture, Texture, type Renderer } from 'pixi.js';
import type { ClipSet } from './clips';
import { geom, RigView, standHeight, type RigDef } from './rig';

/**
 * Pre-draws every frame of every clip into one atlas texture, so a crowd of hundreds is just
 * sprites swapping frames (one GPU texture, batched). Hero and boss stay live rigs.
 */
export interface Baked {
  frames: Record<string, Texture[]>;
  /** normalized anchor of the ground point inside a frame */
  ax: number;
  ay: number;
  /** frame px per rig px */
  px: number;
  /** standing height in rig px (front view) */
  stand: number;
}

export function rigBox(def: RigDef, clips: ClipSet): [number, number, number, number] {
  const views = [...new Set(Object.values(clips).map((c) => c.view))];
  let half = 0;
  let top = 0;
  for (const v of views) {
    const g = geom(def, v);
    half = Math.max(half, g.w * 0.5 + 12, ...g.shoulders.map(([x]) => Math.abs(x) + def.armLen * 0.85 + def.handR * 1.5 + def.ow));
    top = Math.max(top, standHeight(def, v));
  }
  return [-half - 14, -(top + Math.max(80, top * 0.2)), half + 14, def.footH * 0.9 + def.ow * 2];
}

export function bake(renderer: Renderer, def: RigDef, clips: ClipSet, px: number): Baked {
  const box = rigBox(def, clips);
  const [x0, y0, x1, y1] = box;
  const cw = Math.ceil((x1 - x0) * px) + 2;
  const ch = Math.ceil((y1 - y0) * px) + 2;
  const total = Object.values(clips).reduce((n, c) => n + c.frames, 0);
  const cols = Math.max(1, Math.min(total, Math.floor(2048 / cw)));
  const rows = Math.ceil(total / cols);
  const rt = RenderTexture.create({ width: cols * cw, height: rows * ch, antialias: true });
  const sheet = new Container();
  const frames: Record<string, Texture[]> = {};
  let n = 0;
  for (const [name, clip] of Object.entries(clips)) {
    frames[name] = [];
    for (let f = 0; f < clip.frames; f++) {
      const ph = clip.loop ? f / clip.frames : f / (clip.frames - 1);
      const cx = (n % cols) * cw;
      const cy = Math.floor(n / cols) * ch;
      const rv = new RigView(def).set(clip.fn(ph));
      rv.scale.set(px);
      rv.position.set(cx + 1 - x0 * px, cy + 1 - y0 * px);
      sheet.addChild(rv);
      frames[name].push(new Texture({ source: rt.source, frame: new Rectangle(cx, cy, cw, ch) }));
      n++;
    }
  }
  renderer.render({ container: sheet, target: rt, clear: true });
  sheet.destroy({ children: true });
  return { frames, ax: (1 - x0 * px) / cw, ay: (1 - y0 * px) / ch, px, stand: standHeight(def, clips.idle?.view ?? Object.values(clips)[0].view) };
}
