// What the parts of the Halloween decorations share: the page kind, the pointer, the wind, whether a treat was left,
// and the treat bubble that clicked creatures leave. The helpers that every season uses come from ../shared.
import { clamp, el, motionQuery, pointer, reduced } from "../shared";
import { nextTip, renderTip } from "../tips";

export { clamp, el, put, rand, RF_FACE, SVG_NS, type Part } from "../shared";

export type Page = "home" | "news";

export const world = {
  page: "home" as Page,
  get pointer() {
    return pointer.at;
  },
  // the wind of a gust: `s` its strength from 0 to 1, `v` the signed push (positive blows to the right)
  wind: { s: 0, v: 0 },
  // whether the visitor has got a treat on this page; then the spiders stop asking for a poke (invite.ts)
  treated: false,
  reduced,
  motionQuery,
};

// a fixed layer over the whole window that only its clickable creatures react to
export function windowLayer(className: string): SVGSVGElement {
  const svg = el("svg", { class: `rc-halloween ${className}`, "aria-hidden": "true" });
  document.body.appendChild(svg);
  return svg;
}

// A tip as a treat near the click, above it, or above the whole `anchor` box so that it does not cover what was
// clicked; it fades after a few seconds.
export function treat(x: number, y: number, title = "Treat!", anchor?: DOMRect): void {
  world.treated = true;
  const bubble = document.createElement("div");
  bubble.className = "rc-halloween rc-hw-treat";
  bubble.setAttribute("role", "status");
  const heading = document.createElement("strong");
  heading.textContent = title;
  bubble.append(heading, " ", ...renderTip(nextTip()));
  document.body.appendChild(bubble);
  const w = bubble.offsetWidth, h = bubble.offsetHeight;
  let top = anchor ? anchor.top - h - 12 : y - h - 22;
  if (top < 70) top = anchor ? anchor.bottom + 12 : y + 26;
  const left = anchor ? anchor.left : x - w / 2;
  bubble.style.left = `${clamp(left, 16, innerWidth - w - 16)}px`;
  bubble.style.top = `${clamp(top, 16, innerHeight - h - 16)}px`;
  setTimeout(() => bubble.classList.add("rc-hw-out"), 3400);
  setTimeout(() => bubble.remove(), 3900);
}
