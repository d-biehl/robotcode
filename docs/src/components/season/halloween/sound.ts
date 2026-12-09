// The sounds of the Halloween decorations, made in the browser with the Web Audio API through the shared audio core
// (../audio.ts), so there are no audio files: thunder after a lightning bolt, a far rumble after a soft lightning, the
// patter and squeak of a clicked spider, the pop of the egg sac, the ghost's boo, the patter of walking spiders, and an
// own waltz for the music box.
import { duck, hallSend, live, noise, setTunes, startAudio, type Tune } from "../audio";
import { clamp, rand } from "../shared";

// thunder `delay` seconds from now: a near one cracks dully, then rolls and dies away over seven to nine seconds; a far
// one only rumbles softly; both deep, with the lows lifted
export function thunder(near: boolean, delay: number): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const t = a.currentTime + delay, len = near ? rand(7, 9.5) : rand(3.5, 5), peak = near ? 1.3 : 0.4;
  const src = a.createBufferSource();
  src.buffer = noise(a, "brown");
  src.loop = true;
  const lp = a.createBiquadFilter();
  lp.type = "lowpass";
  lp.frequency.setValueAtTime(near ? 650 : 450, t);
  lp.frequency.exponentialRampToValueAtTime(near ? 80 : 90, t + len * 0.6);
  const lows = a.createBiquadFilter();
  lows.type = "lowshelf";
  lows.frequency.value = 110;
  lows.gain.value = 6;
  const g = a.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(peak, t + (near ? 0.05 : 0.6));
  // the roll: a few swells over the first half, then a long tail
  let at = t + (near ? 0.3 : 0.9);
  for (; at < t + len * 0.5; at += rand(0.3, 0.7)) {
    g.gain.linearRampToValueAtTime(peak * Math.pow(1 - (at - t) / len, 1.2) * rand(0.4, 1), at);
  }
  g.gain.setTargetAtTime(0.0001, at, len * 0.12);
  duck(t, len, near ? 0.35 : 0.7);
  src.connect(lp).connect(lows).connect(g).connect(dest);
  src.start(t, rand(0, 1.5));
  src.stop(t + len + 0.05);
  if (near) {
    const crack = a.createBufferSource();
    crack.buffer = noise(a, "white");
    const hp = a.createBiquadFilter();
    hp.type = "highpass";
    hp.frequency.value = 250;
    const dull = a.createBiquadFilter();
    dull.type = "lowpass";
    dull.frequency.value = 1800;
    const cg = a.createGain();
    cg.gain.setValueAtTime(0.25, t);
    cg.gain.exponentialRampToValueAtTime(0.0001, t + 0.45);
    crack.connect(hp).connect(dull).connect(cg).connect(dest);
    crack.start(t, rand(0, 1));
    crack.stop(t + 0.5);
  }
}

// a clicked spider: its legs patter off in `steps` quick taps, and it squeaks
export function scurry(steps = 8): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const t0 = a.currentTime;
  const src = a.createBufferSource();
  src.buffer = noise(a, "white");
  const bp = a.createBiquadFilter();
  bp.type = "bandpass";
  bp.frequency.value = 3800;
  bp.Q.value = 1.2;
  const g = a.createGain();
  g.gain.value = 0;
  src.connect(bp).connect(g).connect(dest);
  let t = t0;
  for (let i = 0; i < steps; i++) {
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(rand(0.5, 0.9) * (1 - i / (steps + 2)), t + 0.003);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.018);
    t += rand(0.022, 0.04);
  }
  src.start(t0, rand(0, 1));
  src.stop(t + 0.05);
  const squeak = a.createOscillator();
  squeak.type = "triangle";
  squeak.frequency.setValueAtTime(2300, t0);
  squeak.frequency.exponentialRampToValueAtTime(3600, t0 + 0.07);
  squeak.frequency.exponentialRampToValueAtTime(2800, t0 + 0.12);
  const sg = a.createGain();
  sg.gain.setValueAtTime(0.0001, t0);
  sg.gain.exponentialRampToValueAtTime(0.14, t0 + 0.015);
  sg.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.14);
  squeak.connect(sg).connect(dest);
  squeak.start(t0);
  squeak.stop(t0 + 0.15);
}

// the feet of a walking spider set down: a faint tick, now and then a second one, from where it is (`at` from 0 at the
// left edge of the window to 1 at the right); a small spider ticks higher and softer
export function patter(at: number, small: boolean): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const pan = a.createStereoPanner();
  pan.pan.value = clamp(at * 2 - 1, -1, 1) * 0.8;
  pan.connect(dest);
  for (let i = 0; i < (Math.random() < 0.4 ? 2 : 1); i++) {
    const t = a.currentTime + (i ? rand(0.008, 0.018) : 0);
    const src = a.createBufferSource();
    src.buffer = noise(a, "white");
    const bp = a.createBiquadFilter();
    bp.type = "bandpass";
    bp.frequency.value = (small ? 6500 : 4200) * rand(0.8, 1.25);
    bp.Q.value = 2;
    const g = a.createGain();
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime((small ? 0.2 : 0.35) * rand(0.6, 1) * (i ? 0.7 : 1), t + 0.002);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.012);
    src.connect(bp).connect(g).connect(pan);
    src.start(t, rand(0, 1.9));
    src.stop(t + 0.015);
  }
}

// the ghost says "boooo": a hollow voice on the vowel u that rises a little and sinks, with breath, a soft b and a
// hall; louder when it is clicked than when it only peeks out
export function boo(loud: boolean): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const t = a.currentTime + 0.05, len = loud ? 1.6 : 1.3, level = loud ? 1 : 0.55;
  const voice = a.createGain();
  voice.gain.setValueAtTime(0.0001, t);
  voice.gain.exponentialRampToValueAtTime(level, t + 0.18);
  voice.gain.setValueAtTime(level, t + len * 0.55);
  voice.gain.exponentialRampToValueAtTime(0.0001, t + len);
  voice.connect(dest);
  voice.connect(hallSend(a, dest));
  // the formants of an u, side by side
  const f1 = a.createBiquadFilter();
  f1.type = "bandpass";
  f1.frequency.value = 330;
  f1.Q.value = 6;
  const f2 = a.createBiquadFilter();
  f2.type = "bandpass";
  f2.frequency.value = 780;
  f2.Q.value = 9;
  const f2g = a.createGain();
  f2g.gain.value = 0.5;
  f1.connect(voice);
  f2.connect(f2g).connect(voice);
  // the voice: two slightly detuned saws with a vibrato, rising a little and then sinking
  const vibrato = a.createOscillator();
  vibrato.frequency.value = 5.5;
  const depth = a.createGain();
  depth.gain.value = 18;
  vibrato.connect(depth);
  vibrato.start(t);
  vibrato.stop(t + len + 0.05);
  for (const detune of [-6, 6]) {
    const o = a.createOscillator();
    o.type = "sawtooth";
    o.frequency.setValueAtTime(190, t);
    o.frequency.linearRampToValueAtTime(215, t + 0.3);
    o.frequency.exponentialRampToValueAtTime(125, t + len);
    o.detune.value = detune;
    depth.connect(o.detune);
    o.connect(f1);
    o.connect(f2);
    o.start(t);
    o.stop(t + len + 0.05);
  }
  // breath
  const breath = a.createBufferSource();
  breath.buffer = noise(a, "white");
  const air = a.createBiquadFilter();
  air.type = "bandpass";
  air.frequency.value = 600;
  const ag = a.createGain();
  ag.gain.value = 0.06;
  breath.connect(air).connect(ag).connect(voice);
  breath.start(t, rand(0, 0.5));
  breath.stop(t + len + 0.05);
  // the b: a soft, low thump
  const b = a.createOscillator();
  b.frequency.setValueAtTime(110, t);
  b.frequency.exponentialRampToValueAtTime(60, t + 0.06);
  const bg = a.createGain();
  bg.gain.setValueAtTime(0.0001, t);
  bg.gain.exponentialRampToValueAtTime(level * 0.3, t + 0.01);
  bg.gain.exponentialRampToValueAtTime(0.0001, t + 0.09);
  b.connect(bg).connect(dest);
  b.start(t);
  b.stop(t + 0.1);
}

// the egg sac bursts with a soft pop, and the hatchlings patter off
export function pop(): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const t = a.currentTime;
  const o = a.createOscillator();
  o.type = "sine";
  o.frequency.setValueAtTime(240, t);
  o.frequency.exponentialRampToValueAtTime(70, t + 0.1);
  const g = a.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(0.5, t + 0.008);
  g.gain.exponentialRampToValueAtTime(0.0001, t + 0.14);
  o.connect(g).connect(dest);
  o.start(t);
  o.stop(t + 0.15);
  scurry(16);
}

// the chords of the accompaniment as MIDI notes: the bass on the first beat, the other two on the second and third
const DM = [62, 65, 69], A = [57, 61, 64], A7 = [57, 61, 67], GM = [55, 62, 70], BB = [58, 62, 65];
// the tune, bar by bar: [MIDI note or 0 for a rest, beats]
const BARS: { notes: [number, number][]; chord: number[] }[] = [
  { notes: [[81, 1], [86, 1], [89, 1]], chord: DM },
  { notes: [[88, 2], [86, 1]], chord: DM },
  { notes: [[85, 1], [88, 1], [81, 1]], chord: A },
  { notes: [[86, 3]], chord: DM },
  { notes: [[89, 1], [88, 1], [86, 1]], chord: DM },
  { notes: [[82, 2], [81, 1]], chord: GM },
  { notes: [[79, 1], [82, 1], [76, 1]], chord: A7 },
  { notes: [[81, 3]], chord: A },
  { notes: [[93, 1], [92, 1], [91, 1]], chord: DM },
  { notes: [[90, 1], [89, 1], [88, 1]], chord: DM },
  { notes: [[87, 1], [86, 1], [85, 1]], chord: A7 },
  { notes: [[86, 2], [0, 1]], chord: DM },
  { notes: [[82, 1], [86, 1], [91, 1]], chord: GM },
  { notes: [[89, 1.5], [88, 0.5], [86, 1]], chord: BB },
  { notes: [[85, 1], [81, 1], [88, 1]], chord: A7 },
  { notes: [[86, 3]], chord: DM },
];
// the music box plays an own little waltz in D minor, round after round
const WALTZ: Tune = { bars: BARS, meter: 3, beat: 0.6 };
setTunes(() => WALTZ);

// at the end, once everything above is set up: the sound starts at once if the browser already allows it
startAudio();
