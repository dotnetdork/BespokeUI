// Your own settings. Copy this file to config.js, next to it, and fill that in.
// config.js stays on your computer (git leaves it out) but is installed on the TV.
// With Glasshouse 0.180 or later you can set the place, its unit, plain HTTP and the
// helper's addresses on its dashboard instead (Home > Home customisation > Launcher
// settings), with no build of your own. A value set here wins; null leaves it to the
// dashboard. ES5 only, like the launcher.
window.BESPOKE = {
  // Where the weather is for, in decimal degrees (lat: 40.7128, lon: -74.006).
  // Left null (and not set on the dashboard), Glasshouse's own weather reading is used.
  // fahrenheit: true or false; null is the dashboard's choice, Fahrenheit until changed.
  // With no place set here, only false wins over the dashboard (and only true for plainHttp).
  // plainHttp: older TVs (webOS 3 and some 4) can't reach Open-Meteo over HTTPS. Set it to
  // true to ask over plain HTTP then, which sends these coordinates (your home) unencrypted
  // across the internet. Off (false, or null with the dashboard's left off), those TVs show
  // Glasshouse's weather instead.
  place: { lat: null, lon: null, fahrenheit: null, plainHttp: null },

  // The Pi helper's addresses (docs/HELPER.md), such as 'http://192.168.1.10:8099/indoor'.
  // null leaves it to the dashboard, and without one there that corner widget is left out.
  indoor: null,
  pihole: null,

  // What an HDMI port left on Automatic shows when its name gives no clue: { port: device }.
  // Devices: ps4, ps5, xbox, switch, switch2, firetv, appletv, roku, googletv, pc, mac,
  // steamdeck, laptop, cable, bluray, soundbar. Example: { 1: 'ps5', 2: 'firetv' }
  start: {},

  // Theme packs of your own: their folder names in themes/, besides the ones that come
  // with it (docs/USING.md). Example: ['family', 'holidays']. 'superheroes' here replaces
  // the Superheroes that comes with it, which has no pictures.
  packs: []
};
