/**
 * What the game keeps on the phone (localStorage, nothing leaves the device): Panela do Dia
 * results, records, settings, the kid mode. Autoplay runs (?bot=1) never write.
 */

const PREFIX = 'pq.';

export const store = {
  readOnly: false,
  get<T>(key: string, def: T): T {
    try {
      const v = localStorage.getItem(PREFIX + key);
      return v === null ? def : (JSON.parse(v) as T);
    } catch {
      return def;
    }
  },
  set(key: string, v: unknown): void {
    if (this.readOnly) return;
    try { localStorage.setItem(PREFIX + key, JSON.stringify(v)); } catch { /* private mode: memory only */ }
  },
  del(key: string): void {
    if (this.readOnly) return;
    try { localStorage.removeItem(PREFIX + key); } catch { /* ignore */ }
  },
};

/** one finished panela, as the result screen and the share card need it */
export interface Result {
  kind: 'daily' | 'free' | 'practice' | 'challenge' | 'duo';
  /** Panela do Dia number, when the sequence is a daily one */
  day: number | null;
  seed: number;
  score: number;
  tier: number;
  complete: boolean;
  overflow: boolean;
  /** pieces dropped */
  at: number;
  length: number | null;
  cells: number[];
  overCell: number;
  merges: number;
  maxChain: number;
  pops: number;
  golds: number;
  /** left the counted attempt in the middle */
  abandoned?: boolean;
  /** two players */
  names?: [string, string];
  scores?: number[];
  loser?: number;
}

/** local date key, e.g. 2026-12-01 */
export function dateKey(d = new Date()): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
