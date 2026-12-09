// The sound of the seasons' decorations, made in the browser with the Web Audio API, so there are no audio files: the
// audio context, the hint while the sound waits for a click, noise, a hall, and a music box that plays the tunes a
// season gives it. Sounds play while sound is on (`data-sound` on <html>, set by Season.astro), the music box while
// music is on as well (`data-music`), both only while the season's decorations are on and the tab is shown; browsers
// let them start only after a click or a key press on the page.
import { clamp, decorationsOn, rand } from "./shared";

const root = document.documentElement;
let ctx: AudioContext | null = null;
let out: GainNode | null = null;
const buffers: { brown?: AudioBuffer; white?: AudioBuffer } = {};

const effectsOn = () => root.dataset.sound === "on" && decorationsOn();
const musicOn = () => root.dataset.music === "on" && decorationsOn();

// creates or resumes the audio context; called on a click or a key press, as browsers require
function unlock() {
  if (!effectsOn() && !musicOn()) return;
  if (!ctx) {
    ctx = new AudioContext();
    out = ctx.createGain();
    out.gain.value = 0.5;
    out.connect(ctx.destination);
    ctx.addEventListener("statechange", waiting);
  }
  if (ctx.state === "suspended" && !document.hidden) void ctx.resume();
}

// while sound is on but the browser still holds it back until a click, Season.astro shows a hint
// (`data-sound-waiting`); once the sound has played, pauses of a hidden tab or a turned off switch are no reason for it
let played = false;
function waiting() {
  if (ctx?.state === "running") played = true;
  if ((effectsOn() || musicOn()) && !played) root.dataset.soundWaiting = "";
  else delete root.dataset.soundWaiting;
}

// falls silent at once when sound and music or the decorations are turned off or the tab is hidden; starts and stops
// the music box
function sync() {
  if (ctx) {
    if ((effectsOn() || musicOn()) && !document.hidden) void ctx.resume();
    else void ctx.suspend();
    if (musicOn()) startMusic();
    else stopMusic();
  }
  waiting();
}

// the first click, tap or key press starts the sound and the music; on touch screens only the end of a tap counts
for (const event of ["pointerdown", "pointerup", "touchend", "keydown"]) {
  addEventListener(
    event,
    () => {
      unlock();
      sync();
    },
    { capture: true, passive: true },
  );
}
for (const event of ["rc-sound", "rc-music"]) {
  document.addEventListener(event, () => {
    unlock();
    sync();
  });
}
document.addEventListener("rc-decorations", sync);
document.addEventListener("visibilitychange", sync);

// the context and the output while sounds may play now
export function live(): [AudioContext, GainNode] | null {
  return effectsOn() && ctx?.state === "running" && out ? [ctx, out] : null;
}

// two seconds of noise: brown for rumbling sounds, white for hissing ones
export function noise(a: AudioContext, kind: "brown" | "white"): AudioBuffer {
  let buffer = buffers[kind];
  if (!buffer) {
    buffer = a.createBuffer(1, a.sampleRate * 2, a.sampleRate);
    const d = buffer.getChannelData(0);
    let last = 0;
    for (let i = 0; i < d.length; i++) {
      const white = Math.random() * 2 - 1;
      last = (last + 0.02 * white) / 1.02;
      d[i] = kind === "brown" ? last * 3.5 : white;
    }
    buffers[kind] = buffer;
  }
  return buffer;
}

// a soft hall: two and a half seconds of decaying noise
function hall(a: AudioContext): AudioBuffer {
  const len = Math.floor(a.sampleRate * 2.5), buffer = a.createBuffer(2, len, a.sampleRate);
  for (let c = 0; c < 2; c++) {
    const d = buffer.getChannelData(c);
    for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 3);
  }
  return buffer;
}

// the hall of the sounds, shared, created with the first sound that needs it
let fxHall: ConvolverNode | null = null;
export function hallSend(a: AudioContext, dest: AudioNode): AudioNode {
  if (!fxHall) {
    fxHall = a.createConvolver();
    fxHall.buffer = hall(a);
    const wet = a.createGain();
    wet.gain.value = 0.4;
    fxHall.connect(wet).connect(dest);
  }
  return fxHall;
}

// The music box: the tunes of a season, played on the tines of a music box that is slightly out of tune and wobbles a
// little, with some reverb. Each round slows down at its end; every third round the spring runs down, the tune sinks
// and stops, and the box is wound up again before it starts over.

// A tune, bar by bar: the notes of the melody as [MIDI note or 0 for a rest, beats], and the chord of the
// accompaniment as MIDI notes, the bass on the first beat, the others on the remaining beats of the bar, or on the
// beats that `comp` names.
export interface Tune {
  bars: { notes: [number, number][]; chord: number[] }[];
  // beats per bar, and the length of a beat in seconds
  meter: number;
  beat: number;
  comp?: number[];
}

// the tune of the next round; a season sets it and may give another one each round
let nextTune: (() => Tune) | null = null;
export function setTunes(next: () => Tune): void {
  nextTune = next;
}

const MUSIC = 0.4;
let bus: GainNode | null = null;
let wow: OscillatorNode | null = null;
let wowDepth: GainNode | null = null;
let timer = 0;
let pass = 0;
let passEnd = 0;
let queue: { at: number; play: () => void }[] = [];

function startMusic() {
  if (bus || !ctx || !out || !nextTune) return;
  const a = ctx;
  bus = a.createGain();
  bus.gain.setValueAtTime(0.0001, a.currentTime);
  bus.gain.exponentialRampToValueAtTime(MUSIC, a.currentTime + 2.5);
  const verb = a.createConvolver();
  verb.buffer = hall(a);
  const wet = a.createGain();
  wet.gain.value = 0.5;
  bus.connect(out);
  bus.connect(verb).connect(wet).connect(out);
  // the wobble of an old mechanism: all tines drift a few cents up and down together
  wow = a.createOscillator();
  wow.frequency.value = 0.23;
  wowDepth = a.createGain();
  wowDepth.gain.value = 9;
  wow.connect(wowDepth);
  wow.start();
  pass = 0;
  queue = [];
  passEnd = a.currentTime + 0.3;
  timer = window.setInterval(tick, 100);
  tick();
}

function stopMusic() {
  if (!bus || !ctx) return;
  clearInterval(timer);
  queue = [];
  const fading = bus, lfo = wow;
  bus = null;
  fading.gain.cancelScheduledValues(ctx.currentTime);
  fading.gain.setTargetAtTime(0.0001, ctx.currentTime, 0.4);
  setTimeout(() => {
    fading.disconnect();
    lfo?.stop();
  }, 3000);
}

// the music goes quiet while a loud sound rolls (thunder, a bang) and comes back as it fades
export function duck(t: number, len: number, depth: number): void {
  if (!bus) return;
  bus.gain.cancelScheduledValues(t);
  bus.gain.setTargetAtTime(MUSIC * depth, t, 0.1);
  bus.gain.setTargetAtTime(MUSIC, t + len * 0.45, len * 0.12);
}

// plays the notes of the next few tenths of a second, and plans the next round in time
function tick() {
  if (!ctx || !bus) return;
  const horizon = ctx.currentTime + 0.4;
  if (!queue.length && passEnd < horizon + 1) plan();
  while (queue.length && queue[0].at < horizon) queue.shift()!.play();
}

// one round of the season's tune from `passEnd` on
function plan() {
  const { bars, meter, beat: BEAT, comp } = nextTune!();
  const offbeats = comp ?? Array.from({ length: meter - 1 }, (_, i) => i + 1);
  const BEATS = bars.length * meter;
  const start = passEnd, windDown = pass % 3 === 2;
  pass++;
  // the start of every beat: the last two bars slow down, much more when the spring runs down
  const slow = meter * 2 + 1;
  const at = [0];
  for (let i = 0; i < BEATS; i++) {
    const late = Math.max(0, (i - (BEATS - slow)) / (slow - 1));
    at.push(at[i] + BEAT * (1 + late * (windDown ? 1.6 : 0.4)));
  }
  const time = (beat: number) => {
    const i = Math.min(Math.floor(beat), BEATS - 1);
    return start + at[i] + (at[i + 1] - at[i]) * (beat - i);
  };
  // when the spring runs down the tune sinks over the last three bars
  const sinkFrom = BEATS - meter * 3;
  const sink = (beat: number) => (windDown ? -45 * Math.max(0, (beat - sinkFrom) / (meter * 3)) : 0);
  const notes: { at: number; play: () => void }[] = [];
  const note = (beat: number, midi: number, level: number) =>
    notes.push({ at: time(beat), play: () => tine(time(beat), midi, level, sink(beat)) });
  bars.forEach(({ notes: melody, chord }, bar) => {
    let beat = bar * meter;
    for (const [midi, beats] of melody) {
      if (midi) note(beat, midi, 0.5);
      beat += beats;
    }
    note(bar * meter, chord[0], 0.26);
    for (const b of offbeats) for (const m of chord.slice(1)) note(bar * meter + b, m, 0.13);
  });
  passEnd = start + at[BEATS] + BEAT;
  if (windDown) {
    const wind = passEnd + 2.5;
    notes.push({ at: wind, play: () => ratchet(wind) });
    passEnd = wind + 2;
  }
  queue = notes.sort((x, y) => x.at - y.at);
}

// a tine of the music box: a sine with a bright, quickly fading partial and the click of the pin
function tine(t: number, midi: number, level: number, cents: number) {
  if (!ctx || !bus) return;
  const a = ctx, f = 440 * Math.pow(2, (midi - 69) / 12), tau = clamp(1.1 - (midi - 62) * 0.025, 0.25, 1.1);
  const detune = cents + rand(-7, 7);
  for (const [ratio, part, length] of [[1, 1, 1], [4.02, 0.22, 0.15]]) {
    const o = a.createOscillator();
    o.frequency.value = f * ratio;
    o.detune.value = detune;
    if (wowDepth) wowDepth.connect(o.detune);
    const g = a.createGain();
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(level * part, t + 0.004);
    g.gain.setTargetAtTime(0, t + 0.004, tau * length);
    o.connect(g).connect(bus);
    o.start(t);
    o.stop(t + 0.01 + tau * length * 7);
  }
  const pin = a.createBufferSource();
  pin.buffer = noise(a, "white");
  const hp = a.createBiquadFilter();
  hp.type = "highpass";
  hp.frequency.value = 3000;
  const pg = a.createGain();
  pg.gain.setValueAtTime(level * 0.12, t);
  pg.gain.exponentialRampToValueAtTime(0.0001, t + 0.006);
  pin.connect(hp).connect(pg).connect(bus);
  pin.start(t, rand(0, 1.5));
  pin.stop(t + 0.01);
}

// the box is wound up again: a ratchet of a dozen clicks
function ratchet(t: number) {
  if (!ctx || !bus) return;
  const a = ctx, src = a.createBufferSource();
  src.buffer = noise(a, "white");
  const bp = a.createBiquadFilter();
  bp.type = "bandpass";
  bp.frequency.value = 2500;
  bp.Q.value = 4;
  const g = a.createGain();
  g.gain.value = 0;
  src.connect(bp).connect(g).connect(bus);
  let at = t;
  for (let i = 0; i < 12; i++) {
    g.gain.setValueAtTime(0, at);
    g.gain.linearRampToValueAtTime(1.2, at + 0.002);
    g.gain.exponentialRampToValueAtTime(0.0001, at + 0.03);
    at += rand(0.09, 0.13);
  }
  src.start(t, rand(0, 0.5));
  src.stop(at + 0.05);
}

// Starts the sound once a season's sounds are loaded: coming from a click on another page of the site, the browser may
// already allow sound (Chromium carries the click over); then it starts at once, without waiting for another click.
export function startAudio(): void {
  if (navigator.userActivation?.hasBeenActive) unlock();
  sync();
}
