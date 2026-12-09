// The sounds of the winter decorations, made in the browser with the Web Audio API through the shared audio core
// (../audio.ts), so there are no audio files: sleigh bells while Santa flies, the ting of a glass ornament, the rustle of
// wrapping paper, the giggle of an elf, Santa's "ho ho ho", the chime of a found present or charm, and the whistle, the
// soft bang and the crackle of a rocket. The music box plays our own arrangements of public-domain tunes: "Jingle
// Bells", "Stille Nacht" and "We Wish You a Merry Christmas" in turn in the Christmas phase, "Auld Lang Syne" in the New
// Year phase.
import { duck, hallSend, live, noise, setTunes, startAudio, type Tune } from "../audio";
import { clamp, rand } from "../shared";
import { isNewYear } from "./world";

// a stereo position from a place in the window
function pan(a: AudioContext, x: number): StereoPannerNode {
  const p = a.createStereoPanner();
  p.pan.value = clamp((x / innerWidth) * 2 - 1, -1, 1) * 0.8;
  return p;
}

// a sine that rises at once and fades with `len`
function partial(a: AudioContext, dest: AudioNode, t: number, f: number, level: number, len: number) {
  const o = a.createOscillator();
  o.frequency.value = f;
  const g = a.createGain();
  g.gain.setValueAtTime(0, t);
  g.gain.linearRampToValueAtTime(level, t + 0.003);
  g.gain.exponentialRampToValueAtTime(0.0001, t + len);
  o.connect(g).connect(dest);
  o.start(t);
  o.stop(t + len + 0.05);
}

// a glass ornament, clicked: a bright, inharmonic ting that rings out in the hall
export function ting(): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const t = a.currentTime, out = a.createGain();
  out.gain.value = 0.16;
  out.connect(dest);
  out.connect(hallSend(a, dest));
  const f = rand(1950, 2250);
  for (const [ratio, level, len] of [[1, 1, 1.4], [1.68, 0.5, 0.9], [2.52, 0.3, 0.6], [3.36, 0.15, 0.35]]) partial(a, out, t, f * ratio, level, len);
}

// a shake of the sleigh bells at `x`: three to five little bells at once
export function bells(x: number): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const out = a.createGain();
  out.gain.value = 0.05;
  out.connect(pan(a, x)).connect(dest);
  const n = Math.round(rand(3, 5));
  for (let i = 0; i < n; i++) {
    const t = a.currentTime + rand(0, 0.22), f = rand(2500, 3600), len = rand(0.15, 0.32);
    partial(a, out, t, f, 1, len);
    partial(a, out, t, f * 2.76, 0.45, len * 0.6);
  }
}

// noise through a band-pass filter, a short burst at `t`
function hiss(a: AudioContext, dest: AudioNode, t: number, freq: number, q: number, level: number, len: number) {
  const src = a.createBufferSource();
  src.buffer = noise(a, "white");
  const bp = a.createBiquadFilter();
  bp.type = "bandpass";
  bp.frequency.value = freq;
  bp.Q.value = q;
  const g = a.createGain();
  g.gain.setValueAtTime(0, t);
  g.gain.linearRampToValueAtTime(level, t + 0.004);
  g.gain.exponentialRampToValueAtTime(0.0001, t + len);
  src.connect(bp).connect(g).connect(dest);
  src.start(t, rand(0, 1.5));
  src.stop(t + len + 0.02);
}

// the rustle of wrapping paper: a few crinkles over half a second
export function rustle(x: number): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const out = a.createGain();
  out.gain.value = 0.22;
  out.connect(pan(a, x)).connect(dest);
  for (let i = 0; i < 9; i++) hiss(a, out, a.currentTime + rand(0, 0.55), rand(2800, 6000), 1.2, rand(0.4, 1), rand(0.03, 0.07));
}

// a voice: a sawtooth at `pitch` (it may glide to `to`) through the two formants of a vowel
function voice(a: AudioContext, dest: AudioNode, t: number, pitch: number, to: number, len: number, f1: number, f2: number, level: number) {
  const o = a.createOscillator();
  o.type = "sawtooth";
  o.frequency.setValueAtTime(pitch, t);
  o.frequency.exponentialRampToValueAtTime(to, t + len);
  const g = a.createGain();
  g.gain.setValueAtTime(0, t);
  g.gain.linearRampToValueAtTime(level, t + 0.02);
  g.gain.setTargetAtTime(0, t + len * 0.7, len * 0.15);
  for (const [f, q, part] of [[f1, 6, 1], [f2, 9, 0.5]]) {
    const bp = a.createBiquadFilter();
    bp.type = "bandpass";
    bp.frequency.value = f;
    bp.Q.value = q;
    const pg = a.createGain();
    pg.gain.value = part;
    o.connect(bp).connect(pg).connect(g);
  }
  g.connect(dest);
  o.start(t);
  o.stop(t + len + 0.3);
}

// an elf giggles: "hi-hi-hi", high and quick
export function giggle(x: number): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const out = a.createGain();
  out.gain.value = 1.5;
  out.connect(pan(a, x)).connect(dest);
  for (let i = 0; i < 3; i++) {
    const t = a.currentTime + i * 0.12, p = rand(560, 640) + i * 30;
    hiss(a, out, t, 1800, 0.8, 0.12, 0.035);
    voice(a, out, t + 0.02, p, p * 1.12, 0.08, 330, 2300, 0.9);
  }
}

// Santa: "ho ho ho", deep and warm, falling a little, in the hall
export function hoho(x: number): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const out = a.createGain();
  out.gain.value = 0.7;
  const p = pan(a, x);
  out.connect(p).connect(dest);
  p.connect(hallSend(a, dest));
  for (let i = 0; i < 3; i++) {
    const t = a.currentTime + i * 0.32, f = 150 - i * 14;
    hiss(a, out, t, 900, 0.7, 0.25, 0.06);
    voice(a, out, t + 0.04, f, f * 0.9, 0.22, 480, 820, 1);
  }
}

// a found present or charm: a little rising arpeggio on music box tines
export function chime(): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const out = a.createGain();
  out.gain.value = 0.12;
  out.connect(dest);
  out.connect(hallSend(a, dest));
  [84, 88, 91, 96].forEach((midi, i) => {
    const t = a.currentTime + i * 0.08, f = 440 * Math.pow(2, (midi - 69) / 12);
    partial(a, out, t, f, 1, 1.2);
    partial(a, out, t, f * 4.02, 0.2, 0.2);
  });
}

// a rocket rises with a whistle at `x`
export function whistle(x: number): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const t = a.currentTime, len = rand(0.9, 1.2);
  const out = a.createGain();
  out.gain.setValueAtTime(0, t);
  out.gain.linearRampToValueAtTime(0.035, t + 0.1);
  out.gain.setTargetAtTime(0, t + len * 0.8, 0.08);
  out.connect(pan(a, x)).connect(dest);
  const o = a.createOscillator();
  o.frequency.setValueAtTime(rand(700, 900), t);
  o.frequency.exponentialRampToValueAtTime(rand(2200, 2700), t + len);
  o.connect(out);
  o.start(t);
  o.stop(t + len + 0.3);
  hiss(a, out, t, 4000, 0.6, 0.6, len);
}

// a rocket bursts at `x`: a soft, low bang, and the crackle of glitter after it
export function bang(x: number, glitter: boolean): void {
  const audio = live();
  if (!audio) return;
  const [a, dest] = audio;
  const t = a.currentTime;
  const out = a.createGain();
  out.gain.value = 0.45;
  const p = pan(a, x);
  out.connect(p).connect(dest);
  p.connect(hallSend(a, dest));
  const o = a.createOscillator();
  o.frequency.setValueAtTime(90, t);
  o.frequency.exponentialRampToValueAtTime(38, t + 0.3);
  const g = a.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(0.7, t + 0.01);
  g.gain.exponentialRampToValueAtTime(0.0001, t + 0.45);
  o.connect(g).connect(out);
  o.start(t);
  o.stop(t + 0.5);
  const src = a.createBufferSource();
  src.buffer = noise(a, "brown");
  const lp = a.createBiquadFilter();
  lp.type = "lowpass";
  lp.frequency.value = 1100;
  const ng = a.createGain();
  ng.gain.setValueAtTime(0.0001, t);
  ng.gain.exponentialRampToValueAtTime(0.6, t + 0.012);
  ng.gain.exponentialRampToValueAtTime(0.0001, t + 0.9);
  src.connect(lp).connect(ng).connect(out);
  src.start(t, rand(0, 1));
  src.stop(t + 1);
  duck(t, 1.2, 0.55);
  if (glitter) for (let i = 0; i < 26; i++) hiss(a, out, t + 0.25 + rand(0, 1.1), rand(3000, 7000), 2, 0.25, 0.012);
}

// The tunes of the music box, as MIDI notes and beats; the chords (bass first) as MIDI notes.
const C = [60, 64, 67], F = [53, 65, 69], G = [55, 62, 67], G7 = [55, 62, 65], D7 = [62, 66, 72], E7 = [64, 68, 74], AM = [57, 64, 69];
const JINGLE_BELLS: Tune = {
  meter: 4,
  beat: 0.42,
  bars: [
    { notes: [[88, 1], [88, 1], [88, 2]], chord: C },
    { notes: [[88, 1], [88, 1], [88, 2]], chord: C },
    { notes: [[88, 1], [91, 1], [84, 1.5], [86, 0.5]], chord: C },
    { notes: [[88, 4]], chord: C },
    { notes: [[89, 1], [89, 1], [89, 1.5], [89, 0.5]], chord: F },
    { notes: [[89, 1], [88, 1], [88, 1], [88, 0.5], [88, 0.5]], chord: C },
    { notes: [[88, 1], [86, 1], [86, 1], [88, 1]], chord: D7 },
    { notes: [[86, 2], [91, 2]], chord: G7 },
    { notes: [[88, 1], [88, 1], [88, 2]], chord: C },
    { notes: [[88, 1], [88, 1], [88, 2]], chord: C },
    { notes: [[88, 1], [91, 1], [84, 1.5], [86, 0.5]], chord: C },
    { notes: [[88, 4]], chord: C },
    { notes: [[89, 1], [89, 1], [89, 1.5], [89, 0.5]], chord: F },
    { notes: [[89, 1], [88, 1], [88, 1], [88, 0.5], [88, 0.5]], chord: C },
    { notes: [[91, 1], [91, 1], [89, 1], [86, 1]], chord: G7 },
    { notes: [[84, 4]], chord: C },
  ],
};
const STILLE_NACHT: Tune = {
  meter: 6,
  beat: 0.33,
  comp: [3],
  bars: [
    { notes: [[79, 1.5], [81, 0.5], [79, 1], [76, 3]], chord: C },
    { notes: [[79, 1.5], [81, 0.5], [79, 1], [76, 3]], chord: C },
    { notes: [[86, 2], [86, 1], [83, 3]], chord: G7 },
    { notes: [[84, 2], [84, 1], [79, 3]], chord: C },
    { notes: [[81, 2], [81, 1], [84, 1.5], [83, 0.5], [81, 1]], chord: F },
    { notes: [[79, 1.5], [81, 0.5], [79, 1], [76, 3]], chord: C },
    { notes: [[81, 2], [81, 1], [84, 1.5], [83, 0.5], [81, 1]], chord: F },
    { notes: [[79, 1.5], [81, 0.5], [79, 1], [76, 3]], chord: C },
    { notes: [[86, 2], [86, 1], [89, 1.5], [86, 0.5], [83, 1]], chord: G7 },
    { notes: [[84, 3], [88, 3]], chord: C },
    { notes: [[84, 1.5], [79, 0.5], [76, 1], [79, 1.5], [77, 0.5], [74, 1]], chord: G7 },
    { notes: [[72, 6]], chord: C },
  ],
};
const WE_WISH_YOU: Tune = {
  meter: 3,
  beat: 0.5,
  bars: [
    { notes: [[84, 1], [84, 0.5], [86, 0.5], [84, 0.5], [83, 0.5]], chord: C },
    { notes: [[81, 1], [81, 1], [81, 1]], chord: F },
    { notes: [[86, 1], [86, 0.5], [88, 0.5], [86, 0.5], [84, 0.5]], chord: D7 },
    { notes: [[83, 1], [79, 1], [79, 1]], chord: G },
    { notes: [[88, 1], [88, 0.5], [89, 0.5], [88, 0.5], [86, 0.5]], chord: E7 },
    { notes: [[84, 1], [81, 1], [79, 0.5], [79, 0.5]], chord: AM },
    { notes: [[81, 1], [86, 1], [83, 1]], chord: G7 },
    { notes: [[84, 2], [79, 1]], chord: C },
  ],
};
const AULD_LANG_SYNE: Tune = {
  meter: 4,
  beat: 0.6,
  comp: [2],
  bars: [
    { notes: [[84, 1.5], [84, 0.5], [84, 1], [88, 1]], chord: C },
    { notes: [[86, 1.5], [84, 0.5], [86, 1], [88, 1]], chord: G },
    { notes: [[84, 1.5], [84, 0.5], [88, 1], [91, 1]], chord: C },
    { notes: [[93, 3], [93, 1]], chord: F },
    { notes: [[91, 1.5], [88, 0.5], [88, 1], [84, 1]], chord: C },
    { notes: [[86, 1.5], [84, 0.5], [86, 1], [88, 1]], chord: G },
    { notes: [[84, 1.5], [81, 0.5], [81, 1], [79, 1]], chord: F },
    { notes: [[84, 3], [79, 1]], chord: C },
  ],
};
const CAROLS = [JINGLE_BELLS, STILLE_NACHT, WE_WISH_YOU];
let round = 0;
setTunes(() => (isNewYear() ? AULD_LANG_SYNE : CAROLS[round++ % CAROLS.length]));

// at the end, once everything above is set up: the sound starts at once if the browser already allows it
startAudio();
