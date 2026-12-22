# BespokeUI

A custom Home screen for rooted LG webOS TVs. It runs as a custom launcher in
[Glasshouse](https://github.com/rorygallagher2024/glasshouse) and replaces LG's Home with a
clock, the weather, your inputs and apps, and a couple of widgets for the smart-home gear on
your network.

https://github.com/user-attachments/assets/5fb1cbbe-7c1f-453b-b82b-fa23559ff157

I built it for my own TV, an LG 60UJ7700 from 2017 running webOS 3.9. Its browser engine
dates back to 2014, so the launcher is plain JavaScript and CSS with no frameworks and no
build step.

## What it does

The screen has three rows: your HDMI inputs (with logos for the devices it recognizes), your
apps, and LG's own system apps. You get around with the Magic Remote's pointer, its scroll
wheel or the arrow keys. A clock and the weather sit up top. If you run the small helper on a
Raspberry Pi, your Nest thermostat and Pi-hole stats sit in the bottom corner. Behind it all
is a slowly drifting background from a theme pack you fill with your own pictures.

The gear in the corner opens Settings, where you can rearrange, hide and sort tiles, pick the
background and how often it changes, and turn each widget on or off.

## Getting started

You'll need an LG webOS TV that's rooted, with the Homebrew Channel and Glasshouse
installed. [docs/INSTALL.md](docs/INSTALL.md) walks through the rest. The Nest and Pi-hole
widgets need the Pi helper; everything else works without it.

BespokeUI is made for the latest Glasshouse (0.189). Older versions run it too, with less:
before 0.180 its settings can't be set on Glasshouse's dashboard, only in
`launcher/config.js`; before 0.178 the Magic Remote's wheel works only while the pointer
shows; and before 0.175 there's no weather unless you set a place. It's tested on my
webOS 3.9 TV only. It's written and checked for the older browsers of every TV Glasshouse
runs on, webOS 2 to 11, but webOS 2 is best effort: no one has tried it there yet.

| Doc | What's in it |
|---|---|
| [Install](docs/INSTALL.md) | Rooting, Glasshouse, your settings, putting it on the TV |
| [Using it](docs/USING.md) | The remote, Settings, adding your own backgrounds |
| [The Pi helper](docs/HELPER.md) | Nest (over Matter, no cloud) and Pi-hole stats |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Error codes and what to check |
| [Working on it](docs/DEVELOPING.md) | Previewing on your computer, the old-browser rules |
| [Credits](CREDITS.md) | Everything this is built on, with licenses |

## Tested TVs

From owners' reports in [Does BespokeUI work on your TV?](https://github.com/dotnetdork/BespokeUI/discussions/59).
Yours not listed? A reply there adds it.

| TV | webOS | Browser | Glasshouse | BespokeUI | Result |
|---|---|---|---|---|---|
| LG 60UJ7700 (2017) | 3.9 | Chrome 38 | 0.189 | 0.1.1 (before release) | Works |

## Built on other people's work

This sits on top of a lot of other people's work. throwaway96's
[dejavuln-autoroot](https://github.com/throwaway96/dejavuln-autoroot), using jcxdev's
DejaVuln exploit, roots the TV and installs the
[webOS Homebrew Channel](https://github.com/webosbrew/webos-homebrew-channel), built mainly
by Informatic and throwaway96. Rory Gallagher's Glasshouse is what lets a custom launcher
replace LG's Home screen, and BespokeUI started from its example launcher. The full list is
in [CREDITS.md](CREDITS.md).

BespokeUI isn't affiliated with LG, Google, Nest or Pi-hole.

## License

[Apache 2.0](LICENSE). Use it, change it, fork it, go wild. Just keep the `LICENSE` and
`NOTICE` files with your copy so the credit comes along.

About the name: if you fork it and adjust things, keep calling it BespokeUI and link back
here. If you rework it into a layout that's really your own, give it your own name, and a
"based on BespokeUI" line would be appreciated.

If you're a company and want to use this layout in something, please get in touch with me
first, and maybe consider offering me a job while you're at it. You can find me at
[dotnetdork.dev](https://dotnetdork.dev/).
