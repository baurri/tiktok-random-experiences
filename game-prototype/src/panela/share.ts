import { dayDate } from './sim/daily.ts';
import { NAMES, TOP } from './sim/rules.ts';
import type { Result } from './store.ts';
import { THEME, pieceSrc } from './themes.ts';
import { fmt, pts } from './ui.ts';

/**
 * Sharing without a server: a short text (the game, which panela, the score, the call, the link, one
 * per line), a card image (the mode's badge and colors, the day, the theme, the ladder of the pieces
 * reached), and the challenge link that carries everything needed to replay the same panela (the day
 * or the seed) plus the score to beat.
 * Solo play carries no names. One panela, one attempt that counts (main.ts): a practice ("treino")
 * says so and carries no challenge, only the game's link.
 */


export interface ShareCtx {
  /** a challenge: the score that was to beat */
  target?: { score: number } | null;
  /** a practice ("treino"): it beats nobody and challenges nobody */
  practice?: boolean;
}

export function baseUrl(): string {
  return location.origin + location.pathname.replace(/index\.html$/, '');
}

export function challengeUrl(r: Result): string {
  const q = new URLSearchParams();
  if (r.day !== null) q.set('d', String(r.day));
  else q.set('s', String(r.seed));
  q.set('p', String(r.score));
  q.set('t', String(Math.max(0, r.tier)));
  return `${baseUrl()}?${q}`;
}

export function shortDate(n: number): string {
  return dayDate(n).toLocaleDateString('pt-BR', { day: 'numeric', month: 'short' }).replace('.', '');
}

/** the line under the title, the same on the result screen, the card and the clip: the day and the
 *  day's theme (the free panela: its name and the theme); a practice says so */
export function subtitle(r: Result, practice = r.kind === 'practice'): string {
  if (r.kind === 'duo') return 'Panela a dois';
  return `${r.day !== null ? shortDate(r.day) : 'Panela livre'} · ${THEME.name}${practice ? ' · treino' : ''}`;
}

/** where the Panela do Dia stopped, as numbers ("34/80"); the free panela has no end to count to */
export function stopAt(r: Result): string {
  return r.length !== null ? `${r.at}/${r.length}` : '';
}

/** which panela, short: the mode's badge on the card and the line under the game's name in the text */
export function modeName(r: Result): string {
  if (r.kind === 'duo') return 'Panela a dois';
  return r.day !== null ? `Panela do Dia #${r.day}` : 'Panela Livre';
}

/** the call, the same on the card, in the text and at the end of the clip. Dec 4 2026: "Consegue me
 *  superar?" read as stiff ("careta"): playful, informal, picked by the score so friends don't all get
 *  the same line. No double meanings ("bate a minha" was dropped on Dec 3). */
const CALLS = ['Duvido você passar!', 'Vai encarar?', 'Sua vez. Duvido!', 'Se for brabo, passa essa!', 'Quero ver passar!'];
export function callLine(r: Result, ctx: ShareCtx): string {
  if (r.kind === 'duo') return 'Revanche?';
  if (ctx.practice) return 'Vem jogar também!';
  if (ctx.target && r.score > ctx.target.score) return 'Passei! Sua vez!';
  return CALLS[Math.abs(r.score) % CALLS.length];
}

/** the text that goes with a share (on WhatsApp often alone), one thing per line so nothing wraps in
 *  the middle (Dec 4 2026): the game, which panela, the score, a blank line, the call, the link. Bold is
 *  WhatsApp's *...* */
export function shareText(r: Result, ctx: ShareCtx, link: string | null): string {
  const tail = link ? ['', `${callLine(r, ctx)} ${r.kind === 'duo' ? '😏' : '👇'}`, link] : [];
  if (r.kind === 'duo' && r.names && r.scores) {
    return ['🍲 *PANELA A DOIS*', `${r.names[0]} ${fmt(r.scores[0])} × ${fmt(r.scores[1])} ${r.names[1]}`, ...tail].join('\n');
  }
  return ['🍲 *PANELA DO QUIABO*', `${modeName(r)}${ctx.practice ? ' (treino)' : ''}`, `🏆 *${pts(r.score)}*`, ...tail].join('\n');
}

function loadImg(src: string): Promise<HTMLImageElement> {
  return new Promise((res, rej) => {
    const im = new Image();
    im.onload = () => res(im);
    im.onerror = rej;
    im.src = src;
  });
}

/** the piece's shape filled with one color, on a canvas M px bigger on each side */
const M = 3;
function shape(im: HTMLImageElement, size: number, color: string): HTMLCanvasElement {
  const c = document.createElement('canvas');
  c.width = c.height = size + 2 * M;
  const g = c.getContext('2d')!;
  g.drawImage(im, M, M, size, size);
  g.globalCompositeOperation = 'source-in';
  g.fillStyle = color;
  g.fillRect(0, 0, c.width, c.height);
  return c;
}

/** a piece still to reach: its shape, dark, with a thin light edge (the menu's secret look); drawn
 *  M px up and left of the piece's own box */
function silhouette(im: HTMLImageElement, size: number): HTMLCanvasElement {
  const light = shape(im, size, 'rgba(255,255,255,0.5)');
  const dark = shape(im, size, '#2a1838');
  const c = document.createElement('canvas');
  c.width = c.height = size + 2 * M;
  const g = c.getContext('2d')!;
  for (const [dx, dy] of [[-1.5, 0], [1.5, 0], [0, -1.5], [0, 1.5]]) g.drawImage(light, dx, dy);
  g.drawImage(dark, 0, 0);
  return c;
}

function outlined(g: CanvasRenderingContext2D, s: string, x: number, y: number, size: number, fill: string, stroke = 14): void {
  g.font = `${size}px "Lilita One", system-ui, sans-serif`;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.lineJoin = 'round';
  g.lineWidth = stroke;
  g.strokeStyle = '#1b0d26';
  g.strokeText(s, x, y);
  g.fillStyle = fill;
  g.fillText(s, x, y);
}

/** each mode has its own look on the card, so a friend's score says at a glance where it came from
 *  (Dec 4 2026: the daily and the free cards were identical): background, badge color */
const LOOK = {
  daily: { top: '#3a1d58', bottom: '#140a1e', fade: '20,10,30', badge: '#ff8a3d' },
  free: { top: '#14485a', bottom: '#08161d', fade: '8,22,29', badge: '#22b8a8' },
  duo: { top: '#5a1d4a', bottom: '#1e0a18', fade: '30,10,24', badge: '#e8508f' },
};

/** a pill with outlined text, centered at (x, y) */
function badge(g: CanvasRenderingContext2D, s: string, x: number, y: number, size: number, fill: string): void {
  g.font = `${size}px "Lilita One", system-ui, sans-serif`;
  const w = g.measureText(s).width + size * 1.3;
  const h = size * 1.55;
  g.beginPath();
  if (typeof g.roundRect === 'function') g.roundRect(x - w / 2, y - h / 2, w, h, h / 2); else g.rect(x - w / 2, y - h / 2, w, h);
  g.fillStyle = fill;
  g.fill();
  g.lineWidth = 8;
  g.strokeStyle = '#1b0d26';
  g.stroke();
  outlined(g, s, x, y + 2, size, '#ffffff', 10);
}

/** result card, 1080x1350 PNG (fits WhatsApp, Instagram and stories), over the day's scene. The blocks
 *  are stacked with even gaps and the stack is centered (Dec 4 2026: fixed rows left empty bands when a
 *  line was missing) */
export async function cardImage(r: Result, ctx: ShareCtx, linkText: string): Promise<Blob> {
  const W = 1080;
  const H = 1350;
  const c = document.createElement('canvas');
  c.width = W;
  c.height = H;
  const g = c.getContext('2d')!;
  const duo = r.kind === 'duo' && !!r.names && !!r.scores;
  const look = duo ? LOOK.duo : r.day !== null ? LOOK.daily : LOOK.free;
  const bg = g.createLinearGradient(0, 0, 0, H);
  bg.addColorStop(0, look.top);
  bg.addColorStop(1, look.bottom);
  g.fillStyle = bg;
  g.fillRect(0, 0, W, H);
  try {
    if (!THEME.bgUrl) throw new Error('no scene');
    const k = await loadImg(THEME.bgUrl);
    g.globalAlpha = 0.28;
    g.drawImage(k, 0, 0, W, W * (k.height / k.width));
    g.globalAlpha = 1;
    const fade = g.createLinearGradient(0, 300, 0, H);
    fade.addColorStop(0, `rgba(${look.fade},0)`);
    fade.addColorStop(1, `rgba(${look.fade},1)`);
    g.fillStyle = fade;
    g.fillRect(0, 300, W, H - 300);
  } catch { /* plain background */ }
  const practice = !!ctx.practice;
  const t = Math.max(0, r.tier);
  const pieces = await Promise.all(Array.from({ length: TOP + 1 }, (_, i) => loadImg(pieceSrc(i)).catch(() => null)));

  // the blocks, top to bottom: [height, draw at the block's center y]
  const blocks: [number, (y: number) => void][] = [];
  const gap = (h: number) => blocks.push([h, () => {}]);
  blocks.push([100, (y) => outlined(g, 'PANELA DO QUIABO', W / 2, y, 96, '#ffd23f', 18)]);
  gap(26);
  blocks.push([84, (y) => badge(g, modeName(r).toUpperCase(), W / 2, y, 52, look.badge)]);
  const detail = duo ? '' : `${r.day !== null ? `${shortDate(r.day)} · ` : ''}${THEME.name}${practice ? ' · treino' : ''}`;
  if (detail) { gap(14); blocks.push([46, (y) => outlined(g, detail, W / 2, y, 40, '#ffffff', 10)]); }
  gap(12);
  blocks.push([330, (y) => {
    const glow = g.createRadialGradient(W / 2, y, 40, W / 2, y, 260);
    glow.addColorStop(0, 'rgba(255,210,63,0.55)');
    glow.addColorStop(1, 'rgba(255,210,63,0)');
    g.fillStyle = glow;
    g.fillRect(W / 2 - 300, y - 270, 600, 540);
    const big = pieces[t];
    if (big) g.drawImage(big, W / 2 - 165, y - 165, 330, 330);
  }]);
  blocks.push([66, (y) => outlined(g, NAMES[t], W / 2, y, 60, '#ffffff', 14)]);
  gap(16);
  if (duo) {
    blocks.push([80, (y) => outlined(g, `${r.names![0]} ${fmt(r.scores![0])} × ${fmt(r.scores![1])} ${r.names![1]}`, W / 2, y, 70, '#ffd23f', 16)]);
    if (r.loser !== undefined && r.loser >= 0) { gap(10); blocks.push([60, (y) => outlined(g, `${r.names![r.loser!]} transbordou!`, W / 2, y, 52, '#ff8a8a', 12)]); }
  } else {
    blocks.push([124, (y) => outlined(g, pts(r.score), W / 2, y, 118, '#ffd23f', 20)]);
    gap(26);
    // the ladder: every piece from the Semente up, the ones reached in color (the best one ringed), the
    // rest as dark silhouettes, still to reach
    blocks.push([100, (y) => {
      const n = TOP + 1;
      const size = 88;
      const sp = 26;
      const x0 = W / 2 - (n * size + (n - 1) * sp) / 2 + size / 2;
      for (let i = 0; i < n; i++) {
        const x = x0 + i * (size + sp);
        if (i > 0) outlined(g, '›', x - (size + sp) / 2, y - 2, 40, 'rgba(255,255,255,0.55)', 6);
        const im = pieces[i];
        if (i === t) {
          const ring = g.createRadialGradient(x, y, size * 0.35, x, y, size * 0.85);
          ring.addColorStop(0, 'rgba(255,210,63,0.75)');
          ring.addColorStop(1, 'rgba(255,210,63,0)');
          g.fillStyle = ring;
          g.fillRect(x - size, y - size, size * 2, size * 2);
        }
        if (!im) continue;
        const s2 = i === t ? size * 1.12 : size;
        if (i <= t) g.drawImage(im, x - s2 / 2, y - s2 / 2, s2, s2);
        else g.drawImage(silhouette(im, size), x - size / 2 - M, y - size / 2 - M);
      }
    }]);
    // one short line: completed or where it whistled (piece n of the panela), and a challenge beaten
    const end = [r.complete ? 'Completa!' : r.overflow && r.length !== null ? `Apitou! ${stopAt(r)}` : '',
      !practice && ctx.target && r.score > ctx.target.score ? 'Meta batida!' : ''].filter(Boolean).join(' · ');
    if (end) { gap(22); blocks.push([52, (y) => outlined(g, end, W / 2, y, 46, r.complete || !r.overflow ? '#7dff9a' : '#ffb3b3', 12)]); }
  }
  gap(44);
  blocks.push([70, (y) => outlined(g, callLine(r, ctx), W / 2, y, 64, '#ffd23f', 14)]);
  gap(10);
  blocks.push([40, (y) => outlined(g, linkText, W / 2, y, 36, '#ffffff', 9)]);

  let y = (H - blocks.reduce((s, [h]) => s + h, 0)) / 2;
  for (const [h, draw] of blocks) { draw(y + h / 2); y += h; }
  return new Promise((res, rej) => c.toBlob((b) => (b ? res(b) : rej(new Error('toBlob'))), 'image/png'));
}

// ------------------------------------------------------------------ Panela da Galera

/** one finished Galera match, as the end screen and the share card need it (players in ranking order) */
export interface GaleraSummary {
  players: { name: string; color: number; burns: number; points: number }[];
  /** the biggest fusion: its tier and who made it */
  best: { tier: number; name: string } | null;
  /** who sent the most Maxixes */
  sent: { n: number; name: string } | null;
  /** the biggest +2 pile passed on */
  stack: { n: number; name: string } | null;
  minutes: number;
}


/** WhatsApp-friendly text: the winner and the call, the link on its own line (the ranking and the stats
 *  are on the card image) */
export function galeraText(s: GaleraSummary, link: string): string {
  const win = s.players[0];
  return ['🍲 *PANELA DA GALERA*', ...(win ? [`👑 ${win.name} venceu!`] : []), '', 'Chama a galera e bora 🔥', link].join('\n');
}

/** the Galera's card, 1080x1350 PNG: the winner, the ranking in player colors, the stats */
export async function galeraCardImage(s: GaleraSummary, colors: string[], linkText: string): Promise<Blob> {
  const c = document.createElement('canvas');
  c.width = 1080;
  c.height = 1350;
  const g = c.getContext('2d')!;
  const bg = g.createLinearGradient(0, 0, 0, 1350);
  bg.addColorStop(0, '#3a1d58');
  bg.addColorStop(1, '#140a1e');
  g.fillStyle = bg;
  g.fillRect(0, 0, 1080, 1350);
  outlined(g, 'PANELA DA GALERA', 540, 100, 92, '#ffd23f', 18);
  const win = s.players[0];
  const pieces = await Promise.all(Array.from({ length: TOP + 1 }, (_, i) => loadImg(pieceSrc(i)).catch(() => null)));
  // the winner, big, with a glow in their color
  const glow = g.createRadialGradient(540, 330, 30, 540, 330, 230);
  glow.addColorStop(0, `${colors[win.color]}aa`);
  glow.addColorStop(1, `${colors[win.color]}00`);
  g.fillStyle = glow;
  g.fillRect(260, 100, 560, 460);
  const avatar = pieces[win.color];
  if (avatar) g.drawImage(avatar, 540 - 120, 330 - 120, 240, 240);
  outlined(g, `${win.name} venceu!`, 540, 520, 84, colors[win.color], 16);
  // the ranking
  const n = s.players.length;
  const rowH = n > 4 ? 78 : 92;
  let y = 610;
  s.players.forEach((p, i) => {
    g.fillStyle = 'rgba(27,13,38,0.82)';
    g.beginPath();
    if (typeof g.roundRect === 'function') g.roundRect(150, y, 780, rowH - 14, 28); else g.rect(150, y, 780, rowH - 14);
    g.fill();
    g.lineWidth = 6;
    g.strokeStyle = colors[p.color];
    g.stroke();
    const cy = y + (rowH - 14) / 2;
    outlined(g, `${i + 1}º`, 215, cy + 2, 46, '#ffffff', 10);
    const im = pieces[p.color];
    if (im) g.drawImage(im, 262, cy - 30, 60, 60);
    g.textAlign = 'left';
    g.font = '48px "Lilita One", system-ui, sans-serif';
    g.lineWidth = 10;
    g.strokeStyle = '#1b0d26';
    g.strokeText(p.name, 340, cy + 2);
    g.fillStyle = colors[p.color];
    g.fillText(p.name, 340, cy + 2);
    g.textAlign = 'right';
    g.font = '42px system-ui, sans-serif';
    g.fillStyle = '#ffffff';
    g.fillText(p.burns ? '🔥'.repeat(p.burns) : '✨', 900, cy + 2);
    y += rowH;
  });
  outlined(g, 'Chama a galera!', 540, 1250, 58, '#ffd23f', 14);
  outlined(g, linkText, 540, 1312, 34, '#ffffff', 9);
  return new Promise((res, rej) => c.toBlob((b) => (b ? res(b) : rej(new Error('toBlob'))), 'image/png'));
}

/** system share sheet (phones); false when the browser has none */
export async function shareNative(text: string, file: File | null): Promise<boolean> {
  const nav = navigator as Navigator & { canShare?: (d: ShareData) => boolean };
  try {
    if (file && nav.canShare?.({ files: [file] })) { await nav.share({ files: [file], text }); return true; }
    if (nav.share) { await nav.share({ text }); return true; }
  } catch (e) {
    if ((e as Error).name === 'AbortError') return true;   // the person closed the sheet
  }
  return false;
}

export function whatsappUrl(text: string): string {
  return `https://wa.me/?text=${encodeURIComponent(text)}`;
}

export function download(blob: Blob, name: string): void {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
