# Credits

BespokeUI exists because of these projects and the people behind them.

## Getting the TV open

- **[dejavuln-autoroot](https://github.com/throwaway96/dejavuln-autoroot)** by throwaway96
  (AGPL-3.0) rooted my TV. It uses the DejaVuln exploit found by jcxdev, and installs the
  Homebrew Channel. BespokeUI doesn't include any of its code.
- **[webOS Homebrew Channel](https://github.com/webosbrew/webos-homebrew-channel)** (MIT),
  built mainly by Informatic (Piotr Dobrowolski) and throwaway96, with the webosbrew
  community. It's how homebrew gets onto the TV and keeps root after a restart.
- **[Glasshouse](https://github.com/rorygallagher2024/glasshouse)** by Rory Gallagher
  (MIT) runs on the TV and lets a custom launcher replace LG's Home screen. BespokeUI started
  from Glasshouse's example launcher; its MIT notice is in
  [launcher/LICENSE-example-launcher.txt](launcher/LICENSE-example-launcher.txt). The
  preview (`dev/serve.py`) loads Glasshouse's `home-kit.js` from its repo.

## In the launcher

| What | Used for | License |
|---|---|---|
| [Open-Meteo](https://open-meteo.com/) | Weather data | CC BY 4.0 |
| [Lightkeeper](https://github.com/chiotas/lightkeeper) by Francesco Gola | The device logo pictures in `launcher/logos/` and the rules that guess a device from its port name | MIT ([notice](launcher/logos/LICENSE-lightkeeper.txt)) |
| [Jost](https://github.com/indestructible-type/Jost) | Clock and headings | SIL OFL 1.1 ([notice](launcher/fonts/OFL-Jost.txt)) |
| [Figtree](https://github.com/erikdkennedy/figtree) | Everything else | SIL OFL 1.1 ([notice](launcher/fonts/OFL-Figtree.txt)) |
| [Lucide](https://lucide.dev/) | Interface icons | ISC ([notice](launcher/logos/LICENSE-lucide.txt)) |
| [Phosphor Icons](https://phosphoricons.com/) | Interface and device icons | MIT ([notice](launcher/logos/LICENSE-phosphor.txt)) |
| [Material Symbols](https://fonts.google.com/icons) | Interface icons | Apache 2.0 ([notice](launcher/logos/LICENSE-material-symbols.txt)) |
| [Material Design Icons](https://pictogrammers.com/library/mdi/) | Interface icons | Apache 2.0 ([notice](launcher/logos/LICENSE-material-design-icons.txt)) |
| [Simple Icons](https://simpleicons.org/) | Brand logos on device tiles | CC0 |
| [TweetNaCl.js](https://github.com/dchest/tweetnacl-js) 1.0.3 by Dmitry Chestnykh and Devi Mandiri | Opening the Pi helper's sealed answers (only with `helperKey` set) | Unlicense, public domain ([notice](launcher/vendor/tweetnacl/LICENSE.txt)) |
| [VCSL](https://github.com/sgossner/VCSL) (Versilian Community Sample Library) | Harp, timpani, glockenspiel, tom and cymbal in the Superheroes music | CC0 |

Lightkeeper's logo pictures are themselves renders from Wikimedia Commons in the public
domain.

## On the Pi

- **[Pi-hole](https://pi-hole.net/)**: the helper reads its stats through Pi-hole's own API.
- **[matter.js](https://github.com/matter-js/matter.js)** (Apache 2.0), through its
  `matter-server` package, talks to the Nest over Matter on the local network.
- **[PyNaCl](https://github.com/pyca/pynacl)** (Apache 2.0), from the Python Cryptographic
  Authority, with [libsodium](https://libsodium.org/) (ISC) under it, seals the helper's
  answers when it has a key.

## Trademarks

LG and webOS are trademarks of LG Electronics. Google, Google Home and Nest are trademarks
of Google LLC. Pi-hole is a registered trademark of Pi-hole LLC. Device and brand logos
belong to their owners and are shown only to name the device on each input. The Nest
widget's default icon is the Google Home app's icon, shown to name the thermostat; Settings,
Icons has plain thermostat shapes instead. BespokeUI isn't
affiliated with or endorsed by any of them.

## Not included

The Superheroes background pack I use at home is left out of this repo, since the pictures
aren't mine to share. The theme packs here come empty for your own pictures.
