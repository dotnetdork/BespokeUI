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

The preview serves your own `launcher/config.js`, so it answers only its own pages: open it
at `http://localhost:8765/` (or `127.0.0.1`) in a current browser. Requests from any other
site's page, from another port, or from a browser too old to say where a request came from
are refused with a 403.

The preview shows the launcher at TV size with Glasshouse's own `home-kit.js`: 0.189's
(kit API 7) unless you choose 0.183's (API 6), 0.178's (API 4) or 0.175's (API 3), or the
TV's own once `dev/snapshot.py` has copied it (`--kit` sets which it starts with). The kits
are fetched from Glasshouse's GitHub releases once and checked against a SHA-256 sum. Opening a tile only logs it. Settings save to
`dev/snapshot/store.json`. Arrows move, Enter is OK, and Backspace or Esc is Back.

The controls under the preview:
- **Remote:** Home, and a turn of the Magic Remote's wheel with the pointer hidden, which
  only Glasshouse 0.178 and later pass on (your mouse's wheel over the TV is a turn with
  the pointer showing). Glasshouse's wheel setting, left and right or up and down.
- **TV:** cover the launcher the way an app does, change the app list, fill the System row,
  and have Glasshouse close the launcher behind an app, after 2 minutes as webOS 2 to 6 do
  or after 10 seconds to try it quickly; Home then starts it cold, from what it saved. Load
  ahead starts it again in the background behind an app, as Glasshouse 0.188 and later do
  on webOS 2 to 6: it waits unseen, with no music or picture, until Home. Next to these,
  what the launcher itself has been told: Glasshouse tells it at each heartbeat, every 5
  seconds, so it can lag behind.
- **Devices:** switch an input's device on or off.
- **Weather:** Open-Meteo, Glasshouse's reading for a place in °F or in °C (its kit passes
  no unit), or none; fake the Nest and Pi-hole (heating, cooling, blocking off, not
  answering and so on); and save a weather place on the stand-in for Glasshouse's
  dashboard (Launcher settings, from `launcher/launcher.json`). A place in your
  `launcher/config.js` wins over it, as on the TV; the event log says which was used.
- **Page:** the page at 1920×1080, at 3840×2160, or at 1920×1080 drawn at 2x as on 4K TVs;
  which Glasshouse kit; the launcher's event log (`bespokeLog()`); reload; and the saved
  settings back to the TV's.

If `launcher/config.js` has your helper's address, the preview asks your real helper for
the Nest and Pi-hole numbers.

## What's where

```
launcher/                the launcher; this folder is what gets zipped and uploaded
  index.html             all the code and styles, in one file
  config.example.js      the settings template; copy it to config.js (git ignores that)
  launcher.json          the settings Glasshouse's dashboard offers (0.180 and later)
  themes/<pack>/         background packs: theme.js plus 1920x1080 JPEGs
  fonts/  logos/         fonts and device logos, with their licenses
scripts/
  build.py               zips launcher/ into dist/bespokeui.zip (--release: a release zip)
  check-es5.py           flags JavaScript and CSS the TV can't run
  check-release.py       builds the release zip and checks nothing private is in it
  deploy.sh              check, build and install on the TV over SSH
dev/                     the preview: serve.py, snapshot.py, preview.html
helper/                  the Pi helper for the Nest and Pi-hole widgets (docs/HELPER.md)
tests/                   the checks pull requests run (see below): helper/ and launcher/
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

## Checks on pull requests

Every pull request runs the checks in `.github/workflows/checks.yml`, and one that fails
can't be merged. None of them reach a TV or a Pi, so a fix that passes still needs a look on
a real TV.

| Check | What it catches | Run it yourself |
|---|---|---|
| Code and release | Code the oldest TVs can't run, Python that doesn't parse, a release zip holding a private file or too big for Glasshouse, shell script mistakes | `py scripts/check-es5.py launcher/index.html` and `py scripts/check-release.py` |
| Pi helper | The helper's rules on Python 3.9, 3.11 and 3.13 (the versions Raspberry Pi OS ships): who may read it, how it shares and retries readings, slow or idle connections | `py tests/helper/test_helper.py` |
| Launcher tests | The launcher in headless Chromium against `dev/serve.py`, with config.js, saved settings and every other site faked: it starts, draws its tiles, and the weather rules hold; the preview server refuses requests from other sites | in `tests/launcher`: `npm ci`, `npx playwright install chromium`, then `npm test` |

`check-release.py` builds the zip in a folder of its own, so a release zip already in
`dist/` is left alone. Shell scripts are checked with
[shellcheck](https://www.shellcheck.net/) on GitHub only. The launcher tests take a name to
run just some of them (`node run.js weather`). If you already have Playwright and a Chromium
elsewhere, skip the install and point at them: set `PLAYWRIGHT_MODULE` to the playwright
folder and `CHROMIUM` to the browser.

A fix comes with a test that fails without it, in `tests/helper/` or as a
`tests/launcher/*.test.js` file.

## Sending a change

See [CONTRIBUTING.md](../CONTRIBUTING.md).
