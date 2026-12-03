/**
 * Panela da Galera balance runs in the terminal: robots take turns on one shared pot with the real
 * rules (party/match.ts), cards and all, and the match length, the burns and the cards are measured.
 *
 *   node tools/panela_party.ts                   # 2, 4 and 6 players, 30 matches each
 *   node tools/panela_party.ts --players 4 --n 60
 *   node tools/panela_party.ts --nocards         # without the cards
 *   node tools/panela_party.ts --check           # the same seed twice must give the same match
 *
 * Real minutes are estimated: the simulated play (robots aim in 0.7–2.3 s, the pile settles, burns)
 * plus what people add: HANDOFF s to pass the phone and press "Tô pronto" on every turn, AIM s more
 * than a robot to aim each piece, and the card effects (CARD_FX s each).
 */
import { CLOCK } from '../src/panela/sim/rules.ts';
import { hash32 } from '../src/panela/sim/seq.ts';
import { PartyBots } from '../src/panela/party/bots.ts';
import { Match, PARTY, type PartySetup } from '../src/panela/party/match.ts';

declare const process: { argv: string[] };
const args = process.argv.slice(2);
const opt = (name: string, def: string) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? args[i + 1] : def;
};
const N = Number(opt('n', '30'));
const counts = opt('players', '2,4,6').split(',').map(Number);
const cards = !args.includes('--nocards');
const HANDOFF = 4;
const AIM = 1;
const CARD_FX = 1.8;
// --vent '[0,0,150,140,130,120,110]' overrides the vent depth by players
if (args.includes('--vent')) PARTY.vent = JSON.parse(opt('vent', '[]'));

interface Res {
  min: number; sim: number; turns: number; drops: number; burns: number[]; winner: number; plays: number; earned: number;
  stack: number; sent: number; timeouts: number; cancels: number; maxixes: number; best: number;
  /** cards earned by level (0, 1, 2) and how many came from a combo */
  levels: number[]; combos: number;
}

function play(n: number, s: number): Res {
  const setup: PartySetup = { names: Array.from({ length: n }, (_, i) => `R${i + 1}`), colors: [...Array(n).keys()], cards, stack: true, seed: hash32(s * 7 + n) };
  const m = new Match(setup, CLOCK.duo);
  const bots = new PartyBots('casual', setup.seed);
  let plays = 0;
  let earned = 0;
  const levels = [0, 0, 0];
  let combos = 0;
  let maxixes = 0;
  let handoffs = 0;
  for (let k = 0; m.phase !== 'over' && k < 60 * 60 * 60; k++) {
    if (m.phase === 'ready') {
      handoffs++;
      for (let j = 0; j < 30 && m.phase === 'ready'; j++) {
        const r = bots.react(m);
        if (typeof r === 'object') plays++;
      }
      continue;
    }
    if (bots.step(m)) plays++;
    m.step();
    for (const e of m.notes) {
      if (e.t === 'earn') { earned++; levels[e.level]++; if (e.combo) combos++; }
      if (e.t === 'maxixes') maxixes += e.n;
    }
    m.notes.length = 0;
    m.pot.events.length = 0;
  }
  const sim = m.steps / 60;
  const drops = m.pot.index;
  const min = (sim + handoffs * HANDOFF + drops * AIM + plays * CARD_FX) / 60;
  return {
    min, sim, turns: m.turns, drops, burns: m.players.map((p) => p.burns), winner: m.rank()[0], plays, earned,
    stack: m.maxStack.n, sent: m.players.reduce((a, p) => a + p.stats.sent, 0), timeouts: m.pot.timeouts,
    cancels: m.players.reduce((a, p) => a + p.stats.cancels, 0), maxixes, best: Math.max(...m.players.map((p) => p.stats.best)),
    levels, combos,
  };
}

const pct = (xs: number[], q: number) => {
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.min(s.length - 1, Math.floor(q * s.length))];
};
const avg = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;
const f1 = (x: number) => x.toFixed(1);

if (args.includes('--check')) {
  let bad = 0;
  for (const n of [2, 4, 6]) {
    for (let s = 1; s <= 4; s++) {
      const a = play(n, s);
      const b = play(n, s);
      const same = JSON.stringify(a) === JSON.stringify(b);
      if (!same) bad++;
      console.log(`${n} jogadores #${s}: ${same ? 'igual' : 'DIFERENTE'} (${a.turns} vezes, queimadas ${a.burns.join('/')})`);
    }
  }
  console.log(bad ? `${bad} partidas diferentes!` : 'todas as partidas iguais');
} else {
  for (const n of counts) {
    const t0 = Date.now();
    const rs: Res[] = [];
    for (let s = 1; s <= N; s++) rs.push(play(n, s));
    const spread = rs.map((r) => Math.max(...r.burns) - Math.min(...r.burns));
    const total = rs.map((r) => r.burns.reduce((a, b) => a + b, 0));
    const wins = Array(n).fill(0);
    for (const r of rs) wins[r.winner]++;
    const wb = rs.map((r) => r.burns[r.winner]);
    console.log(`\n${n} jogadores · ${rs.length} partidas · ${cards ? 'com cartas' : 'sem cartas'} · ${((Date.now() - t0) / 1000).toFixed(1)} s`);
    console.log(`  minutos estimados p10/mediana/p90: ${f1(pct(rs.map((r) => r.min), 0.1))} / ${f1(pct(rs.map((r) => r.min), 0.5))} / ${f1(pct(rs.map((r) => r.min), 0.9))}   (média ${f1(avg(rs.map((r) => r.min)))}; só a simulação: ${f1(avg(rs.map((r) => r.sim)) / 60)} min)`);
    console.log(`  vezes por partida (média) ${f1(avg(rs.map((r) => r.turns)))} · peças ${f1(avg(rs.map((r) => r.drops)))} · por pessoa ${f1(avg(rs.map((r) => r.turns)) / n)} vezes`);
    console.log(`  queimadas na partida (média) ${f1(avg(total))} · do vencedor: ${[0, 1, 2].map((b) => `${b}: ${wb.filter((x) => x === b).length}`).join(', ')}`);
    console.log(`  diferença entre mais e menos queimadas: ${[1, 2, 3].map((d) => `${d}: ${spread.filter((x) => x === d).length}`).join(', ')}`);
    console.log(`  vitórias por lugar na roda: ${wins.join(' / ')}`);
    if (cards) {
      console.log(`  cartas ganhas ${f1(avg(rs.map((r) => r.earned)))} · jogadas ${f1(avg(rs.map((r) => r.plays)))} por partida (uma a cada ${f1(avg(rs.map((r) => r.turns / Math.max(1, r.plays))))} vezes)`);
      const lv = [0, 1, 2].map((k) => rs.reduce((a, r) => a + r.levels[k], 0));
      const all = Math.max(1, lv[0] + lv[1] + lv[2]);
      console.log(`  nível das cartas ganhas 0/1/2: ${lv.map((x) => `${Math.round((100 * x) / all)}%`).join(' / ')} · com combo ${Math.round((100 * rs.reduce((a, r) => a + r.combos, 0)) / all)}%`);
      console.log(`  Maxixes mandados ${f1(avg(rs.map((r) => r.sent)))} · cancelados por fusão ${f1(avg(rs.map((r) => r.cancels)))} · soltos ${f1(avg(rs.map((r) => r.maxixes)))} · maior +2 empilhado: mediana ${pct(rs.map((r) => r.stack), 0.5)}, máx ${Math.max(...rs.map((r) => r.stack))}`);
    }
    console.log(`  ampulheta soltou ${rs.reduce((a, r) => a + r.timeouts, 0)} peças · maior fusão (mediana) tier ${pct(rs.map((r) => r.best), 0.5)}`);
  }
}
