// Santa in his sleigh with three reindeer, the Robot Framework face under his red cap: in the Christmas phase he flies
// across the window about ten seconds after a page opens and then every 40 to 70 seconds, leaving a trail of sparkles,
// with sleigh bells ringing, and drops a present that lands in the snowdrift. Clicked, he says "Ho ho ho!" and drops a
// present if he has not dropped one yet. `callSanta` sends him at once; in the New Year phase he is on holiday.
import { el, put, rand, reduced, RF_FACE, type Part } from "../shared";
import { actors, drop, itemsInDrift, MAX_BURIED } from "./buried";
import { makePresent } from "./items";
import { sparks } from "./particles";
import { bells, hoho } from "./sound";
import { f1, isNewYear, say } from "./world";

const PLATE = "M6.6 2.68H17.4L21.32 6.6V17.4L17.4 21.32H6.6L2.68 17.4V6.6Z";

interface Deer {
  g: SVGGElement;
  legs: { hx: number; front: boolean; ph: number; p: SVGPathElement }[];
}

interface Flight {
  g: SVGGElement;
  deer: Deer[];
  reins: SVGPathElement;
  tail: SVGPathElement;
  pom: SVGCircleElement;
  dir: 1 | -1;
  scale: number;
  x0: number;
  x1: number;
  x: number;
  y: number;
  y0: number;
  arc: number;
  t: number;
  dur: number;
  dropAt: number;
  dropped: boolean;
  nextBells: number;
}

// a reindeer facing +x, its body at the origin; the lead one has a glowing nose
function reindeer(parent: Element, lead: boolean): Deer {
  const g = el("g", {}, parent);
  const legs: Deer["legs"] = [];
  for (const [hx, front, ph] of [[-8, false, 0], [-5, false, 1.2], [7, true, 0.4], [10, true, 1.6]] as const) {
    legs.push({ hx, front, ph, p: el("path", { class: "rc-wt-deer-leg" }, g) });
  }
  el("path", { class: "rc-wt-deer-tail", d: "M-12.5-2.5q-3.5-2-3 1.5" }, g);
  el("ellipse", { class: "rc-wt-deer", cx: 0, cy: 0, rx: 13, ry: 6.5 }, g);
  el("ellipse", { class: "rc-wt-deer-belly", cx: 1, cy: 2.8, rx: 9, ry: 2.6 }, g);
  el("path", { class: "rc-wt-deer", d: "M8-3C10-8 12-11 15-13L19-10C16-8 13-4 11 1Z" }, g);
  const head = el("g", { transform: "translate(18 -13) rotate(-12)" }, g);
  el("path", { class: "rc-wt-antler", d: "M-1-3L-3-10-6-12M-3-10L-1-14M-2.2-7L-5.5-7.5M1-3L2-9 0-12M2-9L5-11" }, head);
  el("path", { class: "rc-wt-deer", d: "M-3.5-1.5L-1.2-5.2.6-1.6Z" }, head);
  el("ellipse", { class: "rc-wt-deer", cx: 2, cy: 0, rx: 6, ry: 3.6 }, head);
  el("circle", { cx: 1.5, cy: -1.2, r: 0.8, fill: "#1b130d" }, head);
  if (lead) el("circle", { cx: 8, cy: 0.4, r: 5, fill: "rgb(255 70 50 / 25%)" }, head);
  el("circle", { cx: 8, cy: 0.4, r: lead ? 1.9 : 1.3, fill: lead ? "#ff4436" : "#2b1d14" }, head);
  el("path", { class: "rc-wt-harness", d: "M4-6.4C6-2 6 2 4 6.2" }, g);
  el("circle", { cx: 5.6, cy: 1.6, r: 1.6, fill: "var(--wt-gold)" }, g);
  return { g, legs };
}

// the sleigh with Santa, facing +x, the runners at y 6
function sleigh(parent: Element): Pick<Flight, "g" | "deer" | "reins" | "tail" | "pom"> {
  const g = el("g", { class: "rc-wt-santa rc-wt-clickable" }, parent);
  el("rect", { class: "rc-wt-hitbox", x: -58, y: -60, width: 245, height: 72 }, g);
  const deer = [0, 1, 2].map((i) => reindeer(g, i === 2));
  const reins = el("path", { class: "rc-wt-reins" }, g);
  el("path", { class: "rc-wt-runner", d: "M-46 6H30C42 6 48 2 50-6 51-11 46-12 45-8" }, g);
  el("path", { class: "rc-wt-runner", d: "M-36 6V0M-6 6V0M22 6V0" }, g);
  // the sack with presents behind Santa
  el("rect", { x: -45, y: -47, width: 9, height: 8, rx: 1, fill: "#2b63c6", stroke: "var(--wt-rim)", "stroke-width": 0.5 }, g);
  el("rect", { x: -36, y: -49, width: 8, height: 9, rx: 1, fill: "#1f8a4c", stroke: "var(--wt-rim)", "stroke-width": 0.5 }, g);
  el("path", { class: "rc-wt-sack", d: "M-46-12C-52-24-46-38-36-40-33-45-26-44-28-39-20-35-18-23-22-12Z" }, g);
  el("ellipse", { class: "rc-wt-coat", cx: -8, cy: -22, rx: 11.5, ry: 12 }, g);
  el("path", { class: "rc-wt-fur", d: "M-9.4-34H-6.6V-12H-9.4Z" }, g);
  const plate = el("g", { transform: "translate(-12.2 -48.2) scale(0.6)" }, g);
  el("path", { class: "rc-wt-plate", d: PLATE }, plate);
  el("path", { class: "rc-wt-face", d: RF_FACE }, plate);
  el("path", { class: "rc-wt-fur", d: "M-11.6-36.5C-11.5-30-7.5-26.5-5-26.5-2-26.5 1.6-30 1.7-36.5-2-34.5-8-34.5-11.6-36.5Z" }, g);
  const hat = el("g", { transform: "translate(0 -5)" }, g);
  el("path", { class: "rc-wt-coat", d: "M-11.5-43.5C-10.5-52-2-55 1.5-44.5Z" }, hat);
  const tail = el("path", { class: "rc-wt-sleeve", d: "M-5-51C-10-55-16-54-19-49" }, hat);
  const pom = el("circle", { class: "rc-wt-fur", cx: -19, cy: -49, r: 2.6 }, hat);
  el("path", { class: "rc-wt-fur", d: "M-12.5-44.5Q-5-47.5 2.5-45L2-42Q-5-44.5-12-41.5Z" }, hat);
  el("path", { class: "rc-wt-sleigh", d: "M-50 0C-54-10-52-24-44-31-40-34-37-30-39-26L-37-12H18C28-12 33-20 37-27 40-31 46-29 45-23 43-10 36 0 26 0Z" }, g);
  el("path", { class: "rc-wt-sleigh-trim", d: "M-46-6H33M38-24C40-27 43-27 43-24" }, g);
  el("path", { class: "rc-wt-sleeve", d: "M-4-28Q6-26 14-22" }, g);
  el("circle", { cx: 14, cy: -22, r: 2.6, fill: "#1f5a3c" }, g);
  return { g, deer, reins, tail, pom };
}

let flight: Flight | null = null;

// Santa flies across now; at New Year he is on holiday
export function callSanta(): void {
  const W = document.documentElement.clientWidth, H = innerHeight;
  if (isNewYear()) {
    say(W / 2, H - 60, "Santa is on holiday until next Christmas.", 2400);
    return;
  }
  if (flight || reduced()) return;
  const dir = Math.random() < 0.5 ? 1 : -1;
  const scale = W < 600 ? 0.6 : W < 1000 ? 0.8 : 1;
  const x0 = dir > 0 ? -190 * scale : W + 190 * scale;
  const x1 = dir > 0 ? W + 70 * scale : -70 * scale;
  const dropX = rand(W * 0.2, W * 0.8);
  const f: Flight = {
    ...sleigh(actors()),
    dir, scale, x0, x1, x: x0, y: 0, y0: rand(H * 0.16, H * 0.36), arc: rand(20, 60), t: 0,
    dur: Math.abs(x1 - x0) / rand(160, 210), dropAt: (dropX - x0) / (x1 - x0), dropped: itemsInDrift() >= MAX_BURIED, nextBells: 0,
  };
  f.g.addEventListener("click", (e) => {
    say(e.clientX, e.clientY - 14, "Ho ho ho!");
    hoho(e.clientX);
    if (!f.dropped) dropPresent(f);
  });
  flight = f;
}

function dropPresent(f: Flight) {
  f.dropped = true;
  drop(f.x - f.dir * 34 * f.scale, f.y - 32 * f.scale, ((f.x1 - f.x0) / f.dur) * 0.35, (p) => makePresent(p, 18, 14));
}

export function santa(): Part {
  let next = performance.now() + rand(9000, 11000);
  return {
    update(dt, now) {
      if (dt === 0) return;
      if (!flight) {
        if (now >= next) {
          callSanta();
          next = now + rand(40000, 70000);
        }
        return;
      }
      const f = flight;
      f.t += dt;
      const k = f.t / f.dur;
      if (k >= 1) {
        f.g.remove();
        flight = null;
        return;
      }
      f.x = f.x0 + (f.x1 - f.x0) * k;
      f.y = f.y0 - Math.sin(k * Math.PI) * f.arc + Math.sin(f.t * 2.2) * 5;
      const slope = (-Math.cos(k * Math.PI) * f.arc * Math.PI) / Math.abs(f.x1 - f.x0);
      put(f.g, "transform", `translate(${f1(f.x)} ${f1(f.y)}) rotate(${f1(slope * 57.3 * 0.6)}) scale(${f.dir * f.scale} ${f.scale})`);
      const pts: string[] = [];
      f.deer.forEach((d, i) => {
        const dx = 70 + i * 40, dy = -16 + Math.sin(f.t * 7 + i * 0.9) * 2.2;
        put(d.g, "transform", `translate(${dx} ${f1(dy)})`);
        for (const leg of d.legs) {
          const a = (leg.front ? 0.75 : -0.75) + Math.sin(f.t * 9 + leg.ph + i) * 0.5;
          put(leg.p, "d", `M${leg.hx} 3L${f1(leg.hx + Math.sin(a) * 11)} ${f1(3 + Math.cos(a) * 11)}`);
        }
        pts.push(`${dx + 5} ${f1(dy - 1)}`);
      });
      put(f.reins, "d", `M14 -22L${pts.join("L")}`);
      const sw = Math.sin(f.t * 6) * 2;
      put(f.tail, "d", `M-5-51C-10-55-16 ${f1(-54 + sw)} -19 ${f1(-49 + sw)}`);
      put(f.pom, "cy", f1(-49 + sw));
      // a trail of sparkles from the runners, and the bells while the sleigh is in the window
      if (Math.random() < 0.8) {
        const life = 1;
        sparks.push({ x: f.x - f.dir * 40 * f.scale + rand(-4, 4), y: f.y + 6 * f.scale, vx: -f.dir * rand(10, 30), vy: rand(5, 25), r: rand(1.4, 2.6), life, max: life });
      }
      if (now >= f.nextBells && f.x > 0 && f.x < innerWidth) {
        f.nextBells = now + rand(220, 320);
        bells(f.x);
      }
      if (!f.dropped && k >= f.dropAt) dropPresent(f);
    },
    // with reduced motion Santa stays away
    calm() {
      flight?.g.remove();
      flight = null;
    },
  };
}
