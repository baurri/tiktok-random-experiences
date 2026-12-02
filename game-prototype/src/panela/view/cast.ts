import { Container, Graphics, Sprite } from 'pixi.js';
import type { Fx } from '../../game/view/fx.ts';
import { Pot, type PotEvent } from '../sim/pot.ts';
import { BOX, MAXIXE_ART } from '../sim/rules.ts';
import { ART, frame, type StripName } from './assets.ts';

/**
 * The two characters on the pot's rim: Quiabo Mocassim on the left of the opening and Jiló Rei,
 * the villain who throws the Maxixes in, on the right. They tell the player where the match is:
 * Jiló gets bigger and bolder as the panela heats up, holds up the next Maxixe and gloats when the
 * pile nears the line, while the Quiabo gets scared. A big fusion, a popped Maxixe or a golden
 * fusion turns it around for a moment. Presentation only: nothing here touches the Pot.
 */

export interface Mood {
  /** heat stage 0..3 */
  stage: number;
  /** 0..1: how close the pile is to the danger line (1: at it) */
  scare: number;
  /** the robot playing behind the menu: no reactions */
  calm: boolean;
  /** kid mode: a softer villain */
  kids: boolean;
}

/** where they stand (design px): feet on the front of the rim, beside the opening; slope of the rim there */
const HERO = { x: 102, y: 500, h: 176, slope: 0.3 };
const BOSS = { x: 630, y: 493, h: 180, slope: -0.3 };
const THROW = 0.3;

/** body center minus the strip's ground anchor, per frame (fraction of the standing height): keeps the body in place across poses */
const BODY: Record<StripName, number[]> = {
  hero: [0.03, 0.03, -0.065, 0.05, -0.005, -0.095, 0, 0],
  maxixe: [0, 0, 0, 0, 0, 0, 0, 0],
  bossActions: [0.215, 0.19, 0.055, -0.025, 0.205, 0.215, 0.1, -0.035],
  bossRoar: [0.22, 0.155, 0.09, 0.005],
  bossWalk: [-0.1, -0.095, -0.095, -0.1],
};

type Flip = 'big' | 'pop' | 'save';

function shadow(): Graphics {
  return new Graphics()
    .ellipse(0, 0, 46, 12).fill({ color: 0x12061a, alpha: 0.2 })
    .ellipse(0, 0, 32, 8).fill({ color: 0x12061a, alpha: 0.4 });
}

export class Cast {
  readonly layer = new Container();
  private fx: Fx;
  private heroShadow = shadow();
  private bossShadow = shadow();
  private aura = new Sprite();
  private hero = new Sprite();
  private boss = new Sprite();
  private held = new Sprite();
  private thrown = new Sprite();
  private t = 0;
  private heroPose = -1;
  private heroT = 0;
  private flip: Flip = 'big';
  private flipT = 0;
  private roarT = 0;
  private roarCD = 6;
  private throwT = -1;
  private throwIdx = -1;
  private throwFrom = { x: 0, y: 0 };
  private endT = 0;
  private bossK = 1;
  private menace = 0;
  private calm = false;

  /** calm: the robot playing behind the menu (no reactions, no Maxixe throwing) */
  constructor(fx: Fx, calm = false) {
    this.fx = fx;
    this.calm = calm;
    this.aura.texture = ART.glow;
    this.aura.anchor.set(0.5);
    this.aura.blendMode = 'add';
    this.aura.tint = 0xff2a40;
    this.aura.alpha = 0;
    for (const s of [this.held, this.thrown]) {
      s.texture = ART.pieces[MAXIXE_ART];
      s.anchor.set(0.5);
      s.visible = false;
    }
    this.heroShadow.position.set(HERO.x + 4, HERO.y + 2);
    this.heroShadow.rotation = HERO.slope;
    this.bossShadow.position.set(BOSS.x - 4, BOSS.y + 2);
    this.bossShadow.rotation = BOSS.slope;
    this.layer.addChild(this.heroShadow, this.bossShadow, this.aura, this.boss, this.held, this.hero, this.thrown);
  }

  /** the Maxixe is flying from Jiló's hands to the drop point (the drop holder waits for it) */
  get throwing(): boolean {
    return this.throwT >= 0 && this.throwT < THROW;
  }

  /** the panela got hotter: Jiló roars */
  roar(): void {
    if (this.calm) return;
    this.roarT = 1.1;
    this.roarCD = 6;
  }

  /** the Quiabo cheers and Jiló flinches, for `t` seconds */
  private turn(t: number, kind: Flip): void {
    if (this.calm) return;
    this.heroPose = 3;
    this.heroT = Math.max(this.heroT, t);
    if (this.flipT <= 0 || kind === 'big' || this.flip !== 'big') this.flip = kind;
    this.flipT = Math.max(this.flipT, t);
    this.roarT = 0;
  }

  event(e: PotEvent): void {
    switch (e.t) {
      case 'merge':
        if (e.tier >= 6 || e.gold || e.chain >= 3) this.turn(e.tier >= 6 ? 1.4 : 1, 'big');
        else if (e.tier >= 5) this.turn(0.8, 'big');
        break;
      case 'feast':
        this.turn(1.8, 'big');
        break;
      case 'pop': {
        // the popped Maxixe flies back at Jiló
        const m = ART.strips.maxixe;
        this.fx.corpse(m.frames[6], e.x, e.y, 110, m.ax, m.ay, m.stand, (BOSS.x - e.x) * 1.3 + 60, -720, 9, 0.9);
        this.turn(0.8, 'pop');
        break;
      }
      case 'save':
        this.turn(1.1, 'save');
        break;
      case 'drop':
        if (e.tier < 0 && !this.calm) { this.heroPose = 4; this.heroT = Math.max(this.heroT, 0.7); }
        break;
    }
  }

  update(p: Pot, dt: number, mood: Mood): void {
    this.calm = mood.calm;
    this.t += dt;
    this.heroT -= dt;
    this.flipT -= dt;
    this.roarT -= dt;
    if (p.done) this.endT += dt;

    // the Maxixe: held up while it is the next piece, thrown in when it becomes the current one
    // (not behind the menu: there Jiló just stands around)
    const cur = p.current;
    const holding = !p.done && !mood.calm && p.next?.tier === -1;
    if (!p.done && !mood.calm && cur?.tier === -1 && this.throwIdx !== p.index) {
      this.throwIdx = p.index;
      this.throwT = 0;
      this.throwFrom = { x: this.held.x, y: this.held.y };
      if (!this.held.visible) this.throwFrom = { x: BOSS.x - 20, y: BOSS.y - BOSS.h * 1.2 };
    }
    if (this.throwT >= 0) this.throwT += dt;
    const danger = p.danger > 0;
    this.menace = mood.calm ? 0 : Math.min(1, 0.16 * mood.stage + 0.5 * mood.scare + (holding || cur?.tier === -1 ? 0.2 : 0) + (danger ? 0.3 : 0));
    if (!mood.calm && mood.stage >= 2 && !p.done) {
      this.roarCD -= dt;
      if (this.roarCD <= 0) { this.roarT = 1; this.roarCD = mood.stage >= 3 ? 3.6 : 7; }
    }

    this.drawHero(p, mood);
    this.drawBoss(p, dt, mood, holding);
    this.drawMaxixe(p, holding);
  }

  private drawHero(p: Pot, mood: Mood): void {
    const t = this.t;
    const h = HERO.h;
    let pose: number;
    let hop = 0;
    let dx = 0;
    let rot = 0;
    if (p.overflow) {
      // knocked back, then flat on the rim
      const u = Math.min(1, this.endT / 0.55);
      pose = u < 1 ? 6 : 7;
      dx = -26 * u;
      hop = u < 1 ? Math.sin(u * Math.PI) * 34 : -4;
      rot = u < 1 ? -0.5 * u : HERO.slope;
    } else if (p.complete) {
      pose = 3;
      hop = this.endT < 2.6 ? Math.abs(Math.sin(this.endT * 7.5)) * 30 : Math.max(0, Math.sin(this.endT * 4)) * 14;
    } else if (this.heroT > 0 && this.heroPose >= 0) {
      pose = this.heroPose;
      if (pose === 3) hop = Math.abs(Math.sin(this.heroT * 9)) * 26;
    } else if (!mood.calm && p.danger > 0) {
      pose = 5;
      dx = Math.sin(t * 46) * 2.5;
    } else if (!mood.calm && mood.scare > 0.45) {
      // close to the line: arms out, wobbling on the rim
      pose = 4;
      rot = Math.sin(t * 5.5) * 0.07 * mood.scare;
    } else if (!mood.calm && p.current?.tier === -1) pose = 4;
    else pose = Math.floor(t * 2) % 2;
    frame(this.hero, ART.strips.hero, pose, h);
    this.hero.position.set(HERO.x - BODY.hero[pose] * h + dx, HERO.y - hop + (pose <= 1 ? Math.sin(t * 4) * 1.5 : 0));
    this.hero.rotation = rot;
    const air = Math.max(0, hop) / 90;
    this.heroShadow.scale.set(Math.max(0.45, 1 - air), Math.max(0.45, 1 - air));
    this.heroShadow.alpha = Math.max(0.4, 1 - air);
  }

  private drawBoss(p: Pot, dt: number, mood: Mood, holding: boolean): void {
    const t = this.t;
    const S = ART.strips;
    let key: StripName = 'bossActions';
    let f = 3;
    let dy = 0;
    let dx = 0;
    let rot = 0;
    let breathe = 0.012;
    let target = mood.kids ? 1 + 0.02 * mood.stage : 1 + 0.04 * mood.stage + 0.06 * this.menace;
    if (p.complete) {
      // beaten: the crown flies, then dizzy
      if (this.endT < 0.6) { f = 6; dx = Math.sin(t * 50) * 3; } else { f = 7; rot = Math.sin(t * 2.6) * 0.06; }
      target = 0.94;
      breathe = 0;
    } else if (p.overflow) {
      // won: laughs, then arms crossed
      if (this.endT < 1.5) { key = 'bossRoar'; f = Math.floor(t * 6) % 2 ? 3 : 2; } else { key = 'bossWalk'; f = 1; }
      target += 0.06;
    } else if (this.flipT > 0) {
      if (this.flip === 'pop') { f = Math.floor(t * 11) % 2 ? 5 : 4; dx = Math.sin(t * 60) * 3; } else if (this.flip === 'save') f = 2;
      else { f = 6; dx = Math.sin(t * 50) * 2.5; }
      target = 0.93;
      breathe = 0;
    } else if (this.throwing) {
      f = 1;
      dy = -Math.sin((this.throwT / THROW) * Math.PI) * 14;
    } else if (holding) {
      key = 'bossRoar';
      f = 2;
      dy = Math.sin(t * 7) * 2;
    } else if (this.roarT > 0) {
      key = 'bossRoar';
      f = this.roarT > 0.8 ? 1 : this.roarT > 0.25 ? 2 : 3;
      dx = this.roarT > 0.25 && this.roarT < 0.8 ? Math.sin(t * 40) * 2 : 0;
    } else if (!mood.calm && p.danger > 0) {
      // the pile is over the line: laughing
      key = 'bossRoar';
      f = Math.floor(t * 4.5) % 2 ? 3 : 1;
    } else if (!mood.calm && (mood.scare > 0.55 || p.current?.tier === -1)) {
      key = 'bossWalk';
      f = Math.floor(t * 1.8) % 2 ? 3 : 1;
    } else if (mood.calm || mood.stage === 0) f = 3;
    else if (mood.stage === 1) { key = 'bossWalk'; f = Math.floor(t * 1.8) % 2 ? 3 : 1; }
    else { f = 0; breathe = mood.stage >= 3 ? 0.028 : 0.02; }
    this.bossK += (target - this.bossK) * Math.min(1, dt * 4);
    const h = BOSS.h * this.bossK;
    frame(this.boss, S[key], f, h, -1);
    const k = this.boss.scale.y;
    this.boss.scale.y = k * (1 + Math.sin(t * (mood.stage >= 2 ? 5 : 2.6)) * breathe);
    this.boss.position.set(BOSS.x + BODY[key][f] * h + dx, BOSS.y + dy);
    this.boss.rotation = rot;
    // a red glow behind him when he is winning
    const glow = mood.kids || p.complete ? 0 : Math.max(0, this.menace - 0.3) / 0.7;
    this.aura.alpha += (glow * 0.55 * (0.85 + 0.15 * Math.sin(t * 5)) - this.aura.alpha) * Math.min(1, dt * 8);
    this.aura.position.set(BOSS.x - 6, BOSS.y - h * 0.55);
    this.aura.width = h * 1.9;
    this.aura.height = h * 1.7;
    const air = Math.max(0, -dy) / 90;
    this.bossShadow.scale.set(this.bossK * (1.08 - air), this.bossK * (1.08 - air));
  }

  private drawMaxixe(p: Pot, holding: boolean): void {
    const t = this.t;
    const d = Pot.radius(-1) * 2 * 1.08;
    // over Jiló's head while it is the next piece
    this.held.visible = holding && !this.throwing;
    if (this.held.visible) {
      const h = BOSS.h * this.bossK;
      this.held.width = this.held.height = d * 1.1;
      this.held.position.set(BOSS.x - 0.06 * h, BOSS.y - h * 1.15 + Math.sin(t * 7) * 3);
      this.held.rotation = Math.sin(t * 3) * 0.12;
    }
    // thrown into the drop holder
    this.thrown.visible = this.throwing;
    if (this.thrown.visible) {
      const u = this.throwT / THROW;
      const tx = p.dropX;
      const ty = BOX.top - Pot.radius(-1) - 6;
      this.thrown.width = this.thrown.height = d * (1.1 - 0.1 * u);
      this.thrown.position.set(this.throwFrom.x + (tx - this.throwFrom.x) * u, this.throwFrom.y + (ty - this.throwFrom.y) * u - Math.sin(u * Math.PI) * 90);
      this.thrown.rotation = -u * 7;
    }
  }
}
