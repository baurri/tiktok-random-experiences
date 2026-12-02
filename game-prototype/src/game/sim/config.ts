/**
 * Every tunable of the game in one place (no logic here). Units: design pixels on a 720x1280
 * portrait screen, seconds, hit points per second. The map runs upward: y decreases ahead.
 */

export const W = 720;
export const H = 1280;
export const CORRIDOR = { x0: 70, x1: 650 };

export type EnemyKind = 'n' | 'big' | 'fast';

export interface EnemyDef {
  hp: number; speed: number; r: number; bite: number; heroDmg: number; xp: number;
  /** on-screen height of the sprite */
  h: number;
  /** how many minis can punch it at once */
  attackers: number;
}

export const T = {
  hero: { speed: 240, hp: 120, regen: 4.5, r: 20, h: 96, invuln: 0.6 },
  mini: { speed: 340, dps: 11, r: 9, h: 45, engage: 125, leash: 280, cap: 700, spacing: 14.5, start: 5 },
  enemy: {
    n: { hp: 26, speed: 78, r: 16, bite: 0.65, heroDmg: 5, xp: 1, h: 52, attackers: 6 },
    big: { hp: 150, speed: 54, r: 27, bite: 1.2, heroDmg: 14, xp: 5, h: 82, attackers: 14 },
    fast: { hp: 12, speed: 155, r: 12, bite: 0.8, heroDmg: 4, xp: 1, h: 41, attackers: 4 },
  } as Record<EnemyKind, EnemyDef>,
  aggro: 540,
  /** delay before the first bite once a Maxixe reaches a mini (its wind-up) */
  windup: 0.55,
  /** spawn things this far ahead of the hero, so they enter from the top of the screen */
  lookahead: 980,
  /** enemies this far behind the hero are gone */
  despawnBehind: 1300,
  xp: { base: 12, step: 13, quad: 1.2 },
  skill: { cooldown: 10, share: 0.3, max: 50, min: 3, radius: 135, dmgBase: 45, dmgPerMini: 2.2, flight: 0.6, range: 520 },
  roller: { w: 210, h: 46, speed: 250, heroDmg: 18 },
  cage: { pick: 64 },
  boss: {
    hp: 33000, r: 92, speed: 44, h: 260, contactDps: 18, stompR: 150, stompHero: 24,
    climbCap: 30, groundCap: 30, shakeAt: 26, shakeCd: 6, shakeDeath: 0.4, summon: 8,
    engage: 270, arenaHalf: 560,
  },
  panela: {
    diam: [42, 52, 64, 78, 94, 111, 129, 150, 172],
    invaderDiam: 58,
    /** the pot art: drawn 780 px wide, interior measured on public/merge/pot.png */
    potScale: 0.956,
    potTop: 352,
    potInner: { x0: 236, x1: 576, top: 140, bottom: 745 },
    points: [0, 1, 3, 6, 10, 15, 21, 28, 36, 45],
    weights: [32, 28, 20, 12, 8],
    gravity: 1900,
    /** minis that become one piece */
    perPiece: 6,
    minPieces: 16,
    maxPieces: 40,
    /** next-map starting bonus by highest tier reached */
    bonus: [0, 0, 0, 2, 5, 8, 12, 20, 35],
  },
};

export type Op =
  | { op: 'add'; v: number }
  | { op: 'mul'; v: number }
  | { op: 'pct'; v: number }
  | { op: 'rand' };

export type Ev =
  | { at: number; kind: 'cage'; n: number; x?: number }
  | { at: number; kind: 'pack'; mix: [EnemyKind, number][]; x?: number }
  | { at: number; kind: 'ambush'; mix: [EnemyKind, number][] }
  | { at: number; kind: 'portal'; left: Op; right: Op }
  | { at: number; kind: 'roller'; speed?: number; dir?: 1 | -1 }
  | { at: number; kind: 'end' };

export interface FaseDef {
  name: string;
  theme: 'roxo' | 'noite' | 'verde' | 'vinho';
  hpMul: number;
  events: Ev[];
}

/** "?" portals roll one of these (weights) */
export const RANDOM_PORTAL: [Op, number][] = [
  [{ op: 'mul', v: 2 }, 30],
  [{ op: 'add', v: 40 }, 30],
  [{ op: 'pct', v: -40 }, 40],
];

export const MAP: FaseDef[] = [
  {
    name: 'A Horta', theme: 'roxo', hpMul: 1,
    events: [
      { at: 450, kind: 'cage', n: 4 },
      { at: 1050, kind: 'pack', mix: [['n', 6]] },
      { at: 1800, kind: 'portal', left: { op: 'add', v: 5 }, right: { op: 'mul', v: 2 } },
      { at: 2500, kind: 'cage', n: 6, x: 200 },
      { at: 3300, kind: 'pack', mix: [['n', 13]] },
      { at: 4100, kind: 'portal', left: { op: 'mul', v: 2 }, right: { op: 'add', v: 10 } },
      { at: 5000, kind: 'pack', mix: [['n', 22]] },
      { at: 5800, kind: 'cage', n: 8, x: 520 },
      { at: 6600, kind: 'portal', left: { op: 'add', v: 20 }, right: { op: 'mul', v: 1.5 } },
      { at: 7600, kind: 'ambush', mix: [['n', 34]] },
      { at: 8600, kind: 'pack', mix: [['big', 1], ['n', 26]] },
      { at: 9600, kind: 'end' },
    ],
  },
  {
    name: 'Rua dos Maxixes', theme: 'noite', hpMul: 1.7,
    events: [
      { at: 900, kind: 'pack', mix: [['n', 20], ['fast', 8]] },
      { at: 1700, kind: 'portal', left: { op: 'add', v: 30 }, right: { op: 'mul', v: 1.5 } },
      { at: 2500, kind: 'roller' },
      { at: 3300, kind: 'pack', mix: [['n', 26], ['big', 3]] },
      { at: 4100, kind: 'cage', n: 12 },
      { at: 4900, kind: 'portal', left: { op: 'rand' }, right: { op: 'mul', v: 1.5 } },
      { at: 5800, kind: 'ambush', mix: [['fast', 20], ['n', 24]] },
      { at: 6600, kind: 'roller', dir: -1 },
      { at: 7400, kind: 'pack', mix: [['n', 32], ['big', 4]] },
      { at: 8300, kind: 'portal', left: { op: 'mul', v: 1.5 }, right: { op: 'add', v: 60 } },
      { at: 9200, kind: 'pack', mix: [['big', 5], ['n', 30], ['fast', 14]] },
      { at: 10300, kind: 'end' },
    ],
  },
  {
    name: 'Feira do Jiló', theme: 'verde', hpMul: 2.4,
    events: [
      { at: 900, kind: 'pack', mix: [['n', 30], ['fast', 14]] },
      { at: 1700, kind: 'portal', left: { op: 'mul', v: 1.5 }, right: { op: 'add', v: 80 } },
      { at: 2400, kind: 'cage', n: 20, x: 220 },
      { at: 3100, kind: 'roller', speed: 300 },
      { at: 3400, kind: 'roller', speed: 280, dir: -1 },
      { at: 4100, kind: 'pack', mix: [['big', 7], ['n', 32]] },
      { at: 4900, kind: 'portal', left: { op: 'rand' }, right: { op: 'mul', v: 2 } },
      { at: 5800, kind: 'ambush', mix: [['n', 40], ['fast', 24]] },
      { at: 6600, kind: 'cage', n: 25, x: 500 },
      { at: 7400, kind: 'portal', left: { op: 'add', v: 100 }, right: { op: 'mul', v: 1.5 } },
      { at: 8100, kind: 'roller', speed: 320 },
      { at: 8900, kind: 'pack', mix: [['big', 9], ['n', 40], ['fast', 18]] },
      { at: 9800, kind: 'cage', n: 30 },
      { at: 10600, kind: 'end' },
    ],
  },
];

export const BOSS_FASE = { name: 'Jiló Rei', theme: 'vinho' as const, hpMul: 2.2 };
