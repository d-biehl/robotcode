// The elves: small robots with the Robot Framework face, a red cap and a green tunic. Every 20 to 30 seconds one walks
// along the snowdrift: at Christmas it digs a hole and buries a present; at New Year it buries a lucky charm, or plants a
// rocket in the drift, lights it, steps back, covers its ears and cheers when it bursts. A clicked elf drops what it
// carries and runs off.
import { el, put, rand, reduced, RF_FACE, type Part } from "../shared";
import { actors, bury, drop, freeSpot, itemsInDrift, MAX_BURIED } from "./buried";
import { launch, skyInView } from "./fireworks";
import { makeItem, makeRocket, remakeOf, type Item, type Rocket } from "./items";
import { burst, sparks } from "./particles";
import { driftTop } from "./settle";
import { giggle } from "./sound";
import { centerOf, f1, isNewYear, say } from "./world";

const PLATE = "M6.6 2.68H17.4L21.32 6.6V17.4L17.4 21.32H6.6L2.68 17.4V6.6Z";

export interface Elf {
  g: SVGGElement;
  bob: SVGGElement;
  legB: SVGPathElement;
  legF: SVGPathElement;
  bootB: SVGEllipseElement;
  bootF: SVGEllipseElement;
  armB: SVGPathElement;
  armF: SVGPathElement;
  handB: SVGCircleElement;
  handF: SVGCircleElement;
  hat: SVGPathElement;
  pom: SVGCircleElement;
  carry: SVGGElement;
}

// an elf stands with its feet at the origin and faces +x
export function makeElf(parent: Element): Elf {
  const g = el("g", { class: "rc-wt-elf rc-wt-clickable" }, parent);
  el("rect", { class: "rc-wt-hitbox", x: -11, y: -56, width: 24, height: 57 }, g);
  const bob = el("g", {}, g);
  const legB = el("path", { class: "rc-wt-leg" }, bob), legF = el("path", { class: "rc-wt-leg" }, bob);
  const bootB = el("ellipse", { class: "rc-wt-boot", rx: 3.4, ry: 1.8 }, bob);
  const bootF = el("ellipse", { class: "rc-wt-boot", rx: 3.4, ry: 1.8 }, bob);
  const armB = el("path", { class: "rc-wt-arm rc-wt-arm-back" }, bob);
  const handB = el("circle", { class: "rc-wt-hand", r: 1.9 }, bob);
  el("path", { class: "rc-wt-tunic", d: "M-7 -9C-8.5-15-7-21-4.5-24H4.5C7-21 8.5-15 7-9Z" }, bob);
  el("rect", { class: "rc-wt-belt", x: -7.4, y: -13.5, width: 14.8, height: 2.2 }, bob);
  el("rect", { class: "rc-wt-buckle", x: -1.6, y: -14, width: 3.2, height: 3.2, rx: 0.5 }, bob);
  el("rect", { class: "rc-wt-neck", x: -1.5, y: -27, width: 3, height: 3.5 }, bob);
  const plate = el("g", { transform: "translate(-5.6 -39.5) scale(0.55)" }, bob);
  el("path", { class: "rc-wt-plate", d: PLATE }, plate);
  el("path", { class: "rc-wt-face", d: RF_FACE }, plate);
  const hat = el("path", { class: "rc-wt-hat" }, bob);
  el("rect", { class: "rc-wt-fur", x: -7.6, y: -39.4, width: 15.2, height: 3, rx: 1.5 }, bob);
  const pom = el("circle", { class: "rc-wt-fur", r: 2.4 }, bob);
  const carry = el("g", { transform: "translate(11 -8) scale(0.85)" }, bob);
  const armF = el("path", { class: "rc-wt-arm" }, bob);
  const handF = el("circle", { class: "rc-wt-hand", r: 1.9 }, bob);
  return { g, bob, legB, legF, bootB, bootF, armB, armF, handB, handF, hat, pom, carry };
}

export type Arms = "carry" | "work" | "up" | "dig" | "ears" | "rest";

// a pose: the phase of the steps, the arms, a hop, sitting, the cap's sway
export function pose(e: Elf, o: { phase?: number; walking?: boolean; arms?: Arms; hop?: number; sway?: number; t?: number; sit?: boolean }): void {
  const { phase = 0, walking = false, arms = "rest", hop = 0, sway = 0, t = 0, sit = false } = o;
  const leg = (path: SVGPathElement, boot: SVGEllipseElement, hipX: number, a: number) => {
    const fx = hipX + Math.sin(a) * 6.5, fy = -1.4 - Math.max(0, Math.sin(a)) * 1.6;
    put(path, "d", `M${hipX} -9L${f1(fx)} ${f1(fy)}`);
    put(boot, "cx", f1(fx + 1.4));
    put(boot, "cy", f1(fy + 0.2));
  };
  if (sit) {
    put(e.legB, "d", "M-2.5 -9L5 -8.4");
    put(e.legF, "d", "M2.5 -9L8 -8.6");
    put(e.bootB, "cx", "6.4");
    put(e.bootB, "cy", "-8.4");
    put(e.bootF, "cx", "9.4");
    put(e.bootF, "cy", "-8.6");
  } else {
    const a = walking ? Math.sin(phase) * 0.55 : 0;
    leg(e.legB, e.bootB, -2.5, a);
    leg(e.legF, e.bootF, 2.5, -a);
  }
  const by = (sit ? 8 : 0) - (walking ? Math.abs(Math.sin(phase)) * 1.4 : 0) - hop;
  put(e.bob, "transform", `translate(0 ${f1(by)})`);
  let hb: [number, number], hf: [number, number];
  if (arms === "carry") [hb, hf] = [[8, -14], [9.5, -15.5]];
  else if (arms === "work") [hb, hf] = [[9, -12 - Math.sin(t * 15) * 3], [10, -12 + Math.sin(t * 15) * 3]];
  else if (arms === "up") [hb, hf] = [[4, -31], [7, -30]];
  else if (arms === "dig") [hb, hf] = [[10, -4 + Math.sin(t * 18) * 3], [11, -4 - Math.sin(t * 18) * 3]];
  else if (arms === "ears") [hb, hf] = [[-2.5, -29], [3.5, -29]];
  else [hb, hf] = [[-3, -11], [3, -11]];
  put(e.armB, "d", `M-1 -20.5L${f1(hb[0])} ${f1(hb[1])}`);
  put(e.armF, "d", `M1 -20.5L${f1(hf[0])} ${f1(hf[1])}`);
  put(e.handB, "cx", f1(hb[0]));
  put(e.handB, "cy", f1(hb[1]));
  put(e.handF, "cx", f1(hf[0]));
  put(e.handF, "cy", f1(hf[1]));
  const b = -37.6, tx = -3 + sway * 4, ty = b - 17;
  put(e.hat, "d", `M-7.6 ${b}Q-6 ${f1(b - 10)} ${f1(tx)} ${f1(ty)}Q${f1(tx + 3)} ${f1(b - 9)} 7.6 ${b}Q0 ${f1(b + 2.2)} -7.6 ${b}Z`);
  put(e.pom, "cx", f1(tx));
  put(e.pom, "cy", f1(ty));
}

type State = "walk" | "dig" | "pat" | "plant" | "light" | "back" | "cover" | "cheer" | "leave" | "flee";

interface Walker {
  e: Elf;
  dir: 1 | -1;
  scale: number;
  x: number;
  speed: number;
  phase: number;
  state: State;
  t: number;
  tx: number;
  item: Item | Rocket | null;
  planted: Rocket | null;
  rx: number;
  ry: number;
}

export function walkers(): Part & { spawn(): void } {
  let list: Walker[] = [];
  let next = performance.now() + rand(5000, 8000);
  const W = () => document.documentElement.clientWidth;

  function spawn() {
    if (list.length >= 2 || reduced()) return;
    const dir = Math.random() < 0.5 ? 1 : -1;
    const e = makeElf(actors());
    const scale = W() < 600 ? 0.8 : 1;
    let item: Item | Rocket | null = null;
    if (isNewYear() && skyInView() && Math.random() < 0.65) {
      item = makeRocket(e.carry);
      put(item.g, "transform", "rotate(30) translate(0 8)");
    } else if (itemsInDrift() < MAX_BURIED) item = makeItem(e.carry, 16, 12);
    const w: Walker = {
      e, dir, scale, x: dir > 0 ? -30 : W() + 30, speed: rand(40, 52), phase: 0, state: item ? "walk" : "leave", t: 0,
      tx: freeSpot(), item, planted: null, rx: 0, ry: 0,
    };
    e.g.addEventListener("click", () => startle(w));
    list.push(w);
  }

  function startle(w: Walker) {
    if (w.state === "flee") return;
    const [x, , top] = centerOf(w.e.g);
    say(x, top, "Eek!", 1400);
    giggle(x);
    if (w.item) {
      w.item.g.remove();
      if (w.item.type !== "rocket") drop(w.x + w.dir * 11, driftTop(w.x) - 14, w.dir * 40, remakeOf(w.item));
      w.item = null;
    }
    if (w.planted) {
      w.planted.g.remove();
      if (!launch(w.rx, w.ry - 30)) burst(w.rx, w.ry - 10, 6);
      w.planted = null;
    }
    w.state = "flee";
    w.t = 0;
  }

  // the lit fuse of a planted rocket sparkles
  function fuse(w: Walker, dt: number) {
    if (Math.random() < dt * 14) {
      const life = 0.35;
      sparks.push({ x: w.rx + rand(-1, 1), y: w.ry - 17, vx: rand(-25, 25), vy: rand(-40, -5), r: rand(1.2, 2.2), life, max: life });
    }
  }

  return {
    spawn,
    update(dt, now) {
      if (dt === 0) return;
      if (now >= next) {
        spawn();
        next = now + rand(20000, 30000);
      }
      for (const w of list) {
        w.t += dt;
        let arms: Arms = w.item ? "carry" : "rest", walking = false, hop = 0, face = w.dir;
        if (w.state === "walk") {
          walking = true;
          w.x += w.dir * w.speed * dt;
          if ((w.tx - w.x) * w.dir <= 0) {
            w.state = w.item?.type === "rocket" ? "plant" : "dig";
            w.t = 0;
          }
        } else if (w.state === "plant") {
          // the rocket goes into the snow in front of the elf; then the elf lights the fuse, steps back and covers its
          // ears
          arms = "dig";
          if (!w.planted) {
            w.item?.g.remove();
            w.item = null;
            w.rx = w.x + w.dir * 16 * w.scale;
            w.ry = driftTop(w.rx) + 5;
            w.planted = makeRocket(actors());
            put(w.planted.g, "transform", `translate(${f1(w.rx)} ${f1(w.ry)})`);
            burst(w.rx, w.ry - 5, 3);
          }
          if (w.t > 0.6) [w.state, w.t] = ["light", 0];
        } else if (w.state === "light") {
          arms = "dig";
          fuse(w, dt);
          if (w.t > 1.1) [w.state, w.t] = ["back", 0];
        } else if (w.state === "back") {
          walking = true;
          face = w.dir === 1 ? -1 : 1;
          w.x -= w.dir * 75 * dt;
          fuse(w, dt);
          if (w.t > 0.5) [w.state, w.t] = ["cover", 0];
        } else if (w.state === "cover") {
          arms = "ears";
          fuse(w, dt);
          if (w.t > 0.7) {
            w.planted?.g.remove();
            w.planted = null;
            // with the sky out of the window the rocket only fizzles
            if (!launch(w.rx, w.ry - 30)) burst(w.rx, w.ry - 10, 6);
            [w.state, w.t] = ["cheer", 0];
          }
        } else if (w.state === "cheer") {
          arms = "up";
          hop = Math.abs(Math.sin(w.t * 9)) * 5;
          if (w.t > 1.1) [w.state, w.t] = ["leave", 0];
        } else if (w.state === "dig") {
          arms = "dig";
          if (Math.random() < dt * 9) burst(w.x + w.dir * 13 * w.scale, driftTop(w.x + w.dir * 13), 2, w.dir * 25);
          if (w.t > 1.2 && w.item && w.item.type !== "rocket") {
            const make = remakeOf(w.item);
            w.item.g.remove();
            w.item = null;
            bury(w.x + w.dir * 13 * w.scale, make, 600);
            [w.state, w.t] = ["pat", 0];
          }
        } else if (w.state === "pat") {
          hop = Math.abs(Math.sin(w.t * 10)) * 3;
          if (w.t > 0.65) [w.state, w.t] = ["leave", 0];
        } else {
          walking = true;
          const fast = w.state === "flee" ? 3 : 1;
          w.x += w.dir * w.speed * fast * dt;
          if (w.state === "flee") hop = w.t < 0.35 ? Math.sin((w.t / 0.35) * Math.PI) * 10 : 0;
        }
        if (walking) w.phase += (dt * w.speed * (w.state === "flee" ? 3 : 1)) / 4.5;
        put(w.e.g, "transform", `translate(${f1(w.x)} ${f1(driftTop(w.x) + 1.5)}) scale(${face * w.scale} ${w.scale})`);
        pose(w.e, { phase: w.phase, walking, arms, hop, t: w.t, sway: Math.sin(w.phase * 0.5) * 0.5 + (w.state === "flee" ? -0.8 : 0) });
      }
      list = list.filter((w) => {
        const gone = w.x < -60 || w.x > W() + 60;
        if (gone && w.state !== "walk" && w.state !== "back") {
          w.e.g.remove();
          return false;
        }
        return true;
      });
    },
    // with reduced motion nobody walks
    calm() {
      for (const w of list) {
        w.e.g.remove();
        w.planted?.g.remove();
      }
      list = [];
    },
  };
}
