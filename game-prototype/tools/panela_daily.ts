/**
 * The tester robot (look-ahead, strong) plays each Panela do Dia before it goes live: a sequence it
 * can't finish is replaced by the next candidate seed of that day (up to 6 tries). Then the rival
 * "Robô" printed on the result card (the 'good' bot: a solid player, beatable) plays the chosen
 * sequence. Output: public/panela/daily.json with the seed and the rival's result for every day. Days
 * outside the range keep what the file already had (a day already live must keep its sequence).
 *
 *   node tools/panela_daily.ts 1 60     # days #1..#60
 *   node tools/panela_daily.ts 4 60     # from #4 on, #1..#3 untouched
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { Bot } from '../src/panela/sim/bot.ts';
import { dailySeed, type DailyTable } from '../src/panela/sim/daily.ts';
import { Pot } from '../src/panela/sim/pot.ts';
import { MODES } from '../src/panela/sim/rules.ts';
import { Seq } from '../src/panela/sim/seq.ts';

declare const process: { argv: string[] };
const [a, b] = process.argv.slice(2).map(Number);
const from = a || 1;
const to = b || from + 59;
const DT = 1 / 60;

function play(seed: number, kind: 'robot' | 'good') {
  const pot = new Pot(new Seq(seed, MODES.daily));
  const bot = new Bot(kind, seed % 100000);
  let t = 0;
  while (!pot.done && t < 900) { bot.update(pot); pot.step(DT); pot.events.length = 0; t += DT; }
  return { score: pot.score, tier: pot.maxTier, complete: pot.complete };
}

const out = new URL('../public/panela/daily.json', import.meta.url);
const days: DailyTable = existsSync(out) ? (JSON.parse(readFileSync(out, 'utf8')) as { days: DailyTable }).days ?? {} : {};
let retries = 0;
for (let n = from; n <= to; n++) {
  let pick: { seed: number; r: ReturnType<typeof play> } | null = null;
  for (let k = 0; k < 6; k++) {
    const seed = dailySeed(n, k);
    const r = play(seed, 'robot');
    if (!pick || (r.complete && !pick.r.complete) || (r.complete === pick.r.complete && r.score > pick.r.score)) pick = { seed, r };
    if (r.complete) break;
    retries++;
  }
  const rival = play(pick!.seed, 'good');
  days[String(n)] = { seed: pick!.seed, robot: rival };
  console.log(`#${n}: seed ${pick!.seed} · testador ${pick!.r.score}${pick!.r.complete ? '' : ' (não completou)'} · rival ${rival.score} pts, maior peça ${rival.tier}${rival.complete ? '' : ', transbordou'}`);
}
mkdirSync(new URL('../public/panela/', import.meta.url), { recursive: true });
writeFileSync(out, JSON.stringify({ epoch: '2026-12-01', generated: new Date().toISOString(), days }, null, 0));
console.log(`ok: ${to - from + 1} dias, ${retries} sequências trocadas`);
