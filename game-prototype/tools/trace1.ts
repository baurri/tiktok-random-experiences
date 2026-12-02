// debug: second-by-second log of the first fase for one seed
import { Bot } from '../src/game/sim/bot.ts';
import { World } from '../src/game/sim/world.ts';
declare const process: { argv: string[] };
const w = new World(Number(process.argv[2] ?? 7));
const bot = new Bot();
let last = -1;
const log: string[] = [];
while (w.time < 40 && w.mode !== 'dead') {
  bot.update(w);
  w.step(1 / 60);
  for (const e of w.events) if (['miniDie', 'heroHit', 'portal', 'cage', 'skill', 'levelUp'].includes(e.t)) log.push(e.t + (e.s ? ':' + e.s : '') + (e.v !== undefined ? ':' + Math.round(e.v) : ''));
  w.events.length = 0;
  if (Math.floor(w.time) !== last) {
    last = Math.floor(w.time);
    const near = w.enemies.filter((e) => Math.hypot(e.x - w.hero.x, e.y - w.hero.y) < 300).length;
    console.log(`t=${last} prog=${Math.round(w.progress)} galera=${w.minis.length} hp=${Math.round(w.hero.hp)} near=${near} enem=${w.enemies.length} input=(${w.input.x.toFixed(2)},${w.input.y.toFixed(2)}) ${log.join(' ')}`);
    log.length = 0;
  }
}
