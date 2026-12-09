// A snowman in the drift, built by three elves of their own. Two walk in from the sides and each rolls a ball towards
// the spot; a ball grows with the snow it takes up from the drift, which keeps a track. Together they lift the middle
// ball onto the bottom one, the third rolls the head, and they lift it up too. Then the snowman gets coal eyes and
// buttons, a carrot nose, twig arms, a scarf and the hat of the phase (a red cap, from December 27 a top hat); the
// elves cheer and walk off. The snowman stays in the drift until the growing snow has covered it, and a minute or two
// later the elves build a new one. Clicked, it waves a twig arm and says something. With reduced motion a finished
// snowman stands in the drift from the start.
import { el, put, rand, reduced, type Part } from "../shared";
import { actors, buried } from "./buried";
import { makeElf, pose, type Arms, type Elf } from "./elves";
import { burst } from "./particles";
import { driftTop, scoop } from "./settle";
import { giggle } from "./sound";
import { centerOf, ease, f1, isNewYear, newYear, say, tween } from "./world";

// the balls from the bottom up: their radius and how high their middle is above the snowman's foot
const R = [16, 12, 9];
const AT = [-14, -38, -56];
// how high the snowman reaches with its hat
const HEIGHT = 80;

interface Ball {
  g: SVGGElement;
  body: SVGCircleElement;
  spin: SVGGElement;
  x: number;
  r: number;
  a: number;
}

interface Man {
  wrap: SVGGElement;
  cut: SVGRectElement;
  balls: Ball[];
  // what it gets once it stands, in that order
  dress: SVGElement[];
  arm: SVGGElement;
  x: number;
  s: number;
  // how high above the bottom of the window its foot is, once the bottom ball stands
  level: number;
  done: boolean;
  waving: boolean;
}

interface Builder {
  e: Elf;
  x: number;
  face: 1 | -1;
  phase: number;
  hop: number;
}

let gradients = 0;

function makeBall(parent: Element, fill: string, r: number): Ball {
  const g = el("g", {}, parent);
  const body = el("circle", { class: "rc-wt-sm-ball", r: 3, fill }, g);
  // a few lumps of snow, so that a rolling ball turns
  const spin = el("g", {}, g);
  for (const [x, y, w] of [[-0.35, -0.3, 0.2], [0.4, 0.1, 0.16], [-0.1, 0.45, 0.14]]) {
    el("ellipse", { class: "rc-wt-sm-lump", cx: f1(x * r), cy: f1(y * r), rx: f1(w * r), ry: f1(w * r * 0.6) }, spin);
  }
  put(g, "opacity", "0");
  return { g, body, spin, x: 0, r: 3, a: 0 };
}

function makeMan(x: number, s: number): Man {
  const wrap = el("g", { class: "rc-wt-snowman" }, actors());
  const id = `rc-wt-snowman-${++gradients}`;
  const defs = el("defs", {}, wrap);
  const grad = el("radialGradient", { id: `${id}-snow`, cx: "0.38", cy: "0.32", r: "0.75" }, defs);
  el("stop", { offset: "0.55", style: "stop-color: var(--wt-snow)" }, grad);
  el("stop", { offset: "1", style: "stop-color: var(--wt-snow-shade)" }, grad);
  const clip = el("clipPath", { id: `${id}-cut` }, defs);
  const cut = el("rect", { x: -60, y: -200, width: 120, height: 400 }, clip);
  const inner = el("g", { "clip-path": `url(#${id}-cut)` }, wrap);
  const body = el("g", {}, inner);
  const balls = R.map((r) => makeBall(body, `url(#${id}-snow)`, r));
  const dress: SVGElement[] = [];
  const coal = (cx: number, cy: number, r: number) => el("circle", { class: "rc-wt-sm-coal", cx, cy, r }, body);
  dress.push(coal(-3.2, -58, 1.2), coal(3.2, -58, 1.2));
  dress.push(el("path", { class: "rc-wt-sm-carrot", d: "M0.5 -55.6L10 -54.2 0.5 -52.8Z" }, body));
  dress.push(coal(0, -42.5, 1.3), coal(0, -36.5, 1.3), coal(0, -30.5, 1.3));
  dress.push(el("path", { class: "rc-wt-sm-twig", d: "M-10 -40L-25 -50M-20.5 -47L-22 -54M-20.5 -47L-27 -45.5" }, body));
  const arm = el("g", {}, body);
  el("path", { class: "rc-wt-sm-twig", d: "M10 -40L25 -50M20.5 -47L22 -54M20.5 -47L27 -45.5" }, arm);
  dress.push(arm);
  const scarf = el("g", {}, body);
  el("path", { class: "rc-wt-sm-scarf", d: "M4 -48L8.5 -38.5 5 -37.6 1.2 -47Z" }, scarf);
  el("rect", { class: "rc-wt-sm-scarf", x: -9.4, y: -50.2, width: 18.8, height: 4.4, rx: 2.2 }, scarf);
  dress.push(scarf);
  const hat = el("g", {}, body);
  if (isNewYear()) {
    el("rect", { class: "rc-wt-sm-tophat", x: -11, y: -65.5, width: 22, height: 2.6, rx: 1.2 }, hat);
    el("rect", { class: "rc-wt-sm-tophat", x: -7, y: -78, width: 14, height: 13, rx: 1 }, hat);
    el("rect", { class: "rc-wt-cap-ring", x: -7, y: -68.6, width: 14, height: 2.6 }, hat);
  } else {
    el("path", { class: "rc-wt-hat", d: "M-9 -63Q-7 -75 3 -77Q5 -71 9 -63Q0 -60.6 -9 -63Z" }, hat);
    el("rect", { class: "rc-wt-fur", x: -9.6, y: -65, width: 19.2, height: 3.6, rx: 1.8 }, hat);
    el("circle", { class: "rc-wt-fur", cx: 3.4, cy: -77.4, r: 2.6 }, hat);
  }
  dress.push(hat);
  for (const part of dress) put(part, "opacity", "0");
  const man: Man = { wrap, cut, balls, dress, arm, x, s, level: innerHeight - driftTop(x), done: false, waving: false };
  body.addEventListener("click", () => wave(man));
  return man;
}

// the foot of the snowman in window coordinates, and a place in window coordinates in the snowman's own
const foot = (m: Man) => innerHeight - m.level;
const local = (m: Man, x: number, y: number): [number, number] => [(x - m.x) / m.s, (y - foot(m)) / m.s];

function placeBall(m: Man, b: Ball, lx: number, ly: number) {
  put(b.g, "transform", `translate(${f1(lx)} ${f1(ly)})`);
  put(b.body, "r", f1(b.r));
  put(b.spin, "transform", `rotate(${f1((b.a * 180) / Math.PI)}) scale(${(b.r / R[m.balls.indexOf(b)]).toFixed(3)})`);
}

// a ball that rolls on the drift at window position `x`
function rollBall(m: Man, b: Ball, x: number) {
  b.x = x;
  const [lx, ly] = local(m, x, driftTop(x));
  placeBall(m, b, lx, ly - b.r + 2);
}

// a ball in its place on the snowman
function setBall(m: Man, i: number) {
  const b = m.balls[i];
  b.r = R[i];
  put(b.g, "opacity", "1");
  placeBall(m, b, 0, AT[i]);
}

// everything at once, as with reduced motion
function finish(m: Man) {
  m.balls.forEach((_, i) => setBall(m, i));
  for (const part of m.dress) put(part, "opacity", "1");
  m.done = true;
  m.wrap.classList.add("rc-wt-clickable");
}

function wave(m: Man) {
  if (!m.done || m.waving) return;
  m.waving = true;
  // above the head, under the hat
  const [x] = centerOf(m.balls[2].g), [, , top] = centerOf(m.dress[m.dress.length - 1]);
  const lines = isNewYear() ? ["Brrr!", `Happy ${newYear()}!`] : ["Brrr!", "Merry Christmas!"];
  say(x, top, lines[Math.floor(Math.random() * lines.length)], 1600);
  tween(
    1000,
    (k) => put(m.arm, "transform", `rotate(${f1(-38 * Math.sin(k * Math.PI * 2) * (1 - k * 0.4))} 10 -40)`),
    () => {
      put(m.arm, "transform", "");
      m.waving = false;
    },
  );
}

// a spot for the snowman between 20 and 80 percent of the window's width, right of the switches in the lower left
// corner and away from the items in the drift
function spot(w: number): number {
  const dock = document.querySelector(".rc-spooky-dock")?.getBoundingClientRect();
  const a = Math.max(w * 0.2, (dock?.right ?? 0) + 30), b = Math.max(a, w * 0.8);
  for (let i = 0; i < 12; i++) {
    const x = rand(a, b);
    if (buried.every((o) => Math.abs(o.x - x) > 70)) return x;
  }
  return rand(a, b);
}

type Stage = "gather" | "roll" | "stack" | "head" | "top" | "dress" | "cheer" | "leave";

export function snowman(): Part {
  let man: Man | null = null;
  let crew: Builder[] = [];
  let stage: Stage | null = null;
  let t = 0;
  let next = performance.now() + rand(20000, 40000);
  // where the balls roll from and to, and the side the head comes from (1: from the right)
  let from = [0, 0, 0], to = [0, 0, 0], side: 1 | -1 = 1;
  const W = () => document.documentElement.clientWidth;

  function builder(x: number, face: 1 | -1): Builder {
    const b: Builder = { e: makeElf(actors()), x, face, phase: 0, hop: 0 };
    b.e.g.addEventListener("click", () => {
      const [cx, , top] = centerOf(b.e.g);
      say(cx, top, "Eek!", 1200);
      giggle(cx);
      b.hop = 0.4;
    });
    return b;
  }

  // walks `b` towards `x`; true once it is there
  function walk(b: Builder, x: number, speed: number, dt: number, s: number): boolean {
    const d = x - b.x;
    if (Math.abs(d) < 1) {
      b.x = x;
      return true;
    }
    b.face = d > 0 ? 1 : -1;
    const step = Math.min(Math.abs(d), speed * s * dt);
    b.x += b.face * step;
    b.phase += step / 4.5;
    return Math.abs(x - b.x) < 1;
  }

  // a ball grows from a handful of snow to its size while it rolls from `from[i]` to `to[i]`
  function grow(ball: Ball, i: number) {
    const span = Math.max(1, Math.abs(to[i] - from[i]));
    ball.r = 3 + (R[i] - 3) * Math.min(1, Math.abs(ball.x - from[i]) / span);
  }

  function show(b: Builder, s: number, arms: Arms, walking: boolean, t: number, hop = 0) {
    put(b.e.g, "transform", `translate(${f1(b.x)} ${f1(driftTop(b.x) + 1.5)}) scale(${b.face * s} ${s})`);
    const startled = b.hop > 0 ? Math.sin((b.hop / 0.4) * Math.PI) * 8 : 0;
    pose(b.e, { phase: b.phase, walking, arms, hop: hop + startled, t, sway: Math.sin(b.phase * 0.5) * 0.5 });
  }

  function start() {
    const w = W(), s = w < 600 ? 0.8 : 1;
    const x = spot(w);
    man = makeMan(x, s);
    const reach = 220 * s;
    // the bottom ball rolls from the left to the spot, the middle one from the right to beside it
    from = [Math.max(16 * s, x - reach), Math.min(w - 16 * s, x + reach), 0];
    to = [x, x + (R[0] + R[1] + 4) * s, 0];
    // the head comes from the side with more room; its roller walks in with the others and waits beyond the start of
    // the ball that rolls on that side
    side = x < w / 2 ? 1 : -1;
    from[2] = Math.min(w - 12 * s, Math.max(12 * s, x + side * (reach + 40 * s)));
    to[2] = x + side * (R[0] + R[2] + 16) * s;
    crew = [builder(-30, 1), builder(w + 30, -1), builder(side > 0 ? w + 30 : -30, side > 0 ? -1 : 1)];
    stage = "gather";
    t = 0;
  }

  // the snow rises around the finished snowman; once it is covered, it is gone
  function snowIn(m: Man, now: number) {
    const depth = innerHeight - driftTop(m.x);
    if (depth < m.level - 3) m.level = depth + 3;
    const rise = depth - m.level;
    if (rise >= HEIGHT * m.s) {
      m.wrap.remove();
      man = null;
      next = now + rand(60000, 120000);
      return;
    }
    put(m.cut, "height", f1(200 - rise / m.s));
  }

  return {
    update(dt, now) {
      if (dt === 0) return;
      if (!man && !stage && now >= next && !reduced()) start();
      const m = man;
      if (!m) return;
      put(m.wrap, "transform", `translate(${f1(m.x)} ${f1(foot(m))}) scale(${m.s})`);
      if (m.done && !stage) {
        snowIn(m, now);
        return;
      }
      if (m.done) snowIn(m, now);
      t += dt;
      const s = m.s;
      for (const b of crew) b.hop = Math.max(0, b.hop - dt);
      const [a, b, c] = crew;
      const behind = (ball: Ball, dir: number) => ball.x - dir * (ball.r + 8) * s;
      if (stage === "gather") {
        // until the bottom ball stands, the snowman's foot is where the snow is now
        m.level = innerHeight - driftTop(m.x);
        const ready = [walk(a, from[0] - 11 * s, 85, dt, s), walk(b, from[1] + 11 * s, 85, dt, s)];
        show(a, s, "rest", !ready[0], t);
        show(b, s, "rest", !ready[1], t);
        show(c, s, "rest", !walk(c, from[2] + side * 11 * s, 85, dt, s), t);
        if (ready[0] && ready[1]) {
          for (const i of [0, 1]) {
            const ball = m.balls[i];
            put(ball.g, "opacity", "1");
            rollBall(m, ball, from[i]);
            burst(from[i], driftTop(from[i]), 4);
          }
          [a.face, b.face] = [1, -1];
          [stage, t] = ["roll", 0];
        }
      } else if (stage === "roll") {
        m.level = innerHeight - driftTop(m.x);
        let arrived = 0;
        show(c, s, "rest", !walk(c, from[2] + side * 11 * s, 85, dt, s), t);
        for (const i of [0, 1]) {
          const ball = m.balls[i], dir = i === 0 ? 1 : -1, elf = crew[i];
          const left = Math.abs(to[i] - ball.x);
          if (left < 1) {
            arrived++;
            show(elf, s, "carry", false, t);
            continue;
          }
          const step = Math.min(left, 34 * s * dt);
          const x0 = ball.x;
          ball.x = x0 + dir * step;
          grow(ball, i);
          ball.a += (dir * step) / (ball.r * s);
          rollBall(m, ball, ball.x);
          scoop(x0, ball.x, 4);
          elf.x = behind(ball, dir);
          elf.phase += step / 4.5;
          show(elf, s, "carry", true, t);
        }
        if (arrived === 2) {
          // the bottom ball stands: from now on the snowman's foot stays where it is
          m.level = innerHeight - driftTop(m.x);
          [stage, t] = ["stack", 0];
        }
      } else if (stage === "stack") {
        // the two lift the middle ball onto the bottom one
        const k = Math.min(1, Math.max(0, (t - 0.3) / 0.9));
        walk(b, m.x + 23 * s, 40, dt, s);
        b.face = -1;
        const ball = m.balls[1];
        const [sx, sy] = local(m, to[1], driftTop(to[1]));
        const e = ease(k);
        placeBall(m, ball, sx * (1 - e), (sy - ball.r + 2) * (1 - e) + AT[1] * e - Math.sin(k * Math.PI) * 10);
        const lifting = t > 0.2;
        show(a, s, lifting ? "up" : "carry", false, t);
        show(b, s, lifting ? "up" : "carry", false, t);
        show(c, s, "rest", !walk(c, from[2] + side * 11 * s, 85, dt, s), t);
        if (k >= 1) {
          setBall(m, 1);
          [stage, t] = ["head", 0];
        }
      } else if (stage === "head") {
        show(a, s, "rest", false, t);
        show(b, s, "rest", false, t);
        const ball = m.balls[2];
        // the third walks to where the head starts, makes a snowball there and rolls it to the snowman
        if (ball.g.style.opacity !== "1") {
          if (walk(c, from[2] + side * 11 * s, 85, dt, s)) {
            put(ball.g, "opacity", "1");
            rollBall(m, ball, from[2]);
            burst(from[2], driftTop(from[2]), 3);
          }
          show(c, s, "rest", true, t);
        } else {
          const dir = -side;
          const left = Math.abs(to[2] - ball.x);
          const step = Math.min(left, 34 * s * dt);
          const x0 = ball.x;
          ball.x = x0 + dir * step;
          grow(ball, 2);
          ball.a += (dir * step) / (ball.r * s);
          rollBall(m, ball, ball.x);
          scoop(x0, ball.x, 3);
          c.x = behind(ball, dir);
          c.face = dir > 0 ? 1 : -1;
          c.phase += step / 4.5;
          show(c, s, "carry", step > 0, t);
          if (left < 1) [stage, t] = ["top", 0];
        }
      } else if (stage === "top") {
        // the head goes on top, lifted by the newcomer and the elf on its side
        const k = Math.min(1, Math.max(0, (t - 0.25) / 0.85));
        const ball = m.balls[2];
        const [sx, sy] = local(m, to[2], driftTop(to[2]));
        const e = ease(k);
        placeBall(m, ball, sx * (1 - e), (sy - ball.r + 2) * (1 - e) + AT[2] * e - Math.sin(k * Math.PI) * 14);
        const helper = side > 0 ? b : a;
        for (const elf of crew) show(elf, s, elf === c || elf === helper ? "up" : "rest", false, t);
        if (k >= 1) {
          setBall(m, 2);
          [stage, t] = ["dress", 0];
        }
      } else if (stage === "dress") {
        // coal, carrot, arms, scarf and hat, one after another
        const shown = Math.min(m.dress.length, Math.floor(t / 0.4));
        for (let i = 0; i < shown; i++) {
          if (m.dress[i].style.opacity === "1") continue;
          put(m.dress[i], "opacity", "1");
          const [x, y] = centerOf(m.dress[i]);
          burst(x, y, 2);
        }
        for (const elf of crew) show(elf, s, "work", false, t);
        if (shown >= m.dress.length && t > m.dress.length * 0.4 + 0.4) {
          finish(m);
          giggle(m.x);
          [stage, t] = ["cheer", 0];
        }
      } else if (stage === "cheer") {
        for (const elf of crew) show(elf, s, "up", false, t, Math.abs(Math.sin(t * 9 + elf.x)) * 5);
        if (t > 1.3) [stage, t] = ["leave", 0];
      } else if (stage === "leave") {
        crew = crew.filter((elf) => {
          const out = elf.x < m.x ? -40 : W() + 40;
          walk(elf, out, 55, dt, s);
          show(elf, s, "rest", true, t);
          if (Math.abs(elf.x - out) < 2) {
            elf.e.g.remove();
            return false;
          }
          return true;
        });
        if (!crew.length) stage = null;
      }
    },
    // with reduced motion nobody builds: the snowman stands finished in the drift
    calm() {
      for (const b of crew) b.e.g.remove();
      crew = [];
      stage = null;
      if (!man) man = makeMan(spot(W()), W() < 600 ? 0.8 : 1);
      if (!man.done) finish(man);
      put(man.wrap, "transform", `translate(${f1(man.x)} ${f1(foot(man))}) scale(${man.s})`);
    },
  };
}
