/**
 * Sound for the Panela: the studio-rendered effects (public/audio/sfx) and the music, played with
 * Web Audio. Same engine as the first prototype plus a tap for the 15 s clip: `tap()` hands out a
 * MediaStream with everything the game is playing, so the video gets the sound too.
 *
 * The music is made on the spot (music.ts: a light baião/bossa, no files) and follows the panela's
 * heat (`setIntensity`, stages 0..3) by adding light layers, never by speeding up. It plays a little
 * under the effects, on its own bus: Music (high-passed, compressed) -> on/off gain -> muffle -> master.
 */

import { Music } from './music.ts';

// effect name -> [file, volume, random pitch spread in semitones]
const SFX: Record<string, [string, number, number]> = {
  drop: ['thud', 0.55, 2], merge: ['merge', 0.8, 0], legend: ['unlock', 1, 0], pop: ['pop', 0.6, 3],
  gold: ['gem', 0.7, 0], combo: ['levelup', 0.55, 0], save: ['whoosh', 0.8, 0], alarm: ['alarm', 0.45, 0],
  over: ['lose', 0.9, 0], win: ['win', 0.9, 0], feast: ['boom', 0.9, 0], card: ['select', 0.7, 0],
  coin: ['coin', 0.5, 2], tap: ['tap', 0.6, 0], turn: ['gate_good', 0.35, 0],
  roar: ['roar', 0.6, 0], tick: ['tap', 0.85, 0],
  // the hourglass in the final stretch: a soft tick (1.5, 1 and 0.5 s left)
  clock: ['tap', 0.32, 0],
  // the pressure lid, synthesized here (names starting with ~): a notch down, a steam puff, the whistle
  hiss: ['~hiss', 0.3, 1.5], puff: ['~puff', 0.55, 2], whistle: ['~whistle', 0.42, 0],
};
const GAP: Record<string, number> = { pop: 0.045, drop: 0.05, alarm: 0.5, coin: 0.05, roar: 1.2, tick: 0.08, clock: 0.2, hiss: 0.08, puff: 0.06, whistle: 0.7 };

/**
 * The pressure lid's sounds, made from noise and a tone (no files): 'hiss' a short bright "tss" (the lid
 * goes down a notch), 'puff' a soft breathy "pfff" (steam from the valve), 'whistle' the shrill "piii"
 * of a pressure cooker. A fixed seed: the same sound on every phone.
 */
function synth(ctx: BaseAudioContext, name: string): AudioBuffer {
  const sr = ctx.sampleRate;
  const len = name === 'whistle' ? 1.0 : name === 'puff' ? 0.5 : 0.26;
  const n = Math.floor(sr * len);
  const buf = ctx.createBuffer(1, n, sr);
  const d = buf.getChannelData(0);
  let seed = 12345;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return (seed / 2147483647) * 2 - 1; };
  let lp = 0, lp2 = 0, prev = 0, phase = 0;
  for (let i = 0; i < n; i++) {
    const t = i / sr;
    const w = rnd();
    if (name === 'hiss') {
      // high-passed noise, quick attack, short tail
      const hp = w - prev;
      prev = w;
      d[i] = hp * 0.45 * Math.min(1, t / 0.012) * Math.exp(-t / 0.065);
    } else if (name === 'puff') {
      // low-passed noise that swells and fades
      lp += (w - lp) * 0.22;
      lp2 += (lp - lp2) * 0.35;
      d[i] = (lp2 * 2.2 + w * 0.08) * Math.min(1, t / 0.035) * Math.exp(-t / 0.13);
    } else {
      // a shrill tone that rises a little and wobbles, with some breath
      const f = 2500 + 160 * Math.min(1, t / 0.1) + 60 * Math.sin(2 * Math.PI * 7 * t);
      phase += (2 * Math.PI * f) / sr;
      const env = Math.min(1, t / 0.05) * (t > len - 0.2 ? Math.max(0, (len - t) / 0.2) : 1);
      d[i] = (Math.sin(phase) * 0.3 + Math.sin(phase * 2) * 0.05 + w * 0.07) * env;
    }
  }
  return buf;
}

/** music level when on (the effects' bus is at 0.8: the music sits under them) */
const MUSIC_VOL = 0.12;
/** the music is written this far ahead (s): enough for a busy frame on a slow phone */
const AHEAD = 0.4;
/** the muffled music's lowpass (menus, pause): behind the glass but still there */
const MUFFLED = 480;

export class Audio {
  private ctx: AudioContext | null = null;
  private master!: GainNode;
  private out!: DynamicsCompressorNode;
  private sfxBus!: GainNode;
  private musicBus!: GainNode;
  private muffleFilter!: BiquadFilterNode;
  private bufs = new Map<string, AudioBuffer>();
  private last: Record<string, number> = {};
  private music: Music | null = null;
  private wantMusic = false;
  private level = 0;
  private dest: MediaStreamAudioDestinationNode | null = null;
  musicOn = true;
  sfxOn = true;

  constructor(prefs: { music: boolean; sfx: boolean }) {
    this.musicOn = prefs.music;
    this.sfxOn = prefs.sfx;
  }

  unlock(): void {
    if (this.ctx) {
      if (this.ctx.state === 'suspended') void this.ctx.resume();
      return;
    }
    const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!Ctx) return;
    const ctx = new Ctx();
    this.ctx = ctx;
    this.master = ctx.createGain();
    this.master.gain.value = 0.9;
    this.out = ctx.createDynamicsCompressor();
    this.out.threshold.value = -10;
    this.out.ratio.value = 3;
    this.master.connect(this.out).connect(ctx.destination);
    this.sfxBus = ctx.createGain();
    this.sfxBus.gain.value = this.sfxOn ? 0.8 : 0;
    this.sfxBus.connect(this.master);
    this.muffleFilter = ctx.createBiquadFilter();
    this.muffleFilter.type = 'lowpass';
    this.muffleFilter.frequency.value = 20000;
    // no resonant bump at the cutoff (Q is in dB for a lowpass): muffled means softer, not boomier
    this.muffleFilter.Q.value = -3.01;
    this.muffleFilter.frequency.automationRate = 'k-rate';
    this.musicBus = ctx.createGain();
    this.musicBus.gain.value = this.musicOn ? MUSIC_VOL : 0;
    this.musicBus.connect(this.muffleFilter).connect(this.master);
    void this.load();
    if (this.wantMusic) this.startMusic();
  }

  private async load(): Promise<void> {
    const ctx = this.ctx!;
    const files = [...new Set(Object.values(SFX).map(([f]) => f))].filter((f) => !f.startsWith('~'));
    for (const f of new Set(Object.values(SFX).map(([f]) => f).filter((f) => f.startsWith('~')))) this.bufs.set(f, synth(ctx, f.slice(1)));
    await Promise.all(files.map(async (f) => {
      try {
        this.bufs.set(f, await ctx.decodeAudioData(await (await fetch(`audio/sfx/${f}.wav`)).arrayBuffer()));
      } catch { /* a missing sound just stays silent */ }
    }));
  }

  setMusic(on: boolean): void {
    this.musicOn = on;
    if (this.music) this.music.enabled = on;
    if (this.ctx) this.musicBus.gain.setTargetAtTime(on ? MUSIC_VOL : 0, this.ctx.currentTime, 0.1);
  }

  setSfx(on: boolean): void {
    this.sfxOn = on;
    if (this.ctx) this.sfxBus.gain.setTargetAtTime(on ? 0.8 : 0, this.ctx.currentTime, 0.05);
  }

  /** menus: the music goes behind the glass */
  muffle(on: boolean): void {
    if (this.ctx) this.muffleFilter.frequency.setTargetAtTime(on ? MUFFLED : 20000, this.ctx.currentTime, 0.12);
  }

  /** how hot the panela is (0..3): the music adds (or drops) its light layers */
  setIntensity(level: number): void {
    const l = Math.max(0, Math.min(3, Math.round(level)));
    if (l === this.level) return;
    this.level = l;
    if (this.ctx && this.music) this.music.setStage(l, this.ctx.currentTime, l === 0 ? 0.35 : 0.6);
  }

  /** the music, started once and kept going */
  playMusic(): void {
    this.wantMusic = true;
    this.startMusic();
  }

  private startMusic(): void {
    const c = this.ctx;
    if (!c || this.music) return;
    const m = new Music(c);
    m.output.connect(this.musicBus);
    m.enabled = this.musicOn;
    m.setStage(this.level, c.currentTime, 0.05);
    m.start(c.currentTime + 0.1);
    this.music = m;
    // written a little ahead on a timer (Web Audio keeps the timing exact); paused with the context
    const pump = () => { if (c.state === 'running') m.pump(c.currentTime, c.currentTime + AHEAD); };
    window.setInterval(pump, 50);
    pump();
  }

  /** play an effect; semis: pitch, vol: a multiplier of its volume */
  play(name: string, semis = 0, vol = 1): void {
    const c = this.ctx;
    if (!c || !this.sfxOn) return;
    const def = SFX[name];
    if (!def) return;
    const buf = this.bufs.get(def[0]);
    if (!buf) return;
    const now = c.currentTime;
    const gap = GAP[name] ?? 0;
    if (gap && (this.last[name] ?? -1) + gap > now) return;
    this.last[name] = now;
    const src = c.createBufferSource();
    src.buffer = buf;
    const spread = def[2] ? (Math.random() * 2 - 1) * def[2] : 0;
    src.playbackRate.value = Math.pow(2, (semis + spread) / 12);
    const g = c.createGain();
    g.gain.value = def[1] * vol;
    src.connect(g).connect(this.sfxBus);
    src.start();
  }

  /** the pressure lid moved (a 'lid' event of the Pot): a hiss down a notch, a puff scaled to the fusion
   *  that pushed it up, the whistle for a big push (a Mini Quiabo or more) and when it bursts */
  lid(k: 'down' | 'push' | 'burst', tier: number): void {
    if (k === 'down') this.play('hiss');
    else if (k === 'push') {
      const t = Math.max(0, tier);
      this.play('puff', 4 - t * 1.1, 0.45 + Math.min(0.7, t * 0.09));
      if (tier >= 6) this.play('whistle', (tier - 6) * 1.5);
    } else this.play('whistle', -1, 1.25);
  }

  /** everything that is playing, as a stream for the clip recorder (null without Web Audio) */
  tap(): MediaStream | null {
    const c = this.ctx;
    if (!c || !c.createMediaStreamDestination) return null;
    if (!this.dest) {
      this.dest = c.createMediaStreamDestination();
      this.out.connect(this.dest);
    }
    return this.dest.stream;
  }
}
