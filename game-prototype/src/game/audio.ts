/**
 * Sound: effects and music rendered with the studio's own engine (tools/render_audio.py), played
 * with Web Audio. Each fase has a calm and a hot loop with the same harmony; they crossfade by
 * `intensity`. Menus muffle the music ("behind the glass", like in the videos). The browser only
 * allows sound after a tap, so `unlock()` runs on the first touch and then loads the files.
 */

type Track = 'f1' | 'f2' | 'f3' | 'boss' | 'panela' | null;

interface Loop { buf: AudioBuffer; start: number; end: number }

// effect name in the game -> [file, volume, random pitch spread in semitones]
const SFX: Record<string, [string, number, number]> = {
  pop: ['pop', 0.55, 3], popBig: ['boom_small', 0.8, 1], mini: ['hit', 0.28, 4], portalGood: ['gate_good', 0.9, 0],
  portalBad: ['gate_bad', 0.9, 0], cage: ['chest', 0.8, 0], level: ['levelup', 0.8, 0], card: ['select', 0.7, 0],
  skill: ['launch', 0.9, 0], boom: ['boom', 0.9, 1], stomp: ['boom', 1, 0], roar: ['roar', 1, 0], hurt: ['hurt', 0.6, 2],
  alarm: ['alarm', 0.7, 0], win: ['win', 0.9, 0], lose: ['lose', 0.9, 0], drop: ['thud', 0.6, 2], merge: ['merge', 0.8, 0],
  legend: ['unlock', 1, 0], recruit: ['gem', 0.35, 3], tap: ['tap', 0.6, 0], whoosh: ['whoosh', 0.7, 0],
  coin: ['coin', 0.5, 2], crunch: ['crunch', 0.6, 2],
};
const GAP: Record<string, number> = { pop: 0.045, mini: 0.06, hurt: 0.15, recruit: 0.08, drop: 0.05, crunch: 0.06 };

export class Audio {
  private ctx: AudioContext | null = null;
  private master!: GainNode;
  private sfxBus!: GainNode;
  private musicBus!: GainNode;
  private muffleFilter!: BiquadFilterNode;
  private bufs = new Map<string, AudioBuffer>();
  private loops = new Map<string, Loop>();
  private last: Record<string, number> = {};
  private playing: { name: Track; nodes: { src: AudioBufferSourceNode; gain: GainNode }[] } = { name: null, nodes: [] };
  private wanted: Track = null;
  intensity = 0;
  musicOn = true;
  sfxOn = true;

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
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -10;
    comp.ratio.value = 3;
    this.master.connect(comp).connect(ctx.destination);
    this.sfxBus = ctx.createGain();
    this.sfxBus.gain.value = this.sfxOn ? 0.8 : 0;
    this.sfxBus.connect(this.master);
    this.muffleFilter = ctx.createBiquadFilter();
    this.muffleFilter.type = 'lowpass';
    this.muffleFilter.frequency.value = 20000;
    this.musicBus = ctx.createGain();
    this.musicBus.gain.value = this.musicOn ? 0.42 : 0;
    this.musicBus.connect(this.muffleFilter).connect(this.master);
    void this.load();
  }

  private async load(): Promise<void> {
    const ctx = this.ctx!;
    const files = [...new Set(Object.values(SFX).map(([f]) => f))];
    await Promise.all(files.map(async (f) => {
      try {
        const data = await (await fetch(`audio/sfx/${f}.wav`)).arrayBuffer();
        this.bufs.set(f, await ctx.decodeAudioData(data));
      } catch { /* a missing sound just stays silent */ }
    }));
    try {
      const meta: Record<string, { file: string; seconds: number }> = await (await fetch('audio/music.json')).json();
      await Promise.all(Object.entries(meta).map(async ([name, m]) => {
        const buf = await ctx.decodeAudioData(await (await fetch(`audio/${m.file}`)).arrayBuffer());
        // skip a decoder lead-in, if any (the loops start with a 30 ms fade-in of their own)
        const ch = buf.getChannelData(0);
        let lead = 0;
        while (lead < ch.length && Math.abs(ch[lead]) < 1e-3) lead++;
        const start = Math.max(0, lead - 22) / buf.sampleRate;
        this.loops.set(name, { buf, start, end: Math.min(buf.duration, start + m.seconds) });
      }));
    } catch { /* no music */ }
    if (this.wanted) this.track(this.wanted, true);
  }

  setMusic(on: boolean): void {
    this.musicOn = on;
    if (this.ctx) this.musicBus.gain.setTargetAtTime(on ? 0.42 : 0, this.ctx.currentTime, 0.1);
  }

  setSfx(on: boolean): void {
    this.sfxOn = on;
    if (this.ctx) this.sfxBus.gain.setTargetAtTime(on ? 0.8 : 0, this.ctx.currentTime, 0.05);
  }

  /** menus: the music goes behind the glass */
  muffle(on: boolean): void {
    if (this.ctx) this.muffleFilter.frequency.setTargetAtTime(on ? 650 : 20000, this.ctx.currentTime, 0.12);
  }

  play(name: string, semis = 0): void {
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
    src.playbackRate.value = Math.pow(2, (semis + spread) / 12) * (name === 'stomp' ? 0.75 : 1);
    const g = c.createGain();
    g.gain.value = def[1];
    src.connect(g).connect(this.sfxBus);
    src.start();
  }

  /** switch the music (crossfade); fase tracks are two synced layers mixed by intensity */
  track(name: Track, force = false): void {
    this.wanted = name;
    const c = this.ctx;
    if (!c || (!force && this.playing.name === name)) return;
    const now = c.currentTime;
    for (const n of this.playing.nodes) {
      n.gain.gain.setTargetAtTime(0, now, 0.25);
      n.src.stop(now + 1.5);
    }
    this.playing = { name, nodes: [] };
    if (!name) return;
    const layers = name.startsWith('f') ? [`${name}_calm`, `${name}_hot`] : [name];
    const t0 = now + 0.05;
    for (const [i, l] of layers.entries()) {
      const lp = this.loops.get(l);
      if (!lp) continue;
      const src = c.createBufferSource();
      src.buffer = lp.buf;
      src.loop = true;
      src.loopStart = lp.start;
      src.loopEnd = lp.end;
      const g = c.createGain();
      g.gain.value = 0;
      g.gain.setTargetAtTime(layers.length > 1 && i === 1 ? 0 : 1, t0, 0.3);
      src.connect(g).connect(this.musicBus);
      src.start(t0, lp.start);
      this.playing.nodes.push({ src, gain: g });
    }
  }

  /** call every frame: mixes the calm and hot layers */
  update(): void {
    const c = this.ctx;
    if (!c || this.playing.nodes.length !== 2) return;
    const i = Math.max(0, Math.min(1, this.intensity));
    this.playing.nodes[0].gain.gain.setTargetAtTime(Math.cos((i * Math.PI) / 2), c.currentTime, 0.4);
    this.playing.nodes[1].gain.gain.setTargetAtTime(Math.sin((i * Math.PI) / 2), c.currentTime, 0.4);
  }
}
