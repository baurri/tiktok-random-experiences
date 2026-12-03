import { dayDate } from './sim/daily.ts';
import { CELLS } from './sim/pot.ts';
import { NAMES, TOP } from './sim/rules.ts';
import type { Result } from './store.ts';
import { THEME, pieceSrc } from './themes.ts';
import { fmt, pts } from './ui.ts';

/**
 * Sharing without a server: a short spoiler-free text (like Wordle's squares: the title, the row of
 * the panela, the best piece and the score, the link), a card image, and the "Bate a minha?" link
 * that carries everything needed to replay the same panela (the day or the seed) plus the score to
 * beat. Solo play carries no names.
 */

const EMOJI = ['🟢', '🟡', '🟠', '🔴', '🟣', '🔵', '😎', '👞', '👑'];

export interface ShareCtx {
  /** a challenge: the score that was to beat */
  target?: { score: number } | null;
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

/** the row of the card: best piece of each tenth, 💥 where it overflowed */
export function row(r: Result): string {
  if (r.length === null) {
    // endless: the ladder reached
    return EMOJI.map((e, i) => (i <= r.tier ? e : '⚫')).join('');
  }
  let s = '';
  for (let i = 0; i < CELLS; i++) {
    if (r.overflow && i === r.overCell) s += '💥';
    else if (r.overflow && i > r.overCell) s += '⚫';
    else s += r.cells[i] >= 0 ? EMOJI[r.cells[i]] : '⚪';
  }
  return s;
}

export function title(r: Result): string {
  if (r.kind === 'duo') return 'Panela a dois 🍲';
  const tag = r.kind === 'practice' ? ' · treino' : r.kind === 'challenge' ? ' · desafio' : '';
  if (r.day !== null) return `Panela do Quiabo #${r.day}${tag} 🍲`;
  return `Panela do Quiabo · livre${tag} 🍲`;
}

/** where the Panela do Dia stopped, as numbers ("34/80"); the free panela has no end to count to */
export function stopAt(r: Result): string {
  return r.length !== null ? `${r.at}/${r.length}` : '';
}

export function shareText(r: Result, ctx: ShareCtx, link: string | null): string {
  const lines = [title(r)];
  if (r.kind === 'duo' && r.names && r.scores) {
    lines.push(`${r.names[0]} ${fmt(r.scores[0])} × ${fmt(r.scores[1])} ${r.names[1]}`);
    if (r.loser !== undefined && r.loser >= 0) lines.push(`💥 ${r.names[r.loser]}`);
  } else {
    // the row already shows where it whistled (💥) or that it was completed
    lines.push(row(r));
    const t = Math.max(0, r.tier);
    lines.push(`${EMOJI[t]} ${pts(r.score)}`);
    if (ctx.target && r.score > ctx.target.score) lines.push(`🎯 Bati ${fmt(ctx.target.score)}!`);
  }
  if (link) lines.push(`Bate a minha? ${link}`);
  return lines.join('\n');
}

function loadImg(src: string): Promise<HTMLImageElement> {
  return new Promise((res, rej) => {
    const im = new Image();
    im.onload = () => res(im);
    im.onerror = rej;
    im.src = src;
  });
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

/** result card, 1080x1350 PNG (fits WhatsApp, Instagram and stories), over the day's scene */
export async function cardImage(r: Result, ctx: ShareCtx, linkText: string): Promise<Blob> {
  const c = document.createElement('canvas');
  c.width = 1080;
  c.height = 1350;
  const g = c.getContext('2d')!;
  const bg = g.createLinearGradient(0, 0, 0, 1350);
  bg.addColorStop(0, '#3a1d58');
  bg.addColorStop(1, '#140a1e');
  g.fillStyle = bg;
  g.fillRect(0, 0, 1080, 1350);
  try {
    if (!THEME.bgUrl) throw new Error('no scene');
    const k = await loadImg(THEME.bgUrl);
    g.globalAlpha = 0.28;
    g.drawImage(k, 0, 0, 1080, 1080 * (k.height / k.width));
    g.globalAlpha = 1;
    const fade = g.createLinearGradient(0, 300, 0, 1350);
    fade.addColorStop(0, 'rgba(20,10,30,0)');
    fade.addColorStop(1, 'rgba(20,10,30,1)');
    g.fillStyle = fade;
    g.fillRect(0, 300, 1080, 1050);
  } catch { /* plain background */ }
  outlined(g, 'PANELA DO QUIABO', 540, 110, 100, '#ffd23f', 18);
  const tag = r.kind === 'practice' ? ' · treino' : r.kind === 'challenge' ? ' · desafio' : '';
  const sub = r.kind === 'duo' ? 'Panela a dois' : r.day !== null ? `Panela do Dia #${r.day}${tag || ` · ${shortDate(r.day)}`}` : `Panela livre${tag}`;
  outlined(g, sub, 540, 200, 50, '#ffffff', 12);
  const t = Math.max(0, r.tier);
  // the best piece, with a glow
  const glow = g.createRadialGradient(540, 470, 40, 540, 470, 300);
  glow.addColorStop(0, 'rgba(255,210,63,0.55)');
  glow.addColorStop(1, 'rgba(255,210,63,0)');
  g.fillStyle = glow;
  g.fillRect(200, 150, 680, 640);
  const pieces = await Promise.all(Array.from({ length: TOP + 1 }, (_, i) => loadImg(pieceSrc(i)).catch(() => null)));
  const big = pieces[t];
  if (big) g.drawImage(big, 540 - 190, 470 - 190, 380, 380);
  outlined(g, NAMES[t], 540, 720, 66, '#ffffff', 14);
  if (r.kind === 'duo' && r.names && r.scores) {
    outlined(g, `${r.names[0]} ${fmt(r.scores[0])} × ${fmt(r.scores[1])} ${r.names[1]}`, 540, 830, 70, '#ffd23f', 16);
    if (r.loser !== undefined && r.loser >= 0) outlined(g, `${r.names[r.loser]} transbordou!`, 540, 940, 54, '#ff8a8a', 12);
  } else {
    outlined(g, pts(r.score), 540, 830, 112, '#ffd23f', 20);
    // the row: one piece per tenth (or the ladder in endless mode)
    const n = r.length === null ? TOP + 1 : CELLS;
    const size = 84;
    const gap = 10;
    const x0 = 540 - (n * size + (n - 1) * gap) / 2 + size / 2;
    for (let i = 0; i < n; i++) {
      const x = x0 + i * (size + gap);
      const y = 965;
      let tier: number;
      if (r.length === null) tier = i <= r.tier ? i : -2;
      else if (r.overflow && i === r.overCell) tier = -3;
      else if (r.overflow && i > r.overCell) tier = -2;
      else tier = r.cells[i];
      g.beginPath();
      g.arc(x, y, size / 2, 0, Math.PI * 2);
      g.fillStyle = tier === -3 ? '#e0283c' : 'rgba(27,13,38,0.85)';
      g.fill();
      g.lineWidth = 4;
      g.strokeStyle = 'rgba(255,255,255,0.25)';
      g.stroke();
      const im = tier >= 0 ? pieces[tier] : null;
      if (im) g.drawImage(im, x - size / 2 + 4, y - size / 2 + 4, size - 8, size - 8);
      else if (tier === -3) outlined(g, '!', x, y + 2, 56, '#ffffff', 8);
    }
    // one short line under the row: completed, where it stopped (numbers), a challenge beaten
    const end = r.complete ? 'Completa!' : stopAt(r);
    if (end) outlined(g, end, 540, 1068, 48, r.complete ? '#7dff9a' : '#ffb3b3', 12);
    if (ctx.target && r.score > ctx.target.score) outlined(g, 'Meta batida!', 540, 1138, 44, '#7dff9a', 10);
  }
  outlined(g, 'Bate a minha?', 540, 1236, 62, '#ffd23f', 14);
  outlined(g, linkText, 540, 1302, 36, '#ffffff', 9);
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

const PLACE = ['🥇', '🥈', '🥉'];

/** WhatsApp-friendly text: the ranking with each player's color (the piece emojis) and burns, the time, the link */
export function galeraText(s: GaleraSummary, link: string): string {
  const lines = ['Panela da Galera 🍲🔥'];
  s.players.forEach((p, i) => {
    lines.push(`${PLACE[i] ?? `${i + 1}º`} ${EMOJI[p.color] ?? '⚪'} ${p.name} ${p.burns ? '🔥'.repeat(p.burns) : '✨'}`);
  });
  lines.push(`⏱️ ${Math.max(1, Math.round(s.minutes))} min`);
  lines.push(link);
  return lines.join('\n');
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
  outlined(g, 'Bora jogar?', 540, 1250, 58, '#ffd23f', 14);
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
