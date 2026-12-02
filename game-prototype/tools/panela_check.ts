/**
 * Replay check: a recorded panela (only the drops: step + aim) replayed on a fresh pot must end
 * exactly the same. The 15 s clip depends on this. Then the bounce: how high a piece rises after it
 * lands, how long until the pot is still, and the most any piece went up in one go in those panelas
 * (a fusion may shove its neighbors aside, not throw them out of the pot).
 *
 *   node tools/panela_check.ts
 */
import { Bot } from '../src/panela/sim/bot.ts';
import { Pot } from '../src/panela/sim/pot.ts';
import { MODES, NAMES, type ModeId, type SeqRules } from '../src/panela/sim/rules.ts';
import { Seq, hash32 } from '../src/panela/sim/seq.ts';

const DT = 1 / 60;
let bad = 0;
let launch = 0;
for (const mode of ['daily', 'free', 'duo'] as ModeId[]) {
  for (let s = 1; s <= 6; s++) {
    const seed = hash32(s * 31 + mode.length);
    const live = new Pot(new Seq(seed, MODES[mode]), mode === 'duo');
    const bots = [new Bot('casual', s), new Bot('casual', s + 9)];
    // how far each piece has gone up in one go (steps in a row moving up): a bounce, a piece shoved
    // aside by a new bigger one, or one thrown upward
    const lastY = new Map<number, { y: number; climb: number }>();
    while (!live.done && live.steps < 60 * 900) {
      bots[live.turn % (mode === 'duo' ? 2 : 1)].update(live);
      live.step(DT);
      live.events.length = 0;
      for (const p of live.pieces) {
        const l = lastY.get(p.id);
        const up = l ? l.y - p.y : 0;
        const climb = up > 0.5 ? (l ? l.climb : 0) + up : 0;
        launch = Math.max(launch, climb);
        lastY.set(p.id, { y: p.y, climb });
      }
    }
    const re = new Pot(new Seq(seed, MODES[mode]), mode === 'duo');
    let i = 0;
    while (!re.done && re.steps < live.steps + 5) {
      while (i < live.log.length && live.log[i].k === re.steps) { re.aim(live.log[i].x); re.drop(); i++; }
      re.step(DT);
      re.events.length = 0;
    }
    const same = re.score === live.score && re.steps === live.steps && re.index === live.index && re.overflow === live.overflow;
    if (!same) bad++;
    console.log(`${mode} #${s}: ${same ? 'igual' : 'DIFERENTE'} (pontos ${live.score}/${re.score}, passos ${live.steps}/${re.steps}, peças ${live.index}/${re.index})`);
  }
}
console.log(bad ? `${bad} replays diferentes` : 'todos os replays iguais');

/** one piece of `tier` dropped in the middle of the empty pot (pile 0) or on a pile of Maxixes */
function landing(tier: number, pile: number): string {
  const rules: SeqRules = {
    length: pile + 1, weights: [1], late: [], start: [...Array<number>(pile).fill(-1), tier],
    inv: { from: 1e9, block: 1, ramp: [] }, gold: { from: 1e9, block: 1, maxTier: 0 },
  };
  const pot = new Pot(new Seq(1, rules));
  const b = pot.box;
  const run = () => { pot.step(DT); pot.events.length = 0; };
  for (let k = 0; k <= pile; k++) {
    while (!pot.canDrop()) run();
    if (k === pile) for (let w = 0; w < 240; w++) run();   // the pile rests first
    pot.aim(k === pile ? (b.x0 + b.x1) / 2 : b.x0 + 32 + ((k * 97) % (b.x1 - b.x0 - 64)));
    pot.drop();
  }
  const id = pot.pieces[pot.pieces.length - 1].id;
  const last = new Map(pot.pieces.map((p) => [p.id, { x: p.x, y: p.y }]));
  let fall = 0, touch = -1, low = 0, rise = 0, moving = 0;
  for (let s = 0; s < 240; s++) {
    run();
    for (const p of pot.pieces) {
      const l = last.get(p.id);
      if (l && Math.hypot(p.x - l.x, p.y - l.y) / DT > 30) moving = s;
      if (p.id === id && l) {
        const dy = p.y - l.y;
        if (touch < 0 && dy < fall - 0.5) { touch = s; low = l.y; }   // free fall only speeds up
        fall = dy;
        if (touch >= 0) { low = Math.max(low, p.y); rise = Math.max(rise, low - p.y); }
      }
      last.set(p.id, { x: p.x, y: p.y });
    }
  }
  return `${NAMES[tier]} sobe ${rise.toFixed(1)} px, tudo parado em ${((moving - touch + 1) * DT).toFixed(2)} s`;
}
console.log('\nquique (sobe = altura depois de tocar):');
for (const pile of [0, 12]) console.log(`  ${pile ? 'pilha de Maxixes' : 'fundo vazio'}: ${[0, 4, 7].map((t) => landing(t, pile)).join(' · ')}`);
console.log(`  maior subida de uma peça de uma vez nas panelas acima: ${launch.toFixed(0)} px`);
