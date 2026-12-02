import { ankleY, geom, TAU, type Limb, type Pose, type RigDef } from './rig';

/**
 * Animation clips: pure functions of the cycle phase (0..1) returning a Pose.
 * `travel` is how far the ground moves per cycle (rig px) so feet don't slide:
 * axis 'x' for side views, 'y' for walking toward (+) or away from (-) the camera.
 */
export interface Clip {
  view: string;
  loop: boolean;
  frames: number;
  hz: number;
  travel?: { axis: 'x' | 'y'; perCycle: number };
  fn: (ph: number) => Pose;
}

const sin = Math.sin;
const cos = Math.cos;
const PI = Math.PI;
const pos = (v: number) => (v > 0 ? v : 0);
const smooth = (t: number) => t * t * (3 - 2 * t);

export function rest(def: RigDef, view: string): Pose {
  const g = geom(def, view);
  const ay = ankleY(def);
  const legs: Limb[] = g.hips.map(([x]) => ({
    x: g.side ? x * 0.3 : x * def.stance,
    y: ay,
    kx: g.side ? 1 : Math.sign(x) || 1,
  }));
  const arms: Limb[] = g.shoulders.map(([x]) => {
    const sd = g.side ? 0 : Math.sign(x) || 1;
    return { x: sd * def.armLen * 0.3, y: def.armLen * 0.9, kx: g.side ? -1 : sd, ky: 0 };
  });
  return { view, bx: 0, by: 0, rot: 0, sx: 1, sy: 1, arms, legs };
}

const side = (def: RigDef, view: string, i: number, arm: boolean) => {
  const g = geom(def, view);
  const p = arm ? g.shoulders[i] : g.hips[i];
  return Math.sign(p[0]) || (i === 0 ? -1 : 1);
};

interface Gait {
  stride: number;   // foot travel (rig px, half amplitude)
  lift: number;     // foot lift
  bob: number;      // body bob
  sway: number;     // body roll (rad)
  swing: number;    // arm swing
  squash: number;   // body squash/stretch
  bent?: number;    // 0 straight arms, 1 bent running arms
  lean?: number;    // constant body lean (rad)
}

/** Walking/running seen from the front (dir 1) or the back (dir -1). */
function gaitFront(def: RigDef, view: string, dir: 1 | -1, p: Gait) {
  return (ph: number): Pose => {
    const P = rest(def, view);
    const a = ph * TAU;
    P.legs.forEach((L, i) => {
      const q = a + i * PI;
      const f = cos(q);                   // 1: foot forward
      const lift = pos(-sin(q)) * p.lift; // swinging forward
      L.y += dir * f * p.stride * 0.45 - lift;
      L.s = 1 + dir * f * 0.1;
      L.x *= 1 - 0.05 * f;
    });
    const bent = p.bent ?? 0;
    P.arms.forEach((A, i) => {
      const sd = side(def, view, i, true);
      const fa = -cos(a + i * PI);        // arm opposite to the leg on its side
      A.x = sd * def.armLen * (0.3 + 0.18 * bent) + sd * fa * p.swing * 0.08;
      A.y = def.armLen * (0.88 - 0.42 * bent) + dir * fa * p.swing * 0.4;
      A.s = 1 + dir * fa * 0.12;
      A.kx = sd;
      A.ky = bent ? 0.6 : 0;
    });
    const up = Math.abs(sin(a));
    P.by = -p.bob * up;
    P.rot = p.sway * sin(a) + (p.lean ?? 0);
    const sq = p.squash * cos(2 * a);
    P.sy = 1 - sq;
    P.sx = 1 + sq * 0.6;
    return P;
  };
}

/** Walking/running seen from the side, facing +x. */
function gaitSide(def: RigDef, view: string, p: Gait & { kick?: number }) {
  return (ph: number): Pose => {
    const P = rest(def, view);
    const a = ph * TAU;
    P.legs.forEach((L, i) => {
      const q = a + i * PI;
      const x = sin(q);                   // +1 foot forward
      const swinging = cos(q) > 0;        // moving forward
      const lift = pos(cos(q)) * p.lift;
      const kick = swinging ? 0 : pos(-x) * pos(-cos(q)) * (p.kick ?? 0);
      L.x += x * p.stride;
      L.y -= lift + kick;
      L.rot = swinging ? -0.28 * pos(cos(q)) + 0.2 * pos(-x) : 0.55 * kick / Math.max(1, p.kick ?? 1);
      L.kx = 1;
      L.ky = 0;
    });
    const bent = p.bent ?? 0;
    P.arms.forEach((A, i) => {
      const fa = -sin(a + i * PI);
      A.x = fa * p.swing + bent * def.armLen * 0.08;
      A.y = def.armLen * (0.9 - 0.5 * bent) - bent * pos(fa) * def.armLen * 0.55;
      A.kx = -1;
      A.ky = bent ? 0.5 : 0;
    });
    P.by = -p.bob * (1 - Math.abs(sin(a)));
    P.rot = (p.lean ?? 0) + p.sway * sin(2 * a);
    const sq = p.squash * cos(2 * a);
    P.sy = 1 + sq;
    P.sx = 1 - sq * 0.6;
    return P;
  };
}

function idle(def: RigDef, view: string, amp = 1) {
  return (ph: number): Pose => {
    const P = rest(def, view);
    const a = ph * TAU;
    P.sy = 1 + 0.022 * amp * sin(a);
    P.sx = 1 - 0.012 * amp * sin(a);
    P.by = -1.2 * amp * (0.5 + 0.5 * sin(a));
    P.arms.forEach((A, i) => {
      const sd = side(def, view, i, true);
      A.y += 2.5 * amp * sin(a + i * 0.8);
      A.x += sd * 1.8 * amp * sin(a + 0.6);
    });
    return P;
  };
}

/** Jump with fists up (minis cheering, hero celebrating). */
function cheer(def: RigDef, view: string, jump: number) {
  return (ph: number): Pose => {
    const P = rest(def, view);
    let by = 0;
    let sy = 1;
    let tuck = 0;
    if (ph < 0.18) { const k = sin((ph / 0.18) * PI); sy = 1 - 0.12 * k; by = 4 * k; }
    else if (ph < 0.78) { const k = (ph - 0.18) / 0.6; by = -jump * sin(k * PI); sy = 1 + 0.07 * sin(k * PI); tuck = sin(k * PI); }
    else { const k = sin(((ph - 0.78) / 0.22) * PI); sy = 1 - 0.1 * k; by = 3 * k; }
    P.by = by;
    P.sy = sy;
    P.sx = 2 - sy;
    P.legs.forEach((L) => { L.y += Math.min(0, by) * 0.85 - tuck * def.legLen * 0.22; });
    const a = ph * TAU * 2;
    P.arms.forEach((A, i) => {
      const sd = side(def, view, i, true);
      A.x = sd * def.armLen * 0.5;
      A.y = -def.armLen * (0.72 + 0.12 * sin(a + i * PI));
      A.kx = sd;
      A.ky = 0.3;
    });
    return P;
  };
}

/** Climbing (seen from the back): hands reach up in turn, legs push like a frog. */
function climb(def: RigDef, view: string) {
  return (ph: number): Pose => {
    const P = rest(def, view);
    const a = ph * TAU;
    P.arms.forEach((A, i) => {
      const sd = side(def, view, i, true);
      const r = 0.5 + 0.5 * sin(a + i * PI);
      A.x = sd * def.armLen * (0.42 - 0.12 * r);
      A.y = -def.armLen * (0.35 + 0.5 * r);
      A.kx = sd;
      A.ky = 0.4;
    });
    P.legs.forEach((L, i) => {
      const sd = side(def, view, i, false);
      const r = 0.5 + 0.5 * sin(a + i * PI + PI);
      L.x *= 1.25;
      L.y -= def.legLen * 0.45 * r;
      L.kx = sd;
    });
    P.by = -6 * sin(2 * a) - 4;
    P.rot = 0.05 * sin(a);
    return P;
  };
}

/** Thrown through the air: arms flail above the head, legs kick. Spin is added in game. */
function fly(def: RigDef, view: string) {
  return (ph: number): Pose => {
    const P = rest(def, view);
    const a = ph * TAU;
    P.arms.forEach((A, i) => {
      const sd = side(def, view, i, true);
      A.x = sd * def.armLen * (0.62 + 0.12 * sin(a * 2 + i));
      A.y = -def.armLen * (0.5 + 0.28 * sin(a * 2 + i * PI));
      A.kx = sd;
      A.ky = -0.3;
    });
    P.legs.forEach((L, i) => {
      const sd = side(def, view, i, false);
      L.x += sd * 6;
      L.y -= def.legLen * (0.18 + 0.28 * (0.5 + 0.5 * sin(a * 2 + i * PI)));
      L.kx = sd;
    });
    P.sy = 1.05;
    P.sx = 0.96;
    P.by = -4 * sin(a);
    return P;
  };
}

/** Punching toward the camera, one fist after the other. */
function punch(def: RigDef, view: string) {
  return (ph: number): Pose => {
    const P = rest(def, view);
    const a = ph * TAU;
    P.arms.forEach((A, i) => {
      const sd = side(def, view, i, true);
      const k = pos(sin(a + i * PI)) ** 2;
      A.x = sd * def.armLen * (0.38 - 0.42 * k);
      A.y = def.armLen * (0.45 + 0.4 * k);
      A.s = 1 + 0.5 * k;
      A.kx = sd;
      A.ky = -0.2;
    });
    P.legs.forEach((L) => { L.x *= 1.15; });
    P.by = -3 * Math.abs(sin(a));
    P.sy = 1 - 0.035 * Math.abs(sin(a));
    P.sx = 1 + 0.02 * Math.abs(sin(a));
    P.rot = 0.07 * sin(a);
    return P;
  };
}

/** Rage: fists flailing over the head (maxixe attack). */
function flail(def: RigDef, view: string) {
  return (ph: number): Pose => {
    const P = rest(def, view);
    const a = ph * TAU;
    P.arms.forEach((A, i) => {
      const sd = side(def, view, i, true);
      const r = sin(a + i * PI);
      A.x = sd * def.armLen * (0.55 + 0.15 * r);
      A.y = -def.armLen * (0.25 + 0.45 * pos(r)) + def.armLen * 0.25 * pos(-r);
      A.kx = sd;
      A.ky = -0.2;
    });
    P.legs.forEach((L, i) => { L.y -= pos(sin(a + i * PI)) * def.legLen * 0.25; });
    P.by = -4 * Math.abs(sin(a));
    P.rot = 0.09 * sin(a);
    P.sy = 1 + 0.05 * cos(2 * a);
    P.sx = 1 - 0.03 * cos(2 * a);
    return P;
  };
}

/** One-shot hit reaction: squash, recoil, arms flung, settle. */
function hit(def: RigDef, view: string) {
  return (ph: number): Pose => {
    const P = rest(def, view);
    const k = ph < 0.12 ? ph / 0.12 : 1 - smooth((ph - 0.12) / 0.88);
    P.rot = -0.26 * k;
    P.bx = -10 * k;
    P.sy = 1 - 0.1 * k * (ph < 0.12 ? 1 : 0.5);
    P.sx = 2 - P.sy;
    P.arms.forEach((A, i) => {
      const sd = side(def, view, i, true);
      A.x = sd * def.armLen * (0.3 + 0.4 * k);
      A.y = def.armLen * (0.9 - 1.4 * k);
      A.kx = sd;
    });
    P.legs.forEach((L, i) => {
      if (i === 1) L.y -= def.legLen * 0.25 * k;
    });
    return P;
  };
}

/** Heavy stomp (boss): crouch, hop, land with a big squash. */
function stomp(def: RigDef, view: string) {
  return (ph: number): Pose => {
    const P = rest(def, view);
    let by = 0;
    let sy = 1;
    if (ph < 0.25) { const k = smooth(ph / 0.25); sy = 1 - 0.1 * k; by = 6 * k; }
    else if (ph < 0.6) { const k = (ph - 0.25) / 0.35; by = -def.legLen * 2.2 * sin(k * PI); sy = 1.08 - 0.08 * k; }
    else { const k = (ph - 0.6) / 0.4; const e = Math.exp(-6 * k) * cos(k * 18); sy = 1 - 0.16 * e; by = 8 * e; }
    P.by = by;
    P.sy = sy;
    P.sx = 2 - sy;
    P.legs.forEach((L) => { L.y += Math.min(0, by) * 0.7; L.x *= 1.1; });
    return P;
  };
}

/** Roar (boss, roar body): trembling with the mouth open. */
function roar(def: RigDef, view: string) {
  return (ph: number): Pose => {
    const P = rest(def, view);
    const a = ph * TAU;
    const env = sin(ph * PI);
    P.bx = 3.5 * env * sin(a * 9);
    P.by = -2 * env;
    P.sy = 1 + 0.06 * env + 0.01 * sin(a * 9);
    P.sx = 1 + 0.03 * env;
    P.legs.forEach((L) => { L.x *= 1.12; });
    return P;
  };
}

export type ClipSet = Record<string, Clip>;

export function heroClips(def: RigDef): ClipSet {
  const walk: Gait = { stride: 52, lift: 26, bob: 7, sway: 0.015, swing: 44, squash: 0.012, lean: -0.1, bent: 0.3 };
  const run: Gait & { kick: number } = { stride: 84, lift: 46, bob: 15, sway: 0.02, swing: 64, squash: 0.03, bent: 1, lean: 0.03, kick: 52 };
  return {
    idle: { view: 'F', loop: true, frames: 8, hz: 0.45, fn: idle(def, 'F') },
    walk: { view: 'S', loop: true, frames: 12, hz: 1.5, travel: { axis: 'x', perCycle: walk.stride * 4 }, fn: gaitSide(def, 'S', walk) },
    run: { view: 'S', loop: true, frames: 12, hz: 2.3, travel: { axis: 'x', perCycle: run.stride * 4 }, fn: gaitSide(def, 'S', run) },
    cheer: { view: 'F', loop: true, frames: 10, hz: 1.1, fn: cheer(def, 'F', 70) },
    hit: { view: 'F', loop: false, frames: 8, hz: 1.4, fn: hit(def, 'F') },
  };
}

export function miniClips(def: RigDef): ClipSet {
  const walk: Gait = { stride: 30, lift: 28, bob: 9, sway: 0.05, swing: 30, squash: 0.03 };
  const run: Gait = { stride: 40, lift: 46, bob: 16, sway: 0.07, swing: 38, squash: 0.06, bent: 1 };
  return {
    idle: { view: 'F', loop: true, frames: 8, hz: 0.6, fn: idle(def, 'F', 1.4) },
    walk: { view: 'F', loop: true, frames: 12, hz: 1.7, travel: { axis: 'y', perCycle: walk.stride * 1.8 }, fn: gaitFront(def, 'F', 1, walk) },
    run: { view: 'F', loop: true, frames: 12, hz: 2.6, travel: { axis: 'y', perCycle: run.stride * 1.8 }, fn: gaitFront(def, 'F', 1, run) },
    walkB: { view: 'B', loop: true, frames: 12, hz: 1.7, travel: { axis: 'y', perCycle: -walk.stride * 1.8 }, fn: gaitFront(def, 'B', -1, walk) },
    runB: { view: 'B', loop: true, frames: 12, hz: 2.6, travel: { axis: 'y', perCycle: -run.stride * 1.8 }, fn: gaitFront(def, 'B', -1, run) },
    cheer: { view: 'F', loop: true, frames: 10, hz: 1.3, fn: cheer(def, 'F', 60) },
    climb: { view: 'B', loop: true, frames: 8, hz: 1.6, fn: climb(def, 'B') },
    fly: { view: 'F', loop: true, frames: 8, hz: 2.2, fn: fly(def, 'F') },
    attack: { view: 'F', loop: true, frames: 8, hz: 2.4, fn: punch(def, 'F') },
    hit: { view: 'F', loop: false, frames: 8, hz: 1.6, fn: hit(def, 'F') },
  };
}

export function maxixeClips(def: RigDef): ClipSet {
  const walk: Gait = { stride: 16, lift: 16, bob: 5, sway: 0.09, swing: 22, squash: 0.03 };
  const run: Gait = { stride: 22, lift: 24, bob: 10, sway: 0.11, swing: 28, squash: 0.05, bent: 1 };
  return {
    idle: { view: 'F', loop: true, frames: 8, hz: 0.7, fn: idle(def, 'F', 1.6) },
    walk: { view: 'F', loop: true, frames: 12, hz: 1.9, travel: { axis: 'y', perCycle: walk.stride * 1.8 }, fn: gaitFront(def, 'F', 1, walk) },
    run: { view: 'F', loop: true, frames: 12, hz: 2.8, travel: { axis: 'y', perCycle: run.stride * 1.8 }, fn: gaitFront(def, 'F', 1, run) },
    attack: { view: 'F', loop: true, frames: 8, hz: 2.2, fn: flail(def, 'F') },
    hit: { view: 'F', loop: false, frames: 8, hz: 1.6, fn: hit(def, 'F') },
  };
}

export function bossClips(def: RigDef): ClipSet {
  const walk: Gait = { stride: 14, lift: 22, bob: 6, sway: 0.06, swing: 0, squash: 0.045 };
  return {
    idle: { view: 'I', loop: true, frames: 8, hz: 0.5, fn: idle(def, 'I', 2.2) },
    walk: { view: 'I', loop: true, frames: 12, hz: 0.95, travel: { axis: 'y', perCycle: walk.stride * 1.8 }, fn: gaitFront(def, 'I', 1, walk) },
    roar: { view: 'R', loop: true, frames: 12, hz: 0.6, fn: roar(def, 'R') },
    stomp: { view: 'I', loop: true, frames: 12, hz: 0.7, fn: stomp(def, 'I') },
    hit: { view: 'I', loop: false, frames: 8, hz: 1.3, fn: hit(def, 'I') },
  };
}
