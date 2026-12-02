/**
 * Builds the folder that goes online (dist-site/) from the Vite build in dist/: the Panela as
 * index.html, the stored galera as galera.html, the code bundles and only the public files the two
 * games load. The test pages (lab, anim, frames, panela art) and the raw art folder stay out.
 * Before finishing it checks that no value from the .env files ended up in the output.
 *
 *   npm run site
 *   npx wrangler pages deploy game-prototype/dist-site --project-name quiabo-mocassim --branch main
 */
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';

const ROOT = new URL('../', import.meta.url);
const DIST = new URL('dist/', ROOT);
const OUT = new URL('dist-site/', ROOT);
const PAGES: [string, string][] = [['index.html', 'index.html'], ['game.html', 'galera.html']];
const FOLDERS = ['assets', 'audio', 'fonts', 'frames', 'merge', 'scene', 'panela', 'themes'];

if (!existsSync(new URL('index.html', DIST))) throw new Error('dist/ is missing: run "npm run build" first');
rmSync(OUT, { recursive: true, force: true });
mkdirSync(OUT, { recursive: true });
for (const [from, to] of PAGES) {
  // Cloudflare serves galera.html at /galera, and PixiJS then takes "galera" for a folder (it asked
  // for /galera/frames/...). A base of "./" points every relative path at the page's own folder,
  // which also works under a subfolder such as GitHub Pages' /jogo/.
  const html = readFileSync(new URL(from, DIST), 'utf8');
  if (!html.includes('<head>')) throw new Error(`dist/${from} has no <head>`);
  writeFileSync(new URL(to, OUT), html.replace('<head>', '<head>\n  <base href="./" />'));
}
for (const f of FOLDERS) cpSync(new URL(`${f}/`, DIST), new URL(`${f}/`, OUT), { recursive: true });

// nothing secret may go online: every value from the .env files is searched for in every file
const secrets: string[] = [];
for (const name of readdirSync(ROOT)) {
  if (!/^\.env(\..+)?$/.test(name)) continue;
  for (const line of readFileSync(new URL(name, ROOT), 'utf8').split(/\r?\n/)) {
    if (!line.includes('=') || line.trimStart().startsWith('#')) continue;
    const value = line.slice(line.indexOf('=') + 1).trim().replace(/^["']|["']$/g, '');
    if (value.length >= 12) secrets.push(value);
  }
}
const leaks: string[] = [];
let files = 0;
let bytes = 0;
const walk = (dir: URL, rel: string): void => {
  for (const name of readdirSync(dir)) {
    if (statSync(new URL(name, dir)).isDirectory()) { walk(new URL(`${name}/`, dir), `${rel}${name}/`); continue; }
    const text = readFileSync(new URL(name, dir), 'latin1');
    files++;
    bytes += text.length;
    if (secrets.some((s) => text.includes(s))) leaks.push(rel + name);
  }
};
walk(OUT, '');
if (leaks.length) {
  rmSync(OUT, { recursive: true, force: true });
  throw new Error(`a value from a .env file is inside ${leaks.join(', ')}; dist-site/ was deleted and nothing should be published`);
}
console.log(`dist-site/ ready: ${files} files, ${(bytes / 1048576).toFixed(1)} MB; ${secrets.length} secret value(s) searched for, none found`);
