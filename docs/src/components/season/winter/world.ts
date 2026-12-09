// What the parts of the winter decorations share: the page kind and the phase, the wind, the page's clock, the fixed
// layer over the window, and the bubbles that say something or give a tip.
import { clamp, el, rand, reduced, type Part } from "../shared";
import { nextTip, renderTip } from "../tips";

export type Page = "home" | "news";
export type Phase = "christmas" | "newyear";

const root = document.documentElement;

export const world = {
  page: "home" as Page,
  // the wind of a gust plus a light breeze: the push in pixels a second, positive blows to the right
  wind: { v: 0 },
};

export const phase = (): Phase => (root.dataset.seasonPhase === "newyear" ? "newyear" : "christmas");
export const isNewYear = (): boolean => phase() === "newyear";
export const isLight = (): boolean => root.dataset.theme === "light";

// The page's clock: the visitor's, or with `?countdown=<seconds>` in a New Year preview that many seconds before the
// coming midnight of New Year's Eve, so that the countdown can be checked on any day.
let offset = 0;
const countdown = new URLSearchParams(location.search).get("countdown");
if (countdown !== null && isNewYear() && Number(countdown) >= 0) {
  offset = new Date(new Date().getFullYear() + 1, 0, 1).getTime() - Number(countdown) * 1000 - Date.now();
}
export const clock = (): Date => new Date(Date.now() + offset);
// the year that begins at the coming midnight of New Year's Eve, or began at the last one
export const newYear = (): number => {
  const d = clock();
  return d.getMonth() >= 6 ? d.getFullYear() + 1 : d.getFullYear();
};

// a fixed layer over the whole window that only its clickable parts react to
export function windowLayer(className: string): SVGSVGElement {
  const svg = el("svg", { class: `rc-winter ${className}`, "aria-hidden": "true" });
  document.body.appendChild(svg);
  return svg;
}

// the wind: a light breeze all the time, and every 20 to 30 seconds a gust, mostly from the left
let gustUntil = 0;
let gustTarget = 0;
let nextGust = performance.now() + rand(6000, 10000);
export function gust(now = performance.now()): void {
  gustTarget = (Math.random() < 0.7 ? 1 : -1) * rand(70, 120);
  gustUntil = now + rand(2600, 4200);
  nextGust = now + rand(20000, 30000);
}
export function wind(): Part {
  return {
    update(dt, now) {
      if (dt === 0) return;
      if (now >= nextGust) gust(now);
      if (now > gustUntil) gustTarget = 0;
      const breeze = 7 * Math.sin(now / 5200) + 3 * Math.sin(now / 1900);
      world.wind.v += (gustTarget + breeze - world.wind.v) * Math.min(1, dt * (gustTarget ? 1.2 : 0.5));
    },
    calm() {
      world.wind.v = 0;
      gustTarget = 0;
    },
  };
}

function place(bubble: HTMLElement, x: number, y: number, gap: number) {
  const w = bubble.offsetWidth, h = bubble.offsetHeight;
  let top = y - h - gap;
  if (top < 70) top = y + gap + 8;
  bubble.style.left = `${clamp(x - w / 2, 16, innerWidth - w - 16)}px`;
  bubble.style.top = `${clamp(top, 16, innerHeight - h - 16)}px`;
}

// a tip in a bubble above the found present or charm; it fades after a few seconds
export function treat(x: number, y: number, title: string): void {
  const bubble = document.createElement("div");
  bubble.className = "rc-winter rc-wt-treat";
  bubble.setAttribute("role", "status");
  const heading = document.createElement("strong");
  heading.textContent = title;
  bubble.append(heading, " ", ...renderTip(nextTip()));
  document.body.appendChild(bubble);
  place(bubble, x, y, 18);
  setTimeout(() => bubble.classList.add("rc-wt-out"), 7000);
  setTimeout(() => bubble.remove(), 7500);
}

// what Santa or an elf says, in a small bubble
export function say(x: number, y: number, text: string, ms = 2200): void {
  const bubble = document.createElement("div");
  bubble.className = "rc-winter rc-wt-say";
  bubble.textContent = text;
  document.body.appendChild(bubble);
  place(bubble, x, y, 10);
  setTimeout(() => bubble.classList.add("rc-wt-out"), ms);
  setTimeout(() => bubble.remove(), ms + 400);
}

// the middle and the top of an element, in window coordinates
export function centerOf(node: Element): [number, number, number] {
  const r = node.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2, r.top];
}

// Short animations that the loop runs: `step` gets the progress from 0 to 1, `done` is called at the end. With reduced
// motion every running animation jumps to its end (`finishTweens`).
const tweens: { ms: number; t: number; step: (k: number) => void; done?: () => void }[] = [];
export function tween(ms: number, step: (k: number) => void, done?: () => void): void {
  if (reduced()) {
    step(1);
    done?.();
    return;
  }
  tweens.push({ ms, t: 0, step, done });
}
export function tweensPart(): Part {
  return {
    update(dt) {
      if (dt === 0) return;
      for (const w of tweens.splice(0)) {
        w.t += dt * 1000;
        const k = Math.min(1, w.t / w.ms);
        w.step(k);
        if (k < 1) tweens.push(w);
        else w.done?.();
      }
    },
    calm() {
      for (let round = 0; round < 30 && tweens.length; round++) {
        for (const w of tweens.splice(0)) {
          w.step(1);
          w.done?.();
        }
      }
    },
  };
}
export const ease = (k: number): number => (k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2);
export const f1 = (v: number): string => v.toFixed(1);
