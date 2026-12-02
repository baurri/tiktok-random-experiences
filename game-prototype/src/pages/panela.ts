import { Application, Assets, Container, Sprite, Text, Texture } from 'pixi.js';

/**
 * Look check for the Panela da Galera art: the pot with a still pile of pieces inside and the
 * evolution row on top. Not the merge game yet (that comes with the gameplay milestone).
 */

interface MergeMeta { pieces: { img: string; name: string }[]; pot: { img: string; w: number; h: number } }
const FONT = 'system-ui, -apple-system, Segoe UI, Roboto, sans-serif';
// piece diameter grows with tier (same curve as the concept video)
const SIZE = [44, 57, 71, 87, 104, 122, 144, 168, 194, 56];

async function main() {
  const stage = document.getElementById('stage')!;
  const app = new Application();
  await app.init({
    width: stage.clientWidth, height: stage.clientHeight, background: '#170a24', antialias: true,
    resolution: Math.min(window.devicePixelRatio || 1, 2.5), autoDensity: true,
  });
  stage.appendChild(app.canvas);
  const meta: MergeMeta = await (await fetch('merge/merge.json')).json();
  const tex: Texture[] = await Promise.all(meta.pieces.map((p) => Assets.load(`merge/${p.img}`)));
  const potTex: Texture = await Assets.load(`merge/${meta.pot.img}`);

  const root = new Container();
  app.stage.addChild(root);
  // a hand-placed still pile (x in pot widths from the center, tier), bottom row first
  const PILE: [number, number][][] = [
    [[-0.32, 6], [0.02, 7], [0.33, 5]],
    [[-0.3, 3], [-0.08, 9], [0.12, 4], [0.33, 2]],
    [[-0.26, 1], [-0.06, 0], [0.12, 1], [0.3, 0]],
  ];

  function layout() {
    root.removeChildren();
    const W = app.screen.width;
    const H = app.screen.height;
    // evolution row
    const rowH = Math.min(64, (W - 32) / 10);
    const label = new Text({ text: 'Evolução (a última é o Maxixe invasor)', style: { fontFamily: FONT, fontSize: 12, fill: '#cbb8e6' } });
    label.position.set(16, 10);
    root.addChild(label);
    tex.forEach((t, i) => {
      const s = new Sprite(t);
      s.anchor.set(0.5);
      const d = rowH * (0.55 + 0.45 * Math.min(1, SIZE[i] / 194)) * (i === 9 ? 0.9 : 1);
      s.width = s.height = d;
      s.position.set(16 + rowH * (i + 0.5), 34 + rowH / 2);
      root.addChild(s);
    });
    // pot
    const top = 50 + rowH;
    const potH = Math.min(H - top - 16, (W - 32) * (meta.pot.h / meta.pot.w));
    const potW = potH * (meta.pot.w / meta.pot.h);
    const pot = new Sprite(potTex);
    pot.width = potW;
    pot.height = potH;
    pot.position.set((W - potW) / 2, top);
    root.addChild(pot);
    // interior: roughly from 30% to 87% of the pot height, 26%..74% of its width
    const inner = { x: W / 2, y: top + potH * 0.86, w: potW * 0.5 };
    const unit = inner.w / 3.1 / 194 * 1.25;
    let y = inner.y;
    for (const row of PILE) {
      let rowMax = 0;
      for (const [fx, tier] of row) {
        const d = SIZE[tier] * unit * 1.6;
        rowMax = Math.max(rowMax, d);
        const s = new Sprite(tex[tier]);
        s.anchor.set(0.5, 1);
        s.width = s.height = d;
        s.position.set(inner.x + fx * inner.w * 1.3, y + d * 0.06);
        s.rotation = (tier % 3 - 1) * 0.12;
        root.addChild(s);
      }
      y -= rowMax * 0.78;
    }
  }
  new ResizeObserver(() => { app.renderer.resize(stage.clientWidth, stage.clientHeight); layout(); }).observe(stage);
  layout();
}

main();
