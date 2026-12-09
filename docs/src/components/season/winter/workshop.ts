// The elf's workshop on top of the first demo window of the home page, or the first figure of a news post: the elf
// wraps a present (at New Year it polishes a lucky charm) on the snow, carries it to an edge, throws it over and hides
// it behind the block, where only a part of it peeks out, as the ghost of the Halloween season hides: next to the block
// in its parent, below it. With three hidden it naps until one is found. The page opens with one already hidden.
import { el, put, rand, type Part } from "../shared";
import { makeElf, pose, type Arms, type Elf } from "./elves";
import { makeItem, open, stage, type Item } from "./items";
import { sparkle } from "./particles";
import { snowTop } from "./settle";
import { giggle, rustle } from "./sound";
import { centerOf, ease, f1, say, tween, type Page } from "./world";

const WRAP_S = 5.2;
type Spot = "right" | "left" | "bottom";
const SPOTS: Spot[] = ["right", "left", "bottom"];
type State = "wrap" | "carry" | "peek" | "return" | "nap";

export function workshop(page: Page): Part | null {
  const host =
    page === "home"
      ? document.querySelector<HTMLElement>("figure[data-season-peek]")
      : document.querySelector<HTMLElement>(".sl-markdown-content figure");
  const parent = host?.parentElement;
  if (!host || !parent) return null;
  if (getComputedStyle(parent).position === "static") parent.style.position = "relative";
  host.classList.add("rc-wt-peek-host");
  // the layer behind the block, where the presents hide, and the layer in front of it, where the elf works; both reach
  // 80 pixels beyond the block, and their groups use the block's coordinates
  const svg = (cls: string) => el("svg", { class: `rc-winter rc-wt-workshop ${cls}`, "aria-hidden": "true" });
  const backSvg = svg("rc-wt-workshop-back"), frontSvg = svg("rc-wt-workshop-front");
  host.before(backSvg);
  host.after(frontSvg);
  const back = el("g", { transform: "translate(80 80)" }, backSvg);
  const front = el("g", { transform: "translate(80 80)" }, frontSvg);
  function place() {
    for (const s of [backSvg, frontSvg]) {
      s.style.left = `${host!.offsetLeft - 80}px`;
      s.style.top = `${host!.offsetTop - 80}px`;
      s.style.width = `${host!.offsetWidth + 160}px`;
      s.style.height = `${host!.offsetHeight + 160}px`;
    }
  }
  place();
  new ResizeObserver(place).observe(host);

  const scale = innerWidth < 600 ? 0.85 : 1;
  const elf: Elf = makeElf(front);
  let state: State = "wrap", t = 0, x = Math.round(host.offsetWidth * 0.3), dir: 1 | -1 = 1, hop = 0, phase = 0, nextZ = 0;
  let home = x, edge = 0, spot: Spot = "right", rustled = false, popped = false;
  let item: Item | null = null;
  const hidden: { item: Item; spot: Spot; open: boolean }[] = [];
  const top = (at: number) => snowTop(host, at);

  elf.g.addEventListener("click", () => {
    const [cx, , ty] = centerOf(elf.g);
    giggle(cx);
    if (state === "nap") {
      say(cx, ty, "Zzz…", 1600);
      return;
    }
    say(cx, ty, "Psst! Don't tell anyone.", 2000);
    tween(450, (k) => (hop = Math.sin(k * Math.PI) * 9), () => (hop = 0));
  });

  function spotOf(s: Spot, it: Item) {
    const w = host!.offsetWidth, h = host!.offsetHeight;
    if (s === "right") return { at: [w, h - 12], out: [w + it.w * 0.9, h - 12] };
    if (s === "left") return { at: [0, h - 12], out: [-it.w * 0.9, h - 12] };
    return { at: [w * 0.62, h + it.h * 0.5], out: [w * 0.62, h + it.h + 10] };
  }

  function newItem() {
    item?.g.remove();
    item = makeItem(front, 20, 15);
    rustled = popped = false;
    stage(item, 0);
  }

  function hide(it: Item, s: Spot) {
    const { at } = spotOf(s, it);
    if (it.g.parentNode !== back) back.appendChild(it.g);
    put(it.g, "transform", `translate(${f1(at[0])} ${f1(at[1])})`);
    const entry = { item: it, spot: s, open: false };
    hidden.push(entry);
    it.g.classList.add("rc-wt-clickable");
    it.g.addEventListener("click", () => {
      if (entry.open) return;
      entry.open = true;
      const { at: a, out } = spotOf(s, it);
      tween(
        300,
        (k) => put(it.g, "transform", `translate(${f1(a[0] + (out[0] - a[0]) * ease(k))} ${f1(a[1] + (out[1] - a[1]) * ease(k))})`),
        () =>
          open(it, () => {
            it.g.remove();
            hidden.splice(hidden.indexOf(entry), 1);
            if (state === "nap") {
              [state, t] = ["wrap", 0];
              newItem();
            }
          }),
      );
    });
  }

  function moveTo(it: Item, from: number[], to: number[], ms: number, arc: number, next: () => void) {
    tween(
      ms,
      (k) => {
        const e = ease(k);
        const px = from[0] + (to[0] - from[0]) * e, py = from[1] + (to[1] - from[1]) * e - Math.sin(k * Math.PI) * arc;
        put(it.g, "transform", `translate(${f1(px)} ${f1(py)})${arc ? ` rotate(${Math.round(k * 360)})` : ""}`);
      },
      next,
    );
  }

  // the item flies over the edge, falls down beside the block and slips behind it
  function toss() {
    const it = item!;
    item = null;
    const s = spotOf(spot, it);
    const ox = spot === "left" ? -it.w * 0.9 : host!.offsetWidth + it.w * 0.9;
    const hand = [x + 11 * dir * scale, top(x) - 8 * scale];
    back.appendChild(it.g);
    [state, t] = ["peek", 0];
    const down = spot === "bottom" ? [ox, s.out[1]] : [ox, s.at[1]];
    const legs = spot === "bottom" ? [s.out, s.at] : [s.at];
    moveTo(it, hand, [ox, -14], 520, 26, () =>
      moveTo(it, [ox, -14], down, 800, 0, () => {
        let from = down;
        const next = () => {
          const to = legs.shift();
          if (!to) {
            hide(it, spot);
            [state, t] = ["return", 0];
            return;
          }
          moveTo(it, from, to, 420, 0, () => {
            from = to;
            next();
          });
        };
        next();
      }),
    );
  }

  function render(arms: Arms, walking: boolean, sit: boolean, lean: number) {
    const y = top(x) + 1.2;
    put(elf.g, "transform", `translate(${f1(x)} ${f1(y)}) rotate(${f1(lean * dir)}) scale(${dir * scale} ${scale})`);
    pose(elf, { phase, walking, arms, hop, t, sit, sway: Math.sin(phase * 0.5) * 0.4 });
    if (!item) return;
    if (state === "carry") put(item.g, "transform", `translate(${f1(x + 11 * dir * scale)} ${f1(y - 8 * scale)}) scale(${(0.85 * scale).toFixed(2)})`);
    else {
      const px = home + 17 * scale;
      put(item.g, "transform", `translate(${f1(px)} ${f1(top(px) + 1)}) scale(${scale})`);
    }
  }

  // one present is hidden already, so that there is something to find at once
  hide(makeItem(back, 20, 15), "right");
  newItem();

  return {
    update(dt) {
      if (dt === 0) {
        // the still picture: the elf stands by its finished present or charm, or sits if it naps
        if (state !== "wrap" && state !== "nap") {
          [state, x] = ["wrap", home];
          newItem();
        }
        if (state === "wrap" && item) stage(item, 1);
        render("rest", false, state === "nap", 0);
        return;
      }
      t += dt;
      let arms: Arms = "rest", walking = false, sit = false, lean = 0;
      if (state === "wrap" && item) {
        dir = 1;
        arms = t < WRAP_S ? "work" : "rest";
        const k = Math.min(1, t / WRAP_S);
        stage(item, k);
        const [cx, cy, ty] = centerOf(item.g);
        if (item.type === "present" && k > 0.15 && !rustled) {
          rustled = true;
          rustle(cx);
        }
        // a lucky charm is polished until it shines
        if (item.type === "charm" && k > 0.3 && k < 1 && Math.random() < dt * 5) sparkle(cx + rand(-6, 6), cy + rand(-6, 6), 2, 25);
        if (k > 0.86 && !popped) {
          popped = true;
          sparkle(cx, ty, 8, 40);
        }
        if (t >= WRAP_S + 0.5) {
          const free = SPOTS.filter((s) => !hidden.some((h) => h.spot === s));
          spot = free[Math.floor(Math.random() * free.length)] ?? "right";
          edge = spot === "left" ? 10 : host.offsetWidth - 10;
          [state, t] = ["carry", 0];
        }
      } else if (state === "carry" || state === "return") {
        const target = state === "carry" ? edge : home;
        dir = target > x ? 1 : -1;
        walking = true;
        arms = state === "carry" ? "carry" : "rest";
        x += dir * 58 * dt;
        phase += dt * 12;
        if ((target - x) * dir <= 0) {
          x = target;
          if (state === "carry") toss();
          else if (hidden.length >= 3) [state, t] = ["nap", 0];
          else {
            [state, t] = ["wrap", 0];
            newItem();
          }
        }
      } else if (state === "peek") {
        arms = t < 0.4 ? "up" : "rest";
        lean = t > 0.4 ? 14 : 0;
      } else {
        sit = true;
        if (t > nextZ) {
          nextZ = t + 1.4;
          const zx = x + 4, zy = top(x) - 30;
          const z = el("text", { class: "rc-wt-zz", x: f1(zx), y: f1(zy) }, front);
          z.textContent = "z";
          tween(
            1800,
            (k) => {
              put(z, "x", f1(zx + k * 8 + Math.sin(k * 6) * 2));
              put(z, "y", f1(zy - k * 18));
              put(z, "opacity", (1 - k).toFixed(2));
              put(z, "font-size", f1(8 + k * 5));
            },
            () => z.remove(),
          );
        }
      }
      render(arms, walking, sit, lean);
    },
  };
}
