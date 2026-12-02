/** Small DOM helpers for the HTML screens over the game. */

export const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

/** text safe to put inside HTML (names come from links) */
export function esc(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!);
}

/** a modal card over everything (the screen below stays); resolves when closed */
export function modal(html: string, wire: (root: HTMLElement, close: (v?: unknown) => void) => void): Promise<unknown> {
  return new Promise((resolve) => {
    const root = $('modal');
    root.innerHTML = `<div class="card">${html}</div>`;
    root.classList.remove('hidden');
    const close = (v?: unknown) => {
      root.classList.add('hidden');
      root.innerHTML = '';
      resolve(v);
    };
    wire(root, close);
  });
}

export function fmt(n: number): string {
  return Math.round(n).toLocaleString('pt-BR');
}

/** "1 ponto", "812 pontos" */
export function pts(n: number): string {
  return `${fmt(n)} ${Math.round(n) === 1 ? 'ponto' : 'pontos'}`;
}

/** "faltou 1 ponto", "faltaram 34 pontos" */
export function missing(n: number): string {
  return `${Math.round(n) === 1 ? 'faltou' : 'faltaram'} ${pts(n)}`;
}
