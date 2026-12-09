// Snow that settles and stays: on the letters of the home page title, the news badge, the action buttons, the gallery
// picture and the demo windows, on the title and the figures of a news post, and in a drift along the bottom of the
// window that slowly grows while the page is shown and that strong gusts blow into snowdrifts.
//
// A surface is a row of columns of `col` pixels: `base` is how far below the top of the surface its top lies in each
// column (NaN where there is nothing to lie on, as between letters), `s` how deep the snow is. Snow slides from a column
// to its neighbour while the slope between them is steeper than `repose`, and falls off where a neighbour has nothing to
// lie on, so it stays on flat tops and slides off steep sides and edges; it also sticks together a little (`cohesion`),
// so that on a round top it lies as a cap that follows the curve. The snow of a surface is drawn in a small canvas
// right above it, at most ten times a second and only when it changed.
import { rand, type Part } from "../shared";
import { burst, puffs } from "./particles";
import { world, type Page } from "./world";

interface Surface {
  kind: "title" | "box" | "drift";
  node: HTMLElement | null;
  col: number;
  n: number;
  base: Float32Array;
  s: Float32Array;
  max: number;
  p: number;
  repose: number;
  edge: number;
  cohesion: number;
  canvas: HTMLCanvasElement;
  ctx: CanvasRenderingContext2D;
  dpr: number;
  head: number;
  cw: number;
  ch: number;
  dirty: boolean;
  // where its top left corner is in the window, its size when it was measured, and whether it is in the window
  vx: number;
  vy: number;
  w: number;
  h: number;
  active: boolean;
}

let surfaces: Surface[] = [];
let layer: HTMLElement | null = null;
let colors = { snow: "#f4f8fb", shade: "#a9bccc", edge: "rgba(255,255,255,0)", deep: "169, 188, 204" };

function readColors() {
  const cs = getComputedStyle(document.documentElement);
  const v = (name: string, fallback: string) => cs.getPropertyValue(name).trim() || fallback;
  colors = { ...colors, snow: v("--wt-snow", colors.snow), shade: v("--wt-snow-shade", colors.shade), edge: v("--wt-snow-edge", colors.edge) };
  // the shade as red, green and blue, for the shadow that a deep drift gets towards the bottom (a canvas gives a color
  // back as #rrggbb)
  const g = document.createElement("canvas").getContext("2d")!;
  g.fillStyle = colors.shade;
  const hex = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(String(g.fillStyle));
  if (hex) colors.deep = hex.slice(1).map((h) => parseInt(h, 16)).join(", ");
}

function surface(
  kind: Surface["kind"],
  node: HTMLElement | null,
  base: Float32Array,
  col: number,
  max: number,
  options: Partial<Pick<Surface, "p" | "repose" | "edge" | "cohesion">> = {},
): Surface {
  const n = base.length;
  let foot = 0;
  for (const b of base) if (b === b) foot = Math.max(foot, b);
  const head = max + 3;
  foot += 2;
  const canvas = document.createElement("canvas");
  canvas.className = kind === "drift" ? "rc-winter rc-wt-cap rc-wt-drift" : "rc-wt-cap";
  canvas.setAttribute("aria-hidden", "true");
  // the drift, which may grow to half the window, at one pixel per CSS pixel
  const dpr = kind === "drift" ? 1 : Math.min(devicePixelRatio || 1, 2);
  const cw = n * col, ch = head + foot;
  canvas.width = Math.ceil(cw * dpr);
  canvas.height = Math.ceil(ch * dpr);
  canvas.style.width = `${cw}px`;
  canvas.style.height = `${ch}px`;
  if (kind === "drift") {
    canvas.style.bottom = `${-foot}px`;
    document.body.appendChild(canvas);
  } else layer!.appendChild(canvas);
  return {
    kind, node, col, n, base, s: new Float32Array(n), max, p: options.p ?? 0.5, repose: options.repose ?? 1.3,
    edge: options.edge ?? 1.2, cohesion: options.cohesion ?? 0.12, canvas, ctx: canvas.getContext("2d")!, dpr, head, cw, ch,
    dirty: true, vx: 0, vy: 0, w: 0, h: 0, active: false,
  };
}

// a block with rounded corners: its top edge, curving down at the corners
function box(node: HTMLElement, max: number): Surface | null {
  const r = node.getBoundingClientRect();
  if (r.width < 20) return null;
  const radius = Math.min(parseFloat(getComputedStyle(node).borderTopLeftRadius) || 0, r.height / 2);
  const col = 2, n = Math.floor(r.width / col);
  const base = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const x = (i + 0.5) * col;
    const d = Math.min(x, r.width - x);
    base[i] = d < radius ? radius - Math.sqrt(radius * radius - (radius - d) ** 2) : 0;
  }
  const t = surface("box", node, base, col, max);
  t.w = r.width;
  t.h = r.height;
  return t;
}

// a title: the top of the ink of every letter, measured by drawing each character at its place in the title onto a
// canvas, as blood.ts of the Halloween season does; a title on two lines, as on a narrow window, holds snow on the
// letters of its first line and, where that line has none, on those of the second
function title(node: HTMLElement): Surface | null {
  const text = node.firstChild;
  if (!text || text.nodeType !== Node.TEXT_NODE || !text.textContent) return box(node, 8);
  const r = node.getBoundingClientRect();
  if (r.width < 20) return null;
  const style = getComputedStyle(node);
  const probe = document.createElement("span");
  probe.style.cssText = "display: inline-block; width: 0; height: 0; vertical-align: baseline";
  node.insertBefore(probe, text.nextSibling);
  const range = document.createRange();
  const chars = text.textContent ?? "";
  // how far the baseline lies above the bottom of a character's box, from the last character and the probe after it
  range.setStart(text, chars.length - 1);
  range.setEnd(text, chars.length);
  const descent = range.getBoundingClientRect().bottom - probe.getBoundingClientRect().bottom;
  probe.remove();
  const w = Math.ceil(r.width), h = Math.ceil(r.height);
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const g = canvas.getContext("2d", { willReadFrequently: true })!;
  g.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  g.textBaseline = "alphabetic";
  for (let i = 0; i < chars.length; i++) {
    range.setStart(text, i);
    range.setEnd(text, i + 1);
    const c = range.getBoundingClientRect();
    g.fillText(chars[i], c.left - r.left, c.bottom - descent - r.top);
  }
  const data = g.getImageData(0, 0, w, h).data;
  const col = 2, n = Math.floor(w / col);
  const base = new Float32Array(n).fill(NaN);
  for (let i = 0; i < n; i++) {
    let top = Infinity;
    for (let dx = 0; dx < col; dx++) {
      const x = i * col + dx;
      for (let y = 0; y < Math.min(h, top); y++) {
        if (data[(y * w + x) * 4 + 3] > 140) {
          top = y;
          break;
        }
      }
    }
    if (top < Infinity) base[i] = top;
  }
  const t = surface("title", node, base, col, Math.round(parseFloat(style.fontSize) * 0.13), { p: 0.65, repose: 1.3, edge: 1.6, cohesion: 0.07 });
  t.w = r.width;
  t.h = r.height;
  return t;
}

// The drift grows with the time the page has been shown, counted by the loop's own clock, so that a hidden tab and
// reduced motion add no snow: from a low drift to half the window's height in about an hour, then it stays.
// `?snowfall=<minutes>` in a preview starts that clock at that many minutes.
const GROW = 3600;
const query = new URLSearchParams(location.search);
const snowfall = Number(query.get("snowfall") ?? NaN);
let shown = query.has("season") && snowfall >= 0 ? snowfall * 60 : 0;

// how deep the drift is on average by now, and how deep one of its columns may get, for ridges and the snow at a wall
function driftDepth(): { level: number; max: number } {
  const low = document.documentElement.clientWidth < 700 ? 12 : 18;
  const level = low * 0.35 + (innerHeight / 2 - low * 0.35) * Math.min(1, shown / GROW);
  return { level, max: Math.max(low, Math.min(level * 1.2 + 8, innerHeight * 0.62)) };
}

// the drift along the bottom of the window; the sides of the window hold it like walls. A new drift takes over the snow
// of the one before, stretched to the new width and to the depth that belongs to the new height, so that a new window
// size keeps its shape and how far it is snowed in.
function drift(old: Surface | undefined): Surface {
  const col = 4, w = document.documentElement.clientWidth;
  const { level, max } = driftDepth();
  const t = surface("drift", null, new Float32Array(Math.ceil(w / col) + 1), col, max, { p: 0.2, repose: 1.6, edge: Infinity });
  let mean = 0;
  if (old) for (let i = 0; i < old.n; i++) mean += old.s[i] / old.n;
  if (old && mean > 1) {
    for (let i = 0; i < t.n; i++) t.s[i] = Math.min(max, (old.s[Math.floor((i * old.n) / t.n)] * level) / mean);
    relax(t, 0, t.n - 1);
  } else prefill(t, level);
  return t;
}

// a drift deeper than its canvas gets a higher one, in steps, so that it is not made anew for every pixel
function fit(t: Surface) {
  if (t.max + 3 <= t.head) return;
  const foot = t.ch - t.head;
  t.head = Math.ceil((t.max + 3) / 48) * 48;
  t.ch = t.head + foot;
  t.canvas.height = Math.ceil(t.ch * t.dpr);
  t.canvas.style.height = `${t.ch}px`;
  t.dirty = true;
}

function build(page: Page) {
  const old = surfaces.find((t) => t.kind === "drift");
  for (const t of surfaces) t.canvas.remove();
  surfaces = [];
  const list: (Surface | null)[] = [];
  if (page === "home") {
    const h1 = document.querySelector<HTMLElement>(".rc-hero h1");
    if (h1) list.push(title(h1));
    const badge = document.querySelector<HTMLElement>(".rc-news-badge");
    if (badge) list.push(box(badge, 5));
    document.querySelectorAll<HTMLElement>(".rc-actions a.sl-link-button:not(.minimal)").forEach((a) => list.push(box(a, 6)));
    const picture = document.querySelector<HTMLElement>("rc-hero-gallery .rc-picture img");
    if (picture) list.push(box(picture, 11));
    document.querySelectorAll<HTMLElement>("figure[data-season-peek]").forEach((f) => list.push(box(f, 10)));
  } else {
    const h1 = document.querySelector<HTMLElement>("main h1");
    if (h1) list.push(title(h1));
    [...document.querySelectorAll<HTMLElement>(".sl-markdown-content figure")].slice(0, 12).forEach((f) => list.push(box(f, 9)));
  }
  surfaces = list.filter((t): t is Surface => t !== null);
  for (const t of surfaces) prefill(t, t.max * 0.55);
  surfaces.push(drift(old));
  readColors();
  for (const t of surfaces) draw(t);
}

// snow that had fallen before the page opened: flakes dropped at random until the snow is `goal` deep on average; a
// deep drift first gets an even layer, the flakes only make its surface
function prefill(t: Surface, goal: number) {
  const cols: number[] = [];
  for (let i = 0; i < t.n; i++) if (t.base[i] === t.base[i]) cols.push(i);
  if (!cols.length) return;
  if (goal > 12) for (const i of cols) t.s[i] = goal - 6;
  for (let k = 0; k < t.n * 10; k++) {
    deposit(t, cols[Math.floor(Math.random() * cols.length)], rand(2, 3.4));
    if (k % 50 === 49) {
      let sum = 0;
      for (const i of cols) sum += t.s[i];
      if (sum / cols.length >= goal) break;
    }
  }
}

function deposit(t: Surface, i: number, r: number) {
  const w = Math.max(1, Math.round((r * 1.1) / t.col));
  const amount = r * 0.42;
  for (let k = -w; k <= w; k++) {
    const j = i + k;
    if (j < 0 || j >= t.n || t.base[j] !== t.base[j]) continue;
    t.s[j] += amount * (1 - (k / (w + 1)) ** 2);
  }
  relax(t, i - w - 14, i + w + 14);
  t.dirty = true;
}

// where snow fell off an edge in this frame, so that a few flakes drop from there
const spills: [Surface, number][] = [];

function relax(t: Surface, a: number, b: number) {
  a = Math.max(0, a);
  b = Math.min(t.n - 1, b);
  const { s, base, repose, edge, cohesion, max, n, col } = t;
  for (let pass = 0; pass < 6; pass++) {
    let moved = false;
    for (let j = a; j <= b; j++) {
      if (base[j] !== base[j]) continue;
      if (s[j] > max) s[j] = max;
      for (const k of [j - 1, j + 1]) {
        if (k < 0 || k >= n || base[k] !== base[k]) {
          // over an edge only a little snow can hang; the rest falls down
          if (s[j] > edge) {
            const lost = (s[j] - edge) * 0.5;
            s[j] -= lost;
            moved = true;
            if (lost > 0.6 && t.active) spills.push([t, j]);
          }
          continue;
        }
        const d = s[j] - base[j] - (s[k] - base[k]) - repose;
        if (d > 0.05 && s[j] > 0) {
          const m = Math.min(s[j], d * 0.5);
          s[j] -= m;
          s[k] += m;
          moved = true;
        } else if (k > j && Math.abs(base[k] - base[j]) < col) {
          const m = (s[j] - s[k]) * cohesion;
          s[j] -= m;
          s[k] += m;
        }
      }
    }
    if (!moved) break;
  }
}

// A flake in front of the page that crosses the surface of a snow-covered thing in this frame lies down there now and
// then; returns whether it did.
export function land(x: number, before: number, after: number, r: number): boolean {
  for (const t of surfaces) {
    if (!t.active) continue;
    const i = Math.floor((x - t.vx) / t.col);
    if (i < 0 || i >= t.n) continue;
    const b = t.base[i];
    if (b !== b) continue;
    const top = t.vy + b - t.s[i];
    if (before <= top && after > top && Math.random() < t.p) {
      deposit(t, i, r);
      return true;
    }
  }
  return false;
}

// the top of the snow at x on the surface of `node`, relative to the node's top (negative is above it)
export function snowTop(node: HTMLElement, x: number): number {
  const t = surfaces.find((s) => s.node === node);
  if (!t) return 0;
  const i = Math.min(t.n - 1, Math.max(0, Math.floor(x / t.col)));
  return t.base[i] === t.base[i] ? t.base[i] - t.s[i] : 0;
}

// a snowball that rolls over the drift from `x0` to `x1` takes up its snow there, so the drift keeps a track about
// `depth` deep; a short step takes its share of a column, so a column that the ball crosses in several steps is not
// dug out deeper
export function scoop(x0: number, x1: number, depth: number): void {
  const d = surfaces.find((t) => t.kind === "drift");
  if (!d) return;
  const a = Math.max(0, Math.floor(Math.min(x0, x1) / d.col)), b = Math.min(d.n - 1, Math.floor(Math.max(x0, x1) / d.col));
  const take = depth * Math.min(1, Math.abs(x1 - x0) / d.col);
  for (let i = a; i <= b; i++) d.s[i] = Math.max(Math.min(d.s[i], 1.5), d.s[i] - take);
  d.dirty = true;
}

// the top of the snowdrift at x, in window coordinates
export function driftTop(x: number): number {
  const d = surfaces.find((t) => t.kind === "drift");
  const H = innerHeight;
  if (!d) return H;
  const i = Math.min(d.n - 1, Math.max(0, Math.floor(x / d.col)));
  return H - d.s[i];
}

function draw(t: Surface) {
  const g = t.ctx;
  g.setTransform(t.dpr, 0, 0, t.dpr, 0, 0);
  g.clearRect(0, 0, t.cw, t.ch);
  g.translate(0, t.head);
  const { n, col, base, s } = t;
  const fill = new Path2D(), top = new Path2D(), under = new Path2D();
  const has = (i: number) => s[i] > 0.4 && base[i] === base[i];
  // the depth a little smoothed, so that single flakes don't show as spikes
  const depth = (k: number) => {
    let sum = 0, w = 0;
    for (let q = -2; q <= 2; q++) {
      const j = k + q;
      if (j < 0 || j >= n || base[j] !== base[j]) continue;
      const f = 3 - Math.abs(q);
      sum += s[j] * f;
      w += f;
    }
    return sum / w;
  };
  let i = 0;
  while (i < n) {
    while (i < n && !has(i)) i++;
    if (i >= n) break;
    const a = i;
    while (i < n && has(i)) i++;
    const b = i - 1;
    // through the middle of the columns, smoothed, down to the surface at both ends
    const pts: [number, number][] = [[a * col, base[a] + 0.6]];
    for (let k = a; k <= b; k++) pts.push([(k + 0.5) * col, base[k] - depth(k)]);
    pts.push([(b + 1) * col, base[b] + 0.6]);
    fill.moveTo(pts[0][0], pts[0][1]);
    top.moveTo(pts[0][0], pts[0][1]);
    for (let k = 1; k < pts.length - 1; k++) {
      const mx = (pts[k][0] + pts[k + 1][0]) / 2, my = (pts[k][1] + pts[k + 1][1]) / 2;
      fill.quadraticCurveTo(pts[k][0], pts[k][1], mx, my);
      top.quadraticCurveTo(pts[k][0], pts[k][1], mx, my);
    }
    const end = pts[pts.length - 1];
    fill.lineTo(end[0], end[1]);
    top.lineTo(end[0], end[1]);
    under.moveTo(end[0], end[1]);
    for (let k = b; k >= a; k--) {
      fill.lineTo((k + 0.5) * col, base[k] + 0.6);
      under.lineTo((k + 0.5) * col, base[k] + 0.6);
    }
    fill.closePath();
  }
  g.fillStyle = colors.snow;
  g.fill(fill);
  // a blue-grey shade where the snow meets what it lies on, and an outline in the light theme; a deep drift gets darker
  // towards the bottom of the window, so that it looks like a bank of snow
  g.save();
  g.clip(fill);
  if (t.kind === "drift" && t.head > 60) {
    const deep = g.createLinearGradient(0, -t.head, 0, 0);
    deep.addColorStop(0, `rgba(${colors.deep}, 0)`);
    deep.addColorStop(1, `rgba(${colors.deep}, 0.45)`);
    g.fillStyle = deep;
    g.fillRect(0, -t.head, t.cw, t.ch);
  }
  g.strokeStyle = colors.shade;
  g.lineWidth = 2.6;
  g.stroke(under);
  g.restore();
  g.strokeStyle = colors.edge;
  g.lineWidth = 0.9;
  g.stroke(top);
  t.dirty = false;
}

// Measures where every surface is now and moves its canvas there; a surface whose size changed is measured anew, and
// its snow settles anew.
function place(page: Page): boolean {
  const H = innerHeight;
  for (const t of surfaces) {
    if (t.kind === "drift") {
      t.vx = 0;
      t.vy = H;
      t.active = true;
      continue;
    }
    const r = t.node!.getBoundingClientRect();
    if (Math.abs(r.width - t.w) > 1 || Math.abs(r.height - t.h) > 1) return false;
    t.vx = r.left;
    t.vy = r.top;
    t.active = r.bottom > -40 && r.top - t.max < H + 40 && r.width > 0;
    t.canvas.style.left = `${(r.left + scrollX).toFixed(1)}px`;
    t.canvas.style.top = `${(r.top + scrollY - t.head).toFixed(1)}px`;
  }
  void page;
  return true;
}

export function settle(page: Page): Part {
  layer = document.createElement("div");
  layer.className = "rc-winter rc-wt-caps";
  layer.setAttribute("aria-hidden", "true");
  document.body.appendChild(layer);
  build(page);
  place(page);
  let lastDraw = 0, lastDrift = 0, lastPlace = 0, powderClock = 0, owed = 0, gusting = false, ridgePhase = 0, ridgeLength = 0;
  let width = document.documentElement.clientWidth, height = innerHeight;
  // a new size of the window, or of a surface, lets the snow settle anew: once the window has its size (resizing
  // restarts the wait), or right after a surface was found changed (that does not restart it)
  let rebuild = 0;
  const again = (restart: boolean) => {
    if (rebuild && !restart) return;
    clearTimeout(rebuild);
    rebuild = window.setTimeout(() => {
      rebuild = 0;
      build(page);
      place(page);
    }, 250);
  };
  addEventListener("resize", () => {
    if (document.documentElement.clientWidth !== width || innerHeight !== height) {
      width = document.documentElement.clientWidth;
      height = innerHeight;
      again(true);
    }
  });
  new MutationObserver(() => {
    readColors();
    for (const t of surfaces) draw(t);
  }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

  // while the wind blows hard, it takes powder from the snow that lies on things
  function powder(dt: number) {
    if (Math.abs(world.wind.v) < 40) return;
    powderClock += dt;
    if (powderClock < 0.1) return;
    powderClock = 0;
    const live = surfaces.filter((t) => t.active);
    if (!live.length) return;
    const t = live[Math.floor(Math.random() * live.length)];
    for (let tries = 0; tries < 8; tries++) {
      const j = Math.floor(Math.random() * t.n);
      if (!(t.s[j] > 1.5)) continue;
      for (let k = -2; k <= 2; k++) {
        const c = j + k;
        if (c >= 0 && c < t.n && t.s[c] > 0) t.s[c] = Math.max(0, t.s[c] - rand(0.4, 0.9) * (1 - Math.abs(k) / 3));
      }
      relax(t, j - 8, j + 8);
      t.dirty = true;
      const x = t.vx + (j + 0.5) * t.col, y = t.vy + t.base[j] - t.s[j];
      for (let q = 0; q < 5; q++) {
        const life = rand(1.4, 2.6);
        puffs.push({ x: x + rand(-4, 4), y: y + rand(-2, 1), vx: world.wind.v * rand(0.5, 1.3), vy: rand(-28, -6), r: rand(0.8, 1.6), life, max: life });
      }
      return;
    }
  }

  // besides the flakes that land, the drift gets an even, unseen snowfall that keeps pace with its growth
  function grow(d: Surface, dt: number) {
    const { level, max } = driftDepth();
    if (max > d.max) {
      d.max = max;
      fit(d);
    }
    let sum = 0;
    for (let i = 0; i < d.n; i++) sum += d.s[i];
    owed = Math.min(40, owed + (Math.max(0, level - sum / d.n) * d.n * dt * 0.5) / 3.2);
    for (; owed >= 1; owed--) deposit(d, Math.floor(Math.random() * d.n), rand(2, 3.4));
  }

  // A strong gust carries snow from the surface of the drift downwind: the snow that crosses from one column to the
  // next rises and falls along the drift, so it lies down in a few ridges, two to five across the window, and piles up
  // at the wall the wind blows to. Each gust has ridges of its own length and place.
  let flux = new Float32Array(0);
  function blow(d: Surface, dt: number) {
    const v = world.wind.v;
    if (Math.abs(v) < 60) {
      gusting = false;
      return;
    }
    if (!gusting) {
      gusting = true;
      ridgePhase = rand(0, Math.PI * 2);
      ridgeLength = Math.max(30, d.n * rand(0.2, 0.45));
    }
    const { n, s } = d;
    if (flux.length !== n) flux = new Float32Array(n);
    const strength = Math.min(1, (Math.abs(v) - 60) / 40) * (40 + driftDepth().level * 0.2);
    for (let j = 0; j < n; j++) flux[j] = strength * (0.5 + 0.5 * Math.sin((2 * Math.PI * j) / ridgeLength + ridgePhase)) * Math.min(1, s[j] / 12);
    // to the right: a column gives to the next on the right and gets from the one on its left; the last gives nothing
    if (v > 0) {
      flux[n - 1] = 0;
      for (let j = n - 1; j >= 0; j--) s[j] += ((j > 0 ? flux[j - 1] : 0) - flux[j]) * dt;
    } else {
      flux[0] = 0;
      for (let j = 0; j < n; j++) s[j] += ((j < n - 1 ? flux[j + 1] : 0) - flux[j]) * dt;
    }
    relax(d, 0, n - 1);
    d.dirty = true;
  }

  return {
    update(dt, now) {
      if (now - lastPlace > 100 || dt === 0) {
        lastPlace = now;
        if (!place(page)) again(false);
      }
      const d = surfaces.find((t) => t.kind === "drift");
      if (dt > 0) {
        shown += dt;
        if (d) {
          grow(d, dt);
          blow(d, dt);
        }
        powder(dt);
        // snow that slid off an edge falls as a few flakes
        for (const [t, j] of spills.splice(0, 4)) burst(t.vx + (j + 0.5) * t.col, t.vy + t.base[j] - t.s[j], 1, 0);
        spills.length = 0;
      }
      // the drift, which may be large, at most five times a second
      if (now - lastDraw > 100 || dt === 0) {
        lastDraw = now;
        const driftDue = now - lastDrift > 200 || dt === 0;
        if (driftDue) lastDrift = now;
        for (const t of surfaces) if (t.dirty && (t.active || dt === 0) && (t !== d || driftDue)) draw(t);
      }
    },
  };
}
