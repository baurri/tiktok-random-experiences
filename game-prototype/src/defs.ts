import type { RigDef } from './rig';

/** Limb sizes are in pixels of the original art, measured on the sheets. */

export const HERO: RigDef = {
  name: 'hero',
  views: {
    F: { tex: 'hero_front', side: false },
    S: { tex: 'hero_side', side: true, armsBehind: [true, false] },
  },
  legLen: 110, legW: 17, armLen: 80, armW: 19, handR: 16,
  footL: 72, footH: 32, foot: 'loafer', ow: 6, stance: 1.0, flex: 1.5,
  skin: '#bbcb02', skinDark: '#7f8e00', skinLight: '#e4ef6a',
  shoe: '#9b5623', shoeDark: '#5c2f10', shoeLight: '#d08a4c', buckle: '#f4c51c',
  sock: { from: 0.42, color: '#fbf6ee', stripe: '#ff2f86' },
};

export const MINI: RigDef = {
  name: 'mini',
  views: {
    F: { tex: 'mini_front', side: false },
    B: { tex: 'mini_back', side: false, back: true },
  },
  legLen: 104, legW: 24, armLen: 50, armW: 24, handR: 22,
  footL: 86, footH: 46, foot: 'loafer', ow: 6, stance: 1.2, flex: 0.9,
  skin: '#b7c601', skinDark: '#7c8a00', skinLight: '#e2ee5c',
  shoe: '#90520b', shoeDark: '#4f2a06', shoeLight: '#cc8a3c', buckle: '#f4c51c',
};

export const MAXIXE: RigDef = {
  name: 'maxixe',
  views: { F: { tex: 'maxixe', side: false } },
  legLen: 44, legW: 24, armLen: 44, armW: 22, handR: 20,
  footL: 66, footH: 40, foot: 'boot', ow: 6, stance: 1.05,
  skin: '#94c501', skinDark: '#5e8a00', skinLight: '#cfee55',
  shoe: '#2e4a14', shoeDark: '#17280a', shoeLight: '#5d8a2a',
};

export const BOSS: RigDef = {
  name: 'boss',
  views: {
    I: { tex: 'boss_idle', side: false },
    R: { tex: 'boss_roar', side: false },
  },
  legLen: 40, legW: 44, armLen: 0, armW: 0, handR: 0,
  footL: 104, footH: 50, foot: 'blob', ow: 7, stance: 1.12,
  skin: '#d3db0d', skinDark: '#94a000', skinLight: '#f2f585',
  shoe: '#d3db0d', shoeDark: '#94a000', shoeLight: '#f2f585',
};
