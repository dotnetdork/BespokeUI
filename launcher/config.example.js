// Your own settings. Copy this file to config.js, next to it, and fill that in.
// config.js stays on your computer (git leaves it out) but is installed on the TV.
// ES5 only, like the launcher.
window.BESPOKE = {
  // Where the weather is for, in decimal degrees (lat: 40.7128, lon: -74.006).
  // Leave them null to use Glasshouse's own weather reading instead.
  // plainHttp: older TVs (webOS 3 and some 4) can't reach Open-Meteo over HTTPS. Set it to
  // true to ask over plain HTTP then, which sends these coordinates (your home) unencrypted
  // across the internet. Left false, those TVs show Glasshouse's weather instead.
  place: { lat: null, lon: null, fahrenheit: true, plainHttp: false },

  // The Pi helper's addresses (docs/HELPER.md), such as 'http://192.168.1.10:8099/indoor'.
  // null leaves that corner widget out.
  indoor: null,
  pihole: null,

  // What an HDMI port left on Automatic shows when its name gives no clue: { port: device }.
  // Devices: ps4, ps5, xbox, switch, switch2, firetv, appletv, roku, googletv, pc, mac,
  // steamdeck, laptop, cable, bluray, soundbar. Example: { 1: 'ps5', 2: 'firetv' }
  start: {},

  // Theme packs of your own: their folder names in themes/, besides the four that come
  // with it (docs/USING.md). Example: ['family', 'holidays']
  packs: []
};
