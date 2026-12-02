/**
 * Headless balance runs: the bot plays the whole map (3 fases + Jiló Rei) and the Panela with the
 * real game rules, no browser needed.
 *
 *   node tools/sim.ts            # seeds 1..5
 *   node tools/sim.ts 7 8 9      # chosen seeds
 *   node tools/sim.ts 3 --trace  # print a line every 5 s of game time
 *   node tools/sim.ts --casual   # an average player instead of a good one
 */
import { Bot } from '../src/game/sim/bot.ts';
import { Panela } from '../src/game/sim/panela.ts';
import { World } from '../src/game/sim/world.ts';

declare const process: { argv: string[] };
const args = process.argv.slice(2);
const trace = args.includes('--trace');
const casual = args.includes('--casual');
const seeds = args.filter((a: string) => /^\d+$/.test(a)).map(Number);
if (!seeds.length) seeds.push(1, 2, 3, 4, 5);

const DT = 1 / 60;

function run(seed: number) {
  const w = new World(seed);
  const bot = new Bot({ casual, seed });
  const fases: string[] = [];
  let lastTrace = 0;
  let levels = 0;
  while (w.time < 1500) {
    bot.update(w);
    w.step(DT);
    for (const e of w.events) if (e.t === 'levelUp') levels++;
    w.events.length = 0;
    if (trace && w.time - lastTrace >= 5) {
      lastTrace = w.time;
      const s = w.summary();
      console.log(`  t=${s.time.toFixed(0).padStart(4)} f${s.fase} prog=${Math.round(w.progress)} galera=${s.galera} enem=${s.enemies} hp=${s.hp} lvl=${s.level}${s.boss !== null ? ` boss=${s.boss}` : ''}`);
    }
    if (w.mode === 'faseDone') {
      const s = w.summary();
      fases.push(`f${s.fase} ${s.faseTime.toFixed(0)}s ${w.stats.faseStart}->${s.galera}`);
      w.nextFase();
    } else if (w.mode === 'won' || w.mode === 'dead') break;
  }
  const s = w.summary();
  const result = w.mode === 'won' ? `VENCEU chefe em ${w.stats.bossTime.toFixed(0)}s` : w.mode === 'dead' ? `MORREU na fase ${s.fase} (${s.name})` : 'tempo esgotado';
  let panela = '';
  if (w.mode === 'won') {
    const p = new Panela(seed, w.minis.length, 3);
    const b = new Bot();
    let t = 0;
    while (!p.done && t < 300) { b.panela(p); p.step(DT); t += DT; p.events.length = 0; }
    panela = `panela: ${p.total} peças, maior=${p.maxTier}, pontos=${p.score}, ${t.toFixed(0)}s${p.overflow ? ' (transbordou)' : ''}, bônus +${p.bonus}`;
  }
  console.log(`seed ${seed}: ${result} | total ${s.time.toFixed(0)}s | ${fases.join(' | ')} | final=${s.galera} pico=${s.peak} nível=${s.level} kills=${s.kills} perdidos=${s.lost} hpMin=${s.minHp} cartas=${JSON.stringify(s.picked)}`);
  if (panela) console.log(`         ${panela}`);
  return w.mode === 'won';
}

let wins = 0;
for (const s of seeds) if (run(s)) wins++;
console.log(`${casual ? 'bot casual' : 'bot bom'}: venceu ${wins} de ${seeds.length}`);
