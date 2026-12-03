import { Application, BitmapText, Container, Graphics, Sprite } from 'pixi.js';
import type { Audio } from './audio.ts';
import { FONT } from '../game/view/fx.ts';
import { Pot, type Drop, type Moment, type PotEvent } from './sim/pot.ts';
import { H, NAMES, MODES, W, type LidRules, type ModeId } from './sim/rules.ts';
import { Seq } from './sim/seq.ts';
import { ART } from './view/assets.ts';
import { PotView, type HudInfo } from './view/potView.ts';

/**
 * The automatic 15 s clip. The game is deterministic, so instead of filming the whole match we
 * keep only the drops (step + aim) and replay the best moment on a second, vertical 720x1280
 * canvas, filmed with MediaRecorder together with the game's own sound, then a 2 s end card with
 * the score and "Consegue me superar?". MP4 where the browser can, WebM otherwise.
 */

export interface Recording {
  seed: number;
  mode: ModeId;
  duo: boolean;
  log: Drop[];
  /** last step of the game */
  end: number;
  moments: Moment[];
  /** the hourglass that was on (CLOCK seconds, from which piece); missing: none (older recordings) */
  clock?: { secs: number[]; from: number } | null;
  /** the pressure lid it had (the kid mode's is gentler); missing: none (recordings before the lid) */
  lid?: LidRules | null;
  /** the baba do quiabo experiment was on */
  baba?: boolean;
}

export interface Outro {
  score: string;
  tier: number;
  label: string;
  link: string;
  /** the call under the score ("Consegue me superar?"; a practice: "Bora jogar?") */
  cta: string;
}

const DT = 1 / 60;
/** game steps shown (12.5 s) + up to 0.5 s of settling + the end card ≈ 15 s */
const LEN = 750;
const OUTRO = 2.2;

/** the 12.5 s with the most action, leaning toward windows that end right after a big moment */
export function bestWindow(rec: Recording): { from: number; to: number } {
  const end = rec.end + 40;
  if (end <= LEN) return { from: 0, to: end };
  let best = { from: end - LEN, v: -1 };
  for (const m of rec.moments) {
    const to = Math.min(end, Math.max(LEN, m.step + 150));
    const from = to - LEN;
    let v = 0;
    for (const q of rec.moments) if (q.step >= from && q.step <= to) v += q.w * (q.step > to - 300 ? 1.3 : 1);
    if (v > best.v) best = { from, v };
  }
  return { from: best.from, to: best.from + LEN };
}

function pickMime(): string {
  const c = ['video/mp4;codecs=avc1.42E01E,mp4a.40.2', 'video/mp4;codecs=avc1,mp4a', 'video/mp4',
    'video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm'];
  return c.find((m) => MediaRecorder.isTypeSupported(m)) ?? '';
}

function label(text: string, size: number, color: number, y: number): BitmapText {
  const t = new BitmapText({ text, style: { fontFamily: FONT, fontSize: 64, fill: '#ffffff', stroke: { color: '#1b0d26', width: 10, join: 'round' } } });
  t.anchor.set(0.5);
  t.scale.set(size / 64);
  t.tint = color;
  t.position.set(W / 2, y);
  return t;
}

function outroCard(o: Outro): Container {
  const c = new Container();
  const bg = new Graphics().rect(0, 0, W, H).fill({ color: 0x140a1e, alpha: 0.82 });
  const piece = new Sprite(ART.pieces[Math.max(0, o.tier)]);
  piece.anchor.set(0.5);
  piece.width = piece.height = 280;
  piece.position.set(W / 2, 470);
  const glow = new Sprite(ART.glow);
  glow.anchor.set(0.5);
  glow.tint = 0xffc83a;
  glow.blendMode = 'add';
  glow.width = glow.height = 560;
  glow.position.set(W / 2, 470);
  c.addChild(bg, glow, piece,
    label('PANELA DO QUIABO', 58, 0xffd23f, 160),
    label(o.label, 34, 0xffffff, 230),
    label(NAMES[Math.max(0, o.tier)], 44, 0xffffff, 650),
    label(o.score, 70, 0xffd23f, 740),
    label(o.cta, 60, 0xffd23f, 900),
    label(o.link, 30, 0xffffff, 980));
  return c;
}

export class ClipMaker {
  private app: Application | null = null;

  static supported(): boolean {
    return typeof MediaRecorder !== 'undefined' && typeof HTMLCanvasElement.prototype.captureStream === 'function';
  }

  private async ensureApp(): Promise<Application> {
    if (this.app) return this.app;
    const app = new Application();
    await app.init({ width: W, height: H, resolution: 1, antialias: true, background: '#2a1028', autoStart: false, preserveDrawingBuffer: true, preference: 'webgl' });
    app.ticker.stop();
    this.app = app;
    return app;
  }

  async record(rec: Recording, info: HudInfo, outro: Outro, audio: Audio, sound: (e: PotEvent) => void,
    host: HTMLElement, onProgress: (f: number) => void): Promise<{ blob: Blob; mime: string; ext: string }> {
    const app = await this.ensureApp();
    host.appendChild(app.canvas);
    app.stage.removeChildren();
    const view = new PotView(app.renderer, info);
    app.stage.addChild(view.root);
    const pot = new Pot(new Seq(rec.seed, MODES[rec.mode]), rec.duo);
    // the same rules as the game: the baba, the lid it had (none in recordings made before the lid)
    if (rec.baba) pot.setBaba(true);
    pot.setLid(rec.lid ?? null);
    // the hourglass shows as it did, but only the log drops pieces (its timeouts are in the log)
    if (rec.clock) { pot.setClock(rec.clock.secs, rec.clock.from); pot.clockDrops = false; }
    const win = bestWindow(rec);
    let di = 0;
    const stepOnce = () => {
      while (di < rec.log.length && rec.log[di].k === pot.steps) {
        pot.aim(rec.log[di].x);
        pot.drop(rec.log[di].a === 1);
        di++;
      }
      pot.step(DT);
    };
    // silently up to the start of the window
    while (pot.steps < win.from && !pot.done) {
      stepOnce();
      pot.events.length = 0;
    }
    view.snap(pot);
    view.render(pot, 0);
    app.renderer.render(app.stage);

    const stream = app.canvas.captureStream(30);
    const sound$ = audio.tap();
    if (sound$) for (const tr of sound$.getAudioTracks()) stream.addTrack(tr);
    const mime = pickMime();
    const recorder = new MediaRecorder(stream, mime ? { mimeType: mime, videoBitsPerSecond: 5_000_000 } : { videoBitsPerSecond: 5_000_000 });
    const chunks: Blob[] = [];
    recorder.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    const stopped = new Promise<void>((res) => { recorder.onstop = () => res(); });
    recorder.start(250);

    const card = outroCard(outro);
    const total = (win.to - win.from) / 60 + 0.6 + OUTRO;
    await new Promise<void>((resolve) => {
      let last = performance.now();
      let acc = 0;
      let after = -1;
      let outroT = -1;
      let elapsed = 0;
      const tick = (now: number) => {
        const dt = Math.min(0.1, (now - last) / 1000);
        last = now;
        elapsed += dt;
        if (outroT < 0) {
          acc += dt;
          while (acc >= DT) {
            if (pot.steps < win.to && !pot.done) stepOnce();
            acc -= DT;
          }
          for (const e of pot.events) sound(e);
          view.consume(pot.events, pot);
          pot.events.length = 0;
          if (pot.steps >= win.to || pot.done) {
            after = after < 0 ? 0 : after + dt;
            if (after > (pot.done ? 0.6 : 0.25)) {
              outroT = 0;
              card.alpha = 0;
              app.stage.addChild(card);
            }
          }
        } else {
          outroT += dt;
          card.alpha = Math.min(1, outroT / 0.3);
        }
        view.render(pot, dt);
        app.renderer.render(app.stage);
        onProgress(Math.min(1, elapsed / total));
        if (outroT > OUTRO) { resolve(); return; }
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
    recorder.stop();
    await stopped;
    for (const tr of stream.getVideoTracks()) tr.stop();
    app.stage.removeChildren();
    view.root.destroy({ children: true });
    card.destroy({ children: true });
    const type = mime || chunks[0]?.type || 'video/webm';
    return { blob: new Blob(chunks, { type }), mime: type, ext: type.includes('mp4') ? 'mp4' : 'webm' };
  }
}
