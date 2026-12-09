# documentation-site-seasons Specification

## Purpose

Defines the seasonal looks of RobotCode's documentation site, starting with the Halloween season: when a season is active and how to preview it, which theme it starts with, what it shows on which pages, the switch that turns it off, and how it respects reduced motion.

## Requirements

### Requirement: Halloween season dates

The site SHALL treat October 20 through November 2, by the visitor's local date, as the Halloween season. Whether the season is active SHALL be decided in the visitor's browser on each page load, so that the published site switches the season on and off without being built again. Outside the season the site SHALL look and behave as it does without seasons.

#### Scenario: First day of the season
- **WHEN** a visitor opens the home page on October 20
- **THEN** the home page shows the Halloween season

#### Scenario: After the season
- **WHEN** a visitor opens the home page on November 3, from the same build
- **THEN** the home page shows no Halloween decorations and its usual subline, accent color and favicon

### Requirement: Season preview

Adding `season=halloween` to the query of a page address SHALL show the Halloween season on that page on any day, so that the season can be checked before it starts.

#### Scenario: Preview in summer
- **WHEN** a visitor opens `/?season=halloween` in July
- **THEN** the home page shows the Halloween season

### Requirement: Dark theme during the Halloween season

During the Halloween season, every page SHALL use the dark theme for a visitor who has not picked the light or the dark theme. A visitor who picked the light or the dark theme SHALL keep that theme. After the season, a visitor who picked no theme SHALL see the theme of their system again.

#### Scenario: Light system, no choice
- **WHEN** a visitor whose system prefers light colors and who never picked a theme opens a guide during the season
- **THEN** the guide is shown in the dark theme, without first showing the light theme

#### Scenario: Light theme picked
- **WHEN** a visitor who picked the light theme opens a page during the season
- **THEN** the page is shown in the light theme

### Requirement: Spooky mode switch

During the Halloween season every page with decorations SHALL show a small "Spooky mode" switch next to the pumpkin, also while the decorations are off. Spooky mode SHALL be on until the visitor turns it off. Turning it off SHALL remove all seasonal decorations from the page at once, give the home page its usual pictures and subline, and keep it so on all pages and later visits in that browser until it is turned on again. The switch SHALL NOT change the theme.

#### Scenario: Switch next to the pumpkin
- **WHEN** a visitor opens the home page or a news post during the season
- **THEN** the Spooky mode switch floats next to the pumpkin, in the same lower corner of the window

#### Scenario: Turning decorations off
- **WHEN** a visitor turns Spooky mode off on the home page and then opens a news post
- **THEN** neither page shows spiders, bats, the ghost, the pumpkin or the weather
- **AND** the home page shows its usual pictures, in their usual size, its subline and its usual title
- **AND** the accent color and the theme stay as they were
- **AND** the switch is still shown in its corner, turned off

#### Scenario: Turning decorations on again
- **WHEN** the visitor turns Spooky mode on again
- **THEN** the decorations of the page and the Halloween posters come back

### Requirement: Reduced motion during the season

When the visitor's system asks for reduced motion, the seasonal decorations SHALL NOT move: nothing walks, flies, blows, swings or flickers, and no lightning is shown. The webs, the resting and hanging spiders, the pumpkin, the moon and the fog SHALL stay visible and still.

#### Scenario: Reduced motion on the home page
- **WHEN** a visitor whose system asks for reduced motion opens the home page during the season
- **THEN** no spider walks, no bat flies, no leaf blows and the pumpkin glows steadily
- **AND** the webs, the pumpkin, the moon and the fog are shown

### Requirement: Decorations stay out of the way

Seasonal decorations SHALL NOT take clicks, taps or keyboard focus away from the page, except where a visitor clicks a spider, a spider's speech bubble, the ghost or the pumpkin itself. Text under the fog SHALL stay readable, and every decoration SHALL be visible and readable in the light and in the dark theme. Decorations SHALL pause while the browser tab is hidden.

#### Scenario: Clicking a button under the fog
- **WHEN** a visitor clicks a link or button in the part of the window covered by fog
- **THEN** the link or button reacts as without the fog

#### Scenario: Light theme
- **WHEN** a visitor who picked the light theme opens the home page during the season
- **THEN** the spiders, bats, ghost, pumpkin, moon and fog are visible against the light background

### Requirement: Halloween look of the home page

During the Halloween season, while Spooky mode is on, the home page SHALL show only the Halloween posters in its gallery, larger than the usual pictures, SHALL leave out the subline under the tagline, because every poster carries one, SHALL show its title full of blood that runs down from its letters, and SHALL use a pumpkin accent color. Every page of the site SHALL show a pumpkin favicon.

#### Scenario: Halloween posters
- **WHEN** a visitor opens the home page during the season
- **THEN** one of the Halloween posters is shown, larger than the usual pictures, with its slogan such as "I see dead keywords."
- **AND** no subline is shown under the tagline

#### Scenario: Bloody title
- **WHEN** a visitor looks at the home page during the season
- **THEN** the title "RobotCode" is blood red, and blood runs down from where its letters stand on the baseline
- **AND** drops gather at the end of a trace and fall, and the trace stays and dries darker instead of vanishing
- **AND** the traces end above the tagline

#### Scenario: Accent and favicon
- **WHEN** a visitor opens the home page during the season
- **THEN** the accent color of its buttons and links is pumpkin orange and the browser tab shows the pumpkin favicon

#### Scenario: Favicon on a guide
- **WHEN** the visitor then opens a guide
- **THEN** the browser tab still shows the pumpkin favicon and the guide keeps its usual accent color

### Requirement: Halloween creatures on the home page

During the Halloween season the home page SHALL show spider webs in the top right corner of the window above the hero and in a corner of a band, a spider hanging from the hero web on its thread, a spider resting in the band web, walking robot spiders whose head is the Robot Framework face and whose legs step like a spider's, bats flying across now and then, and a ghost that now and then peeks out from behind a block of the page and hides again.

#### Scenario: Hanging spider
- **WHEN** the pointer comes close to the hanging spider
- **THEN** the spider climbs up its thread
- **AND** it lets itself down again after the pointer has left

#### Scenario: Walking spider meets the pointer
- **WHEN** the pointer comes close to a walking spider
- **THEN** the spider stops for a moment

#### Scenario: Ghost
- **WHEN** a visitor stays on the home page for a while
- **THEN** a ghost peeks out from behind a block, looks around and hides behind it again
- **AND** it peeks out in the upper two thirds of the window, where the fog does not hide it
- **AND** it never hides behind a block that it would show through, such as the hero picture with its transparent parts

### Requirement: Floating pumpkin

During the Halloween season the home page and the news pages SHALL show a pumpkin with the Robot Framework face carved in that glows like a candle inside. The pumpkin SHALL float in one of the two lower corners of the window, chosen at random on each page load, and SHALL stay in that corner while the page scrolls.

#### Scenario: Scrolling
- **WHEN** a visitor scrolls the home page
- **THEN** the pumpkin stays in its lower corner of the window

#### Scenario: Corner
- **WHEN** a visitor loads the home page several times
- **THEN** the pumpkin appears sometimes in the lower left and sometimes in the lower right corner

### Requirement: Halloween weather on the home page

During the Halloween season the home page SHALL show fog drifting and slowly billowing along the bottom of the window, the moon behind the hero's gallery picture, unless that picture shows its own moon, with clouds passing in front of it in a sky as wide as the window, gusts of wind that blow leaves across the page and move the hanging spider, the webs and the pumpkin's light, and lightning now and then that lights the sky of the whole hero. A lightning SHALL consist of at most two soft pulses.

#### Scenario: Gust of wind
- **WHEN** a gust of wind blows across the home page
- **THEN** leaves fly across the page and the hanging spider swings

#### Scenario: Lightning
- **WHEN** lightning is shown
- **THEN** the sky of the hero brightens at most twice and softly

#### Scenario: Poster with a moon
- **WHEN** the gallery shows a Halloween poster with a moon of its own
- **THEN** the moon of the sky fades out until the gallery shows a poster without one

#### Scenario: Wide window
- **WHEN** a visitor opens the home page in a window much wider than the page content
- **THEN** the hero web hangs in the top right corner of the window
- **AND** the moon's glow, the clouds and the lightning show no edges inside the window

### Requirement: Treats

During the Halloween season, clicking a walking spider, the hanging spider, the resting spider, the ghost or the pumpkin SHALL show a short RobotCode tip as a treat, and every tip SHALL be true for the RobotCode release the site documents. A clicked walking spider SHALL run off the screen, and the pumpkin's tip SHALL appear where it does not cover the pumpkin. Typing "boo" on the home page or a news page SHALL send a swarm of bats.

#### Scenario: Catching a walking spider
- **WHEN** a visitor clicks a walking spider
- **THEN** a tip such as "`robotcode discover tests` lists every test of your project without running it." appears
- **AND** the spider runs off the screen

#### Scenario: Pumpkin treat
- **WHEN** a visitor clicks the pumpkin
- **THEN** its light flares up and a tip appears above the pumpkin

#### Scenario: Boo
- **WHEN** a visitor types "boo" on the home page outside a text field
- **THEN** a swarm of bats flies across the page

#### Scenario: Boo hint
- **WHEN** a visitor with a mouse points at the pumpkin on the home page or a news page
- **THEN** a flickering neon sign "type boo" lights up above the pumpkin
- **AND** it goes out when the pointer leaves the pumpkin or the pumpkin is clicked

#### Scenario: Boo after picking a theme
- **WHEN** a visitor has just picked a theme in the theme selector and types "boo"
- **THEN** bats fly across the page

### Requirement: Spiders ask for a poke

During the Halloween season the home page and the news pages SHALL now and then show a spider saying "Trick or treat? Poke me!" in a speech bubble next to it, for about six seconds: first about five seconds after the page opens, then about every 15 seconds, until the visitor has got a treat on the page. The hanging spider, the resting spider and the walking spiders SHALL take turns. With reduced motion no spider SHALL ask.

#### Scenario: First invitation
- **WHEN** a visitor stays on the home page or a news post for about five seconds without clicking a creature
- **THEN** a spider in the window says "Trick or treat? Poke me!" in a speech bubble next to it
- **AND** the bubble disappears after about six seconds

#### Scenario: Taking turns
- **WHEN** the visitor stays on the home page for a minute, with the hanging and the resting spider in the window
- **THEN** the hanging spider, the resting spider and a walking spider ask in turn, about every 15 seconds

#### Scenario: Walking spider asks
- **WHEN** it is a walking spider's turn
- **THEN** the spider stops while its bubble is shown and walks on afterwards

#### Scenario: Spider out of view
- **WHEN** the spider whose turn it is is not in the window, such as the hanging spider after the visitor scrolled down
- **THEN** the next spider in the window asks instead

#### Scenario: Poking the bubble
- **WHEN** the visitor clicks the speech bubble
- **THEN** its spider reacts as when it is clicked, and a treat appears

#### Scenario: After a treat
- **WHEN** the visitor clicks a spider, the ghost or the pumpkin and gets a treat
- **THEN** a speech bubble shown at that moment disappears
- **AND** no spider asks again on that page

#### Scenario: Reduced motion
- **WHEN** a visitor whose system asks for reduced motion stays on the home page
- **THEN** no spider asks

### Requirement: Lightning bolts

During the Halloween season the home page and the news pages SHALL now and then show a jagged lightning bolt in the sky of the hero or at the top of the page, behind the page content, with a strong flash, about once or twice a minute. With reduced motion no bolt SHALL be shown.

#### Scenario: Lightning bolt
- **WHEN** a visitor stays on the home page for a while
- **THEN** a lightning bolt strikes in the sky of the hero and the sky lights up

### Requirement: Sound

During the Halloween season the home page and the news pages SHALL offer a switch next to the "Spooky mode" switch that turns all sound off and on. Sound SHALL be on until the visitor turns it off, SHALL start as soon as the browser allows it, and SHALL be remembered. While it and Spooky mode are on, thunder SHALL follow a lightning bolt, a far rumble a soft lightning, walking spiders SHALL patter, the ghost SHALL boo, and clicked spiders and the egg sac SHALL make a short sound.

#### Scenario: First visit
- **WHEN** a visitor opens the home page during the season for the first time and clicks on the page
- **THEN** the sound switch shows sound on, and sound and music start

#### Scenario: Following a link
- **WHEN** sound plays on the home page and the visitor follows a link to a news post
- **THEN** sound and music go on there without another click, where the browser allows it

#### Scenario: Sound off
- **WHEN** a visitor turns sound off
- **THEN** no sound and no music plays, also on other pages and on later visits

#### Scenario: Thunder
- **WHEN** sound is on and a lightning bolt strikes
- **THEN** thunder rolls a moment later

#### Scenario: Spider sound
- **WHEN** sound is on and a visitor clicks a spider
- **THEN** the spider scurries off with a patter and a squeak

#### Scenario: Walking patter
- **WHEN** sound is on and a robot spider walks across the window
- **THEN** its steps patter softly from the side of the window where it walks

#### Scenario: Ghost boo
- **WHEN** sound is on and the ghost peeks out
- **THEN** it says "boooo", and louder when a visitor clicks it

#### Scenario: Spooky mode off
- **WHEN** a visitor turns Spooky mode off
- **THEN** no sound plays and the sound switch is hidden

### Requirement: Sound hint

While sound is on but the browser holds it back until a click, the pages with decorations SHALL show a hint above the switches to click anywhere for sound, on touch screens to tap, and SHALL hide it once sound plays, while sound is off and while Spooky mode is off.

#### Scenario: Direct visit
- **WHEN** a visitor with sound on opens a news post from a shared link
- **THEN** "Click anywhere for sound" shows above the switches
- **AND** it disappears with the first click, when sound and music start

#### Scenario: Page change
- **WHEN** sound plays and the visitor follows a link of the site to a page where the browser lets it go on
- **THEN** no hint shows

### Requirement: Music box

During the Halloween season the home page and the news pages SHALL offer a music switch beside the sound switch for a music box tune, made in the browser, that plays in a loop while sound is on. Music SHALL be on until the visitor turns it off, and the choice SHALL be remembered; with sound off, the music switch SHALL turn sound and music on. The music SHALL pause while the tab is hidden, SHALL stop while Spooky mode is off, and SHALL become quieter while thunder rolls.

#### Scenario: Music off
- **WHEN** a visitor turns the music off
- **THEN** the music stops and stays off on other pages and on later visits, while the sounds go on

#### Scenario: Sound back on
- **WHEN** a visitor who turned the music off turns sound off and on again
- **THEN** the sounds come back and the music stays off

#### Scenario: Music with sound off
- **WHEN** a visitor with sound off turns the music on
- **THEN** sound and music turn on and the music box fades in

#### Scenario: Thunder over music
- **WHEN** thunder rolls while the music plays
- **THEN** the music becomes quieter until the thunder fades

### Requirement: Egg sac in the corner web

During the Halloween season the web in the top right corner of the window on the home page and the news pages SHALL hold an egg sac in which something stirs now and then. Clicking the egg sac SHALL burst it: three to five small robot spiders hatch from it and run off the page, and the sac grows again within half a minute. While it grows, clicking it SHALL hatch nothing. With reduced motion the egg sac SHALL be shown and SHALL hatch nothing.

#### Scenario: Bursting the egg sac
- **WHEN** a visitor clicks the egg sac
- **THEN** three to five small spiders scatter from it and run off the page
- **AND** the egg sac is gone and grows again within half a minute

#### Scenario: Growing egg sac
- **WHEN** a visitor clicks the egg sac while it grows again
- **THEN** no spiders hatch

### Requirement: Halloween on news pages

During the Halloween season the news pages SHALL show the decorations of the home page except those of its hero and bands: pumpkins at the date badges, a web at the top left of the page and the corner web with the hanging spider and the egg sac, walking spiders, bats, the ghost behind the screenshots and code blocks of a post, the moon with clouds and lightning at the top of the page, the fog, the floating pumpkin, sound and music. The text of the posts SHALL stay unchanged.

#### Scenario: News post during the season
- **WHEN** a visitor opens a news post during the season
- **THEN** the page shows the webs, walking spiders, the moon and the fog, the floating pumpkin and the switches
- **AND** the text of the post is the same as outside the season

#### Scenario: Shared link
- **WHEN** a visitor opens the link of a news post, shared on social media, during the season
- **THEN** the post shows the whole Halloween look, and sound and music start with the first click

### Requirement: Guides and reference without decorations

During a season of the site the pages of Getting Started, Guides and Reference SHALL show no seasonal decorations and no switch of the season; only their theme and their favicon follow the season.

#### Scenario: Reading a guide
- **WHEN** a visitor opens `/guides/cli/analyzing-code/` during the Halloween season
- **THEN** the guide shows no spiders, bats, ghost, pumpkin or weather

#### Scenario: Reading a guide in winter
- **WHEN** a visitor opens `/guides/cli/analyzing-code/` during the winter season
- **THEN** the guide shows no snow, lights, ornaments, Santa, elves, fireworks or Festive mode switch

### Requirement: Winter season dates and phases

The site SHALL treat December 1 through January 6, by the visitor's local date, as the winter season, with a Christmas phase through December 26 and a New Year phase from December 27. Whether the season is active, and which phase, SHALL be decided in the visitor's browser on each page load, so that the published site switches without being built again. Outside the season the site SHALL look and behave as it does without seasons.

#### Scenario: First day of the season
- **WHEN** a visitor opens the home page on December 1
- **THEN** the home page shows the Christmas phase of the winter season

#### Scenario: Change of phase
- **WHEN** a visitor opens the home page on December 27, from the same build
- **THEN** the home page shows the New Year phase

#### Scenario: After the season
- **WHEN** a visitor opens the home page on January 7, from the same build
- **THEN** the home page shows no winter decorations and its usual subline, accent color, title and favicon

### Requirement: Winter season preview

Adding `season=christmas` or `season=newyear` to the query of a page address SHALL show that phase of the winter season on that page on any day. Adding `countdown=<seconds>` to a New Year preview SHALL set the page's clock to that many seconds before midnight of New Year's Eve, so that the countdown can be checked before December 31.

#### Scenario: Preview in summer
- **WHEN** a visitor opens `/?season=christmas` in July
- **THEN** the home page shows the Christmas phase of the winter season

#### Scenario: Countdown preview
- **WHEN** a visitor opens `/?season=newyear&countdown=20`
- **THEN** the countdown shows 20 seconds to midnight and counts down to the new year

### Requirement: Dark theme during the winter season

During the winter season, every page SHALL use the dark theme for a visitor who has not picked the light or the dark theme. A visitor who picked the light or the dark theme SHALL keep that theme.

#### Scenario: Light system, no choice
- **WHEN** a visitor whose system prefers light colors and who never picked a theme opens a guide during the winter season
- **THEN** the guide is shown in the dark theme, without first showing the light theme

### Requirement: Winter favicon

During the winter season every page of the site SHALL show a winter favicon.

#### Scenario: Favicon on a guide
- **WHEN** a visitor opens a guide during the winter season
- **THEN** the browser tab shows the winter favicon and the guide keeps its usual accent color

### Requirement: Festive mode switch

During the winter season every page with decorations SHALL show a small "Festive mode" switch in a lower corner of the window, also while the decorations are off. Festive mode SHALL be on until the visitor turns it off, and SHALL be remembered apart from Spooky mode. Turning it off SHALL remove every winter decoration and sound at once and give the home page its usual pictures, subline, title and accent, on all pages and later visits, until it is turned on again.

#### Scenario: Turning decorations off
- **WHEN** a visitor turns Festive mode off on the home page and then opens a news post
- **THEN** neither page shows snow, lights, ornaments, Santa, elves or fireworks, and no sound plays
- **AND** the home page shows its usual pictures, subline, title and accent color
- **AND** the switch is still shown in its corner, turned off

#### Scenario: Spooky mode was turned off at Halloween
- **WHEN** a visitor who turned Spooky mode off in October opens the home page in December
- **THEN** the home page shows the winter season with Festive mode on

### Requirement: Winter look of the home page

During the winter season, while Festive mode is on, the home page SHALL use a gold accent color, show its title in ice blue and show in its gallery only the posters of the current phase, larger than the usual pictures and without the subline under the tagline, because every poster carries one.

#### Scenario: Christmas posters
- **WHEN** a visitor opens the home page on December 26
- **THEN** one of the Christmas posters is shown, larger than the usual pictures, with its slogan
- **AND** the next button switches only between the Christmas posters, and no subline is shown under the tagline

#### Scenario: New Year posters
- **WHEN** a visitor opens the home page on December 27, from the same build
- **THEN** the gallery holds only the New Year posters and none of the Christmas posters

#### Scenario: Gold accent
- **WHEN** a visitor opens the home page during the winter season and then a guide
- **THEN** the buttons and links of the home page are gold, and the guide keeps its usual accent color

### Requirement: Falling snow

During the winter season the home page and the news pages SHALL show snow falling: small flakes behind the page content and larger ones, with a big crystal now and then, in front of it. Every 20 to 30 seconds a gust of wind SHALL blow the snow sideways.

#### Scenario: Snow in front and behind
- **WHEN** a visitor opens the home page during the winter season
- **THEN** small flakes fall behind the text of the hero and larger flakes fall in front of it

#### Scenario: Gust of wind
- **WHEN** a gust of wind blows across the home page
- **THEN** the falling snow drifts sideways and powder blows off the snow that lies on things

### Requirement: Snow that settles

Some of the falling snow SHALL settle and stay: on the letters of the home page title where they are flat enough to hold it, on the news badge, the action buttons, the gallery picture and the demo windows of the home page, on the title, screenshots and code blocks of a news post, and in a drift along the bottom of the window. A page SHALL open with some snow already lying.

#### Scenario: Snow on the title
- **WHEN** a visitor looks at the home page title during the winter season
- **THEN** snow lies on the flat tops of its letters and follows their round tops, and none lies on steep sides

#### Scenario: Opening a page
- **WHEN** a visitor opens the home page during the winter season
- **THEN** snow already lies on the title, the buttons, the picture and along the bottom of the window

### Requirement: Growing snowdrift

While a page with decorations is shown, the drift along the bottom of the window SHALL slowly grow from a low drift to about half the window's height in about an hour, and then stop growing. Now and then a gust SHALL blow it into snowdrifts. The elves SHALL always walk on its surface; presents and charms in it SHALL slowly be snowed in. Adding `snowfall=<minutes>` to a winter preview SHALL open the page with the drift as deep as after that many minutes.

#### Scenario: Snowed in
- **WHEN** a visitor leaves the home page open for about an hour during the winter season
- **THEN** snow covers about the lower half of the window
- **AND** the Festive mode switch and the sound switches stay visible above it

#### Scenario: Snowdrifts from a gust
- **WHEN** a gust of wind blows across a deep drift
- **THEN** snow moves with the wind and piles up in drifts that stay until the next gust

#### Scenario: Elves on deep snow
- **WHEN** an elf walks along a deep drift
- **THEN** it walks on the surface of the snow, over the drifts, and buries its present there
- **AND** a present that the snow has covered completely is gone, and the elves bury new ones

#### Scenario: Snowfall preview
- **WHEN** a visitor opens `/?season=christmas&snowfall=60`
- **THEN** the drift is as deep as after the page had been open for an hour

### Requirement: Winter night sky

During the winter season the hero of the home page and the top of the news pages SHALL show a night sky: night blue in the dark theme and pale winter blue in the light theme, with stars in the dark theme, the moon behind the gallery picture unless the poster shows a moon of its own, and now and then a shooting star.

#### Scenario: Poster with a moon
- **WHEN** the gallery shows a poster with a moon of its own
- **THEN** the moon of the sky fades out until the gallery shows a poster without one

### Requirement: Fairy lights and ornaments

During the winter season the top of the hero and of the news pages SHALL show fairy lights that hang in swags, twinkle, and swing in the wind and when the pointer brushes a wire. They SHALL end on a snowy fir branch in the top right corner with ornaments on threads: a ball with the Robot Framework face, other balls, a star, a candy cane and an icicle. The home page SHALL show a second branch in a band.

#### Scenario: Brushing an ornament
- **WHEN** the pointer moves across an ornament or a wire of the lights
- **THEN** it swings and comes to rest again

#### Scenario: Clicking an ornament
- **WHEN** a visitor clicks an ornament
- **THEN** it spins and sparkles

### Requirement: Robot elves and Santa

The elves of the winter season SHALL be small robots with the Robot Framework face, a red cap and a green tunic, and Santa SHALL have the Robot Framework face under his red cap, above a white beard.

#### Scenario: Looking at an elf
- **WHEN** an elf walks along the snowdrift
- **THEN** it has the Robot Framework face under a red cap

### Requirement: Santa in his sleigh

During the Christmas phase Santa SHALL fly across the window in his sleigh with three reindeer every 40 to 70 seconds, the first time about ten seconds after a page opens, leaving a trail of sparkles, and drop a present that lands in the snowdrift. Clicking him SHALL show "Ho ho ho!" and drop a present if he has not dropped one yet.

#### Scenario: Santa flies across
- **WHEN** a visitor stays on the home page for a minute during the Christmas phase
- **THEN** Santa flies across the window and a present falls from his sleigh into the snowdrift

#### Scenario: Clicking Santa
- **WHEN** a visitor clicks Santa before he has dropped a present
- **THEN** "Ho ho ho!" shows next to him and a present falls into the snowdrift

### Requirement: Calling Santa

Typing "ho ho ho" on the home page or a news page outside a text field SHALL call Santa in the Christmas phase; in the New Year phase it SHALL show that Santa is on holiday until next Christmas.

#### Scenario: Ho ho ho
- **WHEN** a visitor types "ho ho ho" on the home page during the Christmas phase
- **THEN** Santa flies across the window

#### Scenario: Santa on holiday
- **WHEN** a visitor types "ho ho ho" during the New Year phase
- **THEN** a bubble says that Santa is on holiday until next Christmas, and no sleigh flies

### Requirement: Elves and presents

During the Christmas phase an elf SHALL wrap presents on top of a demo window of the home page, or of a screenshot or code block of a news post, and hide each behind it, where a part peeks out; with three hidden it SHALL nap until one is found. Every 20 to 30 seconds an elf SHALL walk along the snowdrift and bury a present. A page SHALL open with one present hidden and one in the drift.

#### Scenario: Wrapping and hiding
- **WHEN** a visitor watches the elf on the demo window
- **THEN** it wraps a box in paper, ties a ribbon and a bow, carries the present to the edge and hides it behind the window

#### Scenario: Startled elf
- **WHEN** a visitor clicks a walking elf that carries a present
- **THEN** the elf drops the present, which lands in the snowdrift, and runs off

### Requirement: Elves build a snowman

Now and then three elves SHALL build a snowman in the drift: they roll its three balls through the snow, which leaves a track, stack them, and give it coal eyes and buttons, a carrot nose, twig arms, a scarf and a hat, a red cap in the Christmas phase and a top hat in the New Year phase. The snowman SHALL stay until the growing drift has snowed it in; then the elves SHALL build a new one. Clicked, it SHALL wave and say something.

#### Scenario: Building a snowman
- **WHEN** a visitor watches the drift on the home page for a while during the winter season
- **THEN** three elves roll balls through the snow, leaving a track, stack them and dress the snowman
- **AND** they leave it standing in the drift

#### Scenario: Snowman at New Year
- **WHEN** the elves build a snowman during the New Year phase
- **THEN** it wears a top hat instead of the red cap

#### Scenario: Clicking the snowman
- **WHEN** a visitor clicks the snowman
- **THEN** it waves a twig arm and says something, and no tip opens

#### Scenario: Snowed-in snowman
- **WHEN** the growing drift has covered the snowman
- **THEN** it is gone, and the elves later build a new one

### Requirement: Presents and lucky charms open with a tip

Clicking a hidden or buried present SHALL open it and show a short RobotCode tip that is true for the documented release; clicking a lucky charm SHALL show such a tip with good luck for the new year. A found present or charm SHALL disappear after it opens.

#### Scenario: Finding a present
- **WHEN** a visitor clicks the corner of a present that peeks out from behind a demo window
- **THEN** the present comes out, its lid flies off and a tip such as "`robotcode discover tests` lists every test of your project without running it." appears

#### Scenario: Finding a lucky charm
- **WHEN** a visitor clicks a horseshoe in the snowdrift during the New Year phase
- **THEN** it sparkles and a tip appears under "Good luck in <year>!"

### Requirement: New Year fireworks

During the New Year phase the elves SHALL now and then carry a rocket instead of a present, plant it in the snowdrift, light it, step back and cover their ears, and the rocket SHALL burst in the sky behind the page content. Rockets SHALL also rise on their own every 10 to 18 seconds. Typing the new year, such as "2027", outside a text field SHALL light a volley of rockets.

#### Scenario: Rocket elf
- **WHEN** an elf with a rocket walks along the snowdrift
- **THEN** it plants the rocket, lights it, steps back with its hands over its ears, and the rocket bursts behind the hero

#### Scenario: Typing the year
- **WHEN** a visitor types the new year on the home page during the New Year phase
- **THEN** a volley of rockets bursts in the sky

### Requirement: Lucky charms

During the New Year phase the elves SHALL hide lucky charms instead of presents: a four-leaf clover, a horseshoe or a ladybird, which the elf on the demo window polishes until it shines instead of wrapping it.

#### Scenario: Polishing a charm
- **WHEN** a visitor watches the elf on the demo window during the New Year phase
- **THEN** it polishes a lucky charm until it sparkles and hides it behind the window

### Requirement: Countdown to midnight

On December 31 the home page and the news pages SHALL show a countdown to the visitor's local midnight under the fairy lights. The last ten seconds SHALL count down big in the middle of the window, followed by "Happy <year>!" and about 25 seconds of more fireworks.

#### Scenario: New Year's Eve
- **WHEN** a visitor opens the home page at 23:00 on December 31
- **THEN** "01:00:00 until <year>" shows under the fairy lights and counts down

#### Scenario: Midnight
- **WHEN** the visitor's clock reaches midnight while the home page is open
- **THEN** the last ten seconds count down big, then "Happy <year>!" shows and many rockets burst

### Requirement: Winter sound switches

During the winter season the home page and the news pages SHALL offer a sound switch and a music switch beside the Festive mode switch, both on until the visitor turns them off, remembered apart from the Halloween switches, and started with the first click, tap or key press where the browser requires one; until then a hint SHALL ask to click or tap anywhere for sound.

#### Scenario: First visit
- **WHEN** a visitor opens the home page during the winter season for the first time and clicks on the page
- **THEN** the sound switch shows sound on, and sound and music start

### Requirement: Winter sounds

While sound and Festive mode are on, sleigh bells SHALL ring while Santa flies, an ornament SHALL ting when clicked, wrapping paper SHALL rustle, a clicked elf SHALL giggle, a clicked Santa SHALL say "ho ho ho", a found present or charm SHALL chime, and rockets SHALL whistle and burst with a soft bang.

#### Scenario: Sleigh bells
- **WHEN** sound is on and Santa flies across the window
- **THEN** sleigh bells ring from the side of the window where the sleigh is

#### Scenario: Fireworks
- **WHEN** sound is on and a rocket bursts during the New Year phase
- **THEN** a whistle rises and a soft bang follows

### Requirement: Winter music box

The music switch SHALL play a music box made in the browser: public-domain Christmas carols during the Christmas phase and Auld Lang Syne during the New Year phase. It SHALL pause while the tab is hidden and stop while Festive mode or sound is off.

#### Scenario: New Year tune
- **WHEN** music plays on the home page during the New Year phase
- **THEN** the music box plays Auld Lang Syne

### Requirement: Winter season on news pages

During the winter season the news pages SHALL show the winter decorations of the home page except those of its hero and bands: the night sky, the lights and the fir branch at the top of the page, the falling and settling snow, a post title in ice blue, Santa or the fireworks, the elves, the countdown, sound and music. The text of the posts SHALL stay unchanged.

#### Scenario: Shared post
- **WHEN** a visitor opens a news post from a shared link during the winter season
- **THEN** the post shows snow, the lights, the branch, the elves and the switches, and its text is the same as outside the season

### Requirement: Reduced motion in the winter season

When the visitor's system asks for reduced motion, the winter decorations SHALL NOT move: no snow falls, nothing flies, walks, swings or bursts, and the countdown does not animate. The snow that lies, the lights, the ornaments, the elf on the demo window, a finished snowman and the presents and charms already there SHALL stay visible, and a found one SHALL still open with its tip.

#### Scenario: Reduced motion on the home page
- **WHEN** a visitor whose system asks for reduced motion opens the home page during the winter season
- **THEN** no snow falls and Santa does not fly
- **AND** snow lies on the title and the lights glow steadily
- **AND** clicking a present opens it with a tip

### Requirement: Winter decorations stay out of the way

Winter decorations SHALL NOT take clicks, taps or keyboard focus away from the page, except where a visitor clicks an ornament, Santa, an elf, the snowman, a present or a charm. Snow lying on buttons, the badge and frames SHALL sit on their top edge and leave their text readable. Every decoration SHALL be visible in the light and the dark theme and SHALL pause while the tab is hidden.

#### Scenario: Clicking a snowy button
- **WHEN** a visitor clicks the Get Started button with snow on it
- **THEN** the button reacts as without the snow

#### Scenario: Light theme
- **WHEN** a visitor who picked the light theme opens the home page during the winter season
- **THEN** the falling snow, the snow that lies, the lights, Santa and the elves are visible against the light background
