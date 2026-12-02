import { Container, Graphics, Sprite } from 'pixi.js';
import { art } from './art';

/**
 * Cut-out rig: the body is the original art (limbs removed by tools/build_art.py) and the
 * arms and legs are vector "rubber hose" tubes in the same thick-outline style. A pose only
 * says where hands and feet go; the tubes bend to keep their length, so any number of
 * in-between frames can be drawn.
 *
 * Rig space: texture pixels of the original art, origin on the ground between the feet,
 * y pointing down (Pixi convention).
 */

export const TAU = Math.PI * 2;

/** Legs: (x, y) is the ankle in rig space. Arms: (x, y) is the hand relative to the shoulder.
 *  (kx, ky) hints which side the knee/elbow bends toward. s scales hand/foot (depth). */
export interface Limb {
  x: number;
  y: number;
  kx: number;
  ky?: number;
  s?: number;
  rot?: number;
  behind?: boolean;
}

export interface Pose {
  view: string;
  bx: number;
  by: number;
  rot: number;
  sx: number;
  sy: number;
  arms: Limb[];
  legs: Limb[];
}

export type FootStyle = 'loafer' | 'boot' | 'blob';

export interface ViewDef {
  tex: string;
  side: boolean;
  /** seen from behind: shoes show their heels */
  back?: boolean;
  armsBehind?: [boolean, boolean];
}

export interface RigDef {
  name: string;
  views: Record<string, ViewDef>;
  legLen: number;
  legW: number;
  armLen: number;
  armW: number;
  handR: number;
  footL: number;
  footH: number;
  foot: FootStyle;
  ow: number;
  stance: number;
  /** how much tubes bulge when shorter than their length (rubber-hose feel), default 1.1 */
  flex?: number;
  skin: string;
  skinDark: string;
  skinLight: string;
  shoe: string;
  shoeDark: string;
  shoeLight: string;
  buckle?: string;
  sock?: { from: number; color: string; stripe: string };
}

export interface ViewGeom {
  tex: string;
  w: number;
  h: number;
  ax: number;
  ay: number;
  side: boolean;
  back: boolean;
  armsBehind: [boolean, boolean];
  /** relative to the hip midpoint, texture px */
  shoulders: [number, number][];
  hips: [number, number][];
}

const geomCache = new Map<string, ViewGeom>();

export function geom(def: RigDef, view: string): ViewGeom {
  const key = def.name + ':' + view;
  let g = geomCache.get(key);
  if (g) return g;
  const v = def.views[view];
  const m = art.meta.rigs[v.tex];
  const ax = (m.hips[0][0] + m.hips[1][0]) / 2;
  const ay = (m.hips[0][1] + m.hips[1][1]) / 2;
  g = {
    tex: v.tex, w: m.w, h: m.h, ax, ay, side: v.side, back: !!v.back,
    armsBehind: v.armsBehind ?? [false, false],
    shoulders: m.shoulders.map(([x, y]) => [x - ax, y - ay] as [number, number]),
    hips: m.hips.map(([x, y]) => [x - ax, y - ay] as [number, number]),
  };
  geomCache.set(key, g);
  return g;
}

export const ankleY = (def: RigDef) => -def.footH * 0.55;
export const hipY = (def: RigDef) => ankleY(def) - def.legLen * 0.94;

/** Height of the standing character in rig px (ground to top of the body art). */
export function standHeight(def: RigDef, view: string): number {
  const g = geom(def, view);
  return -(hipY(def) - g.ay);
}

const OUTLINE = 0x161412;

export class RigView extends Container {
  readonly back = new Graphics();
  readonly body = new Sprite();
  readonly front = new Graphics();

  constructor(readonly def: RigDef) {
    super();
    this.addChild(this.back, this.body, this.front);
  }

  set(pose: Pose): this {
    drawPose(this, pose);
    return this;
  }
}

export function drawPose(rv: RigView, pose: Pose): void {
  const def = rv.def;
  const g = geom(def, pose.view);
  const body = rv.body;
  body.texture = art.tex[g.tex];
  body.anchor.set(g.ax / g.w, g.ay / g.h);
  const ox = pose.bx;
  const oy = hipY(def) + pose.by;
  body.position.set(ox, oy);
  body.rotation = pose.rot;
  body.scale.set(pose.sx, pose.sy);
  const c = Math.cos(pose.rot);
  const s = Math.sin(pose.rot);
  const T = (p: [number, number]): [number, number] => {
    const x = p[0] * pose.sx;
    const y = p[1] * pose.sy;
    return [ox + x * c - y * s, oy + x * s + y * c];
  };
  const back = rv.back.clear();
  const front = rv.front.clear();
  for (let i = 0; i < g.hips.length && i < pose.legs.length; i++) {
    const L = pose.legs[i];
    const [hx, hy] = T(g.hips[i]);
    const tgt = L.behind === false ? front : back;
    drawLeg(tgt, def, g, hx, hy, L);
  }
  for (let i = 0; i < g.shoulders.length && i < pose.arms.length; i++) {
    const A = pose.arms[i];
    const [sx, sy] = T(g.shoulders[i]);
    const tgt = (A.behind ?? g.armsBehind[i]) ? back : front;
    drawArm(tgt, def, sx, sy, A);
  }
}

// ---------------------------------------------------------------- tubes

interface Curve { x0: number; y0: number; cx: number; cy: number; x1: number; y1: number; nx: number; ny: number }

/** Quadratic tube from (x0,y0) to (x1,y1) that bulges sideways to keep roughly `len`. */
function curve(x0: number, y0: number, x1: number, y1: number, len: number, kx: number, ky: number, flex: number): Curve {
  const dx = x1 - x0;
  const dy = y1 - y0;
  const d = Math.hypot(dx, dy) || 1;
  let nx = -dy / d;
  let ny = dx / d;
  if (nx * kx + ny * ky < 0) { nx = -nx; ny = -ny; }
  const half = len / 2;
  const h = d < len ? Math.sqrt(half * half - (d / 2) * (d / 2)) * flex : 0;
  return { x0, y0, cx: (x0 + x1) / 2 + nx * h, cy: (y0 + y1) / 2 + ny * h, x1, y1, nx, ny };
}

function bez(k: Curve, t: number): [number, number] {
  const u = 1 - t;
  return [u * u * k.x0 + 2 * u * t * k.cx + t * t * k.x1, u * u * k.y0 + 2 * u * t * k.cy + t * t * k.y1];
}

/** Sub-curve between t0 and t1 (de Casteljau). */
function sub(k: Curve, t0: number, t1: number): Curve {
  const [ax, ay] = bez(k, t0);
  const [bx, by] = bez(k, t1);
  // control of the sub-curve: point on the tangent lines
  const u0 = 1 - t0;
  const c0x = u0 * k.cx + t0 * k.x1 - (u0 * k.x0 + t0 * k.cx);
  const c0y = u0 * k.cy + t0 * k.y1 - (u0 * k.y0 + t0 * k.cy);
  const span = t1 - t0;
  return { x0: ax, y0: ay, cx: ax + c0x * span, cy: ay + c0y * span, x1: bx, y1: by, nx: k.nx, ny: k.ny };
}

function path(g: Graphics, k: Curve, ox = 0, oy = 0): Graphics {
  return g.moveTo(k.x0 + ox, k.y0 + oy).quadraticCurveTo(k.cx + ox, k.cy + oy, k.x1 + ox, k.y1 + oy);
}

/** Outline + fill + soft cel shading (light from the top-left). */
function tube(g: Graphics, k: Curve, w: number, ow: number, fill: string, dark: string, light: string, outline = true) {
  if (outline) path(g, k).stroke({ width: w + ow * 2, color: OUTLINE, cap: 'round', join: 'round' });
  path(g, k).stroke({ width: w, color: fill, cap: 'round', join: 'round' });
  const side = k.nx + k.ny >= 0 ? 1 : -1;
  const sx = k.nx * side;
  const sy = k.ny * side;
  path(g, k, sx * w * 0.24, sy * w * 0.24).stroke({ width: w * 0.42, color: dark, cap: 'round', alpha: 0.85 });
  path(g, k, -sx * w * 0.22, -sy * w * 0.22).stroke({ width: w * 0.16, color: light, cap: 'round', alpha: 0.7 });
}

// ---------------------------------------------------------------- arms

function drawArm(g: Graphics, def: RigDef, sx: number, sy: number, A: Limb) {
  if (def.armLen <= 0) return;
  const hx = sx + A.x;
  const hy = sy + A.y;
  const k = curve(sx, sy, hx, hy, def.armLen, A.kx, A.ky ?? 0, def.flex ?? 1.1);
  tube(g, k, def.armW, def.ow, def.skin, def.skinDark, def.skinLight);
  fist(g, def, hx, hy, (A.s ?? 1) * def.handR);
}

function fist(g: Graphics, def: RigDef, x: number, y: number, r: number) {
  g.circle(x, y, r + def.ow).fill(OUTLINE);
  g.circle(x, y, r).fill(def.skinDark);
  g.circle(x - r * 0.14, y - r * 0.16, r * 0.84).fill(def.skin);
  g.circle(x - r * 0.38, y - r * 0.4, r * 0.24).fill({ color: def.skinLight, alpha: 0.8 });
  // knuckle crease
  g.moveTo(x - r * 0.15, y - r * 0.05).quadraticCurveTo(x + r * 0.35, y - r * 0.2, x + r * 0.5, y + r * 0.25)
    .stroke({ width: Math.max(2, def.ow * 0.55), color: OUTLINE, cap: 'round' });
}

// ---------------------------------------------------------------- legs and feet

function drawLeg(g: Graphics, def: RigDef, vg: ViewGeom, hx: number, hy: number, L: Limb) {
  const side = vg.side;
  const k = curve(hx, hy, L.x, L.y, def.legLen, L.kx, L.ky ?? 0, def.flex ?? 1.1);
  if (def.sock) {
    path(g, k).stroke({ width: def.legW + def.ow * 2, color: OUTLINE, cap: 'round', join: 'round' });
    const f = def.sock.from;
    tube(g, sub(k, 0, f + 0.02), def.legW, def.ow, def.skin, def.skinDark, def.skinLight, false);
    const sock = sub(k, f, 1);
    path(g, sock).stroke({ width: def.legW, color: def.sock.color, cap: 'round' });
    path(g, sub(k, f, f + 0.06)).stroke({ width: def.legW * 0.9, color: OUTLINE, cap: 'butt', alpha: 0.35 });
    path(g, sub(k, f + 0.1, f + 0.18)).stroke({ width: def.legW, color: def.sock.stripe, cap: 'butt' });
  } else {
    tube(g, k, def.legW, def.ow, def.skin, def.skinDark, def.skinLight);
  }
  const s = L.s ?? 1;
  if (def.foot === 'loafer') {
    if (side) loaferSide(g, def, L.x, L.y, L.rot ?? 0, s);
    else loaferFront(g, def, L.x, L.y, s, vg.back);
  } else if (def.foot === 'boot') {
    boot(g, def, L.x, L.y, s, side);
  } else {
    blobFoot(g, def, L.x, L.y, s, L.kx);
  }
}

/** Side loafer, toe toward +x, the ankle sits over the back third. */
function loaferSide(g: Graphics, def: RigDef, ax: number, ay: number, rot: number, s: number) {
  const l = def.footL * s;
  const h = def.footH * s;
  const ow = def.ow;
  g.save();
  g.translateTransform(ax, ay);
  g.rotateTransform(rot);
  g.translateTransform(-l * 0.02, h * 0.62);   // shoe origin: sole under the ankle
  const shape = (gg: Graphics) => gg.moveTo(-l * 0.4, 0)
    .lineTo(l * 0.48, 0)
    .quadraticCurveTo(l * 0.66, 0, l * 0.62, -h * 0.42)
    .quadraticCurveTo(l * 0.5, -h * 0.98, l * 0.08, -h)
    .lineTo(-l * 0.3, -h * 1.02)
    .quadraticCurveTo(-l * 0.46, -h, -l * 0.46, -h * 0.5)
    .quadraticCurveTo(-l * 0.46, 0, -l * 0.4, 0)
    .closePath();
  shape(g).stroke({ width: ow * 2, color: OUTLINE, join: 'round' });
  shape(g).fill(def.shoe);
  // sole
  g.roundRect(-l * 0.44, -h * 0.26, l * 1.06, h * 0.26, h * 0.12).fill(def.shoeDark);
  // shine and buckle
  g.ellipse(l * 0.2, -h * 0.7, l * 0.2, h * 0.12).fill({ color: def.shoeLight, alpha: 0.65 });
  if (def.buckle) {
    g.roundRect(l * 0.02, -h * 0.98, l * 0.26, h * 0.2, h * 0.08).fill(OUTLINE);
    g.roundRect(l * 0.04, -h * 0.95, l * 0.22, h * 0.13, h * 0.06).fill(def.buckle);
  }
  g.restore();
}

/** Loafer seen from the front (3/4): rounded toe box over a thick dark sole, saddle strap. */
function loaferFront(g: Graphics, def: RigDef, ax: number, ay: number, s: number, back: boolean) {
  const w = def.footL * 0.44 * s;
  const h = def.footH * s;
  const ow = def.ow;
  const cy = ay + h * 0.16;
  // sole
  g.roundRect(ax - w - ow, cy - h * 0.04 - ow, 2 * w + 2 * ow, h * 0.44 + 2 * ow, h * 0.24).fill(OUTLINE);
  g.roundRect(ax - w, cy - h * 0.04, 2 * w, h * 0.44, h * 0.2).fill(def.shoeDark);
  // toe box (from behind: the heel counter)
  g.ellipse(ax, cy - h * 0.1, w * 0.92 + ow, h * 0.42 + ow).fill(OUTLINE);
  g.ellipse(ax, cy - h * 0.1, w * 0.92, h * 0.42).fill(def.shoe);
  if (back) {
    g.ellipse(ax, cy - h * 0.2, w * 0.55, h * 0.2).fill({ color: def.shoeDark, alpha: 0.5 });
    return;
  }
  g.ellipse(ax - w * 0.34, cy - h * 0.26, w * 0.3, h * 0.11).fill({ color: def.shoeLight, alpha: 0.75 });
  if (def.buckle) {
    g.roundRect(ax - w * 0.52, cy - h * 0.4, w * 1.04, h * 0.2, h * 0.08).fill(OUTLINE);
    g.roundRect(ax - w * 0.46, cy - h * 0.37, w * 0.92, h * 0.13, h * 0.05).fill(def.buckle);
  }
}

function boot(g: Graphics, def: RigDef, ax: number, ay: number, s: number, side: boolean) {
  const w = (side ? def.footL * 0.55 : def.footL * 0.46) * s;
  const h = def.footH * 0.5 * s;
  const cx = ax + (side ? w * 0.25 : 0);
  const cy = ay + h * 0.35;
  g.ellipse(cx, cy, w + def.ow, h + def.ow).fill(OUTLINE);
  g.ellipse(cx, cy, w, h).fill(def.shoeDark);
  g.ellipse(cx - w * 0.08, cy - h * 0.12, w * 0.9, h * 0.8).fill(def.shoe);
  g.ellipse(cx - w * 0.35, cy - h * 0.4, w * 0.3, h * 0.2).fill({ color: def.shoeLight, alpha: 0.6 });
}

function blobFoot(g: Graphics, def: RigDef, ax: number, ay: number, s: number, dir: number) {
  const w = def.footL * 0.5 * s;
  const h = def.footH * 0.5 * s;
  const cx = ax + Math.sign(dir || 1) * w * 0.18;
  const cy = ay + h * 0.25;
  g.ellipse(cx, cy, w + def.ow, h + def.ow).fill(OUTLINE);
  g.ellipse(cx, cy, w, h).fill(def.skinDark);
  g.ellipse(cx - w * 0.05, cy - h * 0.14, w * 0.94, h * 0.82).fill(def.skin);
  g.ellipse(cx - w * 0.35, cy - h * 0.38, w * 0.3, h * 0.2).fill({ color: def.skinLight, alpha: 0.7 });
}
