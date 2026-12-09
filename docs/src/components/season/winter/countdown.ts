// New Year's Eve: on December 31 a countdown to the visitor's midnight (by the page's clock, world.ts) under the fairy
// lights; the last ten seconds count down big in the middle of the window, then "Happy <year>!" shows and the finale of
// the fireworks starts. It runs on its own timer, so it also works with reduced motion, there without the pop of the
// digits.
import { decorationsOn, reduced } from "../shared";
import { finale } from "./fireworks";
import { clock, isNewYear, newYear } from "./world";

export function countdown(top: HTMLElement): void {
  const pill = document.createElement("div");
  pill.className = "rc-winter rc-wt-countdown";
  pill.hidden = true;
  top.appendChild(pill);
  const big = document.createElement("div");
  big.className = "rc-winter rc-wt-bigcount";
  big.setAttribute("aria-hidden", "true");
  big.hidden = true;
  document.body.appendChild(big);
  let celebrated = false;

  function show(text: string, happy: boolean) {
    big.hidden = false;
    if (big.textContent === text) return;
    big.textContent = text;
    big.classList.toggle("rc-wt-happy", happy);
    if (!reduced()) {
      big.animate([{ transform: "scale(1.3)", opacity: 0.3 }, { transform: "scale(1)", opacity: 0.92 }], { duration: 380, easing: "ease-out", fill: "forwards" });
    }
  }

  function update() {
    if (!decorationsOn() || !isNewYear()) {
      pill.hidden = big.hidden = true;
      return;
    }
    const d = clock(), y = newYear();
    const left = new Date(y, 0, 1).getTime() - d.getTime();
    pill.hidden = !(d.getMonth() === 11 && d.getDate() === 31 && left > 0);
    if (!pill.hidden) {
      const s = Math.ceil(left / 1000);
      const hms = [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60].map((v) => String(v).padStart(2, "0")).join(":");
      const text = `${hms} until ${y}`;
      if (pill.textContent !== text) pill.textContent = text;
    }
    if (left > 10000) celebrated = false;
    if (left > 0 && left <= 10000) show(String(Math.ceil(left / 1000)), false);
    else if (left <= 0 && left > -6000) {
      show(`Happy ${y}!`, true);
      if (!celebrated) {
        celebrated = true;
        finale(25000);
      }
    } else big.hidden = true;
  }
  update();
  setInterval(update, 200);
}
