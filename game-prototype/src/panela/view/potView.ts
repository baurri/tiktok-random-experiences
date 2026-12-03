import { BitmapText, Container, Graphics, Sprite, type Renderer } from 'pixi.js';
import { FONT, Fx } from '../../game/view/fx.ts';
import { Pot, type PotEvent } from '../sim/pot.ts';
import { BOX, H, MAXIXE_ART, POT, R, TOP, W } from '../sim/rules.ts';
import { THEME, hexColor } from '../themes.ts';
import { ART } from './assets.ts';
import { Cast } from './cast.ts';
import { Goo, MAXIXE_SLIME, OKRA_SLIME, SLIME, lessMotion, type Fusion } from './goo.ts';
import { BURNER_AREA, Heat, heatMarks, heatStage, mix } from './heat.ts';
import { Hourglass, sandColor } from './hourglass.ts';
import { LidView } from './lid.ts';

/**
 * Draws a Pot: the day's scene (the kitchen by default, see themes.ts), pot on the stove with live
 * flames, pieces with faces, aim guide, the danger line, the HUD (score, ladder, next piece) and two
 * characters on the pot's rim (Quiabo Mocassim and Jiló Rei, see cast.ts). The match heats up in
 * stages (heat.ts): bigger flames, steam and bubbles, a banner at each new stage and, in the Panela
 * do Dia, a countdown of the last pieces. The live game and the 15 s clip use this same view, so the
 * clip looks exactly like the game. Nothing here changes the Pot (replays stay identical): fusions
 * happen at once in the Pot, and the slime that replays them (goo.ts) only changes how the pieces look.
 * The held piece has an hourglass beside it (hourglass.ts) when the Pot's per-piece timer is on.
 * In the solo modes the danger line is the pressure-cooker lid (lid.ts), drawn where the Pot has it;
 * with the baba do quiabo experiment, slime strands tie the equal pieces (goo.ts draws them).
 */

export const PLAYER_COLORS = [0xffd23f, 0xff6fb5];
const SHOUT = ['', '', '', '', '', '', 'MINI QUIABO!', 'QUIABO MOCASSIM!', 'LENDÁRIO!'];
const STAGE_TEXT = ['', 'ESQUENTANDO!', 'FERVENDO!', 'FOGO MÁXIMO!'];
const STAGE_COLOR = [0xffffff, 0xf59b1c, 0xf2622a, 0xe0283c];
/** stage banners sit over the ladder for a moment (clear of the characters on the rim) */
const BANNER_Y = 192;
/** bubbles per second inside the pot at each heat stage */
const BUBBLES = [0.5, 2, 4.5, 7.5];

/** what the view asks the game to play: the heat stage (music), Jiló's roar, a countdown tick, the
 *  hourglass's soft tick in the final stretch (n: 0, 1, 2 at 1.5, 1 and 0.5 s left) */
export type ViewCue = { t: 'stage'; stage: number } | { t: 'roar' } | { t: 'tick'; left: number } | { t: 'clock'; n: number };

export interface HudInfo {
  /** "PANELA DO DIA #1", "PANELA LIVRE"... */
  label: string;
  /** two-player names */
  names?: [string, string];
  /** challenge: the score to beat */
  target?: { score: number } | null;
  /** clip: the brand and the link at the bottom */
  brand?: { link: string };
  /** the robot playing behind the menu: low flame, no banners, no reactions, no cues */
  calm?: boolean;
  /** kid mode: a softer villain (no red glow, no roar) */
  kids?: boolean;
  /** sound for what only the view knows about (music intensity, roar, countdown) */
  cue?: (c: ViewCue) => void;
  /** a special piece whose outfit of the day the player has not seen yet: a silhouette in the ladder */
  secret?: (tier: number) => boolean;
}

let warmed = false;
/**
 * The shared font atlas gets its space first, before any other text. Pixi 8.6's dynamic bitmap font
 * forgets the row height between calls: a new space that wraps to the next row at the start of a call
 * stays on the same row, and the next glyphs are painted over older ones (the HUD then read "Tpçoxiл"
 * for "TREINO" after the one-word tutorial captions). With the space added once, at the top left of
 * the first page, no later call ever brings a new space.
 */
function warmFont(): void {
  if (warmed) return;
  warmed = true;
  const t = new BitmapText({ text: ' ', style: { fontFamily: FONT, fontSize: 64, fill: '#ffffff', stroke: { color: '#1b0d26', width: 10, join: 'round' } } });
  void t.width;   // measuring adds its characters to the atlas
  t.destroy();
}

function txt(size: number, color = 0xffffff): BitmapText {
  // same style as the effects text, so every label shares one font atlas; size and color by scale/tint
  warmFont();
  const t = new BitmapText({ text: '', style: { fontFamily: FONT, fontSize: 64, fill: '#ffffff', stroke: { color: '#1b0d26', width: 10, join: 'round' } } });
  t.scale.set(size / 64);
  t.tint = color;
  t.anchor.set(0.5);
  return t;
}

interface PieceSprite {
  sp: Sprite;
  glow: Sprite | null;
  tier: number;
  gold: boolean;
  /** the fusion this piece was born from, while it forms (valid while form.serial === formN) */
  form: Fusion | null;
  formN: number;
  /** already shown fusing into a new piece (hidden until the view removes it) */
  gone: boolean;
}

export class PotView {
  readonly root = new Container();
  readonly fx: Fx;
  private info: HudInfo;
  private back = new Graphics();
  private scene: Sprite | null = null;
  private heat = new Heat(THEME.flames);
  private cast: Cast;
  private pot = new Sprite();
  /** with a tinted pot: an untinted copy of its painted burner */
  private burner: Container | null = null;
  private ring = mix(0xffffff, hexColor(THEME.accent), 0.45);
  private glowLayer = new Container();
  private pieceLayer = new Container();
  private lines = new Graphics();
  private holder = new Sprite();
  private holderGlow = new Sprite();
  /** the held piece's timer */
  readonly hourglass = new Hourglass();
  /** the pressure lid (solo modes) */
  readonly lid = new LidView();
  /** the tutorial's ghost drop hides the held piece for a moment (0..1) */
  holdAlpha = 1;
  private hud = new Container();
  private panels = new Graphics();
  private label = txt(24);
  private score = txt(62, 0xffd23f);
  private sub = txt(24, 0xe6d8f5);
  private nextBg = new Graphics();
  private nextSp = new Sprite();
  private nextLabel = txt(20);
  private ladder: Sprite[] = [];
  private duoName: BitmapText[] = [txt(26), txt(26)];
  private duoScore: BitmapText[] = [txt(44), txt(44)];
  private brand: BitmapText[] = [];
  private banner = new Container();
  private bannerBg = new Graphics();
  private bannerText = txt(50);
  private bannerT = -1;
  private bannerLen = 1.9;
  private count = txt(112, 0xffd23f);
  private countT = -1;
  private sprites = new Map<number, PieceSprite>();
  /** slime and seeds (fusions, explosions) */
  private goo = new Goo();
  /** pieces born from a fusion this frame, waiting for their sprite (id → fusion) */
  private forming = new Map<number, Fusion>();
  /** a finger (or the mouse button) is down, aiming: the guide brightens and the piece holds still */
  aiming = false;
  private aimK = 0;
  private time = 0;
  private oy = 0;
  private shown = 0;
  private shownDuo = [0, 0];
  private marks: [number, number, number] | null = null;
  private stage = -1;
  private lastLeft: number | null = null;
  private fill = 0;
  private subPulse = 0;

  constructor(renderer: Renderer, info: HudInfo) {
    this.info = info;
    this.fx = new Fx(renderer);
    this.cast = new Cast(this.fx, !!info.calm);
    if (ART.scene) this.scene = new Sprite(ART.scene);
    this.pot.texture = ART.pot;
    this.pot.position.set(POT.x, POT.y);
    this.pot.scale.set(POT.scale);
    if (THEME.potTint !== null) {
      // the theme's pot color is a multiply tint; the gas burner painted under the pot keeps its own
      this.pot.tint = THEME.potTint;
      const copy = new Sprite(ART.pot);
      const mask = new Graphics().poly(BURNER_AREA).fill(0xffffff);
      copy.mask = mask;
      this.burner = new Container();
      this.burner.addChild(copy, mask);
      this.burner.position.set(POT.x, POT.y);
      this.burner.scale.set(POT.scale);
    }
    this.holder.anchor.set(0.5);
    this.holderGlow.texture = ART.glow;
    this.holderGlow.anchor.set(0.5);
    this.holderGlow.blendMode = 'add';
    this.nextSp.anchor.set(0.5);
    this.nextLabel.text = 'próxima';
    for (let t = 0; t <= TOP; t++) {
      const s = new Sprite(ART.pieces[t]);
      s.anchor.set(0.5);
      s.width = s.height = 44;
      s.position.set(144 + t * 54, 166);
      this.ladder.push(s);
    }
    const duo = !!info.names;
    this.hud.addChild(this.panels, this.label, this.score, this.sub, this.nextBg, this.nextSp, this.nextLabel, ...this.ladder);
    if (duo) {
      this.hud.addChild(...this.duoName, ...this.duoScore);
      this.score.visible = false;
    }
    if (info.brand) {
      const a = txt(54, 0xffd23f);
      a.text = 'PANELA DO QUIABO';
      a.position.set(W / 2, H - 108);
      const b = txt(30, 0xffffff);
      b.text = info.brand.link;
      b.position.set(W / 2, H - 52);
      this.brand.push(a, b);
    }
    this.banner.addChild(this.bannerBg, this.bannerText);
    this.banner.position.set(W / 2, BANNER_Y);
    this.banner.visible = false;
    this.count.position.set(W / 2, 336);
    this.count.visible = false;
    this.root.addChild(this.back, ...(this.scene ? [this.scene] : []), this.pot, ...(this.burner ? [this.burner] : []), this.heat.under, this.lid.layer,
      this.glowLayer, this.pieceLayer, this.goo.layer, this.lid.shadow, this.lines, this.heat.steam, this.lid.steam, this.holderGlow, this.holder, this.hourglass.layer, this.cast.layer, this.hud, this.banner,
      this.count, this.fx.layer, this.fx.textLayer, ...this.brand);
    this.setSize(H);
  }

  setSize(vh: number): void {
    this.oy = (vh - H) / 2;
    this.back.clear().rect(-200, -this.oy - 10, W + 400, vh + 20).fill('#2a1028');
    if (this.scene) {
      // cover the whole screen, keeping the picture's proportions
      const k = Math.max(1, vh / H);
      this.scene.width = W * k;
      this.scene.height = H * k;
      this.scene.position.set((W - W * k) / 2, -this.oy);
    }
  }

  reset(): void {
    for (const e of this.sprites.values()) { e.sp.destroy(); e.glow?.destroy(); }
    this.sprites.clear();
    this.goo.clear();
    this.forming.clear();
    this.shown = 0;
    this.shownDuo = [0, 0];
    this.marks = null;
    this.stage = -1;
    this.lastLeft = null;
    this.bannerT = -1;
    this.countT = -1;
    this.hourglass.reset();
    this.lid.reset();
  }

  /** the robot playing behind the menu has no score, ladder or next piece */
  showHud(on: boolean): void {
    this.hud.visible = on;
  }

  /** show the current score at once (a replay that starts in the middle) */
  snap(p: Pot): void {
    this.shown = p.score;
    this.shownDuo = [...p.scores];
  }

  private cue(c: ViewCue): void {
    if (!this.info.calm) this.info.cue?.(c);
  }

  /** a fusion (or a feast) seen in this frame's events: the two old sprites burst as slime and the
   *  piece born from it forms as a slime bubble (goo.ts). Only the drawing changes. */
  private fuse(x: number, y: number, from: number, to: number, gold: boolean, p: Pot, alive: Set<number>, n = 2): void {
    // the pieces that fused (two; a baba group: n): the Pot already removed them, their sprites are still here
    const r0 = Pot.radius(from);
    const near: { s: PieceSprite; d: number }[] = [];
    const reach = n > 2 ? r0 * (1.4 + n * 0.9) + 40 : r0 * 2.6 + 24;
    for (const [id, s] of this.sprites) {
      if (s.tier !== from || s.gone || alive.has(id)) continue;
      const d = Math.hypot(s.sp.x - x, s.sp.y - y);
      if (d <= reach) near.push({ s, d });
    }
    near.sort((u, v) => u.d - v.d);
    const olds = near.slice(0, n).map((o) => o.s);
    const a = olds[0] ?? null;
    const b = olds[1] ?? null;
    for (const s of olds) {
      s.gone = true;
      s.sp.visible = false;
      if (s.glow) s.glow.visible = false;
      if (s.form) { if (s.form.serial === s.formN) this.goo.end(s.form); s.form = null; }
    }
    // a baba group: the others burst as slime where they were, toward the new piece
    for (const s of olds.slice(2)) this.goo.groupBurst(s.sp.x, s.sp.y, r0, from, s.gold, x, y);
    const f = this.goo.fusion({
      ax: a ? a.sp.x : x - r0 * 0.9, ay: a ? a.sp.y : y, ra: a ? a.sp.rotation : 0, goldA: a ? a.gold : gold,
      bx: b ? b.sp.x : x + r0 * 0.9, by: b ? b.sp.y : y, rb: b ? b.sp.rotation : 0, goldB: b ? b.gold : false,
      from, to, gold, x, y,
    });
    if (!f || to < 0) return;
    // the piece born from it (its sprite is made in render)
    let born: number | null = null;
    let dn = Pot.radius(to) + 40;
    for (const q of p.pieces) {
      if (q.tier !== to || this.sprites.has(q.id) || this.forming.has(q.id)) continue;
      const d = Math.hypot(q.x - x, q.y - y);
      if (d < dn) { dn = d; born = q.id; }
    }
    if (born !== null) {
      this.forming.set(born, f);
      this.goo.bind(f);
    }
  }

  /** effects and character reactions for this frame's events */
  consume(events: PotEvent[], p: Pot): void {
    const fx = this.fx;
    const calm = lessMotion();
    const shake = calm ? 0.3 : 1;
    let alive: Set<number> | null = null;
    // the big words sit in the pot's opening; with the lid high they move up over it, clear of the held
    // piece hanging under it
    const up = p.lid ? Math.max(0, BOX.top + 178 - (p.lidY - 30)) : 0;
    for (const e of events) {
      this.cast.event(e);
      switch (e.t) {
        case 'merge': {
          const r = Pot.radius(e.tier);
          const n = e.n ?? 2;
          this.fuse(e.x, e.y, e.from ?? e.tier - 1, e.tier, e.gold, p, alive ??= new Set(p.pieces.map((q) => q.id)), n);
          // baba: a group of 3+ fused at once (5+: two steps up)
          if (n >= 5) {
            fx.text(W / 2, BOX.top + 70 - up, 'BABA COMBO!', '#c4e47e', 62, 1.6, -30);
            fx.shake(0.35 * shake);
          } else if (n > 2) fx.text(e.x, e.y + r + 12, `BABA x${n}`, '#c4e47e', 32, 0.9, -50);
          if (calm) fx.ring(e.x, e.y, r * 0.6, r * 1.4, e.gold ? 0xffd23f : 0xffffff, 0.35, 1);
          // above the new piece, so its slime bubble shows
          fx.text(e.x, e.y - r * 0.8, `+${e.pts}`, e.gold ? '#ffd23f' : '#ffffff', 30 + Math.min(20, e.pts / 3), 0.8, -70);
          if (e.tier >= 6) {
            fx.text(W / 2, BOX.top + 120 - up, SHOUT[e.tier], '#ffd23f', 46 + (e.tier - 6) * 8, 1.3, -40);
            fx.shake((0.18 + (e.tier - 6) * 0.15) * shake);
            // the first time today: the special in the day's outfit
            if (this.info.secret?.(e.tier)) fx.text(W / 2, BOX.top + 178 - up, 'ROUPA NOVA!', THEME.accent, 36, 1.5, -40);
          }
          if (e.chain >= 2) fx.text(e.x, e.y - r - 34, `COMBO x${e.chain}`, '#ff8fd0', 34 + Math.min(4, e.chain) * 3, 0.9, -80);
          if (e.gold) {
            fx.text(e.x, e.y + r + 10, 'DOURADO x2', '#ffd23f', 30, 1, -50);
            fx.burst(e.x, e.y, 18, [0xffd23f, 0xfff3b0], 260, 0.8, 6);
          }
          if (e.tier === TOP) {
            fx.burst(e.x, e.y, 70, [0xffd23f, 0xffffff, 0xff5fa8], 560, 1.3, 9);
            this.goo.seeds(e.x, e.y, 26, 480);
          }
          break;
        }
        case 'feast':
          // the slime and seeds come when the two Lendários meet (goo.ts)
          this.fuse(e.x, e.y, TOP, -1, false, p, alive ??= new Set(p.pieces.map((q) => q.id)));
          fx.burst(e.x, e.y, 90, [0xffd23f, 0xffffff, 0xff5fa8, 0x7dff9a], 700, 1.6, 10);
          fx.text(W / 2, BOX.top + 140 - up, 'BANQUETE!', '#ffd23f', 76, 1.8, -30);
          fx.shake(0.7 * shake);
          break;
        case 'link':
          // baba: two equal pieces tied by a strand
          this.goo.splash(e.x, e.y, 3, SLIME[e.tier], 90, 4, 0.2);
          break;
        case 'snap':
          // baba: a strand pulled too far snaps
          this.goo.splash(e.x, e.y, 5, SLIME[e.tier], 200, 5, 0.3);
          break;
        case 'pop':
          fx.puff(e.x, e.y, 6, 16);
          this.goo.seeds(e.x, e.y, 11, 330);
          this.goo.splash(e.x, e.y, 5, MAXIXE_SLIME, 230, 6);
          fx.text(e.x, e.y - 30, `POF! +${e.pts}`, '#9be15d', 34, 0.8);
          break;
        case 'danger':
          // over the lid's valve, or just over the line
          fx.text(W / 2, p.line - (p.lid ? 150 : 40), 'CUIDADO!', '#ff4d5e', 44, 0.9, -30);
          break;
        case 'lid':
          this.lid.event(e);
          // a big push: the pressure cooker whistles
          if (e.k === 'push' && e.tier >= 6) fx.text(this.lid.tip.x, this.lid.tip.y - 40, e.tier >= TOP ? 'PIIIII!' : 'PIII!', '#ffffff', 40 + (e.tier - 6) * 6, 1, -90);
          break;
        case 'timeout': {
          // the hourglass ran out: the piece drops by itself, a puff of sand from the glass
          const hg = this.hourglass.spot;
          const x = hg.on ? hg.x : e.x;
          const y = hg.on ? hg.y : e.y;
          fx.text(x, y - 18, 'TEMPO!', '#ffb02e', 34, 0.8, -30);
          fx.burst(x, y + 10, calm ? 4 : 10, [sandColor(1), sandColor(0.5)], 150, 0.5, 4, 300);
          break;
        }
        case 'save':
          fx.text(W / 2, BOX.top + 160 - up, 'UFA!', '#7dff9a', 70, 1.1, -40);
          break;
        case 'over': {
          // the panela boils over: okra slime and seeds jump out of the piece that stayed above the line
          let top: { x: number; y: number } = { x: W / 2, y: p.line };
          let ty = Infinity;
          for (const q of p.pieces) if (q.y - q.r < ty) { ty = q.y - q.r; top = q; }
          this.goo.seeds(top.x, ty, 30, 520, 0.7);
          this.goo.splash(top.x, ty, 9, OKRA_SLIME, 340, 8, 0.8);
          // with the lid: the pressure cooker whistles (its steam jet comes with the 'lid' burst event);
          // one word, as the Galera's "QUEIMOU!"
          if (p.lid) fx.text(W / 2, BOX.top + 150, 'APITOU!', '#ff4d5e', 76, 2.2, -10);
          else fx.text(W / 2, BOX.top + 150, 'TRANSBORDOU!', '#ff4d5e', 66, 2.2, -10);
          fx.shake(0.6 * shake);
          this.hideBanner();
          break;
        }
        case 'complete':
          fx.text(W / 2, BOX.top + 150, 'COMPLETA!', '#7dff9a', 70, 2.2, -10);
          fx.burst(W / 2, BOX.top + 150, 60, [0xffd23f, 0x7dff9a, 0xffffff], 500, 1.2, 8);
          this.goo.seeds(W / 2, BOX.top + 150, 22, 460);
          this.hideBanner();
          break;
      }
    }
  }

  /** landing point of the current piece (first contact on a straight fall) */
  private landing(p: Pot, r: number): number {
    let y = BOX.bottom - r;
    for (const q of p.pieces) {
      const dx = q.x - p.dropX;
      const rr = r + q.r;
      if (Math.abs(dx) >= rr) continue;
      y = Math.min(y, q.y - Math.sqrt(rr * rr - dx * dx));
    }
    return y;
  }

  render(p: Pot, dt: number): void {
    this.time += dt;
    const t = this.time;
    this.fx.update(dt);
    this.goo.update(dt);
    this.root.position.set(this.fx.shakeX, this.oy + this.fx.shakeY);

    // how hot the panela is, and how close the pile is to the line
    const calm = !!this.info.calm;
    const marks = (this.marks ??= heatMarks(p));
    const stage = calm ? 0 : heatStage(p, marks);
    this.stageChange(p, stage);
    let top = BOX.bottom;
    for (const q of p.pieces) if (q.age > 1) top = Math.min(top, q.y - q.r);
    this.fill += ((BOX.bottom - top) / (BOX.bottom - p.line) - this.fill) * Math.min(1, dt * 3);
    const scare = p.done ? 0 : p.danger > 0 ? 1 : Math.max(0, Math.min(1, (this.fill - 0.72) / 0.24));
    const prog = Math.min(1, p.index / (marks[2] + 10));
    // a completed panela cools down; an overflowed one stays on full fire
    const cool = calm || p.complete;
    const heat = cool ? 0.08 : Math.min(1.25, 0.22 * stage + 0.25 * prog + 0.3 * scare);
    // with the lid, the boiling steam comes out of its valve and the bubbles stay under it
    this.heat.vent = p.lid ? this.lid.tip : null;
    this.heat.ceiling = p.lid ? p.lidY + 12 : null;
    this.heat.update(dt, heat, cool ? 0 : p.danger > 0 ? 1 : scare * 0.4, cool ? 0 : BUBBLES[stage] + 3 * scare);

    // pieces
    const seen = new Set<number>();
    for (const q of p.pieces) {
      seen.add(q.id);
      let e = this.sprites.get(q.id);
      if (!e) {
        const sp = new Sprite(ART.pieces[q.tier < 0 ? MAXIXE_ART : q.tier]);
        sp.anchor.set(0.5);
        let glow: Sprite | null = null;
        if (q.gold) {
          if (q.tier < TOP) sp.tint = 0xffe7a0;
          glow = new Sprite(ART.glow);
          glow.anchor.set(0.5);
          glow.tint = 0xffc83a;
          glow.blendMode = 'add';
          this.glowLayer.addChild(glow);
        }
        this.pieceLayer.addChild(sp);
        const form = this.forming.get(q.id) ?? null;
        e = { sp, glow, tier: q.tier, gold: q.gold, form, formN: form ? form.serial : 0, gone: false };
        this.sprites.set(q.id, e);
      }
      const born = Math.min(1, q.age / 0.18);
      const pop = q.age < 0.25 ? 1 + 0.25 * Math.sin((q.age / 0.25) * Math.PI) : 1;
      const vy = q.y - q.py;
      const stretch = Math.min(0.14, Math.max(0, vy) * 0.02);
      const d = q.r * 2 * 1.08 * pop * (0.6 + 0.4 * born);
      const rot = (q.x - q.px) * 0.02 + Math.sin(t * 2 + q.id) * 0.04;
      // born from a fusion: hidden behind its slime bubble, then a jelly wobble (goo.ts)
      let fa = 1;
      let kx = 1;
      let ky = 1;
      const f = e.form;
      if (f) {
        if (f.on && f.serial === e.formN) {
          f.track(q.x, q.y, rot);
          fa = f.sa;
          kx = f.sx;
          ky = f.sy;
        } else e.form = null;
      }
      e.sp.width = d * kx * (1 - stretch * 0.5);
      e.sp.height = d * ky * (1 + stretch);
      e.sp.position.set(q.x, q.y);
      e.sp.rotation = rot;
      e.sp.alpha = fa;
      if (e.glow) {
        e.glow.position.set(q.x, q.y);
        e.glow.width = e.glow.height = q.r * 3.4 * (1 + 0.08 * Math.sin(t * 5 + q.id));
        e.glow.alpha = (0.55 + 0.25 * Math.sin(t * 4 + q.id)) * fa;
        if (Math.random() < dt * 3) this.fx.burst(q.x + (Math.random() - 0.5) * q.r, q.y + (Math.random() - 0.5) * q.r, 1, [0xfff3b0], 40, 0.5, 5, -40);
      }
    }
    this.forming.clear();
    for (const [id, e] of this.sprites) {
      if (seen.has(id)) continue;
      if (e.form && e.form.serial === e.formN) this.goo.end(e.form);
      e.sp.destroy();
      e.glow?.destroy();
      this.sprites.delete(id);
    }

    // danger line (the lid, in the solo modes), warning arcs and aim guide
    const g = this.lines.clear();
    const line = p.line;
    const near = p.pieces.some((q) => q.age > 1.2 && q.y - q.r < (p.lid ? p.ceilAt(q.x) : line) + 40);
    this.lid.update(p, dt, p.danger > 0 ? Math.min(1, p.danger / R.overTime) : 0, near && !p.done);
    if (!p.lid) {
      const lineColor = p.danger > 0 ? 0xff4d5e : near ? 0xffd23f : 0xffffff;
      const lineAlpha = p.danger > 0 ? 0.55 + 0.45 * Math.sin(t * 14) : near ? 0.6 : 0.28;
      for (let x = BOX.x0 + 4; x < BOX.x1 - 4; x += 26) g.moveTo(x, line).lineTo(Math.min(x + 14, BOX.x1 - 4), line);
      g.stroke({ width: 4, color: lineColor, alpha: lineAlpha });
    }
    if (p.danger > 0) {
      const u = Math.min(1, p.danger / R.overTime);
      for (const q of p.pieces) {
        if (q.age <= 1.2 || !p.overLine(q)) continue;
        g.arc(q.x, q.y, q.r + 8, -Math.PI / 2, -Math.PI / 2 + u * Math.PI * 2).stroke({ width: 6, color: 0xff4d5e, alpha: 0.9 });
      }
    }
    // baba: the slime strands between tied pieces (behind them)
    this.goo.strands(p);
    const cur = p.current;
    const live = cur !== null && !p.done;
    // a Maxixe in flight from Jiló's hands: the holder shows it when it lands
    const landing = this.cast.throwing;
    this.holder.visible = live && !landing;
    this.holderGlow.visible = live && !landing && !!cur?.gold;
    // while a finger is down the piece holds still, a bit bigger, and its landing guide brightens
    this.aimK += ((this.aiming && live ? 1 : 0) - this.aimK) * Math.min(1, dt * 14);
    const k = this.aimK;
    if (live && cur) {
      const r = Pot.radius(cur.tier);
      // just under the lid (solo modes), or above the rim
      const y = p.holdY(r);
      const land = this.landing(p, r);
      const duoColor = this.info.names ? PLAYER_COLORS[p.turn] : 0xffffff;
      for (let yy = y + r + 8; yy < land - 4; yy += 22) g.moveTo(p.dropX, yy).lineTo(p.dropX, Math.min(yy + 10, land - 4));
      g.stroke({ width: 3 + k, color: duoColor, alpha: 0.45 + 0.3 * k });
      g.circle(p.dropX, land, r).stroke({ width: 3 + k, color: duoColor, alpha: p.cooldown > 0 ? 0.08 + 0.1 * k : 0.22 + 0.25 * k });
      if (this.info.names) g.circle(p.dropX, y, r + 10).stroke({ width: 6, color: duoColor, alpha: 0.95 });
      this.holder.texture = ART.pieces[cur.tier < 0 ? MAXIXE_ART : cur.tier];
      this.holder.tint = cur.gold && cur.tier < TOP ? 0xffe7a0 : 0xffffff;
      this.holder.width = this.holder.height = r * 2.16 * (1 + 0.06 * k);
      this.holder.position.set(p.dropX, y + Math.sin(t * 5) * 3 * (1 - k));
      this.holder.alpha = (p.cooldown > 0 ? 0.35 : 1) * this.holdAlpha;
      this.holderGlow.position.copyFrom(this.holder.position);
      this.holderGlow.tint = 0xffc83a;
      this.holderGlow.width = this.holderGlow.height = r * 3.6;
      this.holderGlow.alpha = 0.6 * this.holdAlpha;
    }
    // the hourglass beside the held piece (the fuse ring sits outside the two-player ring)
    const hr = Pot.radius(cur ? cur.tier : 0);
    const tick = this.hourglass.update(p, dt, p.dropX, p.holdY(hr), hr, live && !calm, stage, hr + (this.info.names ? 21 : 10));
    if (tick >= 0) this.cue({ t: 'clock', n: tick });

    this.renderHud(p, dt);
    this.cast.update(p, dt, { stage, scare, calm, kids: !!this.info.kids });
    this.renderBanner(dt);
  }

  /** a new heat stage: banner, Jiló roars, the music changes; the last pieces of a numbered panela count down */
  private stageChange(p: Pot, stage: number): void {
    if (this.stage < 0) {
      // first frame (a replay may start in the middle): no banner
      this.stage = stage;
      this.lastLeft = p.left;
      this.cue({ t: 'stage', stage });
      return;
    }
    if (stage !== this.stage) {
      const up = stage > this.stage;
      this.stage = stage;
      this.cue({ t: 'stage', stage });
      if (up && !p.done) {
        this.showBanner(stage === 3 && p.left !== null ? `ÚLTIMAS ${p.left} PEÇAS!` : STAGE_TEXT[stage], STAGE_COLOR[stage]);
        this.cast.roar();
        if (!this.info.kids) { this.cue({ t: 'roar' }); this.fx.shake((0.1 + 0.05 * stage) * (lessMotion() ? 0.3 : 1)); }
      }
    }
    const left = p.left;
    if (!this.info.calm && left !== null && this.lastLeft !== null && left < this.lastLeft && !p.done) {
      if (left === 1) {
        this.showBanner('ÚLTIMA PEÇA!', STAGE_COLOR[3], 1.5);
        this.cue({ t: 'tick', left });
        this.subPulse = 1;
      } else if (left >= 2 && left < 10 && stage >= 3) {
        this.count.text = String(left);
        this.count.tint = left <= 3 ? 0xff4d5e : left <= 6 ? 0xff9a2e : 0xffd23f;
        this.countT = 0;
        this.cue({ t: 'tick', left });
        this.subPulse = 1;
      }
    }
    this.lastLeft = left;
  }

  private showBanner(text: string, color: number, len = 1.9): void {
    this.bannerText.text = text;
    this.bannerText.scale.set(50 / 64);
    const w = Math.min(W - 40, this.bannerText.width + 76);
    if (this.bannerText.width + 76 > w) this.bannerText.scale.set((50 / 64) * ((w - 76) / this.bannerText.width));
    this.bannerBg.clear()
      .roundRect(-w / 2, -40, w, 80, 30).fill(color).stroke({ width: 6, color: 0x1b0d26 })
      .roundRect(-w / 2 + 12, -30, w - 24, 18, 9).fill({ color: 0xffffff, alpha: 0.22 });
    this.bannerT = 0;
    this.bannerLen = len;
    this.banner.visible = true;
  }

  private hideBanner(): void {
    this.bannerT = -1;
    this.banner.visible = false;
    this.countT = -1;
    this.count.visible = false;
  }

  private renderBanner(dt: number): void {
    if (this.bannerT >= 0) {
      this.bannerT += dt;
      const u = this.bannerT;
      const s = u < 0.16 ? 0.5 + (u / 0.16) * 0.68 : u < 0.28 ? 1.18 - ((u - 0.16) / 0.12) * 0.18 : 1;
      this.banner.scale.set(s);
      this.banner.alpha = u > this.bannerLen - 0.3 ? Math.max(0, (this.bannerLen - u) / 0.3) : 1;
      this.banner.y = BANNER_Y - (u > this.bannerLen - 0.3 ? (u - this.bannerLen + 0.3) * 60 : 0);
      if (u >= this.bannerLen) { this.bannerT = -1; this.banner.visible = false; }
    }
    if (this.countT >= 0) {
      this.countT += dt;
      const u = this.countT;
      this.count.visible = u < 0.95;
      const s = u < 0.12 ? 0.4 + (u / 0.12) * 0.9 : u < 0.24 ? 1.3 - ((u - 0.12) / 0.12) * 0.3 : 1;
      this.count.scale.set((112 / 64) * s);
      this.count.alpha = u > 0.6 ? Math.max(0, (0.95 - u) / 0.35) : 1;
      this.count.y = 336 - u * 18;
      if (u >= 0.95) this.countT = -1;
    }
  }

  private renderHud(p: Pot, dt: number): void {
    const t = this.time;
    const duo = this.info.names;
    const pn = this.panels.clear();
    // next piece
    const nx = p.next;
    const nxPos = duo ? { x: W / 2, y: 104 } : { x: W - 74, y: 92 };
    pn.circle(nxPos.x, nxPos.y, 44).fill({ color: 0x1b0d26, alpha: 0.75 }).stroke({ width: 4, color: this.ring, alpha: 0.6 });
    this.nextSp.visible = !!nx && !p.done;
    if (nx) {
      this.nextSp.texture = ART.pieces[nx.tier < 0 ? MAXIXE_ART : nx.tier];
      this.nextSp.tint = nx.gold && nx.tier < TOP ? 0xffe7a0 : 0xffffff;
      this.nextSp.width = this.nextSp.height = 66;
      this.nextSp.position.set(nxPos.x, nxPos.y);
    }
    this.nextLabel.position.set(nxPos.x, nxPos.y - 60);
    this.nextLabel.visible = !duo;
    // top line: mode, score
    if (duo) {
      this.label.text = p.done ? 'FIM DE JOGO' : `VEZ DE ${duo[p.turn].toUpperCase()}`;
      this.label.tint = p.done ? 0xffffff : PLAYER_COLORS[p.turn];
      this.label.position.set(W / 2, 22);
      for (let i = 0; i < 2; i++) {
        const x = i === 0 ? 116 : W - 116;
        const active = !p.done && p.turn === i;
        pn.roundRect(x - 100, 36, 200, 108, 26).fill({ color: 0x1b0d26, alpha: 0.82 }).stroke({ width: active ? 6 : 3, color: PLAYER_COLORS[i], alpha: active ? 1 : 0.45 });
        this.shownDuo[i] += (p.scores[i] - this.shownDuo[i]) * Math.min(1, dt * 10);
        this.duoName[i].text = duo[i];
        this.duoName[i].tint = PLAYER_COLORS[i];
        this.duoName[i].position.set(x, 62);
        this.duoScore[i].text = String(Math.round(this.shownDuo[i]));
        this.duoScore[i].position.set(x, 110);
        this.duoScore[i].scale.set((44 / 64) * (active ? 1 + 0.04 * Math.sin(t * 6) : 1));
      }
    } else {
      this.label.text = this.info.label;
      this.label.position.set(W / 2, 24);
      this.shown += (p.score - this.shown) * Math.min(1, dt * 10);
      if (Math.abs(p.score - this.shown) < 0.5) this.shown = p.score;
      this.score.text = String(Math.round(this.shown));
      this.score.position.set(W / 2, 76);
    }
    // ladder: reached tiers lit, the next goal pulsing; a special in an outfit not seen yet is a silhouette
    for (let i = 0; i <= TOP; i++) {
      const s = this.ladder[i];
      const got = i <= p.maxTier;
      const secret = !got && !!this.info.secret?.(i);
      s.tint = got ? 0xffffff : secret ? 0x12081a : 0x3a2350;
      s.alpha = got ? 1 : secret ? 0.92 : 0.75;
      const goal = i === p.maxTier + 1;
      const k = goal ? 1 + 0.12 * Math.sin(t * 6) : i === p.maxTier ? 1.12 : 1;
      s.width = s.height = 44 * k;
    }
    // under the ladder: pieces left or the target (the last ones pulse as they count down)
    const left = p.left;
    const tg = this.info.target;
    let sub = left !== null ? (left === 1 ? 'última peça!' : left === 0 ? 'panela cheia!' : `faltam ${left} peças`) : `${p.index} ${p.index === 1 ? 'peça' : 'peças'}`;
    if (tg) sub += `  ·  meta: ${tg.score}`;
    this.sub.text = sub;
    const last = left !== null && left <= 10 && !p.done;
    this.sub.tint = last ? (left <= 3 ? 0xff8a8a : 0xffd23f) : tg && p.score > tg.score ? 0x7dff9a : 0xe6d8f5;
    this.subPulse = Math.max(0, this.subPulse - dt * 2.5);
    this.sub.scale.set((24 / 64) * (1 + (last ? 0.12 : 0) + 0.35 * this.subPulse));
    this.sub.position.set(W / 2, 214);
  }
}
