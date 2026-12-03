import { Assets, Texture } from 'pixi.js';
import { Rng } from '../game/sim/rng.ts';
import { dayDate, dayNumber } from './sim/daily.ts';
import { hash32 } from './sim/seq.ts';

/**
 * Daily themes ("skins do dia"). Each day the scene behind the pot and the outfits of the special
 * pieces 6–8 (Mini Quiabo, Quiabo Mocassim, Quiabo Lendário) change, the same for everyone; every
 * mode uses the day's theme, and the two characters on the pot's rim wear its outfit. Pieces 0–5,
 * the Maxixe, the rules and the share-text emojis never change, and nothing here touches the Pot
 * (presentation only: replays stay identical).
 *
 * Art, one folder per theme: public/themes/<id>/bg.jpg (720x1280, replaces the kitchen),
 * p6.png, p7.png, p8.png (256x256, framed like merge/piece_06..08) and theme.json
 * ({"id", "name", "tagline", "accent": "#RRGGBB", "potTint": "#RRGGBB" | null}). Only the day's
 * theme is downloaded. Each file falls back on its own: to the default theme's file
 * (themes/cozinha/, where p6..p8 are the specials with the second leg) and then to the original art
 * (scene/kitchen.jpg, merge/piece_06..08.png) and the names below, so loading never breaks.
 * The rim characters in the theme's outfit (hero_actions, jilo_actions, jilo_roar, jilo_walk .png +
 * .json, made by tools/theme_chars.py) are loaded by view/assets.ts, falling back to frames/.
 *
 * ?theme=<id> forces a theme (tests, previews); nothing about it is saved.
 */

export const THEME_IDS = ['cozinha', 'restaurante', 'piquenique', 'praia', 'arraia', 'carnaval', 'roca', 'espaco', 'pirata', 'fliperama', 'natal'] as const;
export type ThemeId = (typeof THEME_IDS)[number];

/** the animated flames (heat.ts) over the burner painted at the bottom of pot.png */
export interface FlameFit {
  /** offset, design px */
  dx: number;
  dy: number;
  /** flame size (1: as painted) */
  scale: number;
  /** false: no animated flames and no burner glow */
  show: boolean;
}

interface Def {
  name: string;
  tagline: string;
  /** subtle UI accent, #rrggbb */
  accent: string;
  flames?: Partial<FlameFit>;
}

/**
 * Built-in names (used while theme.json is missing) and the flame fit of each theme. The pot and
 * its gas burner (pot.png) are drawn over every scene, so the flames stay on that burner in all of
 * them: checked on each background; change a fit here if a scene ever needs it.
 */
const DEFS: Record<ThemeId, Def> = {
  cozinha: { name: 'Cozinha do Quiabo', tagline: 'A panela de sempre, no fogão de casa.', accent: '#ffd23f' },
  restaurante: { name: 'Restaurante Chique', tagline: 'Smoking, luz de vela e panela de cobre.', accent: '#e2b44f' },
  piquenique: { name: 'Piquenique no Parque', tagline: 'Toalha xadrez, cesta de vime e céu azul.', accent: '#ff6b5e' },
  praia: { name: 'Quiosque na Praia', tagline: 'Coqueiro, mar azul e mocassim com meia.', accent: '#35d0c8' },
  arraia: { name: 'Arraiá do Quiabo', tagline: 'Bandeirinha, fogueira e quadrilha!', accent: '#ffb43a' },
  carnaval: { name: 'Bloco de Carnaval', tagline: 'Confete, serpentina e o Rei Momo.', accent: '#ff4fb0' },
  roca: { name: 'Roça Mineira', tagline: 'Fogão a lenha, café coado e queijo.', accent: '#d8834a' },
  espaco: { name: 'Estação Espacial', tagline: 'Panela no fogo em gravidade zero.', accent: '#5fd6ff' },
  pirata: { name: 'Navio Pirata', tagline: 'Barril, lanterna e baú de tesouro.', accent: '#f2b33d' },
  fliperama: { name: 'Fliperama Neon', tagline: 'Neon, fichas e muito anos 90.', accent: '#ff5ce1' },
  natal: { name: 'Natal Tropical', tagline: 'Gorro de Papai Noel e ventilador ligado.', accent: '#ff4d4d' },
};

const FLAMES: FlameFit = { dx: 0, dy: 0, scale: 1, show: true };

// ------------------------------------------------------------------------------------- daily pick

/** themes in one rotation cycle: each appears once per cycle */
const N = THEME_IDS.length;
/** the same theme does not come back within this many days (seasonal dates included), when avoidable */
const NEAR = 5;
/** seed of the shuffles; changing it changes every day's theme (this one starts with the Restaurante on day #2) */
const SALT = 0x525d;
const TRIES = 400;

/** Carnaval: Saturday to Tuesday before Ash Wednesday (Easter - 46 days); day number of the Saturday */
function carnivalSaturday(y: number): number {
  // Easter Sunday, anonymous Gregorian algorithm
  const a = y % 19, b = Math.floor(y / 100), c = y % 100, d = Math.floor(b / 4), e = b % 4;
  const f = Math.floor((b + 8) / 25), g = Math.floor((b - f + 1) / 3);
  const h = (19 * a + b - d - g + 15) % 30;
  const i = Math.floor(c / 4), k = c % 4;
  const l = (32 + 2 * e + 2 * i - h - k) % 7;
  const m = Math.floor((a + 11 * h + 22 * l) / 451);
  const month = Math.floor((h + l - 7 * m + 114) / 31);
  const day = ((h + l - 7 * m + 114) % 31) + 1;
  return dayNumber(new Date(y, month - 1, day)) - 50;
}

/** dates that beat the rotation: Natal (24–25 Dec), Carnaval (Sat–Tue; 6–9 Feb 2027), Festa Junina (13, 24, 29 Jun) */
export function seasonalTheme(n: number): ThemeId | null {
  const date = dayDate(n);
  const m = date.getMonth() + 1;
  const d = date.getDate();
  if (m === 12 && (d === 24 || d === 25)) return 'natal';
  if (m === 6 && (d === 13 || d === 24 || d === 29)) return 'arraia';
  if (m === 2 || m === 3) {
    const sat = carnivalSaturday(date.getFullYear());
    if (n >= sat && n <= sat + 3) return 'carnaval';
  }
  return null;
}

function shuffled(cycle: number, k: number): ThemeId[] {
  const rng = new Rng(hash32(cycle * 1013 + k * 7919 + SALT));
  const a = [...THEME_IDS] as ThemeId[];
  for (let i = a.length - 1; i > 0; i--) {
    const j = rng.int(i + 1);
    [a[i], a[j]] = [a[j], a[i]];
  }
  // day #1 (the launch) was the kitchen
  if (cycle === 0) a.unshift(...a.splice(a.indexOf('cozinha'), 1));
  return a;
}

/** plan[n - 1]: theme of day n, planned cycle by cycle (deterministic, so the same for everyone) */
const plan: ThemeId[] = [];
let cycles = 0;

/**
 * The next cycle: the next N non-seasonal days get a seeded shuffle of all N themes. Of the first
 * TRIES shuffles (in seed order) it keeps the one with the lowest cost: the same theme on two days
 * in a row (seasonal neighbours included) is never chosen when avoidable, and a theme coming back
 * within NEAR days of its last showing or of its seasonal date costs more the sooner it is.
 */
function planCycle(): void {
  const c = cycles++;
  const start = plan.length + 1;
  const rot: number[] = [];
  for (let d = start; rot.length < N; d++) if (!seasonalTheme(d)) rot.push(d);
  const shown = (d: number, P: ThemeId[]): ThemeId | null => {
    if (d < 1) return null;
    if (d <= plan.length) return plan[d - 1];
    const s = seasonalTheme(d);
    if (s) return s;
    const i = rot.indexOf(d);
    return i >= 0 ? P[i] : null;   // a later cycle: checked when that cycle is planned
  };
  const cost = (P: ThemeId[]) => {
    let s = 0;
    rot.forEach((d, i) => {
      if (shown(d - 1, P) === P[i] || shown(d + 1, P) === P[i]) s += 1000;
      for (let k = 2; k <= NEAR; k++) {
        if (shown(d - k, P) === P[i]) s += NEAR + 1 - k;
        if (seasonalTheme(d + k) === P[i]) s += NEAR + 1 - k;
      }
    });
    return s;
  };
  let best = shuffled(c, 0);
  let low = cost(best);
  for (let k = 1; k < TRIES && low > 0; k++) {
    const P = shuffled(c, k);
    const s = cost(P);
    if (s < low) { best = P; low = s; }
  }
  for (let d = start; d <= rot[N - 1]; d++) plan[d - 1] = seasonalTheme(d) ?? best[rot.indexOf(d)];
}

/** the theme of Panela do Dia #n (a clock before day #1 gets the kitchen) */
export function themeOfDay(n: number): ThemeId {
  if (!(n >= 1)) return 'cozinha';
  while (plan.length < n) planCycle();
  return plan[n - 1];
}

/** the day's theme, or the one forced with ?theme=<id> */
export function pickTheme(day: number, q: URLSearchParams): { id: ThemeId; forced: boolean } {
  const f = (q.get('theme') ?? '').toLowerCase();
  if ((THEME_IDS as readonly string[]).includes(f)) return { id: f as ThemeId, forced: true };
  return { id: themeOfDay(day), forced: false };
}

// ------------------------------------------------------------------------------------- state

export interface Theme {
  /** the theme on screen: the day's pick, or 'cozinha' when none of its art could be loaded */
  id: ThemeId;
  /** the day's pick (or the forced one) */
  planned: ThemeId;
  forced: boolean;
  name: string;
  tagline: string;
  /** subtle UI accent, #rrggbb */
  accent: string;
  /** optional multiply tint of the pot (its burner keeps its colors) */
  potTint: number | null;
  flames: FlameFit;
  /** files that came from the theme's own folder */
  own: { json: boolean; bg: boolean; specials: [boolean, boolean, boolean] };
  /** urls in use (the HTML screens and the share card load these) */
  bgUrl: string | null;
  specialUrls: [string, string, string];
}

function base(id: ThemeId, forced: boolean): Theme {
  const d = DEFS[id];
  return {
    id, planned: id, forced, name: d.name, tagline: d.tagline, accent: d.accent, potTint: null,
    flames: { ...FLAMES, ...d.flames },
    own: { json: false, bg: false, specials: [false, false, false] },
    bgUrl: 'scene/kitchen.jpg', specialUrls: ['merge/piece_06.png', 'merge/piece_07.png', 'merge/piece_08.png'],
  };
}

/** the theme in use (filled by loadTheme before the first screen) */
export const THEME: Theme = base('cozinha', false);

/** art of a piece for the HTML screens and the share card: the theme's for 6..8 */
export function pieceSrc(tier: number): string {
  return tier >= 6 && tier <= 8 ? THEME.specialUrls[tier - 6] : `merge/piece_0${tier}.png`;
}

/** a special piece in a new outfit today (not the default theme's) */
export function surprise(tier: number): boolean {
  return THEME.id !== 'cozinha' && tier >= 6 && tier <= 8 && THEME.own.specials[tier - 6];
}

export function hexColor(s: string): number {
  return parseInt(s.slice(1), 16);
}

// ------------------------------------------------------------------------------------- loading

const TEX = { autoGenerateMipmaps: true, scaleMode: 'linear' as const };
const HEX = /^#[0-9a-f]{6}$/i;

/** the first url that loads as a texture (a missing file is a 404, or the server's index.html) */
async function firstTexture(urls: string[]): Promise<{ tex: Texture; i: number } | null> {
  for (let i = 0; i < urls.length; i++) {
    try {
      const tex = await Assets.load<Texture>({ src: urls[i], data: TEX });
      if (tex?.source) return { tex, i };
    } catch { /* missing or not an image: try the next */ }
  }
  return null;
}

async function readJson(id: ThemeId): Promise<Record<string, unknown> | null> {
  try {
    const res = await fetch(`themes/${id}/theme.json`);
    if (!res.ok) return null;
    const j: unknown = await res.json();
    return j && typeof j === 'object' && !Array.isArray(j) ? (j as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

function text(v: unknown, max: number): string | null {
  return typeof v === 'string' && v.trim() && v.trim().length <= max ? v.trim() : null;
}

/**
 * Loads the theme's scene, its special pieces (tiers 6..8) and its theme.json, all at once, each
 * with its own fallback chain; fills THEME. `tick` is called once per finished file (5 in all).
 */
export async function loadTheme(id: ThemeId, forced: boolean, tick: () => void = () => {}): Promise<{ bg: Texture | null; specials: Texture[] }> {
  Object.assign(THEME, base(id, forced));
  const chain = (file: string, original: string) =>
    [`themes/${id}/${file}`, ...(id !== 'cozinha' ? [`themes/cozinha/${file}`] : []), original];
  const bgUrls = chain('bg.jpg', 'scene/kitchen.jpg');
  const pUrls = [6, 7, 8].map((t) => chain(`p${t}.png`, `merge/piece_0${t}.png`));
  const done = <T>(p: Promise<T>) => p.then((v) => { tick(); return v; });
  const [json, bg, ...sp] = await Promise.all([done(readJson(id)), done(firstTexture(bgUrls)), ...pUrls.map((u) => done(firstTexture(u)))]);

  const t = THEME;
  t.own.bg = bg?.i === 0;
  t.bgUrl = bg ? bgUrls[bg.i] : null;
  sp.forEach((s, k) => {
    t.own.specials[k] = s?.i === 0;
    if (s) t.specialUrls[k] = pUrls[k][s.i];
  });
  const visible = id === 'cozinha' || t.own.bg || t.own.specials.some(Boolean);
  if (!visible) {
    // nothing of the day's theme is online yet: it is the kitchen (name and look), without an announcement
    const { bgUrl, specialUrls } = t;
    Object.assign(t, base('cozinha', forced), { planned: id, bgUrl, specialUrls });
  } else if (json) {
    t.own.json = true;
    t.name = text(json.name, 40) ?? t.name;
    t.tagline = text(json.tagline, 90) ?? t.tagline;
    if (typeof json.accent === 'string' && HEX.test(json.accent)) t.accent = json.accent.toLowerCase();
    t.potTint = typeof json.potTint === 'string' && HEX.test(json.potTint) ? hexColor(json.potTint) : null;
  }
  return { bg: bg?.tex ?? null, specials: sp.map((s) => s?.tex ?? Texture.EMPTY) };
}
