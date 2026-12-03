/**
 * Panela do Quiabo balance runs in the terminal: bots play many panelas with the real rules.
 *
 *   node tools/panela_sim.ts                    # daily, casual + good + robot, 30 seeds each
 *   node tools/panela_sim.ts free --bot casual  # endless mode, one bot
 *   node tools/panela_sim.ts duo --n 40         # two players (two casual bots taking turns)
 *   node tools/panela_sim.ts daily --seeds 1-60 --bot robot
 *   node tools/panela_sim.ts daily --clock      # with the hourglass on (CLOCK in rules.ts): how many pieces it drops
 *   node tools/panela_sim.ts daily --kids       # with the kid mode's gentler lid
 *   node tools/panela_sim.ts free --baba        # the baba do quiabo experiment (groups of 3+ fuse)
 *   node tools/panela_sim.ts daily --lid '{"down":[3,3,4,4]}'   # override fields of the mode's pressure lid
 */
import { Bot, type BotKind } from '../src/panela/sim/bot.ts';
import { Pot } from '../src/panela/sim/pot.ts';
import { BABA, BOX, CLOCK, MODES, NAMES, R, type ModeId } from '../src/panela/sim/rules.ts';
import { Seq, hash32 } from '../src/panela/sim/seq.ts';

declare const process: { argv: string[] };
const args = process.argv.slice(2);
const opt = (name: string, def: string) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? args[i + 1] : def;
};
const mode = (args.find((a) => a === 'daily' || a === 'free' || a === 'duo') ?? 'daily') as ModeId;
const n = Number(opt('n', '30'));
const range = opt('seeds', `1-${n}`).split('-').map(Number);
const bots = (opt('bot', mode === 'duo' ? 'casual' : 'casual,good,robot').split(',')) as (BotKind | 'center')[];
const DT = 1 / 60;
// --rules '{"length":80,...}' overrides fields of the mode (for quick tuning)
const over = opt('rules', '');
if (over) Object.assign(MODES[mode], JSON.parse(over));
// --R '{"popSlack":2}' overrides physics/score constants
const rOver = opt('R', '');
if (rOver) Object.assign(R, JSON.parse(rOver));
// --line 90: the danger line this many pixels below the rim
if (args.includes('--line')) BOX.danger = BOX.top + Number(opt('line', '44'));
// --lid '{"start":80}' overrides fields of the mode's pressure lid; --nolid: the fixed line
const lidOver = opt('lid', '');
if (lidOver && MODES[mode].lid) MODES[mode].lid = { ...MODES[mode].lid!, ...JSON.parse(lidOver) };
if (args.includes('--nolid')) delete MODES[mode].lid;
// --babaR '{"pull":0.05}' overrides the baba's numbers
const babaOver = opt('babaR', '');
if (babaOver) Object.assign(BABA, JSON.parse(babaOver));
const kids = args.includes('--kids');
const baba = args.includes('--baba');

interface Res { score: number; tier: number; over: boolean; at: number; time: number; merges: number; gold: number; chain: number; pops: number; loser: number; s: number[]; timeouts: number; lidMax: number; lidAvg: number; lidEnd: number; groups: number; combos: number; snaps: number }
const clock = args.includes('--clock');

/** 'center': no thinking at all, every piece in the middle (±25 px) every 1.2 s */
function mindless(pot: Pot, t: number, state: { next: number; r: number }): void {
  if (t < state.next || !pot.canDrop()) return;
  state.r = (state.r * 16807) % 2147483647;
  pot.aim((pot.box.x0 + pot.box.x1) / 2 + ((state.r / 2147483647) * 2 - 1) * 25);
  pot.drop();
  state.next = t + 1.2;
}

function play(seed: number, kind: BotKind | 'center'): Res {
  const pot = new Pot(new Seq(hash32(seed), MODES[mode]), mode === 'duo');
  if (baba) pot.setBaba(true);
  if (kids) pot.setLid(Pot.kidsLid(pot.lid));
  if (clock) pot.setClock(CLOCK[kids ? 'kids' : mode]);
  const k = kind === 'center' ? 'casual' : kind;
  const players = mode === 'duo' ? [new Bot(k, seed), new Bot(k, seed + 1000)] : [new Bot(k, seed)];
  const st = { next: 0.5, r: seed * 977 + 1 };
  let t = 0;
  // the lid: deepest it went and its average depth at each drop (px below where it started)
  let lidMax = 0, lidSum = 0, lidN = 0, groups = 0, combos = 0, snaps = 0;
  while (!pot.done && t < 1800) {
    if (kind === 'center') mindless(pot, t, st);
    else players[pot.turn % players.length].update(pot);
    pot.step(DT);
    for (const e of pot.events) {
      if (e.t === 'drop') { lidSum += pot.lidY - pot.lidTop; lidN++; }
      if (e.t === 'merge' && e.n) { groups++; if (e.n >= BABA.combo) combos++; }
      if (e.t === 'snap') snaps++;
    }
    lidMax = Math.max(lidMax, pot.lidY - pot.lidTop);
    pot.events.length = 0;
    t += DT;
  }
  return { score: pot.score, tier: pot.maxTier, over: pot.overflow, at: pot.index, time: t, merges: pot.merges, gold: pot.goldMerges, chain: pot.maxChain, pops: pot.pops, loser: pot.loser, s: pot.scores, timeouts: pot.timeouts,
    lidMax, lidAvg: lidN ? lidSum / lidN : 0, lidEnd: pot.lidY - pot.lidTop, groups, combos, snaps };
}

const pct = (xs: number[], q: number) => {
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.min(s.length - 1, Math.floor(q * s.length))];
};

for (const kind of bots) {
  const t0 = Date.now();
  const rs: Res[] = [];
  for (let s = range[0]; s <= range[1]; s++) rs.push(play(s, kind));
  const scores = rs.map((r) => r.score);
  const tiers = Array(NAMES.length).fill(0);
  for (const r of rs) tiers[Math.max(0, r.tier)]++;
  const overs = rs.filter((r) => r.over);
  console.log(`\n${mode} · ${kind} · ${rs.length} panelas · ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  console.log(`  transbordou: ${overs.length}/${rs.length}${overs.length ? ` (na peça ${pct(overs.map((r) => r.at), 0.1)}–${pct(overs.map((r) => r.at), 0.5)}–${pct(overs.map((r) => r.at), 0.9)}, p10–mediana–p90)` : ''}`);
  console.log(`  pontos p10/mediana/p90: ${pct(scores, 0.1)} / ${pct(scores, 0.5)} / ${pct(scores, 0.9)}   tempo mediano ${pct(rs.map((r) => r.time), 0.5).toFixed(0)} s`);
  console.log(`  maior peça: ${tiers.map((c, i) => (c ? `${NAMES[i]} ${c}` : '')).filter(Boolean).join(' · ')}`);
  console.log(`  fusões med ${pct(rs.map((r) => r.merges), 0.5)} · maior combo med ${pct(rs.map((r) => r.chain), 0.5)} · Maxixes estourados med ${pct(rs.map((r) => r.pops), 0.5)} · fusões douradas med ${pct(rs.map((r) => r.gold), 0.5)}`);
  if (clock) console.log(`  ampulheta: ${rs.reduce((s, r) => s + r.timeouts, 0)} peças caíram sozinhas em ${rs.length} panelas`);
  if (MODES[mode].lid) console.log(`  tampa (px abaixo do começo): média por peça med ${pct(rs.map((r) => r.lidAvg), 0.5).toFixed(0)} · mais baixa med ${pct(rs.map((r) => r.lidMax), 0.5).toFixed(0)} (p90 ${pct(rs.map((r) => r.lidMax), 0.9).toFixed(0)}) · no fim med ${pct(rs.map((r) => r.lidEnd), 0.5).toFixed(0)}`);
  if (baba) console.log(`  baba: grupos de 3+ med ${pct(rs.map((r) => r.groups), 0.5)} · BABA COMBO (5+) total ${rs.reduce((s, r) => s + r.combos, 0)} · fios rompidos med ${pct(rs.map((r) => r.snaps), 0.5)}`);
  if (mode === 'duo') {
    const byOver = rs.filter((r) => r.over).length;
    console.log(`  partidas decididas por transbordar: ${byOver}/${rs.length}; peças até o fim (mediana) ${pct(rs.map((r) => r.at), 0.5)}`);
  }
}
