/**
 * Panela da Galera: the eight action cards (UNO-like, with the Maxixe as the punishment), how they are
 * earned and how they are dealt. Pure data and two small functions (no drawing), shared by the game,
 * the autoplay and the terminal balance runs (tools/panela_party.ts).
 *
 * Earning: at the end of your turn, if you made at least one fusion on it, one roll; the bigger the
 * best fusion (and the more fusions), the better the odds (EARN). Hands are open, at most HAND cards.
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
  pula: { name: 'Pula!', text: 'Próximo perde a vez', sym: '⊘', color: '#ff7a2e', kind: 'attack', target: false },
  inverte: { name: 'Inverte', text: 'Muda o sentido', sym: '⇄', color: '#ffc21f', kind: 'neutral', target: false },
  mais2: { name: '+2 Maxixes', text: 'Pro próximo', sym: '+2', color: '#ff4d5e', kind: 'attack', target: false },
  mais4: { name: '+4 Maxixes', text: 'Pra quem você quiser', sym: '+4', color: '#2a1440', kind: 'attack', target: true },
  coringa: { name: 'Coringa', text: 'Escolha a peça', sym: '?', color: '#8f5cff', kind: 'neutral', target: false },
  nao: { name: 'Não!', text: 'Cancela um ataque', sym: 'NÃO!', color: '#2f9bff', kind: 'defense', target: false },
  troca: { name: 'Troca', text: 'Troque as cartas', sym: '⇆', color: '#32c46b', kind: 'neutral', target: true },
  colher: { name: 'Colher de pau', text: 'Mexe a panela', sym: '🥄', color: '#b5713a', kind: 'defense', target: false },
};

/** cards whose symbol already is their name (+2, +4, NÃO!): the card shows no label under it */
export const SELF_NAMED: ReadonlySet<CardId> = new Set(['mais2', 'mais4', 'nao']);

export const CARD_IDS = Object.keys(CARDS) as CardId[];

/** cards in a hand, at most */
export const HAND = 3;

/** chance of a card at the end of a turn, by the biggest tier a fusion made on it (index = tier) */
export const EARN = [0, 0.55, 0.65, 0.75, 0.85, 0.9, 1, 1, 1];
/** each extra fusion on the same turn adds this much */
export const EARN_EXTRA = 0.1;

export function earnChance(best: number, merges: number): number {
  if (merges <= 0 || best < 1) return 0;
  return Math.min(0.95, EARN[Math.min(EARN.length - 1, best)] + EARN_EXTRA * (merges - 1));
}

/** weights of each card for a player at standing r (0: in the lead .. 1: last), n players */
export function dealWeights(r: number, n: number): [CardId, number][] {
  const lead = 1 - r;
  return [
    ['pula', 12],
    ['inverte', n >= 3 ? 9 : 5],
    ['mais2', 12 + 8 * r],
    ['mais4', 1 + 11 * r],
    ['coringa', 10],
    ['nao', 6 + 12 * lead],
    ['troca', 7],
    ['colher', 8 + 6 * lead],
  ];
}
