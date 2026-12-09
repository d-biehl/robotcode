// Falling snow in two canvases: small, slow flakes behind the page content, at one pixel per CSS pixel, and larger flakes,
// with a big crystal now and then, in front of it, fixed over the window. The canvas behind lies in the night sky
// (sky.ts), because the hero and Starlight's main pane isolate their content: only there is it above the sky and below
// the text, so the far flakes and the fireworks (`behind`) show in the sky of the hero or at the top of a news page. All
// flakes move in window coordinates. They sway, drift with the wind and now and then settle on something (settle.ts).
// The front canvas also draws the powder and the sparkles of particles.ts.
import { rand, type Part } from "../shared";
import { driftTop, land } from "./settle";
import { puffs, sparks } from "./particles";
import { skyBox } from "./sky";
import { isLight, world } from "./world";

interface Flake {
  layer: 0 | 1;
  bx: number;
  x: number;
  y: number;
  py: number;
  r: number;
  crystal: boolean;
  vy: number;
  sway: number;
  freq: number;
  ph: number;
  rot: number;
  vr: number;
  drift: number;
}

// what else draws in the canvas behind the page, after the far flakes (the fireworks)
export const behind: ((g: CanvasRenderingContext2D) => void)[] = [];

let dot: HTMLCanvasElement, crystal: HTMLCanvasElement, spark: HTMLCanvasElement;

// the sprites, per theme: on a white page a white flake shows by its soft shadow, a little below it
function sprites() {
  const light = isLight();
  const rim = "rgba(80,110,140,0.55)";
  dot = document.createElement("canvas");
  dot.width = dot.height = 32;
  let g = dot.getContext("2d")!;
  const grd = g.createRadialGradient(16, 16, 0, 16, 16, 16);
  if (light) {
    const sh = g.createRadialGradient(17.5, 18.5, 0, 17.5, 18.5, 11);
    sh.addColorStop(0, rim);
    sh.addColorStop(1, "rgba(80,110,140,0)");
    g.fillStyle = sh;
    g.fillRect(0, 0, 32, 32);
    grd.addColorStop(0, "rgba(255,255,255,1)");
    grd.addColorStop(0.36, "rgba(255,255,255,1)");
    grd.addColorStop(0.5, "rgba(255,255,255,0)");
  } else {
    grd.addColorStop(0, "rgba(255,255,255,1)");
    grd.addColorStop(0.34, "rgba(255,255,255,0.95)");
    grd.addColorStop(1, "rgba(255,255,255,0)");
  }
  g.fillStyle = grd;
  g.fillRect(0, 0, 32, 32);

  crystal = document.createElement("canvas");
  crystal.width = crystal.height = 48;
  g = crystal.getContext("2d")!;
  g.translate(24, 24);
  g.lineCap = "round";
  const arms = () => {
    g.beginPath();
    for (let k = 0; k < 6; k++) {
      const a = (k * Math.PI) / 3, ca = Math.cos(a), sa = Math.sin(a);
      g.moveTo(0, 0);
      g.lineTo(ca * 19, sa * 19);
      for (const [d, l] of [[9, 6], [14, 4]]) {
        for (const s of [-1, 1]) {
          const b = a + s * (Math.PI / 3);
          g.moveTo(ca * d, sa * d);
          g.lineTo(ca * d + Math.cos(b) * l, sa * d + Math.sin(b) * l);
        }
      }
    }
  };
  if (light) {
    arms();
    g.strokeStyle = rim;
    g.lineWidth = 3.8;
    g.stroke();
  }
  arms();
  g.strokeStyle = "rgba(255,255,255,0.95)";
  g.lineWidth = 1.8;
  g.stroke();

  // a golden sparkle: a soft glow with a four-pointed star
  spark = document.createElement("canvas");
  spark.width = spark.height = 32;
  g = spark.getContext("2d")!;
  const glow = g.createRadialGradient(16, 16, 0, 16, 16, 16);
  glow.addColorStop(0, "rgba(255,226,140,0.9)");
  glow.addColorStop(0.3, "rgba(255,200,80,0.35)");
  glow.addColorStop(1, "rgba(255,200,80,0)");
  g.fillStyle = glow;
  g.fillRect(0, 0, 32, 32);
  g.fillStyle = light ? "#e2a012" : "#fff3c4";
  g.beginPath();
  g.moveTo(16, 2);
  g.quadraticCurveTo(17.2, 14.8, 30, 16);
  g.quadraticCurveTo(17.2, 17.2, 16, 30);
  g.quadraticCurveTo(14.8, 17.2, 2, 16);
  g.quadraticCurveTo(14.8, 14.8, 16, 2);
  g.fill();
}

export function snow(): Part {
  const back = document.createElement("canvas"), front = document.createElement("canvas");
  back.className = "rc-wt-snow-back";
  front.className = "rc-winter rc-wt-snow rc-wt-snow-front";
  for (const c of [back, front]) c.setAttribute("aria-hidden", "true");
  skyBox?.appendChild(back);
  document.body.append(front);
  const bctx = back.getContext("2d")!, fctx = front.getContext("2d")!;
  let W = 0, H = 0, BW = 0, BH = 0;
  let flakes: Flake[] = [];
  sprites();
  new MutationObserver(sprites).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

  function makeFlake(layer: 0 | 1, y?: number): Flake {
    const near = layer === 1;
    const isCrystal = near && Math.random() < 0.06;
    const r = isCrystal ? rand(4.5, 7.5) : near ? rand(1.7, 3.3) : rand(0.7, 1.6);
    const x = rand(-10, W + 10);
    return {
      layer, bx: x, x, y: y ?? rand(-0.1 * H, H), py: 0, r, crystal: isCrystal,
      vy: isCrystal ? rand(26, 40) : near ? rand(32, 54) + r * 4 : rand(14, 28),
      sway: rand(6, 20) * (near ? 1 : 0.6), freq: rand(0.35, 1), ph: rand(0, 6.3),
      rot: rand(0, 6.3), vr: rand(-0.7, 0.7), drift: rand(0.75, 1.2),
    };
  }
  // one flake for so many square pixels of the window: 9000 far, 15000 near
  function size() {
    W = document.documentElement.clientWidth;
    H = innerHeight;
    const dpr = Math.min(devicePixelRatio || 1, 1.5);
    BW = back.width = skyBox?.clientWidth ?? 0;
    BH = back.height = skyBox?.clientHeight ?? 0;
    front.width = Math.round(W * dpr);
    front.height = Math.round(H * dpr);
    fctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const far = Math.min(420, Math.round((W * H) / 9000)), near = Math.min(260, Math.round((W * H) / 15000));
    flakes = [];
    for (let i = 0; i < far; i++) flakes.push(makeFlake(0));
    for (let i = 0; i < near; i++) flakes.push(makeFlake(1));
  }
  size();
  if (skyBox) new ResizeObserver(() => {
    BW = back.width = skyBox!.clientWidth;
    BH = back.height = skyBox!.clientHeight;
  }).observe(skyBox);
  let resizing = 0;
  addEventListener("resize", () => {
    clearTimeout(resizing);
    resizing = window.setTimeout(size, 250);
  });
  const respawn = (f: Flake) => Object.assign(f, makeFlake(f.layer, rand(-30, -6)));

  function move(dt: number, now: number) {
    const t = now / 1000;
    for (const f of flakes) {
      f.py = f.y;
      f.bx += world.wind.v * (f.layer ? 1 : 0.55) * f.drift * dt;
      f.y += f.vy * dt;
      f.x = f.bx + Math.sin(t * f.freq + f.ph) * f.sway;
      if (f.crystal) f.rot += f.vr * dt;
      if (f.layer === 1 && land(f.x, f.py + f.r * 0.6, f.y + f.r * 0.6, f.crystal ? f.r * 0.5 : f.r)) {
        respawn(f);
        continue;
      }
      // a flake in front ends in the drift, which may be deep
      if (f.y - f.r * 2 > H || (f.layer === 1 && f.y - f.r > driftTop(f.x))) respawn(f);
      else if (f.x < -30) f.bx += W + 60;
      else if (f.x > W + 30) f.bx -= W + 60;
    }
    for (let i = puffs.length - 1; i >= 0; i--) {
      const p = puffs[i];
      p.vx += (world.wind.v * 1.1 - p.vx) * Math.min(1, dt * 1.5);
      p.vy += 40 * dt;
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.life -= dt;
      if (p.life <= 0 || p.y > driftTop(p.x) + 6) puffs.splice(i, 1);
    }
    for (let i = sparks.length - 1; i >= 0; i--) {
      const s = sparks[i];
      s.vx *= 0.96;
      s.vy += 50 * dt;
      s.x += s.vx * dt;
      s.y += s.vy * dt;
      s.life -= dt;
      if (s.life <= 0 || s.y > driftTop(s.x) + 6) sparks.splice(i, 1);
    }
  }

  function draw() {
    // the canvas behind is drawn in window coordinates, moved to where the sky is
    const at = skyBox?.getBoundingClientRect();
    bctx.setTransform(1, 0, 0, 1, 0, 0);
    bctx.clearRect(0, 0, BW, BH);
    if (at) bctx.setTransform(1, 0, 0, 1, -at.left, -at.top);
    fctx.clearRect(0, 0, W, H);
    bctx.globalAlpha = 0.6;
    fctx.globalAlpha = 0.92;
    for (const f of flakes) {
      if (f.layer === 0) bctx.drawImage(dot, f.x - f.r * 2, f.y - f.r * 2, f.r * 4, f.r * 4);
      else if (f.crystal) {
        fctx.save();
        fctx.translate(f.x, f.y);
        fctx.rotate(f.rot);
        fctx.drawImage(crystal, -f.r * 1.6, -f.r * 1.6, f.r * 3.2, f.r * 3.2);
        fctx.restore();
      } else fctx.drawImage(dot, f.x - f.r * 2, f.y - f.r * 2, f.r * 4, f.r * 4);
    }
    bctx.globalAlpha = 1;
    for (const paint of behind) paint(bctx);
    for (const p of puffs) {
      fctx.globalAlpha = 0.85 * Math.min(1, p.life / 0.8);
      fctx.drawImage(dot, p.x - p.r * 2, p.y - p.r * 2, p.r * 4, p.r * 4);
    }
    for (const s of sparks) {
      const k = s.life / s.max;
      fctx.globalAlpha = Math.min(1, k * 1.6);
      const r = s.r * (0.6 + 0.4 * k);
      fctx.drawImage(spark, s.x - r * 2, s.y - r * 2, r * 4, r * 4);
    }
    fctx.globalAlpha = 1;
  }

  return {
    update(dt, now) {
      if (dt === 0) return;
      move(dt, now);
      draw();
    },
    // with reduced motion no snow is in the air
    calm() {
      bctx.setTransform(1, 0, 0, 1, 0, 0);
      bctx.clearRect(0, 0, BW, BH);
      fctx.clearRect(0, 0, W, H);
      puffs.length = 0;
      sparks.length = 0;
    },
  };
}
