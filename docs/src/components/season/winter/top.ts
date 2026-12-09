// The layer along the top of the page for the fairy lights and the fir branch, from the header and from the left to
// the right edge of the window: on the home page at the top of the hero; on a news page at the top of the body, because
// the table of contents is a transparent fixed panel over the top right corner that would take the ornaments' clicks,
// and on a narrow window below the bar of the table of contents. The lights start at the left edge of the window, on a
// news page right of the sidebar.
import { type Page } from "./world";

export interface Top {
  layer: HTMLElement;
  // where the lights start, in the layer's coordinates
  start: () => number;
}

export function top(page: Page): Top | null {
  const header = document.querySelector<HTMLElement>("header.header");
  const host = page === "home" ? document.querySelector<HTMLElement>(".rc-hero") : document.body;
  if (!host) return null;
  if (page === "home" && getComputedStyle(host).position === "static") host.style.position = "relative";
  const layer = document.createElement("div");
  layer.className = `rc-winter rc-wt-top rc-wt-top-${page}`;
  layer.setAttribute("aria-hidden", "true");
  host.appendChild(layer);
  const main = document.querySelector<HTMLElement>("main");
  const toc = document.querySelector<HTMLElement>("mobile-starlight-toc nav");

  function place() {
    const W = document.documentElement.clientWidth;
    const headerBottom = header?.getBoundingClientRect().bottom ?? 0;
    if (page === "home") {
      const h = host!.getBoundingClientRect();
      layer.style.left = `${(-h.left).toFixed(0)}px`;
      layer.style.top = `${(headerBottom - h.top).toFixed(0)}px`;
    } else {
      const below = toc?.offsetHeight ? Math.max(headerBottom, toc.getBoundingClientRect().bottom) : headerBottom;
      layer.style.left = "0px";
      layer.style.top = `${(below + scrollY).toFixed(0)}px`;
    }
    layer.style.width = `${W}px`;
  }
  place();
  new ResizeObserver(place).observe(page === "home" ? host : document.documentElement);
  return {
    layer,
    start: () => (page === "news" && main ? Math.max(0, main.getBoundingClientRect().left) : 0),
  };
}
