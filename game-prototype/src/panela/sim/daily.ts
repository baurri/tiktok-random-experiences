import { hash32 } from './seq.ts';

/**
 * Panela do Dia numbering: #1 is 1 Dec 2026, counted on the player's own calendar (like Wordle).
 * The seed of day n comes from public/panela/daily.json when the tester robot already played it
 * (tools/panela_daily.ts); otherwise from the plain formula with k = 0.
 */

const EPOCH = Date.UTC(2026, 11, 1);
const DAY = 86400000;

export function dayNumber(now = new Date()): number {
  return Math.floor((Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) - EPOCH) / DAY) + 1;
}

export function dayDate(n: number): Date {
  const d = new Date(EPOCH + (n - 1) * DAY);
  return new Date(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
}

/** k: retry index when the tester rejects a sequence */
export function dailySeed(n: number, k = 0): number {
  return hash32(n * 1009 + k * 7 + 0x5a11);
}

export interface DailyEntry {
  seed: number;
  /** the robot's result on this panela (shown on the result card) */
  robot: { score: number; tier: number; complete: boolean };
}

export type DailyTable = Record<string, DailyEntry>;
