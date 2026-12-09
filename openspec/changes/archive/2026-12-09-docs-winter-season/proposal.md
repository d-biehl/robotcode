# Proposal

## Why

The Halloween season made the v2.8.0 release a little event on robotcode.io. v2.9.0 comes out in December, so the site
gets a winter season that passes from Christmas into New Year: the same kind of friendly, self-switching decorations,
worked out with the user in a prototype (`playground/winter/winter-prototype.html`, git-ignored) and a set of 23
posters (`playground/winter/posters/`).

## What Changes

- The site gets a **winter season** from December 1 to January 6, decided in the visitor's browser like Halloween, in
  two **phases**: Christmas until December 26, New Year from December 27. `?season=christmas` and `?season=newyear`
  preview each phase on any day; `&countdown=<seconds>` sets the page's clock to just before midnight on New Year's Eve,
  `&snowfall=<minutes>` opens the page with the drift as deep as after that many minutes.
- **All pages, during the season**: the dark theme unless the visitor picked one, and a winter favicon. On the pages
  with decorations a floating **"Festive mode"** switch turns everything off, stored under its own key, so a visitor who
  turned off Spooky mode at Halloween still sees the winter season. Sound and music switches sit beside it.
- **Home page, both phases**: a gold accent; the title in ice blue; the gallery shows only the posters of the phase,
  larger, without the subline (14 Christmas posters, 9 New Year posters); snow falling in front of and behind the page
  that settles on the title's letters, the news badge, the buttons, the picture frame and the demo windows, and in a
  drift along the bottom of the window that grows to about half the window in about an hour and that gusts blow into
  snowdrifts, snowing in the presents in it, and in which three elves now and then build a snowman; gusts of wind; a night sky with stars, the moon and shooting stars; fairy
  lights along the top of the hero, ending on a snowy fir branch with ornaments, and a second branch in a band.
- **Christmas phase**: Santa flies across the window in his sleigh with reindeer and drops presents into the drift;
  typing "ho ho ho" calls him. An elf wraps presents on top of a demo window and hides them behind it; other elves bury
  presents in the drift. A found present opens with a short RobotCode tip.
- **New Year phase**: Santa is on holiday. The elves plant rockets in the drift and light them, and fireworks burst in
  the sky behind the page; instead of presents they hide lucky charms (four-leaf clover, horseshoe, ladybird). On
  December 31 a countdown to the visitor's midnight, the last ten seconds big, then "Happy <year>!" and a finale; typing
  the new year lights a volley.
- **Sound and music** like at Halloween, synthesized in the browser and on until the visitor turns them off: a music
  box with public-domain tunes (Christmas carols, then Auld Lang Syne), sleigh bells, the ting of ornaments, the
  rustle of wrapping, the elves' giggle, Santa's "ho ho ho", fireworks.
- **News pages**: the decorations of the home page without its hero and bands, as at Halloween, so a shared v2.9.0
  post shows the season. **Guides and reference**: only the theme and the favicon.
- With reduced motion nothing falls, flies or swings; the snow that lies, the lights and the presents stay, and found
  presents still open.
- Shared parts of the Halloween code (switch logic, small SVG helpers, tips, the audio engine) move to a common place;
  the Halloween season looks and behaves as before.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `documentation-site-seasons`: adds the winter season (dates and phases, preview, theme, Festive mode switch, home
  page look, snow, lights and ornaments, Santa, elves and presents, fireworks and lucky charms, countdown, sound and
  music, news pages, reduced motion); "Guides and reference without decorations" covers every season. The gallery
  holding only the posters of the current phase stays within `documentation-site`'s rule that a season's gallery holds
  only its own pictures, so that spec does not change.

## Impact

- `docs/src/components/ThemeProvider.astro`: a table of seasons with dates, phases, favicon and switch key instead of
  the Halloween check; the previews.
- `docs/src/components/season/`: a new `Season.astro` (switches and loader for both seasons) rendered from
  `Footer.astro` in place of `Halloween.astro`, the decorations under `season/winter/`, shared modules for what both
  seasons use; `season/halloween/` imports those instead of its own copies.
- `docs/src/components/Hero.astro`: pictures per phase; `docs/src/styles/custom.css`: the winter accent and title.
- `docs/src/assets/hero/christmas/` and `docs/src/assets/hero/newyear/`: the posters, scaled to 1024 × 1536 like the
  Halloween ones; `docs/public/winter-favicon.svg`.
- No new dependencies; no changes to the text of pages or posts.
