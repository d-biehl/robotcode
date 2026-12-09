// What the decorations of every season share: small SVG helpers, the Robot Framework face, the pointer, reduced motion,
// and the loop that runs the parts of a season's decorations.

export const SVG_NS = "http://www.w3.org/2000/svg";

// The Robot Framework face, 24 × 24 (icons/light/robot.svg of the RobotCode repository).
export const RF_FACE =
  "M6.53 10.621a2.645 2.645 0 012.64-2.643 2.645 2.645 0 012.644 2.643.96.959 0 01-.96.96.96.959 0 01-.958-.96.724.724 0 00-.725-.722.724.724 0 00-.724.722.959.959 0 11-1.917 0m10.942 4.441a.959.959 0 01-.959.96H7.618a.959.959 0 01-.959-.96.96.959 0 01.959-.96h8.895a.96.959 0 01.96.96m-4.158-3.903a.96.96 0 01.26-1.331l2.223-1.502a.956.956 0 011.332.255.96.96 0 01-.26 1.332l-2.223 1.502a.943.943 0 01-.535.167.965.964 0 01-.797-.423m6.09 5.905a.685.685 0 01-.2.484l-1.653 1.653a.685.685 0 01-.485.2H6.934a.685.685 0 01-.484-.2l-1.652-1.653a.685.685 0 01-.201-.484V6.937c0-.182.072-.355.2-.484L6.45 4.8a.685.685 0 01.484-.2h10.134c.181 0 .355.072.484.2l1.652 1.653a.684.684 0 01.201.484zM20.81 5.348L18.653 3.19a1.744 1.743 0 00-1.232-.51H6.579a1.743 1.743 0 00-1.233.51L3.189 5.348a1.744 1.744 0 00-.51 1.233v10.84c0 .462.184.906.51 1.232l2.159 2.158a1.743 1.743 0 001.233.51h10.84c.462 0 .906-.183 1.232-.51l2.158-2.158a1.744 1.743 0 00.511-1.233V6.581a1.744 1.743 0 00-.51-1.233";

// A part of the decorations: `update` is called once per frame while motion is allowed, and once with `dt = 0` when
// it is not, so that the part can show its still state.
export interface Part {
  update(dt: number, now: number): void;
  // takes away what only exists while things move (flying bats, blown leaves, a peeking ghost)
  calm?(): void;
}

export const motionQuery = matchMedia("(prefers-reduced-motion: reduce)");
export const reduced = (): boolean => motionQuery.matches;

// where the pointer is, in window coordinates, or null when it has left the page
export const pointer: { at: { x: number; y: number } | null } = { at: null };
addEventListener("pointermove", (e) => (pointer.at = { x: e.clientX, y: e.clientY }), { passive: true });
document.addEventListener("pointerleave", () => (pointer.at = null));

export const rand = (a: number, b: number) => a + Math.random() * (b - a);
export const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));

// Sets an attribute, or the opacity, only when its value changes, so that parts at rest cause no work: a change to the
// SVG of a decoration makes the browser paint that part again.
const written = new WeakMap<Element, Record<string, string>>();
export function put(target: Element, name: string, value: string): void {
  let values = written.get(target);
  if (!values) written.set(target, (values = {}));
  if (values[name] === value) return;
  values[name] = value;
  if (name === "opacity") (target as SVGElement).style.opacity = value;
  else target.setAttribute(name, value);
}

export function el<K extends keyof SVGElementTagNameMap>(
  tag: K,
  attrs: Record<string, string | number> = {},
  parent?: Element,
): SVGElementTagNameMap[K] {
  const n = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  if (parent) parent.appendChild(n);
  return n;
}

// whether the decorations of the active season are on (`data-decorations="off"` when its switch is off)
export const decorationsOn = (): boolean =>
  document.documentElement.dataset.season !== undefined && document.documentElement.dataset.decorations !== "off";

// The decorations move at about 30 pictures a second: smooth enough for them, and every picture makes the browser
// paint what moved, so that 60 or the 120 of a fast display would only cost more.
const STEP = 1 / 30;

// Runs the parts in one animation loop while the decorations are on, the tab is shown and motion is allowed; with
// reduced motion every part shows its still state instead. Returns the function that applies a change of these.
export function runParts(parts: Part[]): () => void {
  let raf = 0;
  let last = 0;
  function frame(now: number) {
    raf = requestAnimationFrame(frame);
    const elapsed = (now - last) / 1000;
    if (elapsed < STEP - 0.004) return;
    last = now;
    const dt = Math.min(0.05, elapsed);
    for (const p of parts) p.update(dt, now);
  }
  function sync() {
    cancelAnimationFrame(raf);
    raf = 0;
    if (!decorationsOn()) return;
    if (reduced()) {
      for (const p of parts) {
        p.calm?.();
        p.update(0, performance.now());
      }
      return;
    }
    if (document.hidden) return;
    last = performance.now();
    raf = requestAnimationFrame(frame);
  }
  document.addEventListener("visibilitychange", sync);
  document.addEventListener("rc-decorations", sync);
  motionQuery.addEventListener("change", sync);
  sync();
  return sync;
}
