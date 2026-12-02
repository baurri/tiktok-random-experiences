/**
 * Panela do Quiabo: every tunable in one place (no logic here). Units: design pixels on a 720x1280
 * portrait screen and seconds. The pot drawing and its interior come from the first prototype.
 */

export const W = 720;
export const H = 1280;

/** the ladder: 6 slices, Mini Quiabo, Quiabo Mocassim, Quiabo Lendário (index = tier) */
export const NAMES = ['Quiabinho Verde', 'Quiabinho Amarelo', 'Quiabinho Laranja', 'Quiabinho Rosa', 'Quiabinho Roxo', 'Quiabinho Turquesa',
  'Mini Quiabo', 'Quiabo Mocassim', 'Quiabo Lendário'];
export const TOP = NAMES.length - 1;
/** art index of the Maxixe invader in public/merge */
export const MAXIXE_ART = 9;

export const R = {
  diam: [42, 52, 64, 78, 94, 111, 129, 150, 172],
  invaderDiam: 58,
  /** the pot art: drawn 780 px wide, interior measured on public/merge/pot.png */
  potScale: 0.956,
  potTop: 352,
  potInner: { x0: 236, x1: 576, top: 140, bottom: 745 },
  /** points of a fusion, by the tier it creates: doubling, so building big pieces (planning) is what
   *  scores, not the small fusions that happen by themselves (a Lendário built from scratch: 1024) */
  points: [0, 1, 2, 4, 8, 16, 32, 64, 128],
  /** two Quiabos Lendários meet: both leave the pot (a banquet) */
  feast: 300,
  /** a Maxixe popped by a fusion next to it */
  pop: 10,
  /** how close (px beyond touching) a fusion must happen to pop a Maxixe */
  popSlack: 14,
  /** two equal pieces this close (px beyond touching) fuse (the art is drawn 8% bigger than the body,
   *  so on screen they already touch) */
  mergeSlack: 3,
  /** finished a numbered panela without overflowing */
  complete: 100,
  /** each extra fusion in the same chain (one drop) adds this much to the multiplier */
  combo: 0.5,
  gravity: 1900,
  /** contacts (pieces, floor, walls): a piece keeps this fraction of its landing speed as a bounce... */
  bounce: 0.1,
  /** ...only when it lands faster than this (px/s); slower contacts just stop (no jitter at rest).
   *  Pushing overlapping pieces apart never adds speed (see Pot.step) */
  bounceMin: 150,
  /** upward kick of the piece born from a fusion (px/s) */
  mergeHop: 140,
  /** seconds between drops */
  cooldown: 0.45,
  /** a resting piece above the line for this long overflows the pot */
  overTime: 2.2,
  /** pixels below the rim where the line is drawn */
  dangerBelowRim: 100,
};

export interface SeqRules {
  /** pieces in the panela (null: until it overflows) */
  length: number | null;
  /** spawn weights of tiers 0.. */
  weights: number[];
  /** heavier weights from piece `at` on (the panela "boils" toward the end) */
  late: { at: number; weights: number[] }[];
  /** fixed tiers for the first pieces: a gentle start */
  start: number[];
  /** one Maxixe at a random spot of each block, starting at `from`; blocks shrink at `ramp[i].at` */
  inv: { from: number; block: number; ramp: { at: number; block: number }[] };
  /** one golden piece per block (only small tiers) */
  gold: { from: number; block: number; maxTier: number };
}

export type ModeId = 'daily' | 'free' | 'duo';

export const MODES: Record<ModeId, SeqRules> = {
  /** the Panela do Dia: the same 80 pieces for everyone; it "boils" in the last third (bigger pieces,
   *  a Maxixe every 3 pieces), which is where dropping without thinking stops working */
  daily: {
    length: 80,
    weights: [30, 28, 22, 12, 8],
    late: [{ at: 35, weights: [20, 24, 25, 18, 13] }, { at: 55, weights: [16, 21, 26, 21, 16] }],
    start: [0, 1, 0, 2, 1, 0],
    inv: { from: 10, block: 10, ramp: [{ at: 35, block: 6 }, { at: 55, block: 3 }] },
    gold: { from: 6, block: 30, maxTier: 2 },
  },
  /** free play: endless, the Maxixes come more often as it goes */
  free: {
    length: null,
    weights: [32, 28, 20, 12, 8],
    late: [{ at: 60, weights: [26, 26, 22, 15, 11] }, { at: 120, weights: [20, 24, 24, 18, 14] }],
    start: [0, 1, 0, 2, 1, 0],
    inv: { from: 15, block: 12, ramp: [{ at: 63, block: 9 }, { at: 117, block: 7 }, { at: 180, block: 5 }] },
    gold: { from: 6, block: 30, maxTier: 2 },
  },
  /** two players, one phone, taking turns: whoever makes the pot overflow loses (no end otherwise) */
  duo: {
    length: null,
    weights: [20, 25, 25, 17, 13],
    late: [{ at: 20, weights: [15, 21, 26, 22, 16] }, { at: 40, weights: [10, 17, 26, 26, 21] }],
    start: [0, 0, 1, 1],
    inv: { from: 6, block: 6, ramp: [{ at: 20, block: 4 }, { at: 40, block: 3 }] },
    gold: { from: 6, block: 25, maxTier: 2 },
  },
};

/** pot position on screen and the physics box (its interior) */
const POT_X = (W - 816 * R.potScale) / 2;
export const POT = { x: POT_X, y: R.potTop, scale: R.potScale };
export const BOX = {
  x0: Math.round(POT_X + R.potInner.x0 * R.potScale),
  x1: Math.round(POT_X + R.potInner.x1 * R.potScale),
  top: Math.round(R.potTop + R.potInner.top * R.potScale),
  bottom: Math.round(R.potTop + R.potInner.bottom * R.potScale),
  danger: Math.round(R.potTop + R.potInner.top * R.potScale) + R.dangerBelowRim,
};
