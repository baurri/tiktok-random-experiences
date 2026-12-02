import { CARDS, type Card } from './cards.ts';
import { BOSS_FASE, CORRIDOR, MAP, RANDOM_PORTAL, T, W, H } from './config.ts';
import type { EnemyKind, Ev, FaseDef, Op } from './config.ts';
import { Rng } from './rng.ts';

/**
 * The game rules, with no drawing: the same code runs in the browser and in headless test runs
 * (tools/sim.ts). Fixed time step, seeded random numbers. The view reads the state and the
 * `events` list; the controller writes `input` and calls useSkill / pickCard / nextFase.
 */

export const FOLLOW = 0;
export const FIGHT = 1;
export const CLIMB = 2;
export const FLY = 3;

export interface Mini {
  x: number; y: number; vx: number; vy: number;
  state: number;
  target: Enemy | null;
  onBoss: boolean;
  ang: number;
  ox: number; oy: number;
  fx: number; fy: number; ft: number; fdur: number; fdie: boolean;
  jx: number; jy: number;
  ph: number; face: number; spd: number;
  hitting: boolean;
  dead: boolean;
}

export interface Enemy {
  id: number; kind: EnemyKind;
  x: number; y: number; vx: number; vy: number;
  hp: number; max: number; r: number; speed: number; h: number;
  bite: number; biteT: number; biting: number;
  heroDmg: number; xp: number; cap: number;
  attackers: number; aggro: boolean; flash: number; face: number; ph: number;
  homeX: number; homeY: number; dead: boolean; contact: boolean;
}

export interface Portal { y: number; left: Op; right: Op; used: boolean; chosen: number; result: Op | null; fade: number }
export interface Cage { x: number; y: number; n: number; open: boolean }
export interface Roller { x: number; y: number; vx: number; w: number; h: number; spin: number }

export type BossState = 'enter' | 'walk' | 'stomp' | 'roar' | 'shake' | 'dead';
export interface Boss {
  x: number; y: number; hp: number; max: number;
  state: BossState; t: number; done: boolean;
  jump: number; climbers: number; ground: number;
  shakeCd: number; cycle: number; walkFor: number;
  hurt: number; nextMark: number; face: number; ph: number; vx: number; vy: number;
}

export interface GameEvent {
  t: string;
  x?: number; y?: number;
  v?: number; k?: number;
  s?: string; good?: boolean;
  kind?: string;
}

export type Mode = 'play' | 'cards' | 'faseDone' | 'won' | 'dead';

const GRID = 32;
const GCOLS = Math.ceil(W / GRID) + 1;
const GROWS = 80;

function opValue(op: Op, n: number): number {
  if (op.op === 'add') return n + op.v;
  if (op.op === 'mul') return n * op.v;
  if (op.op === 'pct') return n * (1 + op.v / 100);
  return n * 1.3;
}

export class World {
  rng: Rng;
  seed: number;
  fase = 0;
  def: FaseDef = MAP[0];
  isBoss = false;
  mode: Mode = 'play';
  time = 0;
  faseTime = 0;
  hero = { x: W / 2, y: 0, vx: 0, vy: 0, hp: T.hero.hp, max: T.hero.hp, face: 1, ph: 0, hurt: 99, inv: 0 };
  input = { x: 0, y: 0 };
  minis: Mini[] = [];
  enemies: Enemy[] = [];
  portals: Portal[] = [];
  cages: Cage[] = [];
  rollers: Roller[] = [];
  endY = -1e9;
  evIndex = 0;
  boss: Boss | null = null;
  arenaY = 0;
  level = 1;
  xp = 0;
  xpNext = T.xp.base;
  pendingLevels = 0;
  cards: Card[] | null = null;
  picked: Record<string, number> = {};
  mods = { dmg: 1, speed: 1, armor: 0, regen: 0, skillCd: 1, skillMul: 1, recruitEvery: 0, explode: 0, dodge: 0 };
  skillT = 0;
  aoe: { x: number; y: number; t: number; k: number } | null = null;
  events: GameEvent[] = [];
  stats = { kills: 0, lost: 0, gained: 0, peak: 0, faseStart: 0, bossTime: 0, minHp: T.hero.hp, recruitKills: 0 };
  frame = 0;
  private nextId = 1;
  // spatial grid of minis that can be bitten
  private gy0 = 0;
  private cellStart = new Int32Array(GCOLS * GROWS + 1);
  private cellItems = new Int32Array(T.mini.cap + 64);

  constructor(seed: number, startMinis = T.mini.start) {
    this.seed = seed;
    this.rng = new Rng(seed);
    this.spawnMinis(startMinis, W / 2, 60, false);
    this.stats.faseStart = this.minis.length;
    this.events.push({ t: 'faseStart', s: this.def.name, v: 1 });
  }

  get progress(): number {
    return -this.hero.y;
  }

  get faseLength(): number {
    const end = this.def.events.find((e) => e.kind === 'end');
    return end ? end.at : 1;
  }

  // ------------------------------------------------------------------ public controls

  step(dt: number): void {
    if (this.mode !== 'play') return;
    this.time += dt;
    this.faseTime += dt;
    this.frame++;
    this.updateHero(dt);
    if (!this.isBoss) {
      this.spawnEvents();
      this.triggers();
    }
    this.buildGrid();
    this.updateEnemies(dt);
    if (this.boss) this.updateBoss(dt);
    this.updateMinis(dt);
    this.updateRollers(dt);
    this.updateAoe(dt);
    this.cleanup();
    this.stats.peak = Math.max(this.stats.peak, this.minis.length);
    this.stats.minHp = Math.min(this.stats.minHp, this.hero.hp);
    if (this.hero.hp <= 0 && this.mode === 'play') {
      this.mode = 'dead';
      this.events.push({ t: 'lose' });
      return;
    }
    if (this.pendingLevels > 0 && this.mode === 'play' && !(this.boss && this.boss.state === 'dead')) this.offerCards();
  }

  useSkill(): boolean {
    if (this.skillT > 0 || this.mode !== 'play') return false;
    const avail = this.minis.filter((m) => m.state === FOLLOW || m.state === FIGHT);
    if (avail.length < T.skill.min) return false;
    const h = this.hero;
    let tx = h.x;
    let ty = h.y - 300;
    const b = this.boss;
    if (b && b.state !== 'dead' && Math.hypot(b.x - h.x, b.y - h.y) < T.skill.range + 200) {
      tx = b.x;
      ty = b.y - 110;
    } else {
      let best = -1;
      for (const e of this.enemies) {
        if (e.dead || Math.hypot(e.x - h.x, e.y - h.y) > T.skill.range) continue;
        let n = 0;
        for (const o of this.enemies) if (!o.dead && Math.abs(o.x - e.x) < T.skill.radius && Math.abs(o.y - e.y) < T.skill.radius) n++;
        if (n > best) { best = n; tx = e.x; ty = e.y; }
      }
      if (best < 0) {
        const mag = Math.hypot(this.input.x, this.input.y);
        if (mag > 0.2) { tx = h.x + (this.input.x / mag) * 300; ty = h.y + (this.input.y / mag) * 300; }
      }
    }
    tx = Math.min(CORRIDOR.x1 - 30, Math.max(CORRIDOR.x0 + 30, tx));
    const k = Math.round(Math.min(T.skill.max * this.mods.skillMul, Math.max(T.skill.min, Math.ceil(avail.length * T.skill.share * this.mods.skillMul))));
    avail.sort((a, c) => Math.hypot(a.x - h.x, a.y - h.y) - Math.hypot(c.x - h.x, c.y - h.y));
    for (const m of avail.slice(0, k)) this.launch(m, tx + this.rng.range(-70, 70), ty + this.rng.range(-50, 50), T.skill.flight + this.rng.range(-0.05, 0.08), false);
    this.aoe = { x: tx, y: ty, t: T.skill.flight, k };
    this.skillT = T.skill.cooldown * this.mods.skillCd;
    this.events.push({ t: 'skill', x: tx, y: ty, k });
    return true;
  }

  pickCard(i: number): void {
    if (!this.cards) return;
    const c = this.cards[i];
    c.apply(this);
    this.picked[c.id] = (this.picked[c.id] ?? 0) + 1;
    this.pendingLevels--;
    this.cards = null;
    this.mode = 'play';
    this.events.push({ t: 'card', s: c.name });
  }

  nextFase(): void {
    this.fase++;
    this.enemies = [];
    this.portals = [];
    this.cages = [];
    this.rollers = [];
    this.aoe = null;
    this.evIndex = 0;
    this.endY = -1e9;
    this.faseTime = 0;
    if (this.fase >= MAP.length) {
      this.startBoss();
    } else {
      this.def = MAP[this.fase];
      this.hero.x = W / 2;
      this.hero.y = 0;
      this.regroup();
      this.events.push({ t: 'faseStart', s: this.def.name, v: this.fase + 1 });
    }
    this.stats.faseStart = this.minis.length;
    this.mode = 'play';
  }

  // ------------------------------------------------------------------ minis

  spawnMinis(n: number, x: number, y: number, burst = true): number {
    const room = T.mini.cap - this.minis.length;
    const k = Math.max(0, Math.min(n, room));
    for (let i = 0; i < k; i++) {
      const a = this.rng.range(0, Math.PI * 2);
      const s = burst ? this.rng.range(120, 360) : 0;
      this.minis.push({
        x: x + this.rng.range(-14, 14), y: y + this.rng.range(-14, 14),
        vx: Math.cos(a) * s, vy: Math.sin(a) * s,
        state: FOLLOW, target: null, onBoss: false, ang: 0,
        ox: 0, oy: 0, fx: 0, fy: 0, ft: 0, fdur: 0, fdie: false,
        jx: this.rng.range(-0.5, 0.5) * T.mini.spacing * 1.2, jy: this.rng.range(-0.5, 0.5) * T.mini.spacing,
        ph: this.rng.next(), face: this.rng.next() < 0.5 ? -1 : 1, spd: this.rng.range(0.9, 1.1),
        hitting: false, dead: false,
      });
    }
    this.stats.gained += k;
    return k;
  }

  private regroup(): void {
    const n = this.minis.length;
    this.minis.forEach((m, i) => {
      const [ox, oy] = this.slot(m, i, n);
      m.x = this.hero.x + ox;
      m.y = this.hero.y + oy + 30;
      m.vx = m.vy = 0;
      m.state = FOLLOW;
      m.target = null;
      m.onBoss = false;
    });
  }

  killMini(m: Mini, cause: string): void {
    if (m.dead) return;
    m.dead = true;
    this.stats.lost++;
    this.events.push({ t: 'miniDie', x: m.x, y: m.y, s: cause });
    if (this.mods.explode > 0) this.blast(m.x, m.y, 55, 14 * this.mods.explode, false);
  }

  private launch(m: Mini, tx: number, ty: number, dur: number, die: boolean): void {
    m.state = FLY;
    m.target = null;
    m.onBoss = false;
    m.ox = m.x;
    m.oy = m.y;
    m.fx = tx;
    m.fy = ty;
    m.ft = 0;
    m.fdur = dur;
    m.fdie = die;
  }

  /** formation slot (phyllotaxis disc squeezed into the corridor) relative to its center */
  private slot(m: Mini, i: number, n: number): [number, number] {
    const sp = T.mini.spacing;
    const r = sp * Math.sqrt(i + 2.5);
    const a = i * 2.39996;
    const R = sp * Math.sqrt(n + 2.5);
    const half = (CORRIDOR.x1 - CORRIDOR.x0) / 2 - 22;
    const kx = Math.min(1, half / R);
    const ky = 0.78 / Math.max(0.55, kx);
    return [Math.cos(a) * r * kx + m.jx, Math.sin(a) * r * ky * 0.85 + m.jy];
  }

  private formationCenter(): [number, number, number] {
    const n = this.minis.length;
    const half = (CORRIDOR.x1 - CORRIDOR.x0) / 2 - 22;
    const R = Math.min(half, T.mini.spacing * Math.sqrt(n + 2.5));
    const cx = Math.min(CORRIDOR.x1 - R - 10, Math.max(CORRIDOR.x0 + R + 10, this.hero.x));
    return [cx, this.hero.y, R];
  }

  private updateMinis(dt: number): void {
    const n = this.minis.length;
    const [cx, cy, R] = this.formationCenter();
    const h = this.hero;
    const spMax = T.mini.speed * this.mods.speed;
    const dps = T.mini.dps * this.mods.dmg;
    const ease = 1 - Math.exp(-dt * 9);
    const b = this.boss && this.boss.state !== 'dead' && this.boss.state !== 'enter' ? this.boss : null;
    for (const e of this.enemies) e.attackers = 0;
    for (const m of this.minis) if (m.target && !m.target.dead && m.state === FIGHT) m.target.attackers++;
    let climbers = 0;
    let ground = 0;
    for (const m of this.minis) {
      if (m.state === CLIMB) climbers++;
      else if (m.state === FIGHT && m.onBoss) ground++;
    }
    const retarget = this.frame % 6;
    let bossDmg = 0;
    for (let i = 0; i < n; i++) {
      const m = this.minis[i];
      if (m.dead) continue;
      m.hitting = false;
      if (m.state === FLY) {
        m.ft += dt;
        const u = Math.min(1, m.ft / m.fdur);
        const arc = Math.sin(Math.PI * u) * (120 + Math.hypot(m.fx - m.ox, m.fy - m.oy) * 0.25);
        const nx = m.ox + (m.fx - m.ox) * u;
        const ny = m.oy + (m.fy - m.oy) * u - arc;
        m.vx = (nx - m.x) / dt;
        m.vy = (ny - m.y) / dt;
        m.x = nx;
        m.y = ny;
        if (u >= 1) {
          if (m.fdie && this.rng.next() < T.boss.shakeDeath) { this.killMini(m, 'fall'); continue; }
          m.state = FOLLOW;
          m.vx = m.vy = 0;
          if (b && climbers < T.boss.climbCap && this.inBossBody(b, m.x, m.y, 30)) {
            m.state = CLIMB;
            this.rimSpot(m, [m.x, m.y]);
            climbers++;
          }
        }
        continue;
      }
      if (m.state === CLIMB) {
        if (!b) { m.state = FOLLOW; m.y += 10; continue; }
        m.x = b.x + m.ox;
        m.y = b.y + m.oy - b.jump;
        m.hitting = true;
        bossDmg += dps * dt;
        continue;
      }
      // pick something to punch (staggered over frames)
      if (m.state === FOLLOW && (i % 6) === retarget) {
        if (b && climbers + ground < T.boss.climbCap + T.boss.groundCap && Math.hypot(b.x - m.x, b.y - 30 - m.y) < T.boss.engage + T.boss.r) {
          m.state = FIGHT;
          m.onBoss = true;
          m.ang = Math.atan2(m.y - (b.y - 20), m.x - b.x);
          ground++;
        } else {
          let best: Enemy | null = null;
          let bd = T.mini.engage;
          for (const e of this.enemies) {
            if (e.dead || e.attackers >= e.cap) continue;
            const d = Math.hypot(e.x - m.x, e.y - m.y) - e.r;
            if (d < bd) { bd = d; best = e; }
          }
          if (best) {
            m.state = FIGHT;
            m.target = best;
            m.onBoss = false;
            m.ang = Math.atan2(m.y - best.y, m.x - best.x);
            best.attackers++;
          }
        }
      }
      let tx: number;
      let ty: number;
      let sp = spMax * m.spd;
      if (m.state === FIGHT) {
        const far = Math.hypot(m.x - h.x, m.y - h.y) > T.mini.leash + R;
        if (m.onBoss) {
          if (!b || far) { m.state = FOLLOW; m.onBoss = false; continue; }
          const cr = T.boss.r + T.mini.r;
          const bx = b.x;
          const by = b.y - 20;
          const d = Math.hypot(m.x - bx, m.y - by);
          if (d <= cr + 6) {
            if (climbers < T.boss.climbCap) {
              m.state = CLIMB;
              m.onBoss = false;
              this.rimSpot(m);
              climbers++;
              ground--;
              continue;
            }
            m.hitting = true;
            bossDmg += dps * dt;
            tx = bx + Math.cos(m.ang) * cr;
            ty = by + Math.sin(m.ang) * cr * 0.7;
            sp *= 0.5;
          } else {
            tx = bx + Math.cos(m.ang) * cr;
            ty = by + Math.sin(m.ang) * cr * 0.7;
          }
        } else {
          const e = m.target;
          if (!e || e.dead || far) {
            m.state = FOLLOW;
            m.target = null;
            continue;
          }
          const cr = e.r + T.mini.r + 2;
          tx = e.x + Math.cos(m.ang) * cr;
          ty = e.y + Math.sin(m.ang) * cr * 0.8;
          if (Math.hypot(m.x - e.x, m.y - e.y) <= cr + 7) {
            m.hitting = true;
            e.hp -= dps * dt;
            e.flash = 0.08;
            e.aggro = true;
            m.face = e.x >= m.x ? 1 : -1;
            if (e.hp <= 0) this.killEnemy(e);
          }
        }
      } else {
        const [ox, oy] = this.slot(m, i, n);
        tx = cx + ox;
        ty = cy + oy;
        // keep the boss readable: idle minis walk around his body, not over it
        if (b) {
          const ex = (tx - b.x) / 120;
          const ey = (ty - (b.y - 100)) / 150;
          const e = Math.hypot(ex, ey);
          if (e < 1 && e > 0.001) { tx = b.x + (ex / e) * 120; ty = b.y - 100 + (ey / e) * 150; }
        }
      }
      // stay out of a roller's lane while it is coming; cross when it has passed
      for (const r of this.rollers) {
        const lane = r.h / 2 + T.mini.r + 14;
        const rx = m.x - r.x;
        // free to cross when it is far, or moving away from this mini (rx and vx point opposite ways)
        if (Math.abs(rx) > r.w / 2 + 110 || (rx * r.vx < 0 && Math.abs(rx) > r.w / 2 + 25)) continue;
        const my = m.y - r.y;
        const side = my === 0 ? 1 : Math.sign(my);
        if (Math.abs(my) < lane) ty = r.y + side * (lane + 8);
        else if (Math.sign(ty - r.y) !== side || Math.abs(ty - r.y) < lane) ty = r.y + side * (lane + 4);
      }
      tx = Math.min(CORRIDOR.x1 - 8, Math.max(CORRIDOR.x0 + 8, tx));
      const dx = tx - m.x;
      const dy = ty - m.y;
      const d = Math.hypot(dx, dy);
      let wx = 0;
      let wy = 0;
      if (d > 1.5) {
        const s = Math.min(sp, d * 6);
        wx = (dx / d) * s;
        wy = (dy / d) * s;
      }
      m.vx += (wx - m.vx) * ease;
      m.vy += (wy - m.vy) * ease;
      m.x += m.vx * dt;
      m.y += m.vy * dt;
      if (!m.hitting && Math.abs(m.vx) > 12) m.face = m.vx > 0 ? 1 : -1;
    }
    if (this.boss) {
      this.boss.climbers = climbers;
      this.boss.ground = ground;
      if (b && bossDmg > 0) this.hitBoss(bossDmg);
    }
  }

  // ------------------------------------------------------------------ hero

  private updateHero(dt: number): void {
    const h = this.hero;
    const sp = T.hero.speed * this.mods.speed;
    let ix = this.input.x;
    let iy = this.input.y;
    const mag = Math.hypot(ix, iy);
    if (mag > 1) { ix /= mag; iy /= mag; }
    const k = 1 - Math.exp(-dt * 11);
    h.vx += (ix * sp - h.vx) * k;
    h.vy += (iy * sp - h.vy) * k;
    h.x += h.vx * dt;
    h.y += h.vy * dt;
    h.x = Math.min(CORRIDOR.x1 - T.hero.r, Math.max(CORRIDOR.x0 + T.hero.r, h.x));
    if (this.isBoss) {
      h.y = Math.min(this.arenaY + T.boss.arenaHalf - 90, Math.max(this.arenaY - T.boss.arenaHalf + 140, h.y));
    } else {
      h.y = Math.min(220, h.y);
    }
    if (Math.abs(h.vx) > 20) h.face = h.vx > 0 ? 1 : -1;
    h.inv = Math.max(0, h.inv - dt);
    h.hurt += dt;
    if (h.hurt > 1.5) h.hp = Math.min(h.max, h.hp + (T.hero.regen + this.mods.regen) * dt);
    this.skillT = Math.max(0, this.skillT - dt);
  }

  damageHero(v: number, src: string): void {
    const h = this.hero;
    const d = v * (1 - this.mods.armor);
    h.hp -= d;
    h.hurt = 0;
    this.events.push({ t: 'heroHit', x: h.x, y: h.y, v: d, s: src });
  }

  // ------------------------------------------------------------------ track events

  private spawnEvents(): void {
    const evs = this.def.events;
    while (this.evIndex < evs.length) {
      const ev = evs[this.evIndex];
      const due = ev.kind === 'ambush' ? ev.at : ev.at - T.lookahead;
      if (this.progress < due) break;
      this.spawnEvent(ev);
      this.evIndex++;
    }
  }

  private spawnEvent(ev: Ev): void {
    const y = -ev.at;
    const mid = (CORRIDOR.x0 + CORRIDOR.x1) / 2;
    if (ev.kind === 'cage') this.cages.push({ x: ev.x ?? mid, y, n: ev.n, open: false });
    else if (ev.kind === 'portal') this.portals.push({ y, left: ev.left, right: ev.right, used: false, chosen: -1, result: null, fade: 0 });
    else if (ev.kind === 'end') this.endY = y;
    else if (ev.kind === 'roller') {
      const dir = ev.dir ?? 1;
      const w = T.roller.w;
      this.rollers.push({ x: dir > 0 ? CORRIDOR.x0 + w / 2 : CORRIDOR.x1 - w / 2, y, vx: (ev.speed ?? T.roller.speed) * dir, w, h: T.roller.h, spin: 0 });
    } else if (ev.kind === 'pack') {
      const list: EnemyKind[] = [];
      for (const [kind, n] of ev.mix) for (let i = 0; i < n; i++) list.push(kind);
      // big ones in the middle of the pack
      list.sort((a, b) => (a === 'big' ? 0 : 1) - (b === 'big' ? 0 : 1));
      const cx = ev.x ?? mid;
      const cols = Math.min(9, Math.max(3, Math.ceil(Math.sqrt(list.length * 2))));
      const gap = 52;
      list.forEach((kind, i) => {
        const r = Math.floor(i / cols);
        const c = i % cols;
        const x = cx + (c - (cols - 1) / 2) * gap + (r % 2) * gap * 0.5 + this.rng.range(-10, 10);
        this.spawnEnemy(kind, Math.min(CORRIDOR.x1 - 30, Math.max(CORRIDOR.x0 + 30, x)), y - r * 50 + this.rng.range(-10, 10), false);
      });
    } else if (ev.kind === 'ambush') {
      const h = this.hero;
      const list: EnemyKind[] = [];
      for (const [kind, n] of ev.mix) for (let i = 0; i < n; i++) list.push(kind);
      list.forEach((kind, i) => {
        const side = i % 3;
        let x: number;
        let yy: number;
        if (side === 0) { x = CORRIDOR.x0 + 18; yy = h.y + this.rng.range(-520, 160); }
        else if (side === 1) { x = CORRIDOR.x1 - 18; yy = h.y + this.rng.range(-520, 160); }
        else { x = this.rng.range(CORRIDOR.x0 + 40, CORRIDOR.x1 - 40); yy = h.y - this.rng.range(700, 820); }
        this.spawnEnemy(kind, x, yy, true);
      });
      this.events.push({ t: 'ambush', x: h.x, y: h.y });
    }
  }

  spawnEnemy(kind: EnemyKind, x: number, y: number, aggro: boolean): Enemy {
    const d = T.enemy[kind];
    const hp = d.hp * this.def.hpMul;
    const e: Enemy = {
      id: this.nextId++, kind, x, y, vx: 0, vy: 0, hp, max: hp, r: d.r, speed: d.speed * this.rng.range(0.9, 1.1), h: d.h,
      bite: d.bite, biteT: this.rng.range(0.2, 1 / d.bite), biting: 0, heroDmg: d.heroDmg, xp: d.xp, cap: d.attackers,
      attackers: 0, aggro, flash: 0, face: 1, ph: this.rng.next(), homeX: x, homeY: y, dead: false, contact: false,
    };
    this.enemies.push(e);
    if (aggro) this.events.push({ t: 'enemyIn', x, y, kind });
    return e;
  }

  private triggers(): void {
    const h = this.hero;
    const mid = (CORRIDOR.x0 + CORRIDOR.x1) / 2;
    for (const p of this.portals) {
      if (p.used) { p.fade += 1 / 60; continue; }
      if (h.y < p.y) {
        p.used = true;
        p.chosen = h.x < mid ? 0 : 1;
        let op = p.chosen ? p.right : p.left;
        if (op.op === 'rand') op = this.rng.pick(RANDOM_PORTAL);
        p.result = op;
        this.applyOp(op, h.x, p.y);
      }
    }
    for (const c of this.cages) {
      if (!c.open && Math.hypot(h.x - c.x, h.y - c.y) < T.cage.pick) {
        c.open = true;
        const k = this.spawnMinis(c.n, c.x, c.y);
        this.events.push({ t: 'cage', x: c.x, y: c.y, v: k });
      }
    }
    if (h.y < this.endY && this.mode === 'play') {
      this.mode = 'faseDone';
      this.events.push({ t: 'faseDone', v: this.fase + 1 });
    }
  }

  private applyOp(op: Op, x: number, y: number): void {
    const n = this.minis.length;
    const target = Math.round(opValue(op, n));
    const label = op.op === 'add' ? `+${op.v}` : op.op === 'mul' ? `×${op.v}` : op.op === 'pct' ? `${op.v}%` : '?';
    if (target >= n) {
      const k = this.spawnMinis(target - n, x, y);
      this.events.push({ t: 'portal', x, y, v: k, s: label, good: true });
    } else {
      const lose = n - target;
      const order = [...this.minis].sort(() => this.rng.next() - 0.5).slice(0, lose);
      for (const m of order) this.killMini(m, 'portal');
      this.events.push({ t: 'portal', x, y, v: -lose, s: label, good: false });
    }
  }

  // ------------------------------------------------------------------ enemies

  private buildGrid(): void {
    this.gy0 = this.hero.y - GRID * (GROWS * 0.55);
    const count = this.cellStart;
    count.fill(0);
    const ms = this.minis;
    const cellOf = (m: Mini) => {
      if (m.dead || m.state === FLY || m.state === CLIMB) return -1;
      const c = Math.floor(m.x / GRID);
      const r = Math.floor((m.y - this.gy0) / GRID);
      if (c < 0 || c >= GCOLS || r < 0 || r >= GROWS) return -1;
      return r * GCOLS + c;
    };
    const cells = new Int32Array(ms.length);
    for (let i = 0; i < ms.length; i++) {
      const k = cellOf(ms[i]);
      cells[i] = k;
      if (k >= 0) count[k + 1]++;
    }
    for (let k = 1; k < count.length; k++) count[k] += count[k - 1];
    const fill = count.slice();
    if (this.cellItems.length < ms.length) this.cellItems = new Int32Array(ms.length + 64);
    for (let i = 0; i < ms.length; i++) if (cells[i] >= 0) this.cellItems[fill[cells[i]]++] = i;
  }

  /** nearest bitable mini within `rad` of (x, y), or null */
  private miniNear(x: number, y: number, rad: number): Mini | null {
    const c0 = Math.floor((x - rad) / GRID);
    const c1 = Math.floor((x + rad) / GRID);
    const r0 = Math.floor((y - rad - this.gy0) / GRID);
    const r1 = Math.floor((y + rad - this.gy0) / GRID);
    let best: Mini | null = null;
    let bd = rad;
    for (let r = Math.max(0, r0); r <= Math.min(GROWS - 1, r1); r++) {
      for (let c = Math.max(0, c0); c <= Math.min(GCOLS - 1, c1); c++) {
        const k = r * GCOLS + c;
        for (let j = this.cellStart[k]; j < this.cellStart[k + 1]; j++) {
          const m = this.minis[this.cellItems[j]];
          if (m.dead) continue;
          const d = Math.hypot(m.x - x, m.y - y);
          if (d < bd) { bd = d; best = m; }
        }
      }
    }
    return best;
  }

  private updateEnemies(dt: number): void {
    const h = this.hero;
    const es = this.enemies;
    for (const e of es) {
      if (e.dead) continue;
      e.flash = Math.max(0, e.flash - dt);
      e.biting = Math.max(0, e.biting - dt);
      e.biteT -= dt;
      const dh = Math.hypot(e.x - h.x, e.y - h.y);
      if (!e.aggro && dh < T.aggro) e.aggro = true;
      const prey = this.miniNear(e.x, e.y, e.r + T.mini.r + 4);
      let wx = 0;
      let wy = 0;
      if (prey && !e.contact) e.biteT = Math.max(e.biteT, T.windup);
      e.contact = !!prey;
      if (prey) {
        e.face = prey.x >= e.x ? 1 : -1;
        if (e.biteT <= 0) {
          e.biteT = 1 / e.bite;
          e.biting = 0.3;
          if (this.rng.next() >= this.mods.dodge) this.killMini(prey, 'bite');
          else this.events.push({ t: 'dodge', x: prey.x, y: prey.y });
        }
      } else if (dh < e.r + T.hero.r + 4) {
        e.face = h.x >= e.x ? 1 : -1;
        if (e.biteT <= 0) {
          e.biteT = 1 / e.bite;
          e.biting = 0.3;
          this.damageHero(e.heroDmg, 'bite');
        }
      } else if (e.aggro) {
        const tx = h.x - e.x;
        const ty = h.y - e.y;
        wx = (tx / dh) * e.speed;
        wy = (ty / dh) * e.speed;
      } else {
        const tx = e.homeX + Math.sin(this.time * 0.7 + e.id) * 30 - e.x;
        const ty = e.homeY + Math.cos(this.time * 0.6 + e.id * 1.7) * 18 - e.y;
        wx = tx * 0.8;
        wy = ty * 0.8;
      }
      const k = 1 - Math.exp(-dt * 6);
      e.vx += (wx - e.vx) * k;
      e.vy += (wy - e.vy) * k;
      e.x += e.vx * dt;
      e.y += e.vy * dt;
      if (!prey && Math.abs(e.vx) > 10) e.face = e.vx > 0 ? 1 : -1;
      if (e.y > h.y + T.despawnBehind) e.dead = true;
    }
    // keep them from stacking on each other
    for (let i = 0; i < es.length; i++) {
      const a = es[i];
      if (a.dead) continue;
      for (let j = i + 1; j < es.length; j++) {
        const b = es[j];
        if (b.dead) continue;
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const rr = a.r + b.r;
        if (Math.abs(dx) > rr || Math.abs(dy) > rr) continue;
        const d = Math.hypot(dx, dy) || 0.01;
        if (d < rr) {
          const push = (rr - d) * 0.5;
          const wa = b.r / rr;
          a.x -= (dx / d) * push * wa;
          a.y -= (dy / d) * push * wa;
          b.x += (dx / d) * push * (1 - wa);
          b.y += (dy / d) * push * (1 - wa);
        }
      }
      a.x = Math.min(CORRIDOR.x1 - a.r, Math.max(CORRIDOR.x0 + a.r, a.x));
    }
  }

  killEnemy(e: Enemy, xp = true): void {
    if (e.dead) return;
    e.dead = true;
    this.events.push({ t: 'pop', x: e.x, y: e.y, kind: e.kind });
    if (!xp) return;
    this.stats.kills++;
    this.addXp(e.xp);
    if (this.mods.recruitEvery > 0) {
      this.stats.recruitKills++;
      if (this.stats.recruitKills >= this.mods.recruitEvery) {
        this.stats.recruitKills = 0;
        if (this.spawnMinis(1, e.x, e.y) > 0) this.events.push({ t: 'recruit', x: e.x, y: e.y });
      }
    }
  }

  private blast(x: number, y: number, rad: number, dmg: number, bossToo: boolean): void {
    for (const e of this.enemies) {
      if (e.dead) continue;
      if (Math.hypot(e.x - x, e.y - y) < rad + e.r) {
        e.hp -= dmg;
        e.flash = 0.15;
        e.aggro = true;
        if (e.hp <= 0) this.killEnemy(e);
      }
    }
    const b = this.boss;
    if (bossToo && b && b.state !== 'dead' && b.state !== 'enter' && this.inBossBody(b, x, y, rad)) this.hitBoss(dmg * 6);
  }

  private updateAoe(dt: number): void {
    if (!this.aoe) return;
    this.aoe.t -= dt;
    if (this.aoe.t > 0) return;
    const a = this.aoe;
    this.aoe = null;
    this.blast(a.x, a.y, T.skill.radius, (T.skill.dmgBase + T.skill.dmgPerMini * a.k) * this.mods.dmg, true);
    this.events.push({ t: 'skillLand', x: a.x, y: a.y, k: a.k });
  }

  private addXp(v: number): void {
    this.xp += v;
    while (this.xp >= this.xpNext) {
      this.xp -= this.xpNext;
      this.level++;
      this.pendingLevels++;
      const l = this.level - 1;
      this.xpNext = Math.round(T.xp.base + T.xp.step * l + T.xp.quad * l * l);
    }
  }

  private offerCards(): void {
    const pool = CARDS.filter((c) => (this.picked[c.id] ?? 0) < c.max);
    const out: Card[] = [];
    while (out.length < 3 && pool.length) out.push(pool.splice(this.rng.int(pool.length), 1)[0]);
    this.cards = out;
    this.mode = 'cards';
    this.events.push({ t: 'levelUp', v: this.level });
  }

  // ------------------------------------------------------------------ rollers

  private updateRollers(dt: number): void {
    const h = this.hero;
    for (const r of this.rollers) {
      r.x += r.vx * dt;
      r.spin += r.vx * dt;
      const lo = CORRIDOR.x0 + r.w / 2;
      const hi = CORRIDOR.x1 - r.w / 2;
      if (r.x < lo) { r.x = lo; r.vx = Math.abs(r.vx); }
      if (r.x > hi) { r.x = hi; r.vx = -Math.abs(r.vx); }
      const hw = r.w / 2 + T.mini.r;
      const hh = r.h / 2 + T.mini.r;
      for (const m of this.minis) {
        if (m.dead || m.state === FLY || m.state === CLIMB) continue;
        if (Math.abs(m.x - r.x) < hw && Math.abs(m.y - r.y) < hh) this.killMini(m, 'roller');
      }
      for (const e of this.enemies) {
        if (!e.dead && Math.abs(e.x - r.x) < r.w / 2 + e.r && Math.abs(e.y - r.y) < r.h / 2 + e.r) this.killEnemy(e);
      }
      if (h.inv <= 0 && Math.abs(h.x - r.x) < r.w / 2 + T.hero.r && Math.abs(h.y - r.y) < r.h / 2 + T.hero.r) {
        this.damageHero(T.roller.heroDmg, 'roller');
        h.inv = 0.9;
        h.vy = h.y > r.y ? 520 : -520;
      }
    }
    this.rollers = this.rollers.filter((r) => r.y < h.y + T.despawnBehind);
  }

  // ------------------------------------------------------------------ boss

  startBoss(): void {
    this.isBoss = true;
    this.def = { ...BOSS_FASE, events: [] };
    this.arenaY = 0;
    this.hero.x = W / 2;
    this.hero.y = this.arenaY + 380;
    this.regroup();
    const hp = T.boss.hp;
    this.boss = {
      x: W / 2, y: this.arenaY - 300, hp, max: hp, state: 'enter', t: 0, done: false, jump: 0,
      climbers: 0, ground: 0, shakeCd: 4, cycle: 0, walkFor: 3, hurt: 0, nextMark: 0.9, face: 1, ph: 0, vx: 0, vy: 0,
    };
    this.events.push({ t: 'bossIntro', s: BOSS_FASE.name });
  }

  /** a spot on the boss outline (top and sides), so climbers hang on the edges and his face stays visible */
  private rimSpot(m: Mini, near?: [number, number]): void {
    let a = this.rng.range(-Math.PI - 0.45, 0.45);
    if (near && this.boss) a = Math.atan2((near[1] - (this.boss.y - 120)) / 125, (near[0] - this.boss.x) / 85);
    const k = this.rng.range(0.88, 1.0);
    m.ox = Math.cos(a) * 85 * k;
    m.oy = -120 + Math.sin(a) * 125 * k;
  }

  inBossBody(b: Boss, x: number, y: number, pad = 0): boolean {
    const dx = (x - b.x) / (85 + pad);
    const dy = (y - (b.y - 120 - b.jump)) / (125 + pad);
    return dx * dx + dy * dy <= 1;
  }

  private hitBoss(v: number): void {
    const b = this.boss;
    if (!b || b.state === 'dead' || b.state === 'enter') return;
    b.hp -= v;
    if (b.hp / b.max < b.nextMark) {
      b.nextMark -= 0.1;
      b.hurt = 0.35;
      this.events.push({ t: 'bossHurt', x: b.x, y: b.y, v: b.hp / b.max });
    }
    if (b.hp <= 0) {
      b.hp = 0;
      b.state = 'dead';
      b.t = 0;
      this.stats.bossTime = this.faseTime;
      this.events.push({ t: 'bossDie', x: b.x, y: b.y });
      for (const e of this.enemies) this.killEnemy(e, false);
      for (const m of this.minis) {
        if (m.state === CLIMB || m.state === FIGHT) {
          m.state = FOLLOW;
          m.onBoss = false;
          m.target = null;
        }
      }
    }
  }

  private updateBoss(dt: number): void {
    const b = this.boss!;
    const h = this.hero;
    b.t += dt;
    b.hurt = Math.max(0, b.hurt - dt);
    b.shakeCd -= dt;
    b.ph += dt;
    const toHero = (speed: number) => {
      const dx = h.x - b.x;
      const dy = h.y - 40 - b.y;
      const d = Math.hypot(dx, dy) || 1;
      const k = 1 - Math.exp(-dt * 3);
      b.vx += ((dx / d) * speed - b.vx) * k;
      b.vy += ((dy / d) * speed - b.vy) * k;
    };
    const stop = () => {
      b.vx *= 0.85;
      b.vy *= 0.85;
    };
    switch (b.state) {
      case 'enter':
        stop();
        if (b.t > 2.0) this.bossNext('walk');
        break;
      case 'walk':
        toHero(T.boss.speed);
        if (b.t > b.walkFor) {
          if (b.climbers >= T.boss.shakeAt && b.shakeCd <= 0) this.bossNext('shake');
          else {
            b.cycle++;
            this.bossNext(b.cycle % 3 === 0 ? 'roar' : 'stomp');
          }
        }
        break;
      case 'stomp': {
        stop();
        const t0 = 0.75;
        const t1 = 1.2;
        if (b.t < t0) b.jump = 0;
        else if (b.t < t1) b.jump = Math.sin(((b.t - t0) / (t1 - t0)) * Math.PI) * 95;
        else b.jump = 0;
        if (b.t >= t1 && !b.done) {
          b.done = true;
          this.events.push({ t: 'stomp', x: b.x, y: b.y, v: T.boss.stompR });
          for (const m of this.minis) {
            if (m.dead || m.state === CLIMB || m.state === FLY) continue;
            if (Math.hypot(m.x - b.x, (m.y - b.y) * 1.25) < T.boss.stompR) this.killMini(m, 'stomp');
          }
          if (h.inv <= 0 && Math.hypot(h.x - b.x, (h.y - b.y) * 1.25) < T.boss.stompR * 0.9) {
            this.damageHero(T.boss.stompHero, 'stomp');
            h.inv = 0.8;
          }
        }
        if (b.t > 1.75) this.bossNext('walk');
        break;
      }
      case 'roar':
        stop();
        if (b.t > 0.5 && !b.done) {
          b.done = true;
          this.events.push({ t: 'roar', x: b.x, y: b.y });
          for (let i = 0; i < T.boss.summon; i++) {
            const x = i % 2 ? CORRIDOR.x0 + 30 : CORRIDOR.x1 - 30;
            this.spawnEnemy(i % 4 === 3 ? 'fast' : 'n', x, this.arenaY - T.boss.arenaHalf + 150 + this.rng.range(0, 220), true);
          }
        }
        if (b.t > 1.5) this.bossNext('walk');
        break;
      case 'shake':
        stop();
        if (b.t > 0.35 && !b.done) {
          b.done = true;
          this.events.push({ t: 'shake', x: b.x, y: b.y, v: b.climbers });
          for (const m of this.minis) {
            if (m.state !== CLIMB) continue;
            const a = this.rng.range(0, Math.PI * 2);
            const d = this.rng.range(170, 300);
            const tx = Math.min(CORRIDOR.x1 - 20, Math.max(CORRIDOR.x0 + 20, b.x + Math.cos(a) * d));
            const ty = Math.min(this.arenaY + T.boss.arenaHalf - 60, Math.max(this.arenaY - T.boss.arenaHalf + 120, b.y + Math.sin(a) * d * 0.6));
            this.launch(m, tx, ty, this.rng.range(0.5, 0.8), true);
          }
        }
        if (b.t > 0.95) {
          b.shakeCd = T.boss.shakeCd;
          this.bossNext('walk');
        }
        break;
      case 'dead':
        stop();
        if (b.t > 2.6 && this.mode === 'play') {
          this.mode = 'won';
          this.events.push({ t: 'win' });
        }
        break;
    }
    b.x += b.vx * dt;
    b.y += b.vy * dt;
    b.x = Math.min(CORRIDOR.x1 - 80, Math.max(CORRIDOR.x0 + 80, b.x));
    b.y = Math.min(this.arenaY + T.boss.arenaHalf - 120, Math.max(this.arenaY - T.boss.arenaHalf + 230, b.y));
    if (Math.abs(b.vx) > 8) b.face = b.vx > 0 ? 1 : -1;
    if (b.state !== 'dead' && b.state !== 'enter' && b.jump < 20 && Math.hypot(h.x - b.x, (h.y - b.y) * 1.3) < T.boss.r + T.hero.r) {
      h.hp -= T.boss.contactDps * (1 - this.mods.armor) * dt;
      h.hurt = 0;
      if (this.frame % 20 === 0) this.events.push({ t: 'heroHit', x: h.x, y: h.y, v: 5, s: 'boss' });
    }
  }

  private bossNext(s: BossState): void {
    const b = this.boss!;
    b.state = s;
    b.t = 0;
    b.done = false;
    b.jump = 0;
    if (s === 'walk') b.walkFor = this.rng.range(2.6, 3.8);
    if (s === 'stomp') this.events.push({ t: 'stompWarn', x: b.x, y: b.y, v: T.boss.stompR });
  }

  // ------------------------------------------------------------------ cleanup

  private cleanup(): void {
    if (this.minis.some((m) => m.dead)) this.minis = this.minis.filter((m) => !m.dead);
    if (this.enemies.some((e) => e.dead)) {
      for (const m of this.minis) if (m.target && m.target.dead) { m.target = null; if (m.state === FIGHT) m.state = FOLLOW; }
      this.enemies = this.enemies.filter((e) => !e.dead);
    }
  }

  /** Snapshot for the HUD and for test runs. */
  summary() {
    return {
      fase: this.fase + 1, name: this.def.name, time: +this.time.toFixed(1), faseTime: +this.faseTime.toFixed(1),
      galera: this.minis.length, enemies: this.enemies.length, level: this.level, kills: this.stats.kills,
      lost: this.stats.lost, peak: this.stats.peak, hp: Math.round(this.hero.hp), minHp: Math.round(this.stats.minHp),
      boss: this.boss ? Math.round(this.boss.hp) : null, picked: this.picked,
    };
  }
}

export const VIEW = { W, H };
