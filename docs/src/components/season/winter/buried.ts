// Presents and charms in the snowdrift: what falls from Santa's sleigh or from a startled elf's hands tumbles down and
// sinks into the drift where it lands; what an elf buries sinks in slowly. Only the part above the snow shows, with a
// little mound of snow in front. A click digs the item out and opens it. As the drift grows, the snow rises around an
// item until it is covered and gone, which leaves room for the elves to bury new ones.
import { clamp, el, put, rand, type Part } from "../shared";
import { burst } from "./particles";
import { driftTop } from "./settle";
import { open, type Item } from "./items";
import { ease, f1, tween, windowLayer } from "./world";

export const MAX_BURIED = 4;

interface Buried {
  x: number;
  // how high above the bottom of the window the item lies, and how far its top reaches above that
  level: number;
  height: number;
  wrap: SVGGElement;
  // the bottom of what shows of the item, and the mound in front of it
  cut: SVGRectElement;
  mound: SVGPathElement;
  item: Item;
  deep: number;
  open: boolean;
}

interface Falling {
  wrap: SVGGElement;
  make: (parent: Element) => Item;
  x: number;
  y: number;
  vx: number;
  vy: number;
  rot: number;
  vr: number;
}

let layer: SVGSVGElement | null = null;
export let buried: Buried[] = [];
const falling: Falling[] = [];
let clips = 0;

// the fixed layer of Santa, the walking elves and the items in the drift, above the drift and the near snow
export function actors(): SVGSVGElement {
  layer ??= windowLayer("rc-wt-actors");
  return layer;
}

export const itemsInDrift = (): number => buried.length + falling.length;

// an item sinks into the drift at `x`; `ms` 0 puts it there at once
export function bury(x: number, make: (parent: Element) => Item, ms: number): void {
  const surface = driftTop(x);
  const id = `rc-wt-bury-${++clips}`;
  const wrap = el("g", { transform: `translate(${f1(x)} ${f1(surface)})` }, actors());
  const cp = el("clipPath", { id }, wrap);
  const cut = el("rect", { x: -40, y: -90, width: 80, height: 90 }, cp);
  const inner = el("g", { "clip-path": `url(#${id})` }, wrap);
  const item = make(inner);
  const mound = el("path", { class: "rc-wt-mound", d: "M-15 1.5C-12-3.5-5-4.5 0-4.2 5-4.5 12-3.5 15 1.5Z" }, wrap);
  const deep = item.h * (item.type === "charm" ? 0.4 : 0.5);
  const b: Buried = { x, level: innerHeight - surface, height: -item.g.getBBox().y - deep, wrap, cut, mound, item, deep, open: false };
  buried.push(b);
  const sink = (k: number) => put(item.g, "transform", `translate(0 ${f1(-8 + (deep + 8) * k)})`);
  if (ms) tween(ms, (k) => sink(ease(k)));
  else sink(1);
  item.g.classList.add("rc-wt-clickable");
  item.g.addEventListener("click", () => digOut(b));
}

function digOut(b: Buried) {
  if (b.open) return;
  b.open = true;
  burst(b.x, driftTop(b.x), 6);
  tween(
    320,
    (k) => put(b.item.g, "transform", `translate(0 ${f1(b.deep - (b.deep + 6) * ease(k))})`),
    () =>
      open(b.item, () => {
        b.wrap.remove();
        buried = buried.filter((o) => o !== b);
      }),
  );
}

// an item falls from `x`, `y` with the speed `vx` and lands in the drift
export function drop(x: number, y: number, vx: number, make: (parent: Element) => Item): void {
  const wrap = el("g", {}, actors());
  make(wrap);
  falling.push({ wrap, make, x, y, vx, vy: -30, rot: 0, vr: rand(-120, 120) });
}

// a place in the drift away from the items already in it
export function freeSpot(): number {
  const W = document.documentElement.clientWidth;
  for (let i = 0; i < 12; i++) {
    const x = rand(W * 0.12, W * 0.88);
    if (buried.every((b) => Math.abs(b.x - x) > 70)) return x;
  }
  return rand(W * 0.12, W * 0.88);
}

// The snow rises around the items in the drift: only their part above it shows, and one that it covers is gone. Where
// the wind blows the snow away, an item comes out of it, down to its bottom, and then sinks with the snow.
function snowIn() {
  const H = innerHeight;
  for (let i = buried.length - 1; i >= 0; i--) {
    const b = buried[i];
    if (b.open) continue;
    const depth = H - driftTop(b.x);
    if (depth < b.level - b.deep) b.level = depth + b.deep;
    const rise = depth - b.level;
    if (rise >= b.height) {
      b.wrap.remove();
      buried.splice(i, 1);
      continue;
    }
    put(b.wrap, "transform", `translate(${f1(b.x)} ${f1(H - b.level)})`);
    put(b.cut, "height", f1(90 - rise));
    put(b.mound, "transform", `translate(0 ${f1(-rise)})`);
  }
}

export function fallingPart(): Part {
  return {
    update(dt) {
      if (dt === 0) return;
      snowIn();
      const W = document.documentElement.clientWidth;
      for (let i = falling.length - 1; i >= 0; i--) {
        const f = falling[i];
        f.vy += 380 * dt;
        f.vx *= 0.985;
        f.x += f.vx * dt;
        f.y += f.vy * dt;
        f.rot += f.vr * dt;
        const x = clamp(f.x, 24, W - 24);
        if (f.y >= driftTop(x) - 2) {
          f.wrap.remove();
          falling.splice(i, 1);
          burst(x, driftTop(x), 8);
          bury(x, f.make, 260);
          continue;
        }
        put(f.wrap, "transform", `translate(${f1(f.x)} ${f1(f.y)}) rotate(${f1(f.rot)})`);
      }
    },
    // with reduced motion what falls lies in the drift at once
    calm() {
      for (const f of falling.splice(0)) {
        f.wrap.remove();
        bury(clamp(f.x, 24, document.documentElement.clientWidth - 24), f.make, 0);
      }
    },
  };
}
