// Small particles drawn in the front snow canvas (snow.ts): powder blown off the snow or dug out of the drift, and
// golden sparkles of the ornaments, the presents and Santa's sleigh.
import { rand } from "../shared";

export interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  r: number;
  life: number;
  max: number;
}

export const puffs: Particle[] = [];
export const sparks: Particle[] = [];

// a little powder of snow thrown up at a place, drifting with `vx`
export function burst(x: number, y: number, n = 6, vx = 0): void {
  for (let i = 0; i < n; i++) {
    const life = rand(0.8, 1.4);
    puffs.push({ x: x + rand(-5, 5), y, vx: vx + rand(-30, 30), vy: rand(-55, -20), r: rand(0.9, 1.7), life, max: life });
  }
}

// golden sparkles flying out from a place
export function sparkle(x: number, y: number, n = 12, spread = 70): void {
  for (let i = 0; i < n; i++) {
    const life = rand(0.6, 1.2);
    sparks.push({ x, y, vx: rand(-1, 1) * spread, vy: rand(-1.2, 0.3) * spread, r: rand(2.5, 4.5), life, max: life });
  }
}
