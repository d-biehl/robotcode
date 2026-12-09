// The winter night sky: on the home page behind the hero, from the header to the first band and from the left to the
// right edge of the window, with the moon behind the upper left corner of the gallery picture (it fades while the
// poster shows a moon of its own, `data-picture-moon`); on a news page a strip along the top of the page with a smaller
// moon right of the title. Night blue with stars in the dark theme, pale winter blue in the light theme; now and then a
// shooting star.
import { el, put, rand, reduced, type Part } from "../shared";
import { type Page } from "./world";

// the sky box, in which the canvas of the far snow and the fireworks (snow.ts) lies: above the sky, below the content
export let skyBox: HTMLElement | null = null;

export function sky(page: Page): Part | null {
  const host =
    page === "home" ? document.querySelector<HTMLElement>("rc-hero-gallery") : document.querySelector<HTMLElement>("main");
  if (!host) return null;
  if (getComputedStyle(host).position === "static") host.style.position = "relative";
  const box = document.createElement("div");
  box.className = `rc-winter rc-wt-sky rc-wt-sky-${page}`;
  box.setAttribute("aria-hidden", "true");
  const stars = el("svg", { class: "rc-wt-stars" }, box);
  const moon = document.createElement("div");
  moon.className = "rc-wt-moon";
  box.appendChild(moon);
  host.prepend(box);
  skyBox = box;
  const header = document.querySelector<HTMLElement>("header.header");
  const picture = host.querySelector<HTMLElement>(".rc-picture");
  const column = host.querySelector<HTMLElement>(".sl-markdown-content") ?? host;
  let list: SVGCircleElement[] = [];

  // the sky from the left to the right edge of the window; on the home page from the header down to the end of the hero
  function place() {
    const h = host!.getBoundingClientRect();
    const W = document.documentElement.clientWidth;
    box.style.left = `${(-h.left).toFixed(0)}px`;
    box.style.width = `${W}px`;
    if (page === "home") {
      const top = (header?.getBoundingClientRect().bottom ?? 0) - h.top;
      const hero = host!.closest(".rc-hero")?.getBoundingClientRect();
      box.style.top = `${top.toFixed(0)}px`;
      box.style.height = `${((hero?.bottom ?? h.bottom) - h.top - top).toFixed(0)}px`;
      const p = picture?.getBoundingClientRect();
      if (p?.width) {
        moon.style.left = `${(p.left - 50).toFixed(0)}px`;
        moon.style.top = `${(p.top - 40 - h.top - top).toFixed(0)}px`;
      }
    } else {
      const c = column.getBoundingClientRect();
      moon.style.left = `${(W < 800 ? W - 60 : c.right - 120).toFixed(0)}px`;
      moon.style.top = "14px";
    }
    // a star for about every 7000 square pixels, more towards the top
    const w = box.clientWidth, hh = box.clientHeight;
    stars.setAttribute("viewBox", `0 0 ${w} ${hh}`);
    stars.replaceChildren();
    list = [];
    const count = Math.round((w * hh) / 7000);
    for (let i = 0; i < count; i++) {
      const c = el("circle", { cx: rand(0, w).toFixed(1), cy: (hh * 0.85 * Math.random() ** 1.5).toFixed(1), r: rand(0.5, 1.4).toFixed(2) }, stars);
      c.style.opacity = rand(0.35, 1).toFixed(2);
      list.push(c);
    }
  }
  place();
  let width = document.documentElement.clientWidth;
  new ResizeObserver(() => {
    if (document.documentElement.clientWidth === width && page === "news") return;
    width = document.documentElement.clientWidth;
    place();
  }).observe(page === "home" ? host.closest(".rc-hero") ?? host : document.documentElement);

  function meteor() {
    const w = box.clientWidth, h = box.clientHeight;
    const m = document.createElement("div");
    m.className = "rc-wt-meteor";
    box.appendChild(m);
    const ang = rand(16, 30), rad = (ang * Math.PI) / 180;
    const x0 = rand(w * 0.05, w * 0.6), y0 = rand(10, h * 0.3), dist = rand(260, 420);
    const at = (x: number, y: number, s: number) => `translate(${x}px, ${y}px) rotate(${ang}deg) scaleX(${s})`;
    m.animate(
      [
        { transform: at(x0, y0, 0.3), opacity: 0 },
        { opacity: 1, offset: 0.3 },
        { transform: at(x0 + Math.cos(rad) * dist, y0 + Math.sin(rad) * dist, 1), opacity: 0 },
      ],
      { duration: 1100, easing: "ease-in" },
    ).onfinish = () => m.remove();
  }

  let nextStar = 0;
  let nextMeteor = performance.now() + rand(8000, 14000);
  return {
    update(dt, now) {
      if (dt === 0) return;
      if (now >= nextStar && list.length) {
        nextStar = now + 120;
        for (let k = 0; k < 3; k++) put(list[Math.floor(Math.random() * list.length)], "opacity", rand(0.25, 1).toFixed(2));
      }
      if (now >= nextMeteor) {
        nextMeteor = now + rand(20000, 45000);
        if (!reduced()) meteor();
      }
    },
  };
}
