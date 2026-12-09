# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Guides and reference without decorations

During a season of the site the pages of Getting Started, Guides and Reference SHALL show no seasonal decorations and no switch of the season; only their theme and their favicon follow the season.

#### Scenario: Reading a guide
- **WHEN** a visitor opens `/guides/cli/analyzing-code/` during the Halloween season
- **THEN** the guide shows no spiders, bats, ghost, pumpkin or weather

#### Scenario: Reading a guide in winter
- **WHEN** a visitor opens `/guides/cli/analyzing-code/` during the winter season
- **THEN** the guide shows no snow, lights, ornaments, Santa, elves, fireworks or Festive mode switch
