# Using BespokeUI

## The screen

The clock is at the top left and the weather at the top right: the temperature, today's
high and low, and the chance of rain when it's 20% or more.

Below that are three rows, each scrolling on its own. **Inputs** has a tile for each HDMI
port with a device on it, in that device's colors and logo, then any more devices the TV
sees behind a port (a receiver and what's plugged into it, say), then the TV's other
inputs. LG's All inputs picker is left out. A device the TV can't find is marked Missing.
**Apps** has everything that isn't LG's own, homebrew apps included. **System** has LG's
apps. Which apps show, and their starting order, follow Glasshouse's dashboard (Home, then
Rows and tiles).

If the Pi helper is set up, the bottom corner shows your Nest thermostat and Pi-hole's
numbers for today. The Nest's top line says what it's doing (Heating, Cooling or its mode)
and the bottom line what it's set to.

After 3 minutes untouched, the rows fade away and leave the background, clock and weather.
The first press after that only wakes the screen.

## The remote

Left and right, or the Magic Remote's scroll wheel, move along a row. Up and down move
between rows. To have the wheel move between rows instead, set **Magic Remote wheel** to
**Up and down** in Glasshouse's dashboard, under **Home customisation → Navigation**. That
needs Glasshouse 0.178 or later; with older versions the wheel always moves along the row.
OK opens the tile, and Back returns to the first input. Pointing at a tile selects it
without moving the rows. The number keys 1 to 9 switch HDMI inputs. Each row remembers
where you left it.

## Settings

The gear in the bottom right corner opens Settings. Get there with Down from the rows,
Right from the end of the last row, or by pointing at it.

**Tiles.** Edit layout lets you pick a tile up with OK and move it with the arrows (Back
puts it back); apps can move between Apps and System too. Show/Hide hides tiles or whole
rows. Sort orders tiles A to Z, in your own order, or by how often you use them. Inputs
sets which device is on each port. Automatic guesses it from the port's name on the TV.

**Theme.** Packs picks the background pictures. Rotation sets when the picture changes:
when the launcher opens, once a day, or every 5 or 10 minutes. Animation sets the
background's slow drift (off, transitions only, or a slow, normal or fast drift). Icons
picks the weather, Nest and gear icons. Sound picks a sound pack, then has two switches,
each with a volume (Low, Medium or High; Medium unless you change it):

- **Sound pack**: whose clicks and music play. It starts on the picture pack's own sounds
  (shown by name, and following the pack if you change it); step to Superheroes, Adventure,
  Space, Nature, Cities or Arcade to keep one whatever the pictures are.
- **Navigation sounds**: quiet clicks when you move, open something, or go back.
- **Theme music**: a calm, endless tune in the style of the pack. It starts 3 seconds
  after Home appears (**Starts after** changes that: no wait, 3, 10 or 30 seconds, or
  1 minute) and comes up softly. It stops whenever an app, an input or the screen
  saver is in front. After 50 minutes with no button pressed it winds down (Superheroes
  plays its ending; the others fade slowly) and stops. The next press brings it back.

Superheroes' music is recorded: an intro, a loop and an ending in
`launcher/music/superheroes/`, made with [Strudel](https://strudel.cc) from the code
in `music/superheroes/`. The other packs' music and every pack's clicks are made on the TV
as they play.

**Widgets.** Weather, Nest and Pi-hole each have an on/off switch and a choice of what
they show.

Reset to default, at the bottom, puts every setting back (it keeps how often you've used
each app) and gives you a moment to undo. Credits lists what BespokeUI is built on.

## Your own backgrounds

The theme packs live in `launcher/themes/`, one folder each. Cities, Games, Nature and
Space come empty, ready to fill, so until you add pictures the background is plain. The
pictures go in your own copy of the code: a BespokeUI zip downloaded ready-made has the
packs empty too, so to add some, get the code and build your own
([INSTALL.md](INSTALL.md)).

Superheroes, the pack BespokeUI starts on, comes with its music and clicks but no pictures:
the ones it was made with aren't ours to share. To give it pictures, make it a pack of your
own: a `launcher/themes/superheroes/` folder with a `theme.js` (id `superheroes`), and
`'superheroes'` in `packs`. Yours then takes its place. That folder is kept out of git.

1. Put your pictures in the pack's folder as 1920×1080 JPEGs, for example
   `launcher/themes/nature/lake.jpg`.
2. List them in that folder's `theme.js`, without the `.jpg`:
   `pictures: ['lake', 'forest', 'mountains']`.
3. Build and upload again ([INSTALL.md](INSTALL.md#5-put-it-on-the-tv)), then pick the pack
   in Settings, Theme, Packs.

`change` in `theme.js` sets how one picture turns into the next: `'fade'` for a plain
crossfade, or `'punch'` for a quick zoom with a flash. `sound` picks the pack's music and
clicks: `'heroic'`, `'adventure'`, `'cosmic'`, `'nature'`, `'city'` or `'arcade'`. Without it, the five
packs that come with BespokeUI each have their own, and other packs get `'cosmic'`.

For a pack of your own, copy one of the folders, give it a new `id` and `name` in its
`theme.js`, and add the folder's name to `packs` in `launcher/config.js`, for example
`packs: ['family']`. Folder names use lowercase letters, digits and dashes.

Only use pictures you have the rights to if you share your copy. Keep the rest out of git
by listing their folder in `.gitignore`.
