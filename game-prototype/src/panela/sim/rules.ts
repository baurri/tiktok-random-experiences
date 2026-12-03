/**
 * Panela do Quiabo: every tunable in one place (no logic here). Units: design pixels on a 720x1280
 * portrait screen and seconds. The pot drawing and its interior come from the first prototype.
 */

export const W = 720;
export const H = 1280;

/** the ladder: 6 slices, Mini Quiabo, Quiabo Mocassim, Quiabo Lendário (index = tier) */
export const NAMES = ['Semente', 'Broto', 'Muda', 'Flor do Quiabo', 'Quiabinho', 'Vagem',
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
  /** the pressure lid (solo modes, see LidRules); missing: the fixed danger line (two players) */
  lid?: LidRules;
}

/**
 * Panela de Pressão: in the solo modes the danger line is a pressure-cooker lid ("a pilha sobe, a tampa
 * desce"): the pot's own oval lid, closing from the inside like a Brazilian pressure cooker. It is solid
 * (a ceiling for the pieces) and the held piece hangs just under it. The front of its underside (at the
 * pot's center) starts `start` px below the rim, seated in the rim opening, goes down `down` px with every piece dropped
 * (four values: at the first piece and where heat stages 1, 2 and 3 begin, linear in between, like
 * CLOCK) and every fusion pushes it back up by `push[tier]` px (the tier the fusion creates: small
 * fusions a little, big ones a lot); a popped Maxixe pushes `pop`, a banquet `feast`. It never rises
 * above where it started nor goes lower than `low` px below the rim. A piece resting above its underside
 * for R.overTime seconds: the panela whistles (game over). Moved per drop and per fusion inside the Pot
 * (never by the wall clock), so replays, the clip and the bots see exactly the same lid. It glides
 * there `move` px per fixed step (down, up).
 */
export interface LidRules {
  start: number;
  down: [number, number, number, number];
  push: number[];
  pop: number;
  feast: number;
  low: number;
  move: [number, number];
  /** px between a piece's art and the underside that still counts as pressing it */
  touch: number;
}

export const LID: Record<'daily' | 'free', LidRules> = {
  /** seated in the rim opening (54 px: the art's underside), 46 px above the old line (100); calm at
   *  first (3 px a drop), faster through the heat stages, 7 px in the last 10 pieces */
  daily: { start: 54, down: [3, 5, 6, 7], push: [0, 2, 4, 7, 12, 20, 32, 48, 66], pop: 14, feast: 80, low: 330, move: [1.5, 5], touch: 10 },
  /** endless: calm at first, faster at the heat stages (63/117/180 pieces); fusions push harder, so
   *  skill keeps the lid up for longer */
  free: { start: 54, down: [3, 6, 8, 10], push: [0, 3, 6, 10, 17, 28, 45, 67, 92], pop: 14, feast: 110, low: 330, move: [1.5, 5], touch: 10 },
};

/**
 * The lid's shape (design px), from its art (public/panela/lid.png) seated in the pot's inner rim (in
 * pot.png px: ellipse centered at (407, 101), half-axes 296 × 73.4, drawn at R.potScale): center x and
 * half-axes of the ellipse of its underside. Seen from the front its underside is lowest at the center
 * (Pot.lidY) and rises toward the sides: that curve is the pieces' ceiling.
 */
export const LID_SHAPE = { cx: (W - 816 * R.potScale) / 2 + 407 * R.potScale, a: 296 * R.potScale, b: 73.4 * R.potScale };

/** kid mode: the same lid, gentler (it goes down slower and the fusions push it more) */
export const LID_KIDS = { down: 0.6, push: 1.5 };

/**
 * Baba do quiabo (an experiment: Panela livre only, off by default, never in the Panela do Dia). Equal
 * pieces that touch are tied by a stretchy slime strand instead of fusing; a connected group of `group`
 * or more equal pieces cooks for `wait` seconds (more equal pieces may join it) and then fuses all at
 * once into the next piece (`combo` or more: two steps up, "BABA COMBO!"). A strand pulls its two pieces together (`pull` of the gap per position pass, never adding
 * speed) and snaps when they are pulled farther apart than `snap` times their touching distance.
 * Points: the new piece's value × pieces in the group / 2 (a pair would be ×1). The lid is pushed by
 * push[tier] × `lidK` × pieces / 2. `seq`: spawn weights for it (three of a kind are needed, so more
 * small pieces), replacing the free mode's.
 */
export const BABA = {
  group: 3,
  combo: 5,
  pull: 0.012,
  snap: 1.55,
  lidK: 2,
  /** seconds a group of 3+ cooks before it fuses (more equal pieces can join it: the way to a combo) */
  wait: 0.8,
  seq: {
    weights: [40, 30, 18, 8, 4],
    late: [{ at: 60, weights: [34, 30, 20, 10, 6] }, { at: 120, weights: [30, 28, 22, 12, 8] }],
  } satisfies Partial<SeqRules>,
};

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
    lid: LID.daily,
  },
  /** free play: endless, the Maxixes come more often as it goes */
  free: {
    length: null,
    weights: [32, 28, 20, 12, 8],
    late: [{ at: 60, weights: [26, 26, 22, 15, 11] }, { at: 120, weights: [20, 24, 24, 18, 14] }],
    start: [0, 1, 0, 2, 1, 0],
    inv: { from: 15, block: 12, ramp: [{ at: 63, block: 9 }, { at: 117, block: 7 }, { at: 180, block: 5 }] },
    gold: { from: 6, block: 30, maxTier: 2 },
    lid: LID.free,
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

/**
 * The per-piece timer ("ampulheta"): seconds a held piece waits before it drops by itself, where it is
 * aimed. Four values: at the first piece and where heat stages 1, 2 and 3 begin (Pot.marks: daily
 * 35/55/70, free 63/117/180, duo 20/40/60), linear in between, flat after the last. Counted in fixed
 * steps and only while the piece can be dropped (not in the cooldown, never while paused). Calm at
 * the start (nobody waits 10 s), short in the final stretch. The bots drop within 2.3 s, so the
 * robot's results (daily.json) do not change. No timer during the first-run tutorial.
 */
export const CLOCK: Record<ModeId | 'kids', [number, number, number, number]> = {
  /** the last 10 pieces of the Panela do Dia: 3 s each */
  daily: [10, 7, 5, 3],
  /** endless: floor 3.5 s from piece 180 on */
  free: [10, 7, 5, 3.5],
  /** per turn */
  duo: [8, 6.5, 5, 4],
  /** kid mode, in any mode: gentle, never under 6 s */
  kids: [12, 10, 8, 6],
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
