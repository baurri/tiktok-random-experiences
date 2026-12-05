/**
 * The Panela's background music, made on the spot with Web Audio (no files, the same on every phone):
 * a light, sunny little baião/bossa in G major at 96 bpm. Marimba, kalimba and vibraphone-like mallets
 * play the tune; a soft plucked bass, a nylon-guitar comp on the bossa clave (an accordion on the
 * baião section), a quiet pad and a shaker keep the groove.
 *
 * Song (8 bars per section, 2.5 s a bar, about 2 min 20 s before it repeats): A (the hook, marimba),
 * A2 (the hook on kalimba), B (a sing-along on soft vibes), C (baião with a sanfona and the bVII
 * chord), I (a music-box kalimba arpeggio, no tune: a breather), A, B2. Every other time round the
 * lead instruments swap, so the loop doesn't wear out.
 *
 * Heat stages (setStage 0..3) add light layers and never speed up or build tension: 1 a fuller shaker
 * and a woodblock on the clave (a triangle in the baião), 2 a "pife" (fife) singing a second voice
 * a third/sixth under the tune and a bouncier bass, 3 hand claps on 2 and 4, a triangle on the
 * off-beats and the tune doubled an octave up on kalimba (party time, it's the end of the panela).
 *
 * Kind to phone speakers: no sub-bass (the bass is a soft pluck around 150–300 Hz whose upper harmonics
 * carry the line), only triads, 6ths and m7 chords (no clusters, no detuned drones), the whole thing
 * high-passed at 130 Hz (24 dB/oct), a gentle dip around 250 Hz, then a soft compressor. Every note
 * has an attack and a fade to zero (no clicks).
 *
 * Works on any BaseAudioContext: live, the Audio class calls pump() a little ahead of time; offline
 * (tests), pump() the whole length at once and render.
 */

const BPM = 96;
/** a 16th note, in seconds */
export const STEP = 60 / BPM / 4;
const SEC = 128;

// ------------------------------------------------------------------------------------- notes

const PC: Record<string, number> = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
function midi(name: string): number {
  const m = /^([A-G])([#b]?)(\d)$/.exec(name);
  if (!m) throw new Error(`music: bad note ${name}`);
  return 12 * (Number(m[3]) + 1) + PC[m[1]] + (m[2] === '#' ? 1 : m[2] === 'b' ? -1 : 0);
}
const hz = (m: number) => 440 * Math.pow(2, (m - 69) / 12);
const mod12 = (n: number) => ((n % 12) + 12) % 12;

/** pitch classes, root first: triads, 6ths and m7 only (no maj7: no semitone rubs) */
const CHORDS: Record<string, number[]> = {
  G: [7, 11, 2], G6: [7, 11, 2, 4], Em7: [4, 7, 11, 2], Am7: [9, 0, 4, 7], C: [0, 4, 7], C6: [0, 4, 7, 9],
  D: [2, 6, 9], D6: [2, 6, 9, 11], F: [5, 9, 0],
};

interface Chord { pcs: number[]; bass: number; fifth: number }
interface Note { len: number; m: number }
type Lead = 'marimba' | 'kalimba' | 'vibes';
interface Section {
  /** two per bar (first half, second half); the same object when the chord holds the whole bar */
  chords: Chord[];
  /** tune notes by step in the section */
  mel: Map<number, Note[]>;
  lead: Lead;
  groove: 'bossa' | 'baiao';
  /** the kalimba arpeggio instead of a tune */
  arp: boolean;
}

/** "G6@55 | Em7@52 | C@60 D@62 ...": chord @ bass note, one or two per bar */
function chords(s: string): Chord[] {
  const out: Chord[] = [];
  for (const bar of s.split('|')) {
    const toks = bar.trim().split(/\s+/).map((t) => {
      const [name, b] = t.split('@');
      const pcs = CHORDS[name];
      const bass = Number(b);
      // the chord's fifth, the nearest one to the bass note inside E3..D4
      let fifth = 0;
      for (let m = 50; m <= 62; m++) if (mod12(m) === mod12(pcs[0] + 7) && (!fifth || Math.abs(m - bass) < Math.abs(fifth - bass))) fifth = m;
      return { pcs, bass, fifth };
    });
    out.push(toks[0], toks[1] ?? toks[0]);
  }
  return out;
}

/** one string per bar: "D5:0:3 E5:3:3 ..." = note : step (0..15) : length in 16ths */
function tune(bars: string[]): Map<number, Note[]> {
  const out = new Map<number, Note[]>();
  bars.forEach((bar, b) => {
    for (const tok of bar.split(/\s+/).filter(Boolean)) {
      const [n, st, len] = tok.split(':');
      const s = b * 16 + Number(st);
      out.set(s, [...(out.get(s) ?? []), { m: midi(n), len: Number(len) }]);
    }
  });
  return out;
}

function section(ch: string, mel: string[], lead: Lead, groove: 'bossa' | 'baiao' = 'bossa', arp = false): Section {
  return { chords: chords(ch), mel: tune(mel), lead, groove, arp };
}

// The tune: strong beats always land on chord tones (or the 6th/9th), quick passing notes in between.
const HOOK = [
  'D5:0:3 E5:3:3 G5:6:4 E5:10:2 D5:12:4',
  'B4:0:3 D5:3:3 E5:6:2 D5:8:6',
  'C5:0:3 E5:3:3 A5:6:4 G5:10:2 E5:12:4',
  'F#5:0:3 E5:3:3 D5:6:2 A4:8:6',
  'D5:0:3 E5:3:3 G5:6:4 E5:10:2 D5:12:4',
  'B4:0:3 D5:3:3 G5:6:2 E5:8:6',
  'E5:0:3 G5:3:3 A5:6:2 G5:8:2 E5:10:2 C5:12:4',
  'D5:0:3 E5:3:3 F#5:6:2 A5:8:4 F#5:12:2 E5:14:2',
];
const HOOK_CH = 'G6@55 | Em7@52 | Am7@57 | D6@50 | G6@55 | Em7@52 | C6@60 | D6@62';
const SING = [
  'E5:0:6 D5:6:2 C5:8:4 E5:12:4',
  'D5:0:8 B4:8:4 G4:12:4',
  'C5:0:6 D5:6:2 E5:8:4 C5:12:4',
  'D5:0:10 A4:10:2 B4:12:2 D5:14:2',
  'E5:0:6 D5:6:2 C5:8:4 G5:12:4',
  'G5:0:6 A5:6:2 B5:8:4 G5:12:4',
  'A5:0:6 G5:6:2 E5:8:4 C5:12:4',
  'D5:0:8 E5:8:4 F#5:12:4',
];
const SING_CH = 'C6@60 | G@59 | Am7@57 | D6@62 | C6@60 | G@59 | Am7@57 | D6@62';
const BAIAO_1 = 'D5:0:2 G5:2:2 G5:4:2 B5:6:2 A5:8:2 G5:10:2 D5:12:4';
const BAIAO_2 = 'C5:0:2 F5:2:2 F5:4:2 A5:6:2 G5:8:2 F5:10:2 C5:12:4';
const BAIAO = [
  BAIAO_1, BAIAO_2, BAIAO_1,
  'E5:0:2 G5:2:2 C6:4:4 A5:8:2 F#5:10:2 D5:12:4',
  BAIAO_1, BAIAO_2,
  'E5:0:2 G5:2:2 A5:4:4 B5:8:2 A5:10:2 F#5:12:4',
  'G5:0:4 D5:4:2 B4:6:2 G4:8:6',
];
const BAIAO_CH = 'G@55 | F@53 | G@55 | C@60 D@62 | G@55 | F@53 | C@60 D@62 | G@55';

const A = section(HOOK_CH, HOOK, 'marimba');
const A2 = section(HOOK_CH, [...HOOK.slice(0, 7), 'D5:0:3 E5:3:3 F#5:6:2 D5:8:4 B4:12:2 A4:14:2'], 'kalimba');
const B = section(SING_CH, SING, 'vibes');
const B2 = section(SING_CH, SING, 'kalimba');
const C = section(BAIAO_CH, BAIAO, 'marimba', 'baiao');
const I = section('G6@55 | C6@60 | G6@55 | C6@60 | Em7@52 | Am7@57 | C6@60 | D6@62', [], 'kalimba', 'bossa', true);
const SONG = [A, A2, B, C, I, A, B2];
const SONG_STEPS = SONG.length * SEC;
/** every other time round */
const SWAP: Record<Lead, Lead> = { marimba: 'kalimba', kalimba: 'marimba', vibes: 'kalimba' };

// grooves: [step, 'r' root | 'f' fifth, velocity]; the extras come in at heat stage 2
type Hit = [number, 'r' | 'f', number];
const BASS: Record<'bossa' | 'baiao', Hit[]> = { bossa: [[0, 'r', 1], [6, 'f', 0.8]], baiao: [[0, 'r', 1], [3, 'r', 0.7], [8, 'f', 0.9], [11, 'f', 0.6]] };
const BASS_MORE: Record<'bossa' | 'baiao', Hit[]> = { bossa: [[12, 'r', 0.5], [14, 'f', 0.45]], baiao: [[14, 'r', 0.45]] };
/** the bossa clave over two bars (3-2), played by the guitar and, from stage 1, a woodblock */
const CLAVE: [number, number][][] = [[[0, 0.8], [6, 0.6], [12, 0.7]], [[4, 0.6], [10, 0.7]]];
/** music lowpass per stage: a touch brighter as it heats */
const TONE = [6500, 8500, 11000, 14000];

// ------------------------------------------------------------------------------------- sounds

/** instrument levels (before the bus compressor) */
const LVL = { marimba: 0.3, kalimba: 0.24, vibes: 0.22, sparkle: 0.075, bass: 0.26, guitar: 0.1, sanfona: 0.032, pad: 0.011, pife: 0.036, shaker: 0.18, wood: 0.06, triangle: 0.018, clap: 0.11 };
/** mallets: fundamental decay (s, to -60 dB at C5), second partial ratio, level, decay */
const MALLET: Record<Lead, { att: number; dec: number; r2: number; l2: number; d2: number }> = {
  marimba: { att: 0.003, dec: 0.9, r2: 4, l2: 0.32, d2: 0.09 },
  kalimba: { att: 0.002, dec: 1.15, r2: 6.27, l2: 0.16, d2: 0.045 },
  vibes: { att: 0.005, dec: 1.3, r2: 4, l2: 0.18, d2: 0.22 },
};

/** a small, stable hash in [0, 1): humanizing without Math.random */
function h01(a: number, b: number): number {
  let x = (Math.imul(a, 374761393) + Math.imul(b, 668265263)) | 0;
  x = Math.imul(x ^ (x >>> 13), 1274126177);
  x ^= x >>> 16;
  return (x >>> 0) / 4294967296;
}

/** a second voice under the tune: the nearest chord tone a 3rd or 6th below (a 4th/5th if none) */
function harmony(m: number, pcs: number[]): number | null {
  for (const iv of [3, 4, 8, 9, 5, 7]) if (pcs.includes(mod12(m - iv))) return m - iv;
  return null;
}

/** close voicing inside [lo, lo+12): the root left out when there are 4 notes (the bass has it) */
function voicing(pcs: number[], lo: number): number[] {
  return (pcs.length > 3 ? pcs.slice(1) : pcs).map((pc) => lo + mod12(pc - lo)).sort((a, b) => a - b);
}

/** five chord tones up from the root (D4..C#5), for the music-box arpeggio */
function arpNotes(pcs: number[]): number[] {
  const r = 62 + mod12(pcs[0] - 62);
  const out: number[] = [];
  for (let m = r; out.length < 5; m++) if (pcs.includes(mod12(m))) out.push(m);
  return out;
}

export class Music {
  readonly output: GainNode;
  /** false: time goes on but no notes are made (music switched off) */
  enabled = true;
  private ctx: BaseAudioContext;
  private bus: GainNode[] = [];
  private tone: BiquadFilterNode;
  private waves: Record<'mallet' | 'kalimba' | 'bass' | 'guitar' | 'reed' | 'pad' | 'pife', PeriodicWave>;
  private noise: AudioBuffer;
  private shakerIn: AudioNode[] = [];
  private clapIn: AudioNode[] = [];
  /** notes of layer L are made while their time is before until[L] (a layer fading out finishes its notes) */
  private until = [Infinity, 0, 0, 0];
  private t0 = 0;
  private k = 0;

  constructor(ctx: BaseAudioContext) {
    this.ctx = ctx;
    const mix = ctx.createGain();
    for (let L = 0; L < 4; L++) {
      const g = ctx.createGain();
      g.gain.value = L === 0 ? 1 : 0;
      g.connect(mix);
      this.bus.push(g);
      // shared shaker and clap filters, one per layer
      this.shakerIn.push(this.filter('highpass', 6000, -3.01, g));
      this.clapIn.push(this.filter('bandpass', 1500, 1.1, g));
    }
    this.tone = this.filter('lowpass', TONE[0], -3.01);
    // phone-safe low end: 24 dB/oct high-pass at 130 Hz (Butterworth: Q is in dB here), a dip at 250 Hz
    const hp1 = this.filter('highpass', 130, -3.01);
    const hp2 = this.filter('highpass', 130, -3.01);
    const dip = this.filter('peaking', 250, 0.9);
    dip.gain.value = -4;
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -24;
    comp.knee.value = 10;
    comp.ratio.value = 3;
    comp.attack.value = 0.003;
    comp.release.value = 0.2;
    this.output = ctx.createGain();
    this.output.gain.value = 1;
    mix.connect(this.tone).connect(hp1).connect(hp2).connect(dip).connect(comp).connect(this.output);

    const wave = (h: number[]) => {
      const re = new Float32Array(h.length + 1);
      const im = new Float32Array(h.length + 1);
      h.forEach((a, i) => { im[i + 1] = a; });
      return ctx.createPeriodicWave(re, im);
    };
    this.waves = {
      mallet: wave([1, 0.04]),
      kalimba: wave([1, 0.1, 0.03]),
      // the bass's fundamental is kept below its 2nd harmonic: the line is heard without booming
      bass: wave([0.5, 0.8, 0.5, 0.32, 0.18, 0.1, 0.05]),
      guitar: wave([1, 0.6, 0.35, 0.22, 0.12, 0.07, 0.04]),
      reed: wave([1, 0.7, 0.5, 0.35, 0.25, 0.15, 0.1, 0.06]),
      pad: wave([1, 0.18, 0.07, 0.03]),
      pife: wave([1, 0.22, 0.07, 0.03]),
    };
    // a second of white noise for the shaker and the claps (fixed seed)
    const n = ctx.sampleRate;
    this.noise = ctx.createBuffer(1, n, n);
    const d = this.noise.getChannelData(0);
    let seed = 2024;
    for (let i = 0; i < n; i++) { seed = (seed * 16807) % 2147483647; d[i] = (seed / 2147483647) * 2 - 1; }
  }

  /** start the song from its top at time `at` (fading in) */
  start(at: number): void {
    this.t0 = at;
    this.k = 0;
    const g = this.output.gain;
    g.setValueAtTime(0, at);
    g.linearRampToValueAtTime(1, at + 1.5);
  }

  /** heat stage 0..3: layers fade in (or out), the tempo never changes */
  setStage(stage: number, at: number, fade = 0.6): void {
    for (let L = 1; L <= 3; L++) {
      const on = stage >= L;
      this.bus[L].gain.setTargetAtTime(on ? 1 : 0, at, on ? fade : 0.35);
      this.until[L] = on ? Infinity : at + 2.5;
    }
    this.tone.frequency.setTargetAtTime(TONE[Math.max(0, Math.min(3, stage))], at, fade);
  }

  /** make the notes that start before `until`; behind time (a sleeping tab) it skips ahead, no burst */
  pump(now: number, until: number): void {
    if (this.t0 + this.k * STEP < now - 0.02) this.k = Math.ceil((now - this.t0) / STEP);
    while (this.t0 + this.k * STEP < until) {
      if (this.enabled) this.step(this.k, this.t0 + this.k * STEP);
      this.k++;
    }
  }

  // ----------------------------------------------------------------------------------- the score

  private step(k: number, t: number): void {
    const pass = Math.floor(k / SONG_STEPS);
    const ks = k % SONG_STEPS;
    const sec = SONG[Math.floor(ks / SEC)];
    const s = ks % SEC;
    const bar = s >> 4;
    const st = s & 15;
    const half = bar * 2 + (st >= 8 ? 1 : 0);
    const ch = sec.chords[half];
    const on = (L: number) => t < this.until[L];
    // a few ms late at most and a little louder or softer: played, not typed
    const at = (salt: number) => t + h01(k, salt) * 0.006;
    const vel = (salt: number) => 0.9 + 0.2 * h01(k, salt + 97);
    const [b0, b1, b2, b3] = this.bus;

    // the tune, its second voice (stage 2) and its sparkle an octave up (stage 3)
    const lead = pass % 2 ? SWAP[sec.lead] : sec.lead;
    for (const n of sec.mel.get(s) ?? []) {
      const accent = st % 4 === 0 ? 1 : 0.86;
      this.mallet(lead, at(1), n.m, vel(1) * accent, b0);
      if (n.len >= 2 && on(2)) {
        const hm = harmony(n.m, ch.pcs);
        if (hm !== null) this.pife(at(2), hm, n.len * STEP, vel(2), b2);
      }
      if (n.len >= 2 && on(3)) this.mallet('kalimba', at(3), n.m + 12, vel(3) * (LVL.sparkle / LVL.kalimba), b3);
    }
    if (sec.arp && st % 2 === 0) {
      const notes = arpNotes(ch.pcs);
      // up and down, resting on the bar's last eighth so nothing rings into the next chord
      const i = [0, 1, 2, 3, 4, 3, 2, -1][st >> 1];
      if (i >= 0) this.mallet('kalimba', at(1), notes[i], vel(1) * (st === 0 ? 0.62 : st % 6 === 0 ? 0.52 : 0.42), b0);
    }

    // bass
    for (const [hs, w, v] of BASS[sec.groove]) if (hs === st) this.bass(at(4), w === 'r' ? ch.bass : ch.fifth, v * vel(4), b0);
    if (on(2)) for (const [hs, w, v] of BASS_MORE[sec.groove]) if (hs === st) this.bass(at(4), w === 'r' ? ch.bass : ch.fifth, v * vel(4), b2);

    // comp: nylon guitar on the clave, or the sanfona on the off-beats in the baião
    if (sec.groove === 'bossa') {
      for (const [cs, v] of CLAVE[bar & 1]) if (cs === st) this.strum(at(5), voicing(ch.pcs, 67), v * vel(5), b0);
    } else if (st % 4 === 2) {
      this.sanfona(at(5), voicing(ch.pcs, 67), STEP * 1.6, (st % 8 === 2 ? 0.75 : 0.6) * vel(5), b0);
    }

    // pad: on every chord change, held until the next one
    if ((st === 0 || st === 8) && (s === 0 || sec.chords[half - 1] !== ch)) {
      let j = half + 1;
      while (j < sec.chords.length && sec.chords[j] === ch) j++;
      this.pad(t, voicing(ch.pcs, 64), (j * 8 - s) * STEP, b0);
    }

    // percussion
    if (st % 2 === 0) this.shaker(at(6), (st % 4 === 2 ? 0.55 : 0.25) * vel(6), k, 0);
    if (on(1)) {
      if (st % 2 === 1) this.shaker(at(6), (st % 4 === 3 ? 0.3 : 0.18) * vel(6), k, 1);
      if (sec.groove === 'bossa') {
        for (const [cs, v] of CLAVE[bar & 1]) if (cs === st) this.wood(at(7), v * vel(7), b1);
      } else if (st % 4 === 2) this.triangle(at(7), 0.9 * vel(7), b1);
    }
    if (on(3)) {
      if (st === 4 || st === 12) this.clap(at(8), vel(8), 3);
      if (sec.groove === 'bossa' && st % 4 === 2) this.triangle(at(9), 0.7 * vel(9), b3);
    }
  }

  // ----------------------------------------------------------------------------------- the voices

  private filter(type: BiquadFilterType, f: number, q: number, out?: AudioNode): BiquadFilterNode {
    const b = this.ctx.createBiquadFilter();
    b.type = type;
    b.frequency.value = f;
    // swept once per 128 samples instead of every sample: the same sound, a fraction of the work
    b.frequency.automationRate = 'k-rate';
    b.Q.value = q;
    if (out) b.connect(out);
    return b;
  }

  private osc(w: PeriodicWave | null, f: number, t: number, end: number): OscillatorNode {
    const o = this.ctx.createOscillator();
    if (w) o.setPeriodicWave(w);
    o.frequency.value = f;
    o.start(t);
    o.stop(end);
    return o;
  }

  /** a struck/plucked envelope: a quick rise, an exponential fall to -60 dB, then down to zero; returns the end */
  private hit(peak: number, t: number, att: number, dec: number, out: AudioNode): [GainNode, number] {
    const g = this.ctx.createGain();
    const p = Math.max(peak, 1e-4);
    g.gain.value = 0;
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(p, t + att);
    g.gain.exponentialRampToValueAtTime(p * 0.001, t + att + dec);
    g.gain.linearRampToValueAtTime(0, t + att + dec + 0.015);
    g.connect(out);
    return [g, t + att + dec + 0.03];
  }

  /** a held envelope: rise, hold, release to zero; returns the end */
  private held(peak: number, t: number, att: number, hold: number, rel: number, out: AudioNode): [GainNode, number] {
    const g = this.ctx.createGain();
    const h = Math.max(hold, att);
    g.gain.value = 0;
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(peak, t + att);
    g.gain.setValueAtTime(peak, t + h);
    g.gain.linearRampToValueAtTime(0, t + h + rel);
    g.connect(out);
    return [g, t + h + rel + 0.02];
  }

  private mallet(kind: Lead, t: number, m: number, v: number, out: AudioNode): void {
    const P = MALLET[kind];
    const f = hz(m);
    const dec = P.dec * Math.pow(2, -(m - 72) / 18);
    const [g1, end] = this.hit(LVL[kind] * v, t, P.att, dec, out);
    this.osc(kind === 'kalimba' ? this.waves.kalimba : this.waves.mallet, f, t, end).connect(g1);
    if (f * P.r2 < 9000) {
      const [g2, end2] = this.hit(LVL[kind] * v * P.l2, t, P.att, P.d2, out);
      this.osc(null, f * P.r2, t, end2).connect(g2);
    }
  }

  private bass(t: number, m: number, v: number, out: AudioNode): void {
    const f = hz(m);
    const lp = this.filter('lowpass', f * 7, -3.01);
    lp.frequency.setValueAtTime(f * 7, t);
    lp.frequency.exponentialRampToValueAtTime(f * 1.8, t + 0.3);
    const [g, end] = this.hit(LVL.bass * v, t, 0.006, 0.55, out);
    this.osc(this.waves.bass, f, t, end).connect(lp).connect(g);
  }

  private strum(t: number, notes: number[], v: number, out: AudioNode): void {
    const lp = this.filter('lowpass', 3200, -3.01, out);
    lp.frequency.setValueAtTime(3200, t);
    lp.frequency.exponentialRampToValueAtTime(1100, t + 0.35);
    notes.forEach((m, i) => {
      const ti = t + i * 0.014;
      const [g, end] = this.hit(LVL.guitar * v * (i === notes.length - 1 ? 1 : 0.85), ti, 0.004, 0.6, lp);
      this.osc(this.waves.guitar, hz(m), ti, end).connect(g);
    });
  }

  private sanfona(t: number, notes: number[], len: number, v: number, out: AudioNode): void {
    const lp = this.filter('lowpass', 2200, -3.01, out);
    for (const m of notes) {
      const [g, end] = this.held(LVL.sanfona * v, t, 0.012, len, 0.06, lp);
      this.osc(this.waves.reed, hz(m), t, end).connect(g);
    }
  }

  private pad(t: number, notes: number[], len: number, out: AudioNode): void {
    const lp = this.filter('lowpass', 2400, -3.01, out);
    for (const m of notes) {
      // short release: a voice moving by a semitone at a chord change doesn't smear into the next chord
      const [g, end] = this.held(LVL.pad, t, 0.3, len - 0.05, 0.25, lp);
      this.osc(this.waves.pad, hz(m), t, end).connect(g);
    }
  }

  /** a soft fife: breathy rise, a gentle vibrato that comes in late */
  private pife(t: number, m: number, len: number, v: number, out: AudioNode): void {
    const p = LVL.pife * v;
    const g = this.ctx.createGain();
    const h = Math.max(len - 0.04, 0.12);
    g.gain.value = 0;
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(p, t + 0.045);
    g.gain.linearRampToValueAtTime(p * 0.8, t + 0.16);
    g.gain.setValueAtTime(p * 0.8, t + h);
    g.gain.linearRampToValueAtTime(0, t + h + 0.1);
    g.connect(out);
    const end = t + h + 0.12;
    const o = this.osc(this.waves.pife, hz(m), t, end);
    const lfo = this.osc(null, 5.3, t, end);
    const depth = this.ctx.createGain();
    depth.gain.value = 0;
    depth.gain.setValueAtTime(0, t + 0.12);
    depth.gain.linearRampToValueAtTime(9, t + 0.35);
    lfo.connect(depth).connect(o.detune);
    o.connect(g);
  }

  private noiseHit(t: number, len: number, k: number): AudioBufferSourceNode {
    const src = this.ctx.createBufferSource();
    src.buffer = this.noise;
    src.start(t, h01(k, 7) * 0.8, len);
    return src;
  }

  private shaker(t: number, v: number, k: number, L: number): void {
    const [g] = this.hit(LVL.shaker * v, t, 0.006, 0.07, this.shakerIn[L]);
    this.noiseHit(t, 0.12, k).connect(g);
  }

  private wood(t: number, v: number, out: AudioNode): void {
    const [g, end] = this.hit(LVL.wood * v, t, 0.0015, 0.05, out);
    const o = this.osc(null, 1600, t, end);
    o.frequency.setValueAtTime(1600, t);
    o.frequency.exponentialRampToValueAtTime(1450, t + 0.03);
    o.connect(g);
  }

  private triangle(t: number, v: number, out: AudioNode): void {
    for (const [f, l] of [[5200, 1], [7650, 0.6]]) {
      const [g, end] = this.hit(LVL.triangle * v * l, t, 0.002, 0.45, out);
      this.osc(null, f, t, end).connect(g);
    }
  }

  private clap(t: number, v: number, L: number): void {
    const p = LVL.clap * v;
    const g = this.ctx.createGain();
    g.gain.value = 0;
    g.gain.setValueAtTime(0, t);
    // three quick slaps and a short tail
    for (const d of [0, 0.011, 0.022]) {
      g.gain.linearRampToValueAtTime(p, t + d + 0.002);
      g.gain.linearRampToValueAtTime(p * 0.25, t + d + 0.01);
    }
    g.gain.linearRampToValueAtTime(p, t + 0.026);
    g.gain.exponentialRampToValueAtTime(p * 0.001, t + 0.15);
    g.gain.linearRampToValueAtTime(0, t + 0.16);
    g.connect(this.clapIn[L]);
    this.noiseHit(t, 0.17, 1000 + Math.round(t * 100)).connect(g);
  }
}
