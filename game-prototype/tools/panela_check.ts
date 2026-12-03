/**
 * Replay check: a recorded panela (only the drops: step + aim) replayed on a fresh pot must end
 * exactly the same. The 15 s clip depends on this. The same with the hourglass on (a sleepy player
 * lets it drop pieces, sometimes while still dragging): replayed from the log alone (as the clip
 * does) and with the replay's own hourglass dropping them, both must give the same panela and the
 * same log. The pressure lid (daily and free) moves per drop and fusion inside the Pot: its height
 * must match too, also with the kid mode's gentler lid; and the baba do quiabo experiment (strands,
 * groups of 3+) must replay the same. Then the bounce: how high a piece rises after it
 * lands, how long until the pot is still, and the most any piece went up in one go in those panelas
 * (a fusion may shove its neighbors aside, not throw them out of the pot).
 *
 *   node tools/panela_check.ts
 */
import { Bot } from '../src/panela/sim/bot.ts';
import { Pot } from '../src/panela/sim/pot.ts';
import { CLOCK, LID, MODES, NAMES, type ModeId, type SeqRules } from '../src/panela/sim/rules.ts';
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
    const same = re.score === live.score && re.steps === live.steps && re.index === live.index && re.overflow === live.overflow && re.lidY === live.lidY;
    if (!same) bad++;
    console.log(`${mode} #${s}: ${same ? 'igual' : 'DIFERENTE'} (pontos ${live.score}/${re.score}, passos ${live.steps}/${re.steps}, peças ${live.index}/${re.index}`
      + `${live.lid ? `, tampa ${(live.lidY - live.lidTop).toFixed(1)}/${(re.lidY - re.lidTop).toFixed(1)} px` : ', linha fixa'})`);
  }
}

/** a panela with the hourglass on: the player waits on every third piece or so (dragging it about
 *  meanwhile when drag is on), so the hourglass drops it */
function timed(mode: ModeId, s: number, secs: readonly number[], from: number, drag: boolean): boolean {
  const seed = hash32(s * 53 + mode.length * 7);
  const make = () => { const p = new Pot(new Seq(seed, MODES[mode]), mode === 'duo'); p.setClock(secs, from); return p; };
  const live = make();
  const bots = [new Bot('casual', s), new Bot('casual', s + 9)];
  while (!live.done && live.steps < 60 * 900) {
    if (live.limit > 0 && hash32(live.index * 7 + s) % 3 === 0) {
      if (drag) live.aim(live.dropX + Math.sin(live.steps * 0.13) * 7);
    } else bots[live.turn % (mode === 'duo' ? 2 : 1)].update(live);
    live.step(DT);
    live.events.length = 0;
  }
  // A: the log alone drops the pieces (the clip); the hourglass only shows
  const a = make();
  a.clockDrops = false;
  // B: only the player's own drops are fed; the replay's hourglass must drop the rest at the same steps
  const b = make();
  for (const [re, own] of [[a, false], [b, true]] as [Pot, boolean][]) {
    let i = 0;
    while (!re.done && re.steps < live.steps + 5) {
      while (i < live.log.length && live.log[i].k === re.steps) {
        const d = live.log[i];
        re.aim(d.x);
        if (!(own && d.a)) re.drop(d.a === 1);
        i++;
      }
      re.step(DT);
      re.events.length = 0;
    }
  }
  const same = (re: Pot) => re.score === live.score && re.steps === live.steps && re.index === live.index && re.overflow === live.overflow
    && re.timeouts === live.timeouts && JSON.stringify(re.log) === JSON.stringify(live.log);
  const ok = same(a) && same(b);
  console.log(`${mode} ampulheta #${s}${secs === CLOCK.kids ? ' (criança)' : ''}${from ? ` (a partir da peça ${from})` : ''}${drag ? ' (arrastando)' : ''}: `
    + `${ok ? 'igual' : 'DIFERENTE'} (${live.timeouts} peças caíram sozinhas; log ${same(a) ? 'igual' : 'diferente'}, relógio ${same(b) ? 'igual' : 'diferente'}; `
    + `pontos ${live.score}/${a.score}/${b.score}, peças ${live.index}/${a.index}/${b.index})`);
  return ok && live.timeouts > 0;
}
for (const mode of ['daily', 'free', 'duo'] as ModeId[]) {
  if (!timed(mode, 1, CLOCK[mode], 0, false)) bad++;
  if (!timed(mode, 2, CLOCK[mode], 5, true)) bad++;
  if (!timed(mode, 3, CLOCK.kids, 0, true)) bad++;
}
/** a variant (kid mode's lid, the baba) played by a bot, then replayed from the log alone */
function variant(label: string, mode: ModeId, s: number, setup: (p: Pot) => void, kind: 'casual' | 'good' | 'robot'): boolean {
  const seed = hash32(s * 71 + mode.length * 13);
  const make = () => { const p = new Pot(new Seq(seed, MODES[mode]), mode === 'duo'); setup(p); return p; };
  const live = make();
  const bot = new Bot(kind, s);
  let links = 0, groups = 0, pushes = 0, notches = 0;
  while (!live.done && live.steps < 60 * 900) {
    bot.update(live);
    live.step(DT);
    for (const e of live.events) {
      if (e.t === 'link') links++;
      if (e.t === 'merge' && e.n) groups++;
      if (e.t === 'lid') { if (e.k === 'push') pushes++; else if (e.k === 'down') notches++; }
    }
    live.events.length = 0;
  }
  const re = make();
  let i = 0;
  while (!re.done && re.steps < live.steps + 5) {
    while (i < live.log.length && live.log[i].k === re.steps) { re.aim(live.log[i].x); re.drop(live.log[i].a === 1); i++; }
    re.step(DT);
    re.events.length = 0;
  }
  const ok = re.score === live.score && re.steps === live.steps && re.index === live.index && re.overflow === live.overflow
    && re.lidY === live.lidY && JSON.stringify(re.links) === JSON.stringify(live.links);
  console.log(`${label} #${s}: ${ok ? 'igual' : 'DIFERENTE'} (pontos ${live.score}/${re.score}, peças ${live.index}/${re.index}, `
    + `tampa ${(live.lidY - live.lidTop).toFixed(1)}/${(re.lidY - re.lidTop).toFixed(1)} px, ${notches} descidas, ${pushes} empurrões`
    + `${live.baba ? `, ${links} fios, ${groups} grupos de 3+` : ''})`);
  return ok && notches > 0 && (!live.baba || groups > 0);
}
for (let s = 1; s <= 3; s++) {
  if (!variant('daily tampa criança', 'daily', s, (p) => p.setLid(Pot.kidsLid(p.lid)), 'casual')) bad++;
  if (!variant('free tampa criança', 'free', s, (p) => p.setLid(Pot.kidsLid(p.lid)), 'casual')) bad++;
}
for (let s = 1; s <= 4; s++) {
  if (!variant('free baba', 'free', s, (p) => p.setBaba(true), s % 2 ? 'casual' : 'good')) bad++;
}
if (!variant('free baba + ampulheta', 'free', 5, (p) => { p.setBaba(true); p.setClock(CLOCK.free); }, 'good')) bad++;
console.log(bad ? `${bad} replays diferentes` : 'todos os replays iguais');

/** one piece of `tier` dropped in the middle of the empty pot (pile 0) or on a pile of Maxixes; lid:
 *  with the pressure lid (the piece hangs under it: a shorter drop) */
function landing(tier: number, pile: number, lid = false): string {
  const rules: SeqRules = {
    length: pile + 1, weights: [1], late: [], start: [...Array<number>(pile).fill(-1), tier],
    inv: { from: 1e9, block: 1, ramp: [] }, gold: { from: 1e9, block: 1, maxTier: 0 }, ...(lid ? { lid: LID.daily } : {}),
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
for (const lid of [false, true]) {
  for (const pile of [0, 12]) console.log(`  ${lid ? 'com tampa, ' : 'linha fixa, '}${pile ? 'pilha de Maxixes' : 'fundo vazio'}: ${[0, 4, 7].map((t) => landing(t, pile, lid)).join(' · ')}`);
}
console.log(`  maior subida de uma peça de uma vez nas panelas acima: ${launch.toFixed(0)} px`);
