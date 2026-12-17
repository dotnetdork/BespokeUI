'use strict';
// The launcher starts as a fresh install does, and draws its main parts.
module.exports = async (base, { scenario, ok }) => {
  await scenario('Fresh install, empty config.js', base, {}, async ({ page }) => {
    const tiles = await page.$$eval('#rows .tile', (els) => els.length);
    ok(tiles > 0, 'app and input tiles drawn (' + tiles + ')');
    const clock = (await page.textContent('#clock')).trim();
    ok(/^\d{1,2}:\d\d(AM|PM)$/.test(clock), 'clock shows the time: ' + clock);
    const weather = (await page.textContent('#weather')).trim();
    ok(weather !== '', 'weather shown: ' + weather);
  });
};
