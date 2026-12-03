import { Rng } from '../../game/sim/rng.ts';
import { Bot, type BotKind } from '../sim/bot.ts';
import { BOX } from '../sim/rules.ts';
import type { CardId } from './cards.ts';
import { PARTY, type Match, type Play } from './match.ts';

/**
 * Robots for the Panela da Galera: the terminal balance runs (tools/panela_party.ts) and the autoplay
 * (?bot=1&mode=galera). Each turn a fresh solo Bot aims and drops (sim/bot.ts); around it, a simple
 * card sense: answer attacks on the hand-off (stack a +2, Não! against a skip or 3+ Maxixes), and on
 * the turn play one card most of the time (+4 on whoever leads, the spoon when the pile is high).
 * Seeded: the same match seed gives the same choices.
 */
export class PartyBots {
  readonly kind: BotKind;
  private rng: Rng;
  private bot: Bot | null = null;
  private thought = false;

  constructor(kind: BotKind, seed: number) {
    this.kind = kind;
    this.rng = new Rng((seed ^ 0xb07b07) >>> 0);
  }

  /** one decision on the hand-off card: a play (Não!, stacking), 'pass' (skipped) or 'start' */
  react(m: Match): Play | 'pass' | 'start' {
    if (m.skipped()) {
      if (m.canNo() && this.rng.next() < 0.75) return m.useNo()!;
      m.acceptSkip();
      return 'pass';
    }
    if (m.canStack() && this.rng.next() < 0.9) return m.stack()!;
    if (m.canNo() && m.incomingMaxixes() >= 3) return m.useNo()!;
    m.startTurn();
    this.bot = new Bot(this.kind, 1 + this.rng.int(1e6));
    this.thought = false;
    return 'start';
  }

  /** every fixed step of a robot's turn: first maybe a card, then aim and drop */
  step(m: Match): Play | null {
    if (m.phase !== 'aim') return null;
    if (!this.thought) {
      this.thought = true;
      const p = this.card(m);
      if (p) return p;
    }
    this.bot?.update(m.pot);
    return null;
  }

  private card(m: Match): Play | null {
    const me = m.me;
    const opts = me.hand.map((c, k) => ({ c, k })).filter((o) => m.canPlay(o.c));
    if (!opts.length || this.rng.next() < 0.2) return null;
    const high = m.pot.pileTop() < BOX.danger + 190;
    const others = m.targets();
    const richest = others.reduce((a, b) => (m.players[b].hand.length > m.players[a].hand.length ? b : a), others[0]);
    const want = (c: CardId): number => {
      switch (c) {
        case 'colher': return high ? 10 : 1;
        case 'mais4': return 8;
        case 'mais2': return 7;
        case 'coringa': return 6;
        case 'pula': return 5;
        case 'troca': return m.players[richest].hand.length > me.hand.length ? 6 : 0;
        case 'inverte': return 3;
        default: return 0;
      }
    };
    let best = opts[0];
    for (const o of opts) if (want(o.c) > want(best.c)) best = o;
    if (want(best.c) <= 0) return null;
    // +4 on whoever leads (among the others); Troca with whoever has the most cards
    const lead = m.rank().find((i) => i !== m.cur) ?? others[0];
    const target = best.c === 'mais4' ? lead : best.c === 'troca' ? richest : -1;
    return m.play(best.k, target, best.c === 'coringa' ? coringaTier(m) : -1);
  }
}

/** Coringa: the small piece that fuses right away at the top of the pile (the robot's pick) */
export function coringaTier(m: Match): number {
  let best = PARTY.coringa[0];
  let top = Infinity;
  for (const q of m.pot.pieces) {
    if (!PARTY.coringa.includes(q.tier)) continue;
    if (q.y - q.r < top) { top = q.y - q.r; best = q.tier; }
  }
  return best;
}
