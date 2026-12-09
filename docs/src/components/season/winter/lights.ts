// Fairy lights that hang in swags along the top of the page and end on the fir branch: colorful bulbs that twinkle
// softly and swing in the wind and when the pointer moves across a wire.
import { clamp, el, put, rand, reduced, type Part } from "../shared";
import { f1, world } from "./world";

const COLORS: [string, string][] = [
  ["#a3172a", "#ff5a5f"],
  ["#a66b00", "#ffd25a"],
  ["#0f7a3d", "#4ee08a"],
  ["#1d4fa6", "#6fb4ff"],
  ["#9b2f8a", "#ff8ad8"],
];
const GLASS = "M0 3.5C3.8 3.5 4.7 8 4.3 10.6 3.9 13.6 2.1 15.6 0 15.6-2.1 15.6-3.9 13.6-4.3 10.6-4.7 8-3.8 3.5 0 3.5Z";

interface Bulb {
  t: number;
  g: SVGGElement;
  glow: SVGCircleElement;
  lit: SVGPathElement;
  level: number;
  target: number;
}

interface Swag {
  x0: number;
  x1: number;
  y0: number;
  y1: number;
  sag: number;
  wire: SVGPathElement;
  bulbs: Bulb[];
  a: number;
  v: number;
  kick: number;
  phase: number;
}

let ids = 0;

// `start` is where the lights begin, `end` where they meet the branch (or null without one), both in the coordinates of
// the top layer
export function lights(top: HTMLElement, start: () => number, end: () => [number, number] | null): Part {
  const svg = el("svg", { class: "rc-wt-lights" }, top);
  const defs = el("defs", {}, svg);
  const glowIds = COLORS.map(([, bright]) => {
    const id = `rc-wt-glow-${++ids}`;
    const grad = el("radialGradient", { id }, defs);
    el("stop", { offset: "0", "stop-color": bright, "stop-opacity": "0.85" }, grad);
    el("stop", { offset: "1", "stop-color": bright, "stop-opacity": "0" }, grad);
    return id;
  });
  let swags: Swag[] = [];

  function layout(sw: Swag) {
    const a = sw.a;
    const mid = (sw.x0 + sw.x1) / 2 + a * 18;
    const cy = (sw.y0 + sw.y1) / 2 + 2 * sw.sag * (1 - Math.min(0.3, Math.abs(a) * 0.06));
    put(sw.wire, "d", `M${f1(sw.x0)} ${f1(sw.y0)}Q${f1(mid)} ${f1(cy)} ${f1(sw.x1)} ${f1(sw.y1)}`);
    for (const b of sw.bulbs) {
      const t = b.t, u = 1 - t;
      const x = u * u * sw.x0 + 2 * u * t * mid + t * t * sw.x1;
      const y = u * u * sw.y0 + 2 * u * t * cy + t * t * sw.y1;
      const tx = 2 * u * (mid - sw.x0) + 2 * t * (sw.x1 - mid), ty = 2 * u * (cy - sw.y0) + 2 * t * (sw.y1 - cy);
      // a bulb hangs down; the wire tilts it a little, the swing more in the middle of the swag
      const deg = Math.atan2(ty, tx) * 57.3 * 0.25 - a * 20 * (0.5 + Math.sin(t * Math.PI) * 0.7);
      put(b.g, "transform", `translate(${f1(x)} ${f1(y)}) rotate(${f1(deg)})`);
    }
  }

  function build() {
    for (const sw of swags) sw.wire.parentElement!.remove();
    swags = [];
    const x0 = start(), e = end();
    const x1 = e ? e[0] : top.clientWidth;
    const w = x1 - x0;
    if (w < 100) return;
    const count = Math.max(1, Math.round(w / 280));
    const span = w / count;
    let colorAt = 0;
    for (let i = 0; i < count; i++) {
      const g = el("g", {}, svg);
      const wire = el("path", { class: "rc-wt-wire" }, g);
      const last = i === count - 1 && e;
      const sw: Swag = {
        x0: x0 + i * span, x1: x0 + (i + 1) * span, y0: 1, y1: last ? e[1] : 1,
        sag: clamp(span * 0.12, 16, 30) * rand(0.9, 1.1), wire, bulbs: [], a: 0, v: 0, kick: 0, phase: rand(0, 6),
      };
      const n = Math.max(3, Math.round(span / 40));
      for (let k = 1; k <= n; k++) {
        const ci = colorAt++ % COLORS.length;
        const [dim, bright] = COLORS[ci];
        const bg = el("g", {}, g);
        const glow = el("circle", { cx: 0, cy: 10, r: 13, fill: `url(#${glowIds[ci]})` }, bg);
        el("path", { d: GLASS, fill: dim }, bg);
        const lit = el("path", { d: GLASS, fill: bright }, bg);
        el("ellipse", { cx: -1.6, cy: 8, rx: 1, ry: 2.4, fill: "#fff", opacity: "0.55" }, bg);
        el("rect", { class: "rc-wt-socket", x: -2.6, y: -0.5, width: 5.2, height: 4.6, rx: 1 }, bg);
        sw.bulbs.push({ t: k / (n + 1), g: bg, glow, lit, level: rand(0.6, 1), target: 1 });
      }
      swags.push(sw);
      layout(sw);
    }
    twinkle(0, true);
  }

  let nextTwinkle = 0;
  function twinkle(now: number, steady: boolean) {
    if (!steady && now < nextTwinkle) return;
    nextTwinkle = now + 100;
    for (const sw of swags) {
      for (const b of sw.bulbs) {
        if (steady) b.level = 1;
        else {
          if (Math.random() < 0.04) b.target = Math.random() < 0.25 ? rand(0.25, 0.5) : rand(0.8, 1);
          b.level += (b.target - b.level) * 0.35;
        }
        put(b.glow, "opacity", (0.15 + 0.75 * b.level).toFixed(2));
        put(b.lit, "opacity", (0.2 + 0.8 * b.level).toFixed(2));
      }
    }
  }

  // the pointer that moves across a wire sets it swinging
  document.addEventListener(
    "pointermove",
    (e) => {
      if (!swags.length || reduced()) return;
      const r = svg.getBoundingClientRect();
      const x = e.clientX - r.left;
      for (const sw of swags) {
        if (x < sw.x0 || x > sw.x1) continue;
        const t = (x - sw.x0) / (sw.x1 - sw.x0);
        const y = r.top + sw.y0 + (sw.y1 - sw.y0) * t + 2 * sw.sag * 2 * t * (1 - t);
        if (Math.abs(e.clientY - y) < 18) sw.kick += clamp(e.movementX / 40, -1.5, 1.5);
      }
    },
    { passive: true },
  );

  build();
  let width = top.clientWidth;
  new ResizeObserver(() => {
    if (top.clientWidth === width) return;
    width = top.clientWidth;
    build();
  }).observe(top);

  return {
    update(dt, now) {
      if (dt === 0) {
        twinkle(now, true);
        return;
      }
      const force = (world.wind.v / 100) * 5;
      for (const sw of swags) {
        const f = force * (0.8 + 0.4 * Math.sin(now / 700 + sw.phase));
        sw.v += (-9 * sw.a - 1.8 * sw.v + f) * dt + sw.kick;
        sw.kick = 0;
        sw.a += sw.v * dt;
        layout(sw);
      }
      twinkle(now, false);
    },
    calm() {
      for (const sw of swags) {
        sw.a = 0;
        sw.v = 0;
        layout(sw);
      }
    },
  };
}
