/**
 * Sound for the Panela: the studio-rendered effects and the music loops (public/audio), played with
 * Web Audio. Same engine as the first prototype plus a tap for the 15 s clip: `tap()` hands out a
 * MediaStream with everything the game is playing, so the video gets the sound too.
 *
 * The music follows the panela's heat (`setIntensity`, stages 0..3): the lofi loop starts a little
 * muffled and opens up and speeds up as it heats; in the last stage (the final countdown of the
 * Panela do Dia) Jiló Rei's loop, the boss music of the first prototype, takes over.
 */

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

/** per heat stage: lofi speed, lofi brightness (lowpass Hz) and volume; stage 3 hands over to the boss loop */
const LOFI_RATE = [1, 1.03, 1.06, 1.08];
const LOFI_TONE = [5200, 9000, 16000, 20000];
const LOFI_GAIN = [0.9, 0.97, 1.05, 1.05];
const BOSS_GAIN = 0.85;

interface Loop { buf: AudioBuffer; start: number; end: number }
interface Playing { src: AudioBufferSourceNode; gain: GainNode }

export class Audio {
  private ctx: AudioContext | null = null;
  private master!: GainNode;
  private out!: DynamicsCompressorNode;
  private sfxBus!: GainNode;
  private musicBus!: GainNode;
  private muffleFilter!: BiquadFilterNode;
  private tone!: BiquadFilterNode;
  private bufs = new Map<string, AudioBuffer>();
  private loop: Loop | null = null;
  private bossLoop: Loop | null = null;
  private last: Record<string, number> = {};
  private music: Playing | null = null;
  private boss: Playing | null = null;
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
    this.musicBus = ctx.createGain();
    this.musicBus.gain.value = this.musicOn ? 0.4 : 0;
    this.musicBus.connect(this.muffleFilter).connect(this.master);
    this.tone = ctx.createBiquadFilter();
    this.tone.type = 'lowpass';
    this.tone.frequency.value = LOFI_TONE[this.level];
    this.tone.connect(this.musicBus);
    void this.load();
  }

  private async loadLoop(name: string): Promise<Loop | null> {
    const ctx = this.ctx!;
    try {
      const meta: Record<string, { file: string; seconds: number }> = await (await fetch('audio/music.json')).json();
      const m = meta[name];
      const buf = await ctx.decodeAudioData(await (await fetch(`audio/${m.file}`)).arrayBuffer());
      const ch = buf.getChannelData(0);
      let lead = 0;
      while (lead < ch.length && Math.abs(ch[lead]) < 1e-3) lead++;
      const start = Math.max(0, lead - 22) / buf.sampleRate;
      return { buf, start, end: Math.min(buf.duration, start + m.seconds) };
    } catch {
      return null;
    }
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
    this.loop = await this.loadLoop('panela');
    if (this.wantMusic) this.startMusic();
    // Jiló's loop for the final stage, after everything else
    this.bossLoop = await this.loadLoop('boss');
    this.applyLevel(0.5);
  }

  setMusic(on: boolean): void {
    this.musicOn = on;
    if (this.ctx) this.musicBus.gain.setTargetAtTime(on ? 0.4 : 0, this.ctx.currentTime, 0.1);
  }

  setSfx(on: boolean): void {
    this.sfxOn = on;
    if (this.ctx) this.sfxBus.gain.setTargetAtTime(on ? 0.8 : 0, this.ctx.currentTime, 0.05);
  }

  /** menus: the music goes behind the glass */
  muffle(on: boolean): void {
    if (this.ctx) this.muffleFilter.frequency.setTargetAtTime(on ? 650 : 20000, this.ctx.currentTime, 0.12);
  }

  /** how hot the panela is (0..3): the music follows */
  setIntensity(level: number): void {
    const l = Math.max(0, Math.min(3, Math.round(level)));
    if (l === this.level) return;
    this.level = l;
    this.applyLevel(l === 0 ? 0.35 : 1);
  }

  private applyLevel(fade: number): void {
    const c = this.ctx;
    if (!c) return;
    const now = c.currentTime;
    const l = this.level;
    const bossOn = l >= 3 && !!this.bossLoop && !!this.music;
    this.tone.frequency.setTargetAtTime(LOFI_TONE[l], now, fade);
    if (this.music) {
      this.music.src.playbackRate.setTargetAtTime(LOFI_RATE[l], now, fade * 1.2);
      this.music.gain.gain.setTargetAtTime(bossOn ? 0 : LOFI_GAIN[l], now, bossOn ? 0.25 : fade);
    }
    if (bossOn && !this.boss) {
      const loop = this.bossLoop!;
      const src = c.createBufferSource();
      src.buffer = loop.buf;
      src.loop = true;
      src.loopStart = loop.start;
      src.loopEnd = loop.end;
      const gain = c.createGain();
      gain.gain.value = 0;
      gain.gain.setTargetAtTime(BOSS_GAIN, now + 0.15, 0.3);
      src.connect(gain).connect(this.musicBus);
      src.start(now + 0.05, loop.start);
      this.boss = { src, gain };
    } else if (!bossOn && this.boss) {
      const b = this.boss;
      this.boss = null;
      b.gain.gain.setTargetAtTime(0, now, 0.3);
      b.src.stop(now + 1.6);
    }
  }

  /** the lofi loop, started once and kept going */
  playMusic(): void {
    this.wantMusic = true;
    this.startMusic();
  }

  private startMusic(): void {
    const c = this.ctx;
    if (!c || !this.loop || this.music) return;
    const src = c.createBufferSource();
    src.buffer = this.loop.buf;
    src.loop = true;
    src.loopStart = this.loop.start;
    src.loopEnd = this.loop.end;
    src.playbackRate.value = LOFI_RATE[this.level];
    const gain = c.createGain();
    gain.gain.value = 0;
    gain.gain.setTargetAtTime(LOFI_GAIN[this.level], c.currentTime, 0.4);
    src.connect(gain).connect(this.tone);
    src.start(c.currentTime + 0.05, this.loop.start);
    this.music = { src, gain };
    if (this.level >= 3) this.applyLevel(0.5);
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
