import { dateKey, store } from './store.ts';
import { modal } from './ui.ts';

/**
 * Modo criança (ECA Digital): a daily time limit chosen by an adult, and an adult gate in front of
 * everything that leaves the game (share, WhatsApp, video download, links) and in front of the
 * settings themselves. No ads, no purchases and no chat exist in this prototype at all.
 */

export interface KidsPrefs {
  on: boolean;
  /** minutes per day, 0: no limit */
  limit: number;
}

export class Kids {
  prefs: KidsPrefs = store.get('kids', { on: false, limit: 30 });
  private usedToday = store.get(`kidsTime.${dateKey()}`, 0);
  private unsaved = 0;
  /** extra minutes an adult granted today */
  private extra = store.get(`kidsExtra.${dateKey()}`, 0);

  get on(): boolean { return this.prefs.on; }

  save(): void {
    store.set('kids', this.prefs);
  }

  /** count play time (call every frame while a panela is running) */
  addTime(dt: number): void {
    if (!this.on) return;
    this.usedToday += dt;
    this.unsaved += dt;
    if (this.unsaved > 5) this.flush();
  }

  flush(): void {
    this.unsaved = 0;
    store.set(`kidsTime.${dateKey()}`, Math.round(this.usedToday));
  }

  overLimit(): boolean {
    return this.on && this.prefs.limit > 0 && this.usedToday >= (this.prefs.limit + this.extra) * 60;
  }

  minutesLeft(): number {
    return Math.max(0, Math.ceil((this.prefs.limit + this.extra) - this.usedToday / 60));
  }

  grant(minutes: number): void {
    this.extra += minutes;
    store.set(`kidsExtra.${dateKey()}`, this.extra);
  }

  /** passes right away when the kid mode is off; otherwise asks an adult */
  async guard(): Promise<boolean> {
    return !this.on || this.gate();
  }

  /** "Só adultos": a multiplication typed on a keypad (the sum alone, no explanation) */
  gate(): Promise<boolean> {
    const a = 12 + Math.floor(Math.random() * 13);
    const b = 3 + Math.floor(Math.random() * 6);
    return modal(`
      <h1 class="txt">🔒 Só adultos</h1>
      <div class="gate-q txt" aria-label="Quanto é ${a} vezes ${b}?">${a} × ${b} = ?</div>
      <div class="gate-answer" id="gAns">&nbsp;</div>
      <div class="keypad">${[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<button data-k="${n}">${n}</button>`).join('')}<button data-k="x">⌫</button><button data-k="0">0</button><button data-k="ok" class="ok">OK</button></div>
      <button class="btn alt" id="gCancel">Voltar</button>`, (root, close) => {
      let typed = '';
      const ans = root.querySelector<HTMLElement>('#gAns')!;
      root.querySelectorAll<HTMLElement>('[data-k]').forEach((el) => el.addEventListener('click', () => {
        const k = el.dataset.k!;
        if (k === 'x') typed = typed.slice(0, -1);
        else if (k === 'ok') {
          if (Number(typed) === a * b) { close(true); return; }
          typed = '';
          ans.classList.remove('wrong');
          void ans.offsetWidth;
          ans.classList.add('wrong');
        } else if (typed.length < 4) typed += k;
        ans.textContent = typed || ' ';
      }));
      root.querySelector('#gCancel')!.addEventListener('click', () => close(false));
    }).then((v) => v === true);
  }
}
