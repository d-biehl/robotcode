// Snowy fir branches with ornaments on threads: one in the top right corner of the window, where the fairy lights end,
// and on the home page a smaller one in the top left corner of the first band. An ornament swings in the wind and when
// the pointer brushes it; clicked, it spins and sparkles. The ball with the Robot Framework face is RobotCode's own.
import { el, put, rand, reduced, RF_FACE, type Part } from "../shared";
import { sparkle } from "./particles";
import { ting } from "./sound";
import { f1, tween, world, type Page } from "./world";

const BAUBLE: Record<string, [string, string, string]> = {
  red: ["#ff8a8a", "#c8102e", "#6e0817"],
  blue: ["#9fd0ff", "#1f5fbf", "#0b2a5e"],
  gold: ["#fff1a8", "#e3a51c", "#875a05"],
  green: ["#9af0be", "#1d8a4f", "#0a4527"],
  silver: ["#ffffff", "#b9c6d3", "#5f6e7e"],
};

interface OrnamentSpec {
  at: number;
  L: number;
  kind: "ball" | "star" | "cane" | "icicle";
  color?: string;
  r?: number;
  deco?: "rf" | "band" | "snow";
}

interface BranchSpec {
  stem: [number, number][];
  twigs: [number, number, number][];
  ornaments: OrnamentSpec[];
}

const CORNER: BranchSpec = {
  stem: [[352, 2], [270, -2], [170, 20], [58, 50]],
  twigs: [[0.18, -1, 52], [0.32, 1, 64], [0.5, -1, 48], [0.66, 1, 58], [0.82, -1, 40], [0.9, 1, 34]],
  ornaments: [
    { at: 0.1, L: 40, kind: "ball", color: "red", r: 13, deco: "band" },
    { at: 0.27, L: 74, kind: "ball", color: "blue", r: 17, deco: "rf" },
    { at: 0.42, L: 30, kind: "cane" },
    { at: 0.55, L: 58, kind: "star" },
    { at: 0.7, L: 34, kind: "icicle" },
    { at: 0.84, L: 62, kind: "ball", color: "green", r: 11, deco: "snow" },
  ],
};

const BAND: BranchSpec = {
  stem: [[-12, 2], [40, -2], [100, 8], [165, 26]],
  twigs: [[0.3, 1, 40], [0.5, -1, 32], [0.75, 1, 34]],
  ornaments: [
    { at: 0.3, L: 46, kind: "ball", color: "gold", r: 12, deco: "band" },
    { at: 0.55, L: 26, kind: "ball", color: "silver", r: 10, deco: "snow" },
    { at: 0.75, L: 54, kind: "ball", color: "red", r: 13, deco: "rf" },
  ],
};

interface Ornament {
  g: SVGGElement;
  spin: SVGGElement;
  cy: number;
  ax: number;
  ay: number;
  L: number;
  a: number;
  w: number;
  ph: number;
  spinning: boolean;
}

const bez = ([p0, p1, p2, p3]: [number, number][], t: number): [number, number] => {
  const u = 1 - t;
  return [
    u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0],
    u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1],
  ];
};

let gradientIds = 0;

function ornament(svg: SVGSVGElement, ids: Record<string, string>, o: OrnamentSpec, ax: number, ay: number): Ornament {
  const g = el("g", { class: "rc-wt-ornament" }, svg);
  el("line", { class: "rc-wt-thread", x1: 0, y1: 0, x2: 0, y2: o.L }, g);
  const body = el("g", { transform: `translate(0 ${o.L})` }, g);
  let spin: SVGGElement, cy: number;
  if (o.kind === "ball") {
    const r = o.r!;
    el("circle", { class: "rc-wt-hook", cx: 0, cy: -1.2, r: 1.6 }, body);
    el("rect", { class: "rc-wt-cap-ring", x: -r * 0.3, y: 0, width: r * 0.6, height: r * 0.34, rx: 1 }, body);
    cy = r * 0.34 + r - 1;
    el("circle", { cx: 0, cy, r, fill: `url(#${ids[o.color!]})` }, body);
    spin = el("g", {}, body);
    if (o.deco === "rf") {
      const s = (r * 1.15) / 24;
      el("path", { d: RF_FACE, fill: "rgb(255 255 255 / 88%)", transform: `translate(${f1(-12 * s)} ${f1(cy - 12 * s)}) scale(${s.toFixed(3)})` }, spin);
    } else if (o.deco === "band") {
      el("path", { d: `M${f1(-r * 0.97)} ${f1(cy - r * 0.18)}Q0 ${f1(cy + r * 0.12)} ${f1(r * 0.97)} ${f1(cy - r * 0.18)}M${f1(-r * 0.9)} ${f1(cy + r * 0.3)}Q0 ${f1(cy + r * 0.6)} ${f1(r * 0.9)} ${f1(cy + r * 0.3)}`, fill: "none", stroke: "#ffe08a", "stroke-width": 1.4 }, spin);
      for (const dx of [-0.5, 0, 0.5]) el("circle", { cx: f1(dx * r), cy: f1(cy + r * 0.1 - Math.abs(dx) * 0.1 * r), r: 1.1, fill: "#fff6cc" }, spin);
    } else {
      let d = "";
      for (let k = 0; k < 6; k++) {
        const a = (k * Math.PI) / 3;
        d += `M0 ${f1(cy)}l${f1(Math.cos(a) * r * 0.55)} ${f1(Math.sin(a) * r * 0.55)}`;
      }
      el("path", { d, fill: "none", stroke: "rgb(255 255 255 / 85%)", "stroke-width": 1.2, "stroke-linecap": "round" }, spin);
    }
    el("ellipse", { cx: f1(-r * 0.38), cy: f1(cy - r * 0.42), rx: f1(r * 0.24), ry: f1(r * 0.13), fill: "#fff", opacity: 0.55, transform: `rotate(-35 ${f1(-r * 0.38)} ${f1(cy - r * 0.42)})` }, body);
  } else {
    spin = el("g", {}, body);
    cy = 14;
    if (o.kind === "star") {
      cy = 13;
      let d = "";
      for (let k = 0; k < 10; k++) {
        const a = -Math.PI / 2 + (k * Math.PI) / 5, rr = k % 2 ? 5.2 : 12;
        d += `${k ? "L" : "M"}${f1(Math.cos(a) * rr)} ${f1(cy + Math.sin(a) * rr)}`;
      }
      el("path", { d: `${d}Z`, fill: `url(#${ids.gold})`, stroke: "#8a5d06", "stroke-width": 0.6, "stroke-linejoin": "round" }, spin);
    } else if (o.kind === "cane") {
      const d = "M-5 6C-5-1 5-1 5 6V27";
      el("path", { d, fill: "none", stroke: "#ffffff", "stroke-width": 3.6, "stroke-linecap": "round" }, spin);
      el("path", { d, fill: "none", stroke: "#d4142f", "stroke-width": 3.6, "stroke-dasharray": "2.6 3.2" }, spin);
    } else {
      el("path", { d: "M0 0C4.5 6 3.6 19 0 32-3.6 19-4.5 6 0 0Z", fill: `url(#${ids.silver})`, opacity: 0.92, stroke: "rgb(255 255 255 / 60%)", "stroke-width": 0.6 }, spin);
    }
  }
  const orn: Ornament = { g, spin, cy, ax, ay, L: o.L, a: rand(-0.05, 0.05), w: 0, ph: rand(0, 6), spinning: false };
  g.addEventListener("pointermove", (e) => {
    if (!reduced()) orn.w += Math.max(-1.2, Math.min(1.2, e.movementX * 0.05));
  });
  g.addEventListener("click", () => {
    const r = spin.getBoundingClientRect();
    sparkle(r.left + r.width / 2, r.top + r.height / 2, 10, 55);
    ting();
    if (orn.spinning) return;
    orn.spinning = true;
    orn.w += 0.8;
    tween(
      1100,
      (k) => {
        const sx = Math.cos(k * Math.PI * 4 * (1 - k * 0.25));
        put(spin, "transform", `translate(0 ${f1(cy)}) scale(${sx.toFixed(2)} 1) translate(0 ${f1(-cy)})`);
      },
      () => {
        orn.spinning = false;
        put(spin, "transform", "");
      },
    );
  });
  put(g, "transform", `translate(${f1(ax)} ${f1(ay)})`);
  return orn;
}

// a branch: the stem and its twigs as points along their middle, needles on both sides, shorter towards the tips, snow
// on top, and the ornaments; returns the points of the stem
function branch(svg: SVGSVGElement, spec: BranchSpec, ornaments: Ornament[]): [number, number][] {
  const defs = el("defs", {}, svg);
  const ids: Record<string, string> = {};
  for (const [name, [lit, base, dark]] of Object.entries(BAUBLE)) {
    const id = `rc-wt-bauble-${++gradientIds}`;
    ids[name] = id;
    const g = el("radialGradient", { id, cx: "0.35", cy: "0.3", r: "0.8" }, defs);
    el("stop", { offset: "0", "stop-color": lit }, g);
    el("stop", { offset: "0.45", "stop-color": base }, g);
    el("stop", { offset: "1", "stop-color": dark }, g);
  }
  const lines: [number, number][][] = [];
  const stem: [number, number][] = [];
  for (let i = 0; i <= 60; i++) stem.push(bez(spec.stem, i / 60));
  lines.push(stem);
  for (const [at, side, len] of spec.twigs) {
    const i = Math.round(at * 60);
    const [x, y] = stem[i];
    const [nx, ny] = stem[Math.min(60, i + 1)];
    const a = Math.atan2(ny - y, nx - x) + side * 0.6;
    const twig: [number, number][] = [];
    for (let d = 0; d <= len; d += 3) twig.push([x + Math.cos(a + side * d * 0.004) * d, y + Math.sin(a + side * d * 0.004) * d]);
    lines.push(twig);
  }
  let wood = "", needlesA = "", needlesB = "", snowy = "";
  for (const line of lines) {
    wood += `M${line.map(([x, y]) => `${f1(x)} ${f1(y)}`).join("L")}`;
    for (let i = 0; i < line.length - 1; i++) {
      const [x, y] = line[i], [nx, ny] = line[i + 1];
      const a = Math.atan2(ny - y, nx - x);
      const taper = 1 - (i / line.length) * 0.45;
      for (const side of [-1, 1]) {
        const na = a + side * rand(0.85, 1.2) + 0.15;
        const len = rand(9, 14) * taper;
        const seg = `M${f1(x)} ${f1(y)}l${f1(Math.cos(na) * len)} ${f1(Math.sin(na) * len)}`;
        if (Math.random() < 0.5) needlesA += seg;
        else needlesB += seg;
      }
      if (i % 3 === 0 && Math.random() < 0.75) {
        const rx = rand(4, 7), ry = rand(1.8, 2.8);
        snowy += `M${f1(x - rx)} ${f1(y - 3.5)}a${f1(rx)} ${f1(ry)} 0 1 0 ${f1(rx * 2)} 0a${f1(rx)} ${f1(ry)} 0 1 0 ${f1(-rx * 2)} 0`;
      }
    }
  }
  el("path", { class: "rc-wt-wood", d: wood }, svg);
  el("path", { class: "rc-wt-needles-a", d: needlesA }, svg);
  el("path", { class: "rc-wt-needles-b", d: needlesB }, svg);
  el("path", { class: "rc-wt-snowy", d: snowy }, svg);
  for (const o of spec.ornaments) {
    const [ax, ay] = stem[Math.round(o.at * 60)];
    ornaments.push(ornament(svg, ids, o, ax, ay + 2));
  }
  return stem;
}

export interface Branches {
  part: Part;
  // where the fairy lights end on the corner branch, in the coordinates of the top layer
  end: () => [number, number] | null;
}

export function branches(page: Page, top: HTMLElement): Branches {
  const ornaments: Ornament[] = [];
  const corner = el("svg", { class: "rc-wt-branch rc-wt-branch-corner", viewBox: "0 0 330 260", preserveAspectRatio: "xMaxYMin meet" }, top);
  const stem = branch(corner, CORNER, ornaments);
  if (page === "home") {
    const band = document.querySelector<HTMLElement>(".rc-band");
    if (band) {
      if (getComputedStyle(band).position === "static") band.style.position = "relative";
      const svg = el("svg", { class: "rc-winter rc-wt-branch rc-wt-branch-band", viewBox: "0 0 220 190", preserveAspectRatio: "xMinYMin meet", "aria-hidden": "true" }, band);
      branch(svg, BAND, ornaments);
    }
  }
  return {
    end() {
      const box = corner.getBoundingClientRect(), layer = top.getBoundingClientRect();
      if (!box.width) return null;
      const k = Math.min(box.width / 330, box.height / 260);
      const [x, y] = stem[50];
      return [box.left - layer.left + (box.width - 330 * k) + x * k, y * k];
    },
    part: {
      update(dt, now) {
        for (const o of ornaments) {
          if (dt > 0) {
            const push = world.wind.v * 0.03 * (1 + 0.3 * Math.sin(now / 600 + o.ph));
            o.w += (-(900 / o.L) * Math.sin(o.a) - 1.4 * o.w + push) * dt;
            o.a += o.w * dt;
          }
          put(o.g, "transform", `translate(${f1(o.ax)} ${f1(o.ay)}) rotate(${f1(-o.a * 57.3)})`);
        }
      },
      calm() {
        for (const o of ornaments) {
          o.a = 0;
          o.w = 0;
        }
      },
    },
  };
}
