// Fireworks for the New Year phase, drawn in the canvas behind the page content (snow.ts): rockets rise from the bottom
// of the window, behind the page, and burst in the sky of the hero or at the top of a news page as a peony, a ring, a
// golden willow or glitter, with a whistle and a soft bang. Rockets also rise on their own every 10 to 18 seconds, and a
// finale (after midnight of New Year's Eve, countdown.ts) sends many. The flash of a burst is left out in the light
// theme, where it would only smudge the page; every burst is a single soft pulse.
import { rand, reduced, type Part } from "../shared";
import { skyBox } from "./sky";
import { behind } from "./snow";
import { bang, whistle } from "./sound";
import { isLight, isNewYear } from "./world";

interface Rocket {
  x: number;
  y: number;
  vx: number;
  vy: number;
  top: number;
  color: string;
}

interface Ember {
  x: number;
  y: number;
  vx: number;
  vy: number;
  life: number;
  max: number;
  color: string;
  drag: number;
  g: number;
  twinkle: boolean;
  w: number;
}

const rockets: Rocket[] = [];
const embers: Ember[] = [];
const flashes: { x: number; y: number; life: number; color: string }[] = [];
const COLORS = {
  dark: ["#ffd25a", "#ff5a5f", "#4ee08a", "#6fb4ff", "#ff8ad8", "#ffffff", "#ffb347"],
  light: ["#e0a400", "#d62839", "#1f9d55", "#2563eb", "#c026d3", "#ea580c"],
};
let finaleUntil = 0;

// whether the sky is far enough in the window for a burst
export function skyInView(): boolean {
  return (skyBox?.getBoundingClientRect().bottom ?? 0) >= 160;
}

// a rocket rises from `x`, `y` into the part of the sky that is in the window; false if the sky is not in the window
export function launch(x: number, y: number): boolean {
  if (reduced() || !skyInView()) return false;
  const sky = skyBox!.getBoundingClientRect();
  const H = innerHeight;
  const colors = isLight() ? COLORS.light : COLORS.dark;
  const from = Math.max(H * 0.1, sky.top + 40), to = Math.min(H * 0.32, sky.bottom - 110);
  rockets.push({ x, y, vx: rand(-25, 25), vy: -rand(430, 540), top: to > from ? rand(from, to) : from, color: colors[Math.floor(Math.random() * colors.length)] });
  whistle(x);
  return true;
}

// a few rockets from the bottom of the window, one after another
export function volley(n = 3): void {
  const W = document.documentElement.clientWidth;
  for (let i = 0; i < n; i++) setTimeout(() => launch(rand(W * 0.15, W * 0.85), innerHeight + 10), i * rand(250, 500));
}

// the finale after midnight: many rockets for `ms`
export function finale(ms: number): void {
  finaleUntil = performance.now() + ms;
  volley(5);
}

function explode(r: Rocket) {
  const kinds = ["peony", "peony", "ring", "willow", "glitter"] as const;
  const type = kinds[Math.floor(Math.random() * kinds.length)];
  const n = type === "ring" ? 54 : type === "willow" ? 72 : 90;
  const speed = type === "willow" ? 120 : type === "ring" ? 175 : rand(140, 190);
  const color = type === "willow" ? (isLight() ? "#b7791f" : "#ffcf6a") : r.color;
  for (let i = 0; i < n; i++) {
    const a = type === "ring" ? (i / n) * Math.PI * 2 : rand(0, Math.PI * 2);
    const v = type === "ring" ? speed : speed * (0.5 + 0.5 * Math.random());
    const life = type === "willow" ? rand(2.2, 2.8) : rand(1.1, 1.7);
    embers.push({
      x: r.x, y: r.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life, max: life, color, drag: type === "willow" ? 1.6 : 1.1,
      g: type === "willow" ? 70 : 55, twinkle: type === "glitter", w: type === "willow" ? 1.4 : 1.8,
    });
  }
  flashes.push({ x: r.x, y: r.y, life: 0.25, color: r.color });
  bang(r.x, type === "glitter");
}

function paint(g: CanvasRenderingContext2D) {
  if (!rockets.length && !embers.length && !flashes.length) return;
  const light = isLight();
  g.save();
  g.globalCompositeOperation = light ? "source-over" : "lighter";
  for (const f of light ? [] : flashes) {
    const grd = g.createRadialGradient(f.x, f.y, 0, f.x, f.y, 110);
    grd.addColorStop(0, f.color);
    grd.addColorStop(1, "rgba(0,0,0,0)");
    g.globalAlpha = (f.life / 0.25) * 0.3;
    g.fillStyle = grd;
    g.fillRect(f.x - 110, f.y - 110, 220, 220);
  }
  g.lineCap = "round";
  // every ember twice: a soft, wide glow, then its bright core
  for (const pass of [0, 1]) {
    for (const e of embers) {
      let a = Math.min(1, (e.life / e.max) * 1.4);
      if (e.twinkle && Math.random() < 0.5) a *= 0.25;
      g.globalAlpha = pass ? a : a * (light ? 0.15 : 0.28);
      g.strokeStyle = e.color;
      g.lineWidth = pass ? e.w : e.w * 3.2;
      g.beginPath();
      g.moveTo(e.x - e.vx * 0.07, e.y - e.vy * 0.07);
      g.lineTo(e.x, e.y);
      g.stroke();
    }
  }
  g.globalAlpha = 1;
  g.fillStyle = "#fff4d6";
  for (const r of rockets) g.fillRect(r.x - 1.5, r.y - 1.5, 3, 3);
  g.restore();
}

export function fireworks(): Part {
  behind.push(paint);
  let next = performance.now() + rand(4000, 7000);
  return {
    update(dt, now) {
      if (dt === 0) return;
      if (isNewYear() && (now >= next || (now < finaleUntil && Math.random() < dt * 2.4))) {
        if (now >= next) next = now + rand(10000, 18000);
        launch(rand(innerWidth * 0.1, innerWidth * 0.9), innerHeight + 10);
      }
      for (let i = rockets.length - 1; i >= 0; i--) {
        const r = rockets[i];
        r.vy += 140 * dt;
        r.x += r.vx * dt;
        r.y += r.vy * dt;
        embers.push({ x: r.x, y: r.y + 4, vx: rand(-12, 12), vy: rand(20, 60), life: 0.45, max: 0.45, color: "#ffd9a0", drag: 2, g: 20, twinkle: false, w: 1.2 });
        if (r.y <= r.top || r.vy > -80) {
          explode(r);
          rockets.splice(i, 1);
        }
      }
      for (let i = embers.length - 1; i >= 0; i--) {
        const e = embers[i];
        e.vx -= e.vx * e.drag * dt;
        e.vy -= e.vy * e.drag * dt;
        e.vy += e.g * dt;
        e.x += e.vx * dt;
        e.y += e.vy * dt;
        e.life -= dt;
        if (e.life <= 0) embers.splice(i, 1);
      }
      for (let i = flashes.length - 1; i >= 0; i--) if ((flashes[i].life -= dt) <= 0) flashes.splice(i, 1);
    },
    // with reduced motion nothing bursts
    calm() {
      rockets.length = embers.length = flashes.length = 0;
      finaleUntil = 0;
    },
  };
}
