/**
 * Panela da Galera: the eight action cards (UNO-like, with the Maxixe as the punishment), how they are
 * earned and how they are dealt. Pure data and small functions (no drawing), shared by the game,
 * the autoplay and the terminal balance runs (tools/panela_party.ts).
 *
 * The pot is the game and the cards are a seasoning (Dec 3 2026: with a card almost every turn the
 * match kept stopping). Earning: the tempero meter. Every fusion on your turns fills one notch
 * (METER notches); a combo (COMBO fusions from one drop: 3+ pieces in a row) fills it at once. A full
 * meter at the end of your turn gives one card, and how strong it is comes from the best fusion since
 * your last card (level: the biggest piece made, the biggest combo). One card in hand at most: while
 * you hold it the meter waits full, so play it to earn the next.
 * Dealing, like Mario Kart items: by standing (0 = in the lead .. 1 = last), the ones behind draw
 * stronger attacks (+2, +4), the leader draws more defenses (Não!, Colher de pau).
 */

export type CardId = 'pula' | 'inverte' | 'mais2' | 'mais4' | 'coringa' | 'nao' | 'troca' | 'colher';

export interface CardDef {
  name: string;
  /** a 2–4 word hint (the rules and the "card earned" moment); the card's symbol says the rest */
  text: string;
  /** big symbol on the card */
  sym: string;
  /** card color (CSS) */
  color: string;
  kind: 'attack' | 'defense' | 'neutral';
  /** asks the player for a target */
  target: boolean;
}

export const CARDS: Record<CardId, CardDef> = {
  pula: { name: 'Pula!', text: 'Pula a próxima vez', sym: '⊘', color: '#ff7a2e', kind: 'attack', target: false },
  inverte: { name: 'Inverte', text: 'Muda o sentido', sym: '⇄', color: '#ffc21f', kind: 'neutral', target: false },
  mais2: { name: '+2 Maxixes', text: 'Na próxima vez', sym: '+2', color: '#ff4d5e', kind: 'attack', target: false },
  mais4: { name: '+4 Maxixes', text: 'Pra quem você quiser', sym: '+4', color: '#2a1440', kind: 'attack', target: true },
  coringa: { name: 'Coringa', text: 'Escolha a peça', sym: '?', color: '#8f5cff', kind: 'neutral', target: false },
  nao: { name: 'Não!', text: 'Cancela um ataque', sym: 'NÃO!', color: '#2f9bff', kind: 'defense', target: false },
  troca: { name: 'Rouba!', text: 'Pegue a carta de alguém', sym: '⇆', color: '#32c46b', kind: 'neutral', target: true },
  colher: { name: 'Colher de pau', text: 'Mexe a panela', sym: '🥄', color: '#b5713a', kind: 'defense', target: false },
};

/** cards whose symbol already is their name (+2, +4, NÃO!): the card shows no label under it */
export const SELF_NAMED: ReadonlySet<CardId> = new Set(['mais2', 'mais4', 'nao']);

export const CARD_IDS = Object.keys(CARDS) as CardId[];

/** cards in a hand, at most (holding one, you earn no other) */
export const HAND = 1;

/** notches of the tempero meter: one per fusion on your turns */
export const METER = 4;
/** fusions from one drop that make a combo (it fills the meter at once) */
export const COMBO = 2;

/** what the meter saw since the last card */
export interface Meter {
  /** notches filled (0..METER) */
  n: number;
  /** biggest tier a fusion made */
  best: number;
  /** biggest combo (fusions from one drop) */
  chain: number;
  /** a combo is what filled it */
  combo: boolean;
}

export type Level = 0 | 1 | 2;

/** how strong the card is, by the best fusion since the last card: a combo of 4+ or a Quiabo
 *  Mocassim and up → 2; a combo of 3 or a Vagem and up → 1; else → 0. Measured on 669 cards of robot
 *  matches (tools/panela_party.ts): about 30% / 40% / 30% */
export function level(m: Meter): Level {
  if (m.chain >= 4 || m.best >= 7) return 2;
  if (m.chain >= 3 || m.best >= 5) return 1;
  return 0;
}

/** the cards each level deals, × the standing weights (a card missing from a level never comes) */
export const POOLS: Record<Level, Partial<Record<CardId, number>>> = {
  0: { pula: 1, inverte: 1, nao: 1, colher: 1, coringa: 0.6 },
  1: { pula: 0.7, inverte: 0.5, mais2: 1, coringa: 1, nao: 0.8, colher: 0.8, troca: 0.6 },
  2: { mais4: 1.6, mais2: 0.8, troca: 1, coringa: 0.8, nao: 0.5 },
};

/** weights of each card for a player at standing r (0: in the lead .. 1: last), n players, and the
 *  level of the card earned */
export function dealWeights(r: number, n: number, lv: Level): [CardId, number][] {
  const lead = 1 - r;
  const pool = POOLS[lv];
  const base: [CardId, number][] = [
    ['pula', 12],
    ['inverte', n >= 3 ? 9 : 5],
    ['mais2', 12 + 8 * r],
    ['mais4', 1 + 11 * r],
    ['coringa', 10],
    ['nao', 6 + 12 * lead],
    ['troca', 7],
    ['colher', 8 + 6 * lead],
  ];
  return base.map(([c, w]): [CardId, number] => [c, w * (pool[c] ?? 0)]).filter(([, w]) => w > 0);
}
