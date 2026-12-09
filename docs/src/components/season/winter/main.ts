// The decorations of the winter season, loaded by Season.astro on the home page and the news pages while the season is
// active and Festive mode is on. The shared loop (../shared) drives every part at about 30 pictures a second; it pauses
// while the tab is hidden and while Festive mode is off, and with reduced motion it shows one still frame instead. The
// phase (`data-season-phase`) decides who takes part: Santa at Christmas, the countdown at New Year; the elves, the
// presents or lucky charms, the snowman and the fireworks (which only rise at New Year) in both.
import "./winter.css";
import { runParts, type Part } from "../shared";
import { branches } from "./branch";
import { bury, fallingPart } from "./buried";
import { countdown } from "./countdown";
import { walkers } from "./elves";
import { fireworks } from "./fireworks";
import { makeItem } from "./items";
import { keys } from "./keys";
import { lights } from "./lights";
import { santa } from "./santa";
import { settle } from "./settle";
import { sky } from "./sky";
import { snow } from "./snow";
import { snowman } from "./snowman";
import { top } from "./top";
import { workshop } from "./workshop";
import { isNewYear, tweensPart, wind, world, type Page } from "./world";

let sync: (() => void) | null = null;

function build(page: Page): Part[] {
  // the order matters: the surfaces are measured before the flakes land on them
  const list: (Part | null)[] = [wind(), tweensPart(), sky(page), settle(page), snow()];
  // the fir branch first, so that the fairy lights can end on it
  const layer = top(page);
  if (layer) {
    const b = branches(page, layer.layer);
    list.push(b.part, lights(layer.layer, layer.start, b.end));
    if (isNewYear()) countdown(layer.layer);
  }
  list.push(fireworks(), workshop(page), walkers(), fallingPart(), snowman());
  if (!isNewYear()) list.push(santa());
  // something to find at once: an item in the drift (and one behind the workshop's block)
  bury(document.documentElement.clientWidth * 0.3, (p) => makeItem(p, 18, 14), 0);
  keys();
  return list.filter((p): p is Part => p !== null);
}

export function startWinter(page: string): void {
  if (!sync) {
    world.page = page as Page;
    sync = runParts(build(world.page));
  } else sync();
}
