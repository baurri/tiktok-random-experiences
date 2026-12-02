import { Assets, Texture } from 'pixi.js';

/** Built by tools/build_art.py from the original QuiaboMocassim sheets. */
export interface RigMeta {
  img: string;
  w: number;
  h: number;
  cellH: number;
  outline: number;
  shoulders: number[][];
  hips: number[][];
}
export interface WholeMeta { img: string; w: number; h: number }
export interface ArtMeta {
  rigs: Record<string, RigMeta>;
  whole: Record<string, WholeMeta>;
  colors: Record<string, string>;
  outline: string;
}

export const art = { meta: {} as ArtMeta, tex: {} as Record<string, Texture> };

/** Rigged bodies are stored under their rig key; untouched poses under "whole_<pose>". */
export async function loadArt(base = 'art/'): Promise<void> {
  const meta: ArtMeta = await (await fetch(base + 'rig.json')).json();
  art.meta = meta;
  const entries = [
    ...Object.entries(meta.rigs).map(([k, r]) => ({ alias: k, src: base + r.img })),
    ...Object.entries(meta.whole).map(([k, r]) => ({ alias: 'whole_' + k, src: base + r.img })),
  ];
  const loaded = await Assets.load(entries);
  for (const e of entries) art.tex[e.alias] = loaded[e.alias] as Texture;
}
