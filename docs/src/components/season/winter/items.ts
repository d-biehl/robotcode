// What the elves and Santa carry: presents in the Christmas phase, lucky charms in the New Year phase (a four-leaf
// clover, a horseshoe with its open end up so that the luck stays in, a ladybird), and rockets. Every item stands with
// the middle of its bottom at its origin. A found present or charm opens with a tip.
import { clamp, el, put } from "../shared";
import { sparkle } from "./particles";
import { chime } from "./sound";
import { centerOf, f1, isNewYear, newYear, treat, tween } from "./world";

const PAPERS: [string, string][] = [
  ["#c8102e", "#f6c945"],
  ["#1f8a4c", "#e23a4e"],
  ["#2b63c6", "#eef3f8"],
  ["#e7a614", "#c8102e"],
  ["#7d3fb5", "#f6c945"],
  ["#eef3f8", "#c8102e"],
];
const CHARMS = ["clover", "horseshoe", "ladybird"] as const;
const ROCKETS: [string, string][] = [
  ["#c8102e", "#f6c945"],
  ["#2b63c6", "#eef3f8"],
  ["#1f8a4c", "#f6c945"],
  ["#7d3fb5", "#f6c945"],
];
const pick = <T>(list: readonly T[]): T => list[Math.floor(Math.random() * list.length)];

export interface Present {
  type: "present";
  g: SVGGElement;
  cardboard: SVGRectElement;
  wrapping: SVGGElement;
  band: SVGRectElement;
  lid: SVGGElement;
  bow: SVGGElement;
  w: number;
  h: number;
  colors: [string, string];
}

export interface Charm {
  type: "charm";
  g: SVGGElement;
  body: SVGGElement;
  kind: (typeof CHARMS)[number];
  w: number;
  h: number;
}

export interface Rocket {
  type: "rocket";
  g: SVGGElement;
}

export type Item = Present | Charm;

export function makePresent(parent: Element, w = 20, h = 15, colors: [string, string] = pick(PAPERS)): Present {
  const [paper, ribbon] = colors;
  const g = el("g", {}, parent);
  const cardboard = el("rect", { x: -w / 2, y: -h, width: w, height: h, rx: 1, fill: "#c89b62", stroke: "var(--wt-rim)", "stroke-width": 0.6 }, g);
  const wrapping = el("g", {}, g);
  el("rect", { x: -w / 2, y: -h, width: w, height: h, rx: 1.2, fill: paper, stroke: "var(--wt-rim)", "stroke-width": 0.6 }, wrapping);
  el("rect", { x: w / 2 - w * 0.28, y: -h, width: w * 0.28, height: h, fill: "rgb(0 0 0 / 14%)" }, wrapping);
  const band = el("rect", { x: -1.4, y: -h, width: 2.8, height: h, fill: ribbon }, g);
  const lid = el("g", {}, g);
  el("rect", { x: -w / 2 - 1.2, y: -h - 4, width: w + 2.4, height: 4.4, rx: 1, fill: paper, stroke: "var(--wt-rim)", "stroke-width": 0.6 }, lid);
  el("rect", { x: -1.4, y: -h - 4, width: 2.8, height: 4.4, fill: ribbon }, lid);
  const bow = el("g", { transform: `translate(0 ${-h - 4})` }, lid);
  el("path", { d: "M0 0C-2-5-8-6-7-2-6.5 0-3 .5 0 0Z", fill: ribbon, stroke: "rgb(0 0 0 / 18%)", "stroke-width": 0.4 }, bow);
  el("path", { d: "M0 0C2-5 8-6 7-2 6.5 0 3 .5 0 0Z", fill: ribbon, stroke: "rgb(0 0 0 / 18%)", "stroke-width": 0.4 }, bow);
  el("circle", { cx: 0, cy: -0.4, r: 1.5, fill: ribbon }, bow);
  return { type: "present", g, cardboard, wrapping, band, lid, bow, w, h, colors };
}

export function makeCharm(parent: Element, kind: Charm["kind"] = pick(CHARMS)): Charm {
  const g = el("g", {}, parent);
  const body = el("g", {}, g);
  if (kind === "clover") {
    el("path", { d: "M0 0C0-4 1-7 3-11", fill: "none", stroke: "#2c7a3f", "stroke-width": 1.6, "stroke-linecap": "round" }, body);
    for (let k = 0; k < 4; k++) {
      el("path", { d: "M0 0C-1-3-5-4-5-7-5-9.5-2-10 0-8 2-10 5-9.5 5-7 5-4 1-3 0 0Z", fill: "#3fb35a", stroke: "#1f6b33", "stroke-width": 0.6, transform: `translate(3 -16) rotate(${k * 90 + 45})` }, body);
    }
    el("circle", { cx: 3, cy: -16, r: 1.3, fill: "#2c7a3f" }, body);
    return { type: "charm", g, body, kind, w: 22, h: 26 };
  }
  if (kind === "horseshoe") {
    el("path", { d: "M-7-21V-11A7 7 0 0 0 7-11V-21", fill: "none", stroke: "#c9a227", "stroke-width": 4.4, "stroke-linecap": "round" }, body);
    el("path", { d: "M-7.8-21V-11A7.8 7.8 0 0 0 7.8-11V-21", fill: "none", stroke: "#fff1b0", "stroke-width": 0.9, opacity: 0.7 }, body);
    for (const [x, y] of [[-7, -18], [-7, -14], [7, -18], [7, -14], [-4.6, -6.2], [4.6, -6.2]]) el("circle", { cx: x, cy: y, r: 0.7, fill: "#6b5200" }, body);
    return { type: "charm", g, body, kind, w: 20, h: 24 };
  }
  el("ellipse", { cx: 0, cy: -7.5, rx: 8, ry: 7, fill: "#d7262e", stroke: "#5a0d10", "stroke-width": 0.6 }, body);
  el("path", { d: "M0-14.5V-0.5", stroke: "#1a1a1a", "stroke-width": 0.8 }, body);
  el("circle", { cx: 0, cy: -15, r: 3.6, fill: "#1a1a1a" }, body);
  for (const [x, y, r] of [[-4, -10, 1.6], [4, -10, 1.6], [-4.6, -5, 1.3], [4.6, -5, 1.3]]) el("circle", { cx: x, cy: y, r, fill: "#1a1a1a" }, body);
  for (const x of [-1.4, 1.4]) el("circle", { cx: x, cy: -15.8, r: 0.6, fill: "#fff" }, body);
  return { type: "charm", g, body, kind, w: 18, h: 19 };
}

// a rocket on its stick, origin at the stick's lower end
export function makeRocket(parent: Element): Rocket {
  const g = el("g", {}, parent);
  const [a, b] = pick(ROCKETS);
  el("path", { d: "M0 0V-30", stroke: "#8a6a45", "stroke-width": 1.4 }, g);
  el("rect", { x: -3, y: -30, width: 6, height: 13, rx: 1, fill: a, stroke: "var(--wt-rim)", "stroke-width": 0.5 }, g);
  el("rect", { x: -3, y: -26, width: 6, height: 2, fill: b }, g);
  el("path", { d: "M-3.4-30L0-36 3.4-30Z", fill: b }, g);
  el("path", { d: "M0-17q2 2 1 5", fill: "none", stroke: "#3b2a1a", "stroke-width": 0.8 }, g);
  return { type: "rocket", g };
}

// the item of the phase: a present at Christmas, a lucky charm at New Year
export const makeItem = (parent: Element, w = 20, h = 15): Item => (isNewYear() ? makeCharm(parent) : makePresent(parent, w, h));

// a maker of the same item again, for an item that moves into another layer
export const remakeOf = (item: Item): ((parent: Element) => Item) =>
  item.type === "charm" ? (p) => makeCharm(p, item.kind) : (p) => makePresent(p, 18, 14, item.colors);

// how far an item is made, from 0 to 1: a present is wrapped (the box, the paper from the bottom up, the ribbon, the lid,
// the bow), a lucky charm grows and is polished
export function stage(item: Item, k: number): void {
  const seg = (a: number, b: number) => clamp((k - a) / (b - a), 0, 1);
  if (item.type === "charm") {
    put(item.body, "transform", `scale(${seg(0, 0.3).toFixed(2)})`);
    return;
  }
  const bow = seg(0.86, 1);
  put(item.cardboard, "transform", `scale(${seg(0, 0.12).toFixed(2)})`);
  put(item.wrapping, "transform", `scale(1 ${seg(0.15, 0.55).toFixed(2)})`);
  put(item.band, "transform", `scale(1 ${seg(0.55, 0.72).toFixed(2)})`);
  const lid = seg(0.72, 0.86);
  put(item.lid, "transform", `translate(0 ${f1(-(1 - lid) * 10)})`);
  put(item.lid, "opacity", lid.toFixed(2));
  const s = bow < 0.8 ? (bow / 0.8) * 1.25 : 1.25 - ((bow - 0.8) / 0.2) * 0.25;
  put(item.bow, "transform", `translate(0 ${-item.h - 4}) scale(${s.toFixed(2)})`);
}

// A found item opens: a present loses its lid, a charm rises and sparkles; a tip shows above it, a chime sounds, and the
// item fades away. With reduced motion it opens at once.
export function open(item: Item, done: () => void): void {
  const [x, , top] = centerOf(item.g);
  sparkle(x, top, 16, 90);
  chime();
  if (item.type === "charm") {
    treat(x, top, `Good luck in ${newYear()}!`);
    tween(800, (k) => {
      put(item.body, "transform", `translate(0 ${f1(-k * 14)}) scale(${(1 + k * 0.4).toFixed(2)})`);
      put(item.g, "opacity", (1 - k).toFixed(2));
    }, done);
    return;
  }
  treat(x, top, "A present!");
  tween(900, (k) => {
    put(item.lid, "transform", `translate(${f1(k * 14)} ${f1(-k * 30 + k * k * 18)}) rotate(${f1(k * 40)})`);
    put(item.g, "opacity", (k < 0.6 ? 1 : 1 - (k - 0.6) / 0.4).toFixed(2));
  }, done);
}
