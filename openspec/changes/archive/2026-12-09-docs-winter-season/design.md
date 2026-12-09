# Design

## Context

See proposal.md for the motivation and the specs for the required behavior. The look and the behavior were worked out
with the user in a standalone prototype, `playground/winter/winter-prototype.html` (git-ignored; also a private
artifact). It is the reference for shapes, colors, timings and the animation code, as `playground/halloween/
spider-prototype.html` was for Halloween. The 23 posters are in `playground/winter/posters/`, the motif list with the
verified claims of their slogans in `playground/winter/poster-motive.md`.

The Halloween season (archived changes `docs-halloween-season` and `docs-halloween-trick-or-treat`) left this in the
site, which the winter season reuses:

- `ThemeProvider.astro` decides in `<head>` whether it is the Halloween season (`data-season`), applies
  `data-spooky="off"` from `localStorage["robotcode-spooky"]`, swaps the favicon and defaults the theme to dark;
  `ThemeSelect.astro` resolves Auto to dark while `data-season` is set. Both already work for any season name.
- `Halloween.astro`, rendered from `Footer.astro`, holds the Spooky mode, sound and music switches and the loader that
  imports `season/halloween/main.ts` on the home page and the news pages; the switches move to the end of `<body>`,
  because Starlight renders the footer below the sidebar.
- `Hero.astro` finds season pictures in `src/assets/hero/<season>/`, shows only those while `data-season` matches and
  Spooky mode is on, shows them larger and leaves out the subline (`:root[data-season]:not([data-spooky="off"])`); a
  file name ending in `_moon` marks a poster with its own moon.
- `season/halloween/` has generic pieces next to the Halloween ones: the loop that runs parts at about 30 pictures a
  second, pauses in hidden tabs and shows a still frame with reduced motion; `put`, `el`, `rand`, `clamp`, `RF_FACE`;
  the verified tips; the Web Audio unlock, the hint while sound waits for a click, noise buffers, the hall and the
  music box engine in `sound.ts`.
- Fixed decoration layers lie at `z-index: 9`, below Starlight's header (10); the switches at 10, treats at 30. The
  ghost hides next to a block marked `data-season-peek`, in the block's parent, below the block.

## Goals / Non-Goals

**Goals:**
- Two seasons from one mechanism: the season and its phase are decided in `<head>` from one table, with no flash.
- The Halloween season looks and behaves exactly as before; its visitors' Spooky mode choice keeps working.
- Outside a season, and on guides, nothing of the winter decorations is loaded.
- A load no higher than the Halloween season's (prototype: about 176 ms of main-thread work per second at
  1920 × 1080 in headless Chromium, Halloween about 270).

**Non-Goals:**
- A general season framework beyond what the two seasons share.
- The prototype's choices that were only there to compare: the classic look of the elves and Santa, the snow amount
  presets, the switches for crystals, settling snow, the drift, the lights' palette and the night sky. The site uses
  what the prototype showed by default: robot look, medium snowfall, colorful lights, all on.
- Keyboard access to the elves, Santa, ornaments and presents; as at Halloween they only repeat documented tips.
- Changes to the text of pages or posts.

## Decisions

### One table of seasons in ThemeProvider

The inline script holds a small table: each season has its name, its first and last day, its phases (name and first
day), its favicon, the storage key of its switch and the preview names that select it. Halloween keeps October 20 to
November 2, `/halloween-favicon.svg` and `robotcode-spooky`; winter has December 1 to January 6 (across the turn of the
year), phases `christmas` and `newyear` (from December 27), `/winter-favicon.svg` and `robotcode-festive`.
`?season=halloween`, `?season=christmas` and `?season=newyear` select a season and phase on any day. The script sets
`data-season` and, for winter, `data-season-phase`. `?countdown=<seconds>` is read by the winter decorations, not here.

Alternative: a second hard-coded check next to Halloween's; rejected, because the favicon, the key and the phase would
be duplicated in three places.

### One attribute for "decorations off", one key per season

The attribute that turns the active season's decorations off becomes neutral, `data-decorations="off"`, set from the
active season's own key; the event fired by the switch becomes `rc-decorations`. Every Halloween use of
`data-spooky` and `rc-spooky` (Hero.astro, custom.css, Halloween.astro, `season/halloween/`) is renamed with it. The
stored keys stay per season, as the user chose: `robotcode-spooky` keeps its October values, winter uses
`robotcode-festive`, `robotcode-festive-sound` and `robotcode-festive-music`, so a visitor who turned off the spiders
still sees the snow.

Alternatives: keep `data-spooky` for both seasons (a winter page full of "spooky" selectors); or let shared code test
two attributes (every shared selector doubled).

### One switch component for both seasons

`Halloween.astro` becomes `Season.astro`: the dock with the season's switch, the sound switch, the music switch and the
hint, the script that applies and stores them under the active season's keys, and the loader that imports
`./halloween/main` or `./winter/main` by `data-season`. The dock has the ghost icon and "Spooky mode" in Halloween and
a snowflake and "Festive mode" in winter (both rendered, CSS shows the one of the active season, since the season is
only known in the browser). In winter the dock sits in the lower left corner of the window, above the snowdrift; the
pumpkin corner logic stays Halloween's.

### Shared modules

What both seasons use moves out of `season/halloween/` to `season/`: `shared.ts` (`put`, `el`, `rand`, `clamp`,
`RF_FACE`, the `Part` type, the pointer, reduced motion and the loop), `tips.ts` (the verified tips) and `audio.ts`
(unlock, the waiting hint, noise, the hall, the music box engine, which takes the tune as data). The Halloween modules
import them; Halloween's own parts and its waltz stay where they are.

### Winter decorations as parts, ported from the prototype

`season/winter/` holds the parts, each a `Part` for the shared loop, ported from the prototype: `sky.ts` (night
gradient, stars, the moon behind the gallery picture with the `_moon` rule, shooting stars), `snow.ts` (the two snow
canvases, powder and sparkles), `settle.ts` (surfaces, the snow caps, the drift), `lights.ts`, `branch.ts` (fir
branches and ornaments), `santa.ts`, `elves.ts` (walking elves), `workshop.ts` (the elf on a demo window), `items.ts`
(presents, lucky charms, rockets, opening), `fireworks.ts`, `countdown.ts`, `keys.ts` ("ho ho ho" and the year),
`sound.ts` and `winter.css`. The phase picks what runs: Santa and presents in the Christmas phase; rockets, fireworks,
lucky charms and the countdown in the New Year phase.

- **Snow**: one canvas behind the page content at one pixel per CSS pixel, one in front at up to 1.5 device pixels per
  pixel. The front canvas is fixed over the window at a `z-index` below Starlight's header and sidebar. The canvas
  behind lies in the night sky: the hero and Starlight's `.main-pane` isolate their content, so a canvas behind them
  would be covered by the sky; inside the sky it shows above the sky and below the text. Its flakes and bursts are
  drawn in window coordinates, moved to the sky's place. Flakes, powder and sparkles are drawn from small
  pre-rendered sprites (white with a soft shadow in the light theme); about 30 pictures a second.
- **Settling snow**: a surface is a row of columns with the height of what lies below and the depth of the snow; snow
  slides while the slope is steeper than its angle of repose, sticks together a little, and falls off edges, as in
  the prototype. The surfaces on the home page: the title's letters (the ink of each character drawn at its place on a
  canvas, as `blood.ts` does for the blood), `.rc-news-badge`, the links in `.rc-actions`, the gallery picture and the
  `figure[data-season-peek]` demo windows; on a news post its title and the figures of its content; and a drift of at
  most 18 pixels (12 on narrow windows) along the bottom of the window. The caps are small canvases in one layer over
  the page, redrawn at most ten times a second and only when their snow changed. A changed size of the window or of a
  surface lets that surface's snow settle anew.
- **Growing drift**: the drift's depth limit rises with the time the page has been shown, counted by the loop's own
  clock, so a hidden tab and reduced motion add no snow: from the low drift (18 pixels, 12 on narrow windows) to half
  the window's height in about an hour, then it stays. Besides the flakes that land, the drift gets an even, unseen
  snowfall that keeps that pace, so it rises evenly with the texture of the landing flakes. A strong gust takes snow
  from the surface and lays it down downwind in a few ridges, held by the angle of repose until the next gust shapes
  them anew. The elves already walk on `driftTop()`; a rocket is planted and Santa's present lands on the surface as
  it is then. A present or charm in the drift stays where it was buried and is snowed in as the snow rises; once the
  snow covers it completely it is removed, which frees its place in `MAX_BURIED`, so the elves bury new ones on the
  surface. The drift is not remembered: a new page opens with the low drift; a changed window size keeps its depth
  (taken over to the new width, at most half the new height). Its canvas grows with the snow, at one pixel per CSS
  pixel, and is redrawn at most five times a second; a deep drift gets a blue-grey shade towards the bottom of the
  window, so that it reads as a bank of snow. Flakes in front, powder and sparkles end at its surface. The switches
  (`z-index` 10), the treats and the countdown stay above it. `?snowfall=<minutes>` in a preview starts that clock at that many minutes, as `?countdown=` moves the
  page's clock.
- **Snowman** (`snowman.ts`): three builders of their own, apart from the walking elves, so their burying and
  rockets stay as they are. The first build starts 20 to 40 seconds after the page opens, a new one 60 to 120 seconds
  after the last snowman is gone; one at a time, at a free spot between 20 and 80 percent of the window's width (away
  from the items in the drift and the switches). Two elves roll the bottom and the middle ball from the sides to the
  spot; a ball grows with the snow it picks up, which it takes from the columns of the drift it rolls over, so a track
  stays. They lift the middle ball onto the bottom one; the third rolls the head, and they lift it up. Then come coal
  eyes and buttons, a carrot nose, twig arms, a scarf and the hat of the phase (a red cap like the elves', from
  December 27 a top hat with a glitter band); the builders cheer with a giggle and walk off. The snowman, about
  70 pixels tall (0.8 of that on narrow windows), sits in the drift like an item: the rising snow covers it from
  below, it sinks with the snow where a gust blows it away, and once covered it is gone. A click waves a twig arm and
  shows a short line ("Brrr!", "Merry Christmas!"; "Happy <year>!" at New Year). With reduced motion a finished
  snowman stands in the drift from the start and nothing rolls.
- **Lights and branch**: along the top of the hero (on news pages along the top of `main`); the fir branch in the
  top right corner, in a layer at the top of the body on news pages, because the transparent table of contents would
  take its clicks (as Halloween's corner web); the lights end on the branch. The second branch hangs into the top left
  corner of the first band of the home page. On a news page with the bar of the table of contents (narrow windows)
  the lights hang below that bar. The lights would cover the text that starts right below them, so while the
  decorations are on the title of a news page gets more room above it, and so does the text of the hero on a narrow
  window, where the corner branch is also smaller.
- **Workshop and hiding places**: the elf stands on the snow on top of the first `figure[data-season-peek]` of the
  page (home: the demo window of the feature tour; news: the first figure of the post) and hides presents behind it
  the way the ghost hides: next to the block in its parent, below it, so that only a part peeks out at a side or the
  bottom.
- **Robot look**: elves and Santa have the Robot Framework face, as the user accepted it in the prototype; the
  classic look is not ported.
- **Fireworks** are drawn in the canvas behind the content: rockets from the drift rise behind the page and burst in
  the sky of the hero or the top of a news page. Rockets rise only while the sky is in the window; an elf carries one
  only then, and one lit after the sky has scrolled away only fizzles. The flash of a burst is left out in the light
  theme, where it would only smudge the page; every burst is one soft pulse, far below three flashes a second.
- **Countdown**: a pill under the lights on December 31, the last ten seconds and "Happy <year>!" in a fixed layer in
  the middle of the window. It runs on its own 200 ms timer, so it also works with reduced motion (without the pop
  animation). The year is the one after December, the current one in January. `?countdown=<seconds>` moves the page's
  clock to that many seconds before midnight.
- **Typing**: one `keydown` listener for "ho ho ho" and the new year, ignoring text fields (`input`, `textarea`,
  `[contenteditable]`) as Halloween's "boo" does.

Alternative for the snow: one SVG per flake; rejected in the prototype, a canvas draws hundreds of flakes for less
than the browser would spend on that many SVG nodes.

### Phase pictures

The posters go to `src/assets/hero/christmas/` and `src/assets/hero/newyear/`, scaled from 1360 × 2048 to 1024 × 1536
like the Halloween posters (the gallery renders at most 1024 pixels wide; at full size the 23 files would add about
135 MB to the repository instead of about 70 MB). Names keep the motif numbers (`06_The_Pipeline_Express.png`);
posters with a moon of their own get `_moon` (04, 05, 06, 07, 09, 10 and 14, each looked at when they were moved). Hero.astro chooses the folder by `data-season-phase`, falling back to `data-season`, so Halloween keeps
working unchanged; alt texts go into `SEASON_ALTS`. The larger posters and the missing subline already apply to every
season.

### Accent, title and favicon

`custom.css` gets the gold accent under `:root[data-season="winter"]:not([data-decorations="off"]):has(.rc-hero)`
(`#e9b949` in the dark theme with dark text on buttons, `#8a6100` in the light theme, readable as link text), and the
ice-blue title as a gradient with `background-clip: text`, so the snow on the letters stands out in the dark theme;
`winter.css` gives the title of a news post the same colors, since snow on its white letters would not show.
`public/winter-favicon.svg` is the RobotCode logo with a cap of snow, for both phases (a proposal; it was not part of
the prototype).

### Sound and music like Halloween

All sound is synthesized with the Web Audio API through `audio.ts`, so the site ships no audio files: sleigh bells
(bright inharmonic partials with fast decay, panned to where the sleigh flies, while Santa is in the window), the ting
of a glass ornament, a rustle of band-passed noise for wrapping, a giggle and Santa's "ho ho ho" from formant voices
like Halloween's "boooo", a chime for a found present or charm, and for a rocket a rising whistle, a soft low bang and a
crackle for glitter. The music box plays our own arrangements of public-domain tunes: "Jingle Bells", "Stille Nacht"
and "We Wish You a Merry Christmas" in turn in the Christmas phase, "Auld Lang Syne" in the New Year phase, and grows quieter under a
bang, as it does under Halloween's thunder.

## Risks / Trade-offs

- [The refactor of the shared parts changes Halloween] → mechanical moves and renames only; after them,
  `?season=halloween` is checked on the home page and a news post against the archived spec before any winter code
  is added.
- [Starlight or starlight-blog change their markup or z-indices] → the decorations only run in the season; check
  `?season=christmas` and `?season=newyear` after each update of these packages and before every December.
- [Snow on buttons and frames reads as dirt in the light theme] → white with a blue-grey edge and shade, as checked in
  the prototype in both themes.
- [Moving things distract or slow weak devices] → counts scale with the window, the loop pauses in hidden tabs, the
  switch, reduced motion; measured with traces like Halloween.
- [Half a window of snow hides the page] → only after a page has been shown for a long time, as the user asked;
  clicks pass through the snow, and Festive mode off or the next page clears it.
- [A deep drift costs time to draw] → its canvas only as high as the snow, at one pixel per CSS pixel, redrawn at most
  five times a second; measured with `?snowfall=60`.
- [Fireworks and their bangs startle at work] → soft bangs, one pulse per burst, the sound and music switches.
- [A visitor's clock is wrong on New Year's Eve] → accepted; the countdown is to the visitor's own midnight by intent.
- [Parody posters] → the titles are puns, no film characters or titles appear verbatim, every slogan's claim is
  verified (`poster-motive.md`); accepted by the user.

## Migration Plan

Nothing to migrate. The season goes live with the v2.9.0 release (the site is only deployed at a release); if the
release comes later than mid-December, the Christmas phase is shorter. The code stays and comes back every year by
itself. Rolling back is reverting the change; outside the seasons it has no visible effect.
