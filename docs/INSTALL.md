# Installing BespokeUI

BespokeUI is a custom launcher for Glasshouse, so the TV needs root and Glasshouse first.
After that you install it from Glasshouse's dashboard. Plan on about half an hour if the TV
isn't rooted yet, and a few minutes if it is.

## 1. Root the TV

Rooting is up to you and at your own risk. I used throwaway96's
[dejavuln-autoroot](https://github.com/throwaway96/dejavuln-autoroot), which works on many
webOS TVs whose firmware hasn't been patched. Its README says which ones and how to run it,
and it installs the [Homebrew Channel](https://github.com/webosbrew/webos-homebrew-channel)
for you. Turn off LG's automatic firmware updates afterward, since an update can take root
away.

## 2. Install Glasshouse

Follow Glasshouse's [installation guide](https://rorygallagher2024.github.io/glasshouse/install/).
When it's running, its dashboard opens at `http://<your TV's IP>:8080/` in a browser on the
same network.

### The quick way

In Glasshouse's dashboard, open the Home tab, then Community, and install BespokeUI from the
list. If it isn't listed, install it from a link instead: give it
`https://github.com/dotnetdork/BespokeUI`, the repository's own link rather than the zip's, so
its card reads BespokeUI. Installing from a link needs **Install app from a URL or file**
switched on, on the Apps tab. Then choose BespokeUI under Home, Launchers, and press Home on
the remote.

This way it starts with Glasshouse's weather, plain backgrounds and no Nest or Pi-hole
widgets. With Glasshouse 0.180 or later you can change that on the dashboard: under Home,
Home customisation, Launcher settings, set your weather location (latitude and longitude,
such as `40.7128, -74.006`), Fahrenheit or Celsius, and the Pi helper's addresses
([HELPER.md](HELPER.md)). The launcher picks them up within a few seconds on Glasshouse
0.182 or later, or the next time it starts. Anything on the TV can read these settings, so
put no passwords there. For your own pictures, build it yourself instead (steps 3 to 5).

## 3. Get BespokeUI and add your settings

You need Python 3 on your computer to build the zip. Clone the repo:

```sh
git clone https://github.com/dotnetdork/BespokeUI.git
cd BespokeUI
```

Your own settings can also live in `launcher/config.js`, which git leaves out so they stay
private. What you set there wins over the dashboard's settings; what you leave `null` is left
to them. Make it from the example:

```sh
cp launcher/config.example.js launcher/config.js
```

Then open it and fill in what you want:

- `place`: your latitude and longitude, for the weather. Leave them `null` to use
  Glasshouse's own weather instead. Set `fahrenheit` to `false` for Celsius. Older TVs
  (webOS 3 and some 4) can't reach Open-Meteo over HTTPS and show Glasshouse's weather
  instead. Setting `plainHttp` to `true` lets them ask over plain HTTP, but that sends your
  coordinates unencrypted.
- `indoor` and `pihole`: the Pi helper's addresses, if you set it up
  ([HELPER.md](HELPER.md)). Left `null` (and empty on the dashboard), those widgets stay
  hidden.
- `start`: which device is on which HDMI port, for ports whose names give no clue. You can
  also set this later on the TV, in Settings, Inputs.
- `packs`: background packs of your own, if you make any
  ([USING.md](USING.md#your-own-backgrounds)). Leave it empty to start.

## 4. Add some backgrounds

The theme packs in `launcher/themes/` start out empty, so the background is plain until
you add pictures. [USING.md](USING.md#your-own-backgrounds) shows how. You can do this
later too. It starts on Superheroes, which comes with its music but not its pictures.

## 5. Put it on the TV

Build the zip:

```sh
python3 scripts/build.py     # on Windows: py scripts\build.py
```

That makes `dist/bespokeui.zip`. In Glasshouse's dashboard, go to Home, then Launcher, upload
the zip as a custom launcher and choose it. Press Home on the remote and BespokeUI comes up.

If you have SSH set up to the TV as root, `sh scripts/deploy.sh <ssh-host>` does the same in
one step: it checks the code, builds the zip and installs it through Glasshouse on the TV.

To update later, pull the new code, build again and upload the new zip. Your settings on the
TV are kept by Glasshouse, so they survive updates and power-offs.

## 6. Optional: the Nest and Pi-hole widgets

These read your Nest thermostat and your Pi-hole through a small helper on a Raspberry Pi.
[HELPER.md](HELPER.md) covers setting it up.

## Going back to LG's Home

In Glasshouse's dashboard, go to Home, then Launcher, and pick another launcher or LG's own.
