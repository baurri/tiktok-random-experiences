import { Seq, type Item } from '../sim/seq.ts';

/**
 * The shared pot's pieces for the Panela da Galera: the usual seeded sequence (Seq) plus what the match
 * puts in by hand. Maxixes sent by cards go in at the current spot (the pieces from there on wait
 * behind them), the Coringa replaces the piece in hand, and a burn takes out the Maxixes that were
 * still waiting. The normal pieces keep their seeded order, so the same seed and the same plays give
 * the same match.
 */
export class PartySeq extends Seq {
  private list: Item[] = [];
  /** base pieces taken from the seeded sequence so far */
  private used = 0;

  at(i: number): Item | null {
    if (i < 0) return null;
    while (this.list.length <= i) this.list.push(super.at(this.used++)!);
    return this.list[i];
  }

  /** these pieces go in at index i */
  insert(i: number, items: Item[]): void {
    this.at(i);
    this.list.splice(i, 0, ...items);
  }

  /** n pieces leave from index i on */
  remove(i: number, n: number): void {
    if (n <= 0) return;
    this.at(i + n - 1);
    this.list.splice(i, n);
  }

  /** the piece at index i becomes this one */
  replace(i: number, item: Item): void {
    this.at(i);
    this.list[i] = item;
  }
}
