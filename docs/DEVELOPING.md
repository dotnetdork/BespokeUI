# Working on BespokeUI

## The one rule: it runs on a 2014 browser

webOS 3 TVs run the launcher in Chromium 38. That means ES5 JavaScript only (`var`,
`function`, no arrow functions, `let`, template strings or classes), and CSS without custom
properties, grid or `gap`. Animations and filters still need their `-webkit-` form. A page
that breaks these rules can stop running entirely on the TV while looking fine on your
computer.

After every change to `launcher/index.html`, run the check:

```sh
py scripts/check-es5.py launcher/index.html
```

It's a rough scan, not a parser, so read what it reports. And look at the change on a real
TV before calling it done.

## Previewing on your computer

`dev/serve.py` stands in for Glasshouse, so you can work without the TV. From the repo
folder:

```sh
py dev/snapshot.py --host <your TV's IP>   # optional, once, with the TV on
py dev/serve.py                            # then open http://localhost:8765/
```

`snapshot.py` only reads from the TV (Glasshouse's port 8080): its app list, icons, the
launcher's saved settings and Glasshouse's weather. It saves them in `dev/snapshot/`, which
git ignores. Without a snapshot, the preview uses a short demo list.

The preview shows the launcher at TV size with Glasshouse's own `home-kit.js`. Opening a
tile only logs it. Settings save to `dev/snapshot/store.json`. The controls under the preview
press Home, cover the launcher the way an app does, change the app list, switch the
weather source, and fake the Nest and Pi-hole (heating, cooling, blocking off, not
answering and so on). Arrows move, Enter is OK, and Backspace or Esc is Back.

If `launcher/config.js` has your helper's address, the preview asks your real helper for
the Nest and Pi-hole numbers.

## What's where

```
launcher/                the launcher; this folder is what gets zipped and uploaded
  index.html             all the code and styles, in one file
  config.example.js      the settings template; copy it to config.js (git ignores that)
  themes/<pack>/         background packs: theme.js plus 1920x1080 JPEGs
  fonts/  logos/         fonts and device logos, with their licenses
scripts/
  build.py               zips launcher/ into dist/bespokeui.zip (--release: a release zip)
  check-es5.py           flags JavaScript and CSS the TV can't run
  deploy.sh              check, build and install on the TV over SSH
dev/                     the preview: serve.py, snapshot.py, preview.html
helper/                  the Pi helper for the Nest and Pi-hole widgets (docs/HELPER.md)
```

Settings that belong to one home (location, helper address, which device is on which port)
live in `config.js`. Settings that shape the launcher are near the top of the `<script>` in
`index.html`:

| Setting | What it is |
|---|---|
| `DEVICE_GROUPS` | The devices an HDMI tile can be: name, tile color, logo and logo width |
| `GUESS` | Rules that guess a device from a port's name on the TV |
| `SYSTEM` | Which app IDs go in the System row |
| `DEFAULT_HIDDEN` | Tiles hidden on first run |
| `IDLE_MIN` | Minutes before the rows fade |

## How it stays light

The TV's processor is slow, so the launcher only does work when something changes. Rows
glide with a small animation loop that runs only while they're moving. The background's
drift is the only full-screen animation; it moves only while the screen is idle and can be
turned off. Rows are rebuilt only when the apps, inputs or layout change. The clock and
weather touch the page only when their text changes, Open-Meteo is asked at most every 30
minutes, and nothing runs while an app or input is on screen.

## Making a release

A release zip holds only what git tracks, so it never carries anyone's `config.js` or
pictures kept out of git. Commit everything, then:

```sh
python3 scripts/build.py --release     # on Windows: py scripts\build.py --release
```

That makes `dist/bespokeui-v<version>.zip`, with the version from `VERSION` in
`index.html`, and prints its SHA-256. `config.example.js` goes in as `config.js`, so a
fresh install starts with the weather from Glasshouse, no Nest or Pi-hole, and the theme
packs empty. The same commit always gives the same zip. Install it on a TV first (in
Glasshouse: Home, Custom, Community launchers, Install from a GitHub link or .zip URL), then
tag the release `v<version>` on GitHub with the zip attached. Glasshouse's community catalog
lists a launcher from its release zip and that SHA-256
([how to submit one](https://github.com/rorygallagher2024/glasshouse-catalog#submitting-your-repository)).
Its card shows `docs/preview.png`, a 1920×1080 picture of a fresh install; take a new one
when the look changes.

## Sending a change

See [CONTRIBUTING.md](../CONTRIBUTING.md).
