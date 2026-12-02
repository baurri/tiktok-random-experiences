import { T } from './sim/config.ts';
import type { Panela } from './sim/panela.ts';
import type { World } from './sim/world.ts';

/**
 * First-run hints. Each step shows once, when its moment comes, and goes away when the player
 * does the thing (or after a while). Non-blocking: the game keeps running.
 */

export interface Hint {
  id: string;
  text: string;
  /** world point to point an arrow at */
  target?: { x: number; y: number };
  /** second arrow (portals have two sides) */
  target2?: { x: number; y: number };
  hand?: 'drag' | 'aim';
  pulseSkill?: boolean;
}

export class Tutorial {
  active: boolean;
  private done = new Set<string>();
  private cur: Hint | null = null;
  private t = 0;
  private start = { x: 0, y: 0 };
  private merges = 0;

  constructor(active: boolean) {
    this.active = active;
  }

  get hint(): Hint | null {
    return this.active ? this.cur : null;
  }

  private show(h: Hint): void {
    if (this.done.has(h.id) || this.cur?.id === h.id) return;
    this.cur = h;
    this.t = 0;
  }

  private finish(id: string): void {
    this.done.add(id);
    if (this.cur?.id === id) this.cur = null;
  }

  /** returns true when the core steps of the first fase are done */
  update(w: World, dt: number): boolean {
    if (!this.active) return false;
    this.t += dt;
    const h = w.hero;
    const c = this.cur;
    // finish the current hint when its goal is reached (or it has been up long enough)
    if (c) {
      if (c.id === 'move' && Math.hypot(h.x - this.start.x, h.y - this.start.y) > 140) this.finish('move');
      else if (c.id === 'cage' && w.cages.every((k) => k.open || k.y > h.y + 60)) this.finish('cage');
      else if (c.id === 'portal' && w.portals.every((p) => p.used)) this.finish('portal');
      else if (c.id === 'fight' && this.t > 4.5) this.finish('fight');
      else if (c.id === 'skill' && w.skillT > 0) this.finish('skill');
      else if (c.id === 'roller' && w.rollers.every((r) => r.y > h.y + 40)) this.finish('roller');
      else if (c.id === 'boss' && this.t > 5) this.finish('boss');
      else if (c.id === 'stomp' && (w.boss?.state !== 'stomp')) this.finish('stomp');
      else if (this.t > 9 && c.id !== 'move') this.finish(c.id);
    }
    if (this.cur) {
      // keep arrows on moving targets
      if (this.cur.id === 'roller') {
        const r = w.rollers.find((k) => k.y < h.y);
        if (r) this.cur.target = { x: r.x, y: r.y - 50 };
      }
      return false;
    }
    if (!this.done.has('move') && w.fase === 0 && w.time < 1) {
      this.start = { x: h.x, y: h.y };
      this.show({ id: 'move', text: 'Arraste o dedo em qualquer lugar da tela para andar', hand: 'drag' });
      return false;
    }
    const cage = w.cages.find((k) => !k.open && k.y < h.y && h.y - k.y < 620);
    if (cage) { this.show({ id: 'cage', text: 'Encoste na gaiola para soltar mais Mini Quiabos', target: { x: cage.x, y: cage.y - 110 } }); return false; }
    const aggro = w.enemies.filter((e) => e.aggro && Math.hypot(e.x - h.x, e.y - h.y) < 420).length;
    if (aggro > 0 && !this.done.has('fight')) { this.show({ id: 'fight', text: 'A galera briga sozinha: fique perto dela e deixe os Maxixes virem' }); return false; }
    const portal = w.portals.find((p) => !p.used && p.y < h.y && h.y - p.y < 700);
    if (portal) {
      const mid = 360;
      this.show({
        id: 'portal', text: 'Passe por um dos lados: a conta muda o tamanho da galera',
        target: { x: mid - 145, y: portal.y - 150 }, target2: { x: mid + 145, y: portal.y - 150 },
      });
      return false;
    }
    if (this.done.has('fight') && aggro >= 5 && w.skillT <= 0 && w.minis.length >= T.skill.min) {
      this.show({ id: 'skill', text: 'Toque LANÇAR para arremessar a galera nos Maxixes!', pulseSkill: true });
      return false;
    }
    const roller = w.rollers.find((r) => r.y < h.y && h.y - r.y < 560);
    if (roller) { this.show({ id: 'roller', text: 'Rolo de espinhos! Espere ele passar para atravessar', target: { x: roller.x, y: roller.y - 50 } }); return false; }
    if (w.isBoss && w.boss) {
      if (w.boss.state === 'stomp' && w.boss.t < 0.6) { this.show({ id: 'stomp', text: 'Saia do círculo vermelho antes do pisão!' }); return false; }
      if (!this.done.has('boss')) { this.show({ id: 'boss', text: 'A galera escala o Jiló Rei. Use o LANÇAR em cima dele!' }); return false; }
    }
    return this.done.has('move') && this.done.has('portal') && this.done.has('fight');
  }

  /** Panela hint: until the first fusion */
  panela(p: Panela, dt: number): Hint | null {
    if (!this.active) return null;
    this.t += dt;
    this.merges = p.merges;
    if (this.done.has('panela')) return null;
    if (this.merges > 0) { this.done.add('panela'); return null; }
    return { id: 'panela', text: 'Arraste para mirar e solte. Peças iguais que se tocam viram uma maior!', hand: 'aim' };
  }
}
