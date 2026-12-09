// Typing on the home page or a news page, outside a text field: "ho ho ho" calls Santa (at New Year he is on holiday),
// the new year, such as 2027, lights a volley of rockets in the New Year phase.
import { decorationsOn } from "../shared";
import { volley } from "./fireworks";
import { callSanta } from "./santa";
import { isNewYear, newYear } from "./world";

export function keys(): void {
  let typed = "";
  document.addEventListener("keydown", (e) => {
    const target = e.target as Element | null;
    if (!decorationsOn() || e.key.length !== 1 || target?.closest?.("input, textarea, [contenteditable]")) return;
    typed = (typed + e.key.toLowerCase()).replace(/[^a-z0-9]/g, "").slice(-6);
    if (typed.endsWith("hohoho")) {
      typed = "";
      callSanta();
    } else if (isNewYear() && typed.endsWith(String(newYear()))) {
      typed = "";
      volley(3);
    }
  });
}
