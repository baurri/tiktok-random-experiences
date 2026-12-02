import { Application, Container, Graphics, Sprite, Text, type Texture } from 'pixi.js';
import { art, loadArt } from '../art';
import { bossClips, heroClips, maxixeClips, miniClips, type Clip, type ClipSet } from '../clips';
import { BOSS, HERO, MAXIXE, MINI } from '../defs';
import { RigView, standHeight, type RigDef } from '../rig';
import { bake } from '../bake';
import { CrowdScene } from './crowd';

/** Before/after page: the original 2-frame sprites next to the new rig, same size, same clip. */

interface Entry {
  key: string;
  label: string;
  def: RigDef;
  clips: ClipSet;
  /** frames swapped at 7 Hz in the current videos */
  old: Record<string, string[]>;
  /** units that will be pre-drawn in the game (shown with their real frame count) */
  baked: boolean;
}

const NAMES: Record<string, string> = {
  idle: 'Parado', walk: 'Andando', run: 'Correndo', walkB: 'Andando de costas', runB: 'Correndo de costas',
  cheer: 'Comemorando', climb: 'Escalando', fly: 'Voando', attack: 'Atacando', hit: 'Levando dano',
  roar: 'Rugido', stomp: 'Pisão',
};

const ENTRIES: Entry[] = [
  {
    key: 'hero', label: 'Quiabo Mocassim', def: HERO, clips: heroClips(HERO), baked: false,
    old: { idle: ['hero_peace'], walk: ['hero_run'], run: ['hero_run'], cheer: ['hero_victory'], hit: ['hero_hit'] },
  },
  {
    key: 'mini', label: 'Mini Quiabo', def: MINI, clips: miniClips(MINI), baked: true,
    old: {
      idle: ['mini_front_a'], walk: ['mini_front_a', 'mini_front_b'], run: ['mini_front_a', 'mini_front_b'],
      walkB: ['mini_back_a', 'mini_back_b'], runB: ['mini_back_a', 'mini_back_b'], cheer: ['mini_cheer'],
      climb: ['mini_back_a', 'mini_back_b'], fly: ['mini_fall'], attack: ['mini_front_a', 'mini_front_b'],
      hit: ['mini_fall'],
    },
  },
  {
    key: 'maxixe', label: 'Maxixe', def: MAXIXE, clips: maxixeClips(MAXIXE), baked: true,
    old: {
      idle: ['maxixe_walk_a'], walk: ['maxixe_walk_a', 'maxixe_walk_b'], run: ['maxixe_walk_a', 'maxixe_walk_b'],
      attack: ['maxixe_rage'], hit: ['maxixe_hit'],
    },
  },
  {
    key: 'boss', label: 'Jiló Rei', def: BOSS, clips: bossClips(BOSS), baked: false,
    old: { idle: ['boss_idle'], walk: ['boss_idle'], roar: ['boss_roar'], stomp: ['boss_idle'], hit: ['boss_hurt'] },
  },
];

const FONT = 'system-ui, -apple-system, Segoe UI, Roboto, sans-serif';

class Panel {
  readonly root = new Container();
  readonly bg = new Graphics();
  readonly floor = new Graphics();
  readonly shadow = new Graphics();
  readonly holder = new Container();
  readonly title: Text;
  readonly caption: Text;
  x = 0;
  y = 0;
  w = 1;
  h = 1;
  groundY = 0;
  constructor(title: string, color: string) {
    this.title = new Text({ text: title, style: { fontFamily: FONT, fontSize: 15, fontWeight: '800', fill: color, letterSpacing: 1.5 } });
    this.caption = new Text({ text: '', style: { fontFamily: FONT, fontSize: 12, fill: '#cbb8e6', align: 'center', wordWrap: true, wordWrapWidth: 200 } });
    this.root.addChild(this.bg, this.floor, this.shadow, this.holder, this.title, this.caption);
  }
  layout(x: number, y: number, w: number, h: number) {
    Object.assign(this, { x, y, w, h });
    this.root.position.set(x, y);
    this.bg.clear().roundRect(0, 0, w, h, 18).fill('#220f33').stroke({ width: 1, color: '#3a1d55' });
    this.title.position.set(14, 12);
    this.caption.style.wordWrapWidth = w - 24;
    this.groundY = h * 0.8;
  }
  place(charH: number) {
    // keep the character centered in tall (phone) panels
    this.groundY = Math.min(this.h * 0.8, (this.h + charH) / 2 + 10);
  }
  drawFloor(scroll: number, axis: 'x' | 'y' | null) {
    const f = this.floor.clear();
    const w = this.w;
    const g = this.groundY;
    const fh = Math.min(this.h - g - 34, this.h * 0.16);
    f.rect(8, g - 4, w - 16, fh).fill({ color: '#2e1645', alpha: 1 });
    if (axis === 'x') {
      const step = 46;
      const off = ((scroll % step) + step) % step;
      for (let x = -off; x < w; x += step) {
        if (x < 10 || x > w - 14) continue;
        f.rect(x, g - 4, 3, fh).fill({ color: '#4b2670', alpha: 1 });
      }
    } else if (axis === 'y') {
      const step = 26;
      const off = ((scroll % step) + step) % step;
      for (let y = g - 4 + off; y < g - 4 + fh; y += step) {
        f.rect(10, y, w - 20, 2).fill({ color: '#4b2670', alpha: 1 });
      }
    }
    f.rect(8, g - 4, w - 16, 3).fill('#5b3085');
  }
}

async function main() {
  const stage = document.getElementById('stage')!;
  const app = new Application();
  await app.init({
    width: stage.clientWidth, height: stage.clientHeight, background: '#170a24', antialias: true,
    resolution: Math.min(window.devicePixelRatio || 1, 2.5), autoDensity: true,
  });
  stage.appendChild(app.canvas);
  // the header changes height with the tabs: follow the stage box, not the window
  new ResizeObserver(() => app.renderer.resize(stage.clientWidth, stage.clientHeight)).observe(stage);
  await loadArt('art/');

  const before = new Panel('ANTES', '#ff8fb1');
  const after = new Panel('DEPOIS', '#b6e000');
  const compare = new Container();
  compare.addChild(before.root, after.root);
  app.stage.addChild(compare);

  const strip = new URLSearchParams(location.search).get('strip');
  if (strip) { showStrip(app, ENTRIES.find((e) => e.key === strip) ?? ENTRIES[0]); return; }
  if (new URLSearchParams(location.search).has('atlas')) {
    // debug: the baked mini frames next to the live rig at the same size
    document.querySelector('.bar')?.remove();
    const px = Number(new URLSearchParams(location.search).get('atlas')) || 0.25;
    const bk = bake(app.renderer, MINI, miniClips(MINI), px);
    const names = ['idle', 'walk', 'run'];
    names.forEach((n, r) => bk.frames[n].slice(0, 8).forEach((tx, i) => {
      const s = new Sprite(tx);
      s.position.set(10 + i * tx.width, 10 + r * tx.height);
      app.stage.addChild(s);
      const live = new RigView(MINI).set(miniClips(MINI)[n].fn(i / miniClips(MINI)[n].frames));
      live.scale.set(px);
      live.position.set(10 + i * tx.width + bk.ax * tx.width, 10 + (r + 3) * tx.height + bk.ay * tx.height);
      app.stage.addChild(live);
    }));
    return;
  }

  const oldSprite = new Sprite();
  oldSprite.anchor.set(0.5, 1);
  before.holder.addChild(oldSprite);

  let crowd: CrowdScene | null = null;
  const q = new URLSearchParams(location.search);
  let entry = ENTRIES.find((e) => e.key === q.get('c')) ?? ENTRIES[1];
  let clipName = q.get('clip') && entry.clips[q.get('clip')!] ? q.get('clip')! : 'walk';
  let speed = Number(q.get('speed')) || 1;
  let ph = 0;
  let t = 0;
  let scroll = 0;
  const rigs = new Map<string, RigView>();
  const rigFor = (e: Entry) => {
    let r = rigs.get(e.key);
    if (!r) { r = new RigView(e.def); rigs.set(e.key, r); }
    return r;
  };

  // ---------------------------------------------------------------- controls
  const chars = document.getElementById('chars')!;
  const clipsBar = document.getElementById('clips')!;
  const speedBar = document.getElementById('speed')!;
  const chip = (label: string, on: boolean, onClick: () => void, cls = 'chip') => {
    const b = document.createElement('button');
    b.className = cls + (on ? ' on' : '');
    b.textContent = label;
    b.onclick = onClick;
    return b;
  };
  let crowdCount = 300;
  const renderControls = () => {
    chars.replaceChildren(
      ...ENTRIES.map((e) => chip(e.label, !crowd && e === entry, () => { stopCrowd(); entry = e; if (!e.clips[clipName]) clipName = 'walk' in e.clips ? 'walk' : 'idle'; ph = 0; renderControls(); layout(); })),
      chip('Galera (300)', !!crowd, () => { startCrowd(); renderControls(); }),
    );
    if (crowd) {
      const c = crowd;
      clipsBar.replaceChildren(
        chip('Depois (novo)', c.mode === 'new', () => { c.mode = 'new'; renderControls(); }),
        chip('Antes (vídeos)', c.mode === 'old', () => { c.mode = 'old'; renderControls(); }),
        ...[150, 300, 600].map((n) => chip(n + ' minis', crowdCount === n, () => { crowdCount = n; c.setCount(n); renderControls(); })),
      );
    } else {
      clipsBar.replaceChildren(...Object.keys(entry.clips).map((k) => chip(NAMES[k] ?? k, k === clipName, () => { clipName = k; ph = 0; renderControls(); })));
    }
    speedBar.replaceChildren(...[[1, '1×'], [0.5, '½×'], [0.25, '¼×']].map(([v, l]) => {
      const b = document.createElement('button');
      b.textContent = String(l);
      b.className = speed === v ? 'on' : '';
      b.onclick = () => { speed = Number(v); renderControls(); };
      return b;
    }));
  };

  const startCrowd = () => {
    if (!crowd) {
      crowd = new CrowdScene(app.renderer, crowdCount);
      app.stage.addChild(crowd.root);
    }
    crowd.root.visible = true;
    compare.visible = false;
    layout();
  };
  const stopCrowd = () => {
    if (crowd) { crowd.root.destroy({ children: true }); crowd = null; }
    compare.visible = true;
  };

  // pointer for the crowd scene
  let down = false;
  const toLocal = (e: PointerEvent) => {
    const r = app.canvas.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  };
  app.canvas.addEventListener('pointerdown', (e) => { down = true; crowd?.pointer(toLocal(e)); });
  app.canvas.addEventListener('pointermove', (e) => { if (down) crowd?.pointer(toLocal(e)); });
  window.addEventListener('pointerup', () => { down = false; crowd?.pointer(null); });

  // ---------------------------------------------------------------- layout and frame
  let charH = 200;
  const layout = () => {
    const W = app.screen.width;
    const H = app.screen.height;
    const gap = 12;
    const pw = (W - gap * 3) / 2;
    const phH = H - gap * 2;
    before.layout(gap, gap, pw, phH);
    after.layout(gap * 2 + pw, gap, pw, phH);
    charH = Math.min(phH * 0.56, pw * 1.05);
    before.place(charH);
    after.place(charH);
    crowd?.resize(W, H);
  };
  app.renderer.on('resize', layout);
  layout();
  renderControls();

  const fpsText = new Text({ text: '', style: { fontFamily: FONT, fontSize: 13, fontWeight: '700', fill: '#ffd23f' } });
  app.stage.addChild(fpsText);
  app.ticker.add((tk) => {
    if (fpsText.parent) app.stage.addChild(fpsText);
    const dt = Math.min(0.05, tk.deltaMS / 1000);
    if (crowd) {
      crowd.update(dt * speed);
      fpsText.visible = true;
      fpsText.text = `${Math.round(app.ticker.FPS)} fps · ${crowdCount} minis`;
      fpsText.position.set(app.screen.width - fpsText.width - 12, app.screen.height - fpsText.height - 10);
      return;
    }
    fpsText.visible = false;
    t += dt * speed;
    const clip: Clip = entry.clips[clipName];
    let phase: number;
    if (clip.loop) {
      ph = (ph + dt * speed * clip.hz) % 1;
      phase = ph;
    } else {
      const period = 1 / clip.hz + 0.55;
      ph = (ph + dt * speed) % period;
      phase = Math.min(1, ph * clip.hz);
    }
    const shown = entry.baked ? Math.floor(phase * clip.frames) / (clip.loop ? clip.frames : clip.frames - 1) : phase;
    // new rig
    const rv = rigFor(entry);
    if (rv.parent !== after.holder) { after.holder.removeChildren(); after.holder.addChild(rv); }
    rv.set(clip.fn(Math.min(1, shown)));
    const stand = standHeight(entry.def, clip.view);
    const sc = charH / stand;
    rv.scale.set(sc);
    rv.position.set(after.w / 2, after.groundY);
    // treadmill: ground moves exactly as fast as the planted foot
    const travel = clip.travel;
    if (travel) scroll += dt * speed * clip.hz * travel.perCycle * sc * (travel.axis === 'x' ? -1 : 1);
    after.drawFloor(scroll, travel?.axis ?? null);
    before.drawFloor(scroll, travel?.axis ?? null);
    // old sprite: two frames at 7 Hz (or one fixed pose), same height
    const frames = entry.old[clipName] ?? entry.old.idle;
    const fi = frames.length > 1 ? Math.floor(t * 7) % frames.length : 0;
    const tex: Texture = art.tex['whole_' + frames[fi]];
    oldSprite.texture = tex;
    const os = (charH * 1.12) / tex.height;
    oldSprite.scale.set(os);
    oldSprite.position.set(before.w / 2, before.groundY + 4 + (frames.length === 1 ? -3 * Math.abs(Math.sin(t * 4)) : 0));
    oldSprite.rotation = frames.length > 1 ? 0.04 * Math.sin(t * 2.3) : 0;
    for (const p of [before, after]) {
      p.shadow.clear().ellipse(p.w / 2, p.groundY, charH * 0.26, charH * 0.05).fill({ color: 0, alpha: 0.35 });
    }
    before.caption.text = frames.length > 1 ? '2 quadros, 7 por segundo' : 'pose fixa (1 quadro)';
    after.caption.text = entry.baked
      ? `${clip.frames} quadros por ciclo (pré-desenhados, como no jogo)`
      : 'desenhado a cada quadro (60 por segundo)';
    for (const p of [before, after]) p.caption.position.set(12, p.h - p.caption.height - 10);
  });
}

/** Debug view (?strip=mini[&clips=walk,run][&cols=6]): every frame of every clip. */
function showStrip(app: Application, e: Entry) {
  document.querySelector('.bar')?.remove();
  app.stage.removeChildren();
  const q = new URLSearchParams(location.search);
  const only = q.get('clips')?.split(',');
  const clips = Object.entries(e.clips).filter(([k]) => !only || only.includes(k));
  const cols = Number(q.get('cols')) || Math.max(...clips.map(([, c]) => c.frames));
  const rowsOf = (c: Clip) => Math.ceil(c.frames / cols);
  const totalRows = clips.reduce((n, [, c]) => n + rowsOf(c), 0);
  const W = app.screen.width;
  const H = app.screen.height;
  const cw = W / cols;
  const rh = H / totalRows;
  let row = 0;
  for (const [name, clip] of clips) {
    const label = new Text({ text: NAMES[name] ?? name, style: { fontFamily: FONT, fontSize: 11, fill: '#cbb8e6' } });
    label.position.set(4, row * rh + 2);
    app.stage.addChild(label);
    for (let f = 0; f < clip.frames; f++) {
      const rv = new RigView(e.def).set(clip.fn(clip.loop ? f / clip.frames : f / (clip.frames - 1)));
      const st = standHeight(e.def, clip.view);
      const sc = Math.min((rh * 0.72) / st, (cw * 1.3) / st);
      const r = row + Math.floor(f / cols);
      rv.scale.set(sc);
      rv.position.set(cw * ((f % cols) + 0.5), r * rh + rh * 0.88);
      app.stage.addChild(new Graphics().rect(0, r * rh + rh * 0.88, W, 1).fill('#3a1d55'), rv);
    }
    row += rowsOf(clip);
  }
}

main();
