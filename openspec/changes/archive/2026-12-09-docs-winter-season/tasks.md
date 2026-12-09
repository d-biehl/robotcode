# Tasks

The prototype `playground/winter/winter-prototype.html` is the reference for shapes, colors, timings and animation
code; the posters are in `playground/winter/posters/`. Checks in the browser use `npm run docs:build` and
`npm run docs:preview`, opened in a headless Chromium with its own profile (not the user's browser), with
`?season=christmas` or `?season=newyear` unless a task says otherwise. Dates other than today are checked by
overriding `Date` in the page before its scripts run (CDP `Page.addScriptToEvaluateOnNewDocument`).

## 1. Shared parts, without changing Halloween

- [x] 1.1 Move the generic helpers of `season/halloween/` to `season/shared.ts` (`put`, `el`, `rand`, `clamp`, `RF_FACE`, the `Part` type, the pointer, reduced motion, the loop), the tips to `season/tips.ts` and the audio core to `season/audio.ts` (unlock, waiting hint, noise, hall, a music box engine that takes the tune as data), and let the Halloween modules import them; verify that `npm run docs:build` passes and that with `?season=halloween` the home page and the v2.8.0 post show the same decorations as before, without console errors, and that the music box plays its waltz after a click.
- [x] 1.2 Rename `data-spooky` to `data-decorations` and the `rc-spooky` event to `rc-decorations` in `Hero.astro`, `custom.css`, `Halloween.astro` and `season/halloween/`, keeping the stored key `robotcode-spooky`; verify that `grep -rn "data-spooky\|rc-spooky" docs/src` finds nothing and that with `?season=halloween` turning Spooky mode off removes the decorations and stays off after a reload.
- [x] 1.3 Replace the Halloween check in `ThemeProvider.astro` by the table of seasons of design.md (Halloween; winter with the phases `christmas` and `newyear`, `/winter-favicon.svg`, `robotcode-festive`; the previews `?season=halloween|christmas|newyear`), setting `data-season`, `data-season-phase` and `data-decorations`; verify with overridden dates that October 20 gives Halloween, December 1 and 26 Christmas, December 27 and January 6 New Year and January 7 and November 3 no season, that the previews work on any day, and that a light-preferring profile without a stored theme gets the dark theme in winter without a flash, while a stored `light` stays light.
- [x] 1.4 Turn `Halloween.astro` into `Season.astro` (rendered from `Footer.astro`): both switch variants (ghost and "Spooky mode", snowflake and "Festive mode", CSS shows the active season's), the sound and music switches under the active season's keys, the hint, the winter dock in the lower left corner, and the loader that imports `./halloween/main` or `./winter/main` by `data-season`; verify that with `?season=halloween` the dock still sits next to the pumpkin and works as before, that with `?season=christmas` the Festive mode switch stores `robotcode-festive` and a stored `robotcode-spooky=off` does not turn winter off, and that guides show no switch and request no decorations chunk (network log).

## 2. Winter look of the home page

- [x] 2.1 Scale the 23 posters to 1024 × 1536, copy them to `docs/src/assets/hero/christmas/` (01–14) and `docs/src/assets/hero/newyear/` (15–23) with their numbers and titles in the file names, add `_moon` to those whose poster shows a moon (design.md lists 04, 05, 06, 07, 10 and 14; look at each), and add their alt texts to `SEASON_ALTS`; verify that the build passes and the two folders together are about 70 MB.
- [x] 2.2 Let `Hero.astro` choose the season pictures by `data-season-phase`, falling back to `data-season`; verify that `?season=christmas` shows only Christmas posters (larger, no subline, the next button cycling through the 14), `?season=newyear` only the 9 New Year posters, that with overridden dates December 26 shows Christmas posters and December 27 only New Year posters, `?season=halloween` the Halloween posters as before, and without a season only the usual pictures.
- [x] 2.3 Add the gold accent and the ice-blue title to `custom.css` and draw `docs/public/winter-favicon.svg` (the RobotCode logo with a cap of snow); verify with screenshots of the home page and a guide in both themes that the home page buttons and links are gold and readable, the title is ice blue, the guide keeps its accent, both show the winter favicon, and with Festive mode off the home page has its usual title and accent.

## 3. Snow and night sky

- [x] 3.1 Add `season/winter/main.ts` and `winter.css`: build the parts for the page kind and the phase, run them in the shared loop, and put the layers below Starlight's header and sidebar; verify that the home page shows no console errors in both phases, that the loop stops in a hidden tab, and that a guide and a page outside the season do not request the winter chunk.
- [x] 3.2 Port the night sky (`sky.ts`): the gradient behind the hero, stars in the dark theme, the moon behind the gallery picture that fades for `_moon` posters, shooting stars; verify with screenshots in both themes and with a `_moon` poster shown.
- [x] 3.3 Port the falling snow (`snow.ts`): the back and the front canvas, sprites per theme, crystals, gusts with powder; verify with screenshots in both themes that small flakes fall behind the hero text and larger ones in front of it, and during a gust that the snow drifts.
- [x] 3.4 Port the settling snow (`settle.ts`) for the title's letters, `.rc-news-badge`, the links in `.rc-actions`, the gallery picture, the `figure[data-season-peek]` demo windows and the drift; verify with close-up screenshots in both themes that the snow lies on flat letter tops and not on steep sides, that the page opens with snow already lying, that a click on a snowy button works, and that after a window resize the snow settles anew.

## 4. Lights and ornaments

- [x] 4.1 Port the fairy lights (`lights.ts`) along the top of the hero, twinkling and swinging in gusts and when the pointer brushes a wire, ending on the fir branch; verify with screenshots in both themes and a scripted pointer move across a wire.
- [x] 4.2 Port the fir branches with ornaments (`branch.ts`): the branch in the top right corner of the hero with the ball with the Robot Framework face, the other balls, the star, the candy cane and the icicle, the second branch in the first band, swinging in the wind and when brushed, spinning and sparkling on click; verify with close-up screenshots in both themes and a scripted click on an ornament, and that links under the branches can still be clicked.

## 5. Christmas phase

- [x] 5.1 Port the presents and their opening (`items.ts`): wrapping stages, a found present that comes out, loses its lid, sparkles and shows a tip from `tips.ts` under "A present!"; verify with a scripted click that the tip appears and the present disappears.
- [x] 5.2 Port Santa (`santa.ts`) with the robot look, the three reindeer, the sparkle trail and the present that lands in the drift, first after about ten seconds and then every 40 to 70 seconds, "Ho ho ho!" and a present on click, and `keys.ts` for "ho ho ho" (in the New Year phase the holiday bubble); verify with screenshots of a flight in both themes, a scripted click, and by typing "ho ho ho" in both phases.
- [x] 5.3 Port the walking elves (`elves.ts`) with the robot look: every 20 to 30 seconds one walks along the drift, digs and buries a present; a click startles it, it drops the present and runs; verify with screenshots of each step and a scripted click.
- [x] 5.4 Port the workshop (`workshop.ts`) on the first `figure[data-season-peek]`: the elf wraps a present on the snow, carries it to an edge and hides it behind the window like the ghost (in its parent, below it), naps with three hidden and says "Psst!" when clicked; the page opens with one hidden present and one in the drift; verify with screenshots of each stage and that the hidden present can be found and opened.

## 6. New Year phase

- [x] 6.1 Port the lucky charms (clover, horseshoe, ladybird) for the workshop (polished until they sparkle) and the walking elves, opening with a tip under "Good luck in <year>!"; verify with `?season=newyear` and scripted clicks.
- [x] 6.2 Port the fireworks (`fireworks.ts`) in the back canvas, the rocket elves (plant, light, step back, cover their ears, cheer), rockets on their own every 10 to 18 seconds, and typing the new year for a volley; verify with screenshots of bursts in both themes (no flash in the light theme) and of a rocket elf, and by typing the year.
- [x] 6.3 Port the countdown (`countdown.ts`): the pill under the lights on December 31, the last ten seconds big in the middle, "Happy <year>!", 25 seconds of finale, `?countdown=<seconds>`; verify with `?season=newyear&countdown=20` that all stages show with the right year, with reduced motion without animation, and that no countdown shows on another day.

## 7. Sound and music

- [x] 7.1 Add the winter sounds to `season/winter/sound.ts` through `audio.ts`: sleigh bells panned with the sleigh, the ornament ting, the wrapping rustle, the elf giggle, Santa's "ho ho ho", the chime of a found present or charm, the rocket's whistle, bang and crackle, with the music ducked under a bang; verify that each sound renders without errors and is neither silent nor clipped (rendered into an `OfflineAudioContext` in the page), and leave the listening check to the user.
- [x] 7.2 Arrange "Jingle Bells", "Stille Nacht" and "We Wish You a Merry Christmas" for the Christmas phase and "Auld Lang Syne" for the New Year phase as tune data for the music box engine; verify that each tune renders in an `OfflineAudioContext`, that the phase picks its tunes, and that the music pauses in a hidden tab and stops with Festive mode or sound off.

## 8. News pages

- [x] 8.1 Decorate the news pages without the hero and bands: the night sky at the top of `main`, the lights, the fir branch in a layer at the top of the body, snow settling on the post title, its figures and the drift, the workshop on the first figure of a post, Santa or the fireworks, the walking elves, the countdown, sound and music; verify with screenshots of `/news/` and the v2.8.0 post in both phases and both themes that the post text is unchanged and the table of contents can still be clicked.

## 9. Integration checks

- [x] 9.1 Run `npm run docs:build` and verify it passes, including the link check.
- [x] 9.2 Check the home page, a news post and a guide with `?season=christmas`, `?season=newyear`, `?season=halloween` and without a season, each in the light and the dark theme, at 1920 and at 390 pixels width, with reduced motion emulated and with the season's switch off; verify that every scenario of `documentation-site-seasons` holds and that Halloween and the pages without a season look as before.
- [x] 9.3 Measure the home page with performance traces in headless Chromium at 1920 × 1080 in both phases, as for Halloween; verify the main-thread work stays at or below the Halloween season's (about 270 ms per second over twenty seconds).

## 10. Growing snowdrift

- [x] 10.1 In `settle.ts`, let the drift grow with the time the page has been shown, from the low drift to half the window's height in about an hour, with an even unseen snowfall besides the landing flakes; grow its canvas with the snow at one pixel per CSS pixel and redraw it at most five times a second; keep its depth when the window changes size; read `?snowfall=<minutes>` in a preview; verify with screenshots of `?season=christmas&snowfall=0`, `30`, `60` and `120` in both themes at 1920 and 390 pixels that the drift is low, about a quarter, about half and still half the window high, that it does not grow in a hidden tab or with reduced motion, that a resize keeps its depth, and that the switches stay above it.
- [x] 10.2 Let a strong gust carry snow from the surface of the drift downwind and lay it down in a few ridges; verify with screenshots of a deep drift before and after a gust.
- [x] 10.3 Snow in the presents and charms of the drift as the snow rises and remove one once it is covered completely, so the elves bury new ones on the surface; verify with `?snowfall=` that an elf walks on the surface over the drifts, that a present is snowed in step by step and then gone, that an elf then buries a new one, that a rocket elf plants on the surface and that Santa's present lands on it.
- [x] 10.4 Run `npm run docs:build` and measure the home page with performance traces at 1920 × 1080 with `?season=christmas&snowfall=60` and `?season=newyear&snowfall=60`; verify the build passes and the main-thread work stays at about 270 ms per second or below.

## 11. Snowman

- [x] 11.1 Add the snowman to `season/winter/snowman.ts`: three balls of snow, coal eyes and buttons, a carrot nose, twig arms, a scarf and the hat of the phase (red cap, top hat with a glitter band from December 27), standing on the drift's surface, snowed in like the items in the drift and gone once covered, a click that waves a twig arm and shows a short line without a tip; verify with screenshots in both phases and both themes at 1920 and 390 pixels, a click, and `?snowfall=` that it is snowed in and then gone.
- [x] 11.2 Let three builder elves build it: two roll the bottom and the middle ball from the sides, growing and leaving a track in the drift, they stack them, the third rolls the head and they lift it up, they dress the snowman, cheer and walk off; the first build 20 to 40 seconds after the page opens, a new one 60 to 120 seconds after the last snowman is gone; verify with a screenshot of each stage on the home page and a news post, and that the track shows in the drift.
- [x] 11.3 With reduced motion show a finished snowman from the start; verify that, that Festive mode off removes it, that `npm run docs:build` passes, and that a performance trace at 1920 × 1080 during a build stays at about 270 ms per second or below.

## Workflow follow-up

- The season goes live with the v2.9.0 release; archive the change after it is released and checked on robotcode.io.
