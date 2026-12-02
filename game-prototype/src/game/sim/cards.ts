import type { World } from './world.ts';

/** Level-up cards: each changes how the galera behaves. No card is bought; all are earned. */
export interface Card {
  id: string;
  name: string;
  desc: string;
  max: number;
  color: string;
  apply: (w: World) => void;
}

export const CARDS: Card[] = [
  {
    id: 'socao', name: 'Socão', desc: 'A galera bate 30% mais forte.', max: 5, color: '#ff5d5d',
    apply: (w) => { w.mods.dmg *= 1.3; },
  },
  {
    id: 'reforco', name: 'Reforço', desc: '+12 Mini Quiabos agora.', max: 99, color: '#7bd23f',
    apply: (w) => { w.spawnMinis(12, w.hero.x, w.hero.y); },
  },
  {
    id: 'vento', name: 'Pé de Vento', desc: 'Você e a galera ficam 15% mais rápidos.', max: 3, color: '#4fd6e8',
    apply: (w) => { w.mods.speed *= 1.15; },
  },
  {
    id: 'abraco', name: 'Abraço Explosivo', desc: 'Mini que cai explode e machuca os Maxixes perto.', max: 3, color: '#ff9a2e',
    apply: (w) => { w.mods.explode += 1; },
  },
  {
    id: 'blindado', name: 'Mocassim Blindado', desc: 'Você recebe 35% menos dano e se recupera mais rápido.', max: 2, color: '#b07cff',
    apply: (w) => { w.mods.armor = 1 - (1 - w.mods.armor) * 0.65; w.mods.regen += 3; },
  },
  {
    id: 'turbo', name: 'Lançamento Turbo', desc: 'O lançamento recarrega 30% mais rápido e joga mais minis.', max: 3, color: '#ffd23f',
    apply: (w) => { w.mods.skillCd *= 0.7; w.mods.skillMul *= 1.4; },
  },
  {
    id: 'ima', name: 'Ímã de Galera', desc: 'Ganhe 1 Mini Quiabo a cada 6 Maxixes derrotados (acumula).', max: 3, color: '#ff6fb5',
    apply: (w) => { w.mods.recruitEvery = w.mods.recruitEvery ? Math.max(4, w.mods.recruitEvery - 1) : 6; },
  },
  {
    id: 'gingado', name: 'Gingado', desc: 'Cada mini tem 25% de chance de escapar de uma mordida.', max: 2, color: '#9be15d',
    apply: (w) => { w.mods.dodge = 1 - (1 - w.mods.dodge) * 0.75; },
  },
];
