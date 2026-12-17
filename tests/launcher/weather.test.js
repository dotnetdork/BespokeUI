'use strict';
// The weather card: Open-Meteo when a place is set, Glasshouse's reading otherwise or as a
// stand-in, plain HTTP only when plainHttp is on, and no pile of requests when it's slow.
// Open-Meteo and Glasshouse's weather are both faked.

const READING = { current: { temperature_2m: 70.4, weather_code: 0, is_day: 1 },
  daily: { temperature_2m_max: [75], temperature_2m_min: [60], precipitation_probability_max: [0] } };

module.exports = async (base, { scenario, ok }) => {
  function run(name, plainHttp, mode, body) {
    const seen = { https: 0, http: 0 };
    const ctl = { mode, hold: null, release: null };
    if (mode === 'slow') { ctl.mode = 'ok'; ctl.hold = new Promise((r) => { ctl.release = r; }); }
    const place = { lat: 1.5, lon: 2.5, fahrenheit: true };
    if (plainHttp !== undefined) place.plainHttp = plainHttp;
    return scenario(name, base, {
      config: { place },
      time: '2026-12-17T12:00:00',
      route: async (u, route) => {
        if (u.hostname === 'api.open-meteo.com') {
          seen[u.protocol === 'https:' ? 'https' : 'http']++;
          if (ctl.hold) await ctl.hold;
          if (ctl.mode === 'ok' || (ctl.mode === 'httpsfail' && u.protocol === 'http:')) {
            await route.fulfill({ contentType: 'application/json', headers: { 'Access-Control-Allow-Origin': '*' }, body: JSON.stringify(READING) });
          } else {
            await route.abort('failed');
          }
          return true;
        }
        if (u.hostname === 'localhost' && u.pathname === '/api/home/weather') {
          await route.fulfill({ contentType: 'application/json', body: JSON.stringify({ ok: true, condition: 'rainy', temp: 12, unit: 'C', city: 'Test' }) });
          return true;
        }
        return false;
      },
    }, async ({ page }) => {
      const wx = () => page.evaluate(() => {
        const e = document.getElementById('weather');
        return (e.querySelector('.temp') || {}).textContent || '';
      });
      await body({ page, seen, ctl, wx });
    });
  }
  const later = async (page, ms) => { await page.clock.runFor(ms); await page.waitForTimeout(300); };

  await run('HTTPS works', undefined, 'ok', async ({ seen, wx }) => {
    const t = await wx();
    ok(t === '70°F', 'Open-Meteo reading in °F: ' + t);
    ok(seen.http === 0, 'no plain HTTP');
  });
  await run('HTTPS fails, plainHttp left out', undefined, 'fail', async ({ seen, wx }) => {
    const t = await wx();
    ok(seen.http === 0, 'no plain HTTP request (https=' + seen.https + ')');
    ok(t === '12°', 'Glasshouse reading, with no unit letter: ' + t);
  });
  await run('HTTPS fails, plainHttp true', true, 'fail', async ({ seen }) => {
    ok(seen.https === 1 && seen.http === 1, 'falls back to plain HTTP (https=' + seen.https + ' http=' + seen.http + ')');
  });
  await run('plainHttp true: HTTPS is tried again after a plain success', true, 'httpsfail', async ({ page, ctl, seen, wx }) => {
    const t = await wx();
    ok(t === '70°F' && seen.https === 1 && seen.http === 1, 'plain HTTP filled in: ' + t + ' (https=' + seen.https + ' http=' + seen.http + ')');
    ctl.mode = 'ok';
    await later(page, 31 * 60000);
    ok(seen.https === 2 && seen.http === 1, 'next refresh goes over HTTPS (https=' + seen.https + ' http=' + seen.http + ')');
  });
  await run('First load with a slow request', false, 'slow', async ({ page, ctl, wx }) => {
    let t = await wx();
    ok(t === '12°', 'Glasshouse reading while Open-Meteo is slow: ' + t);
    ctl.release(); ctl.hold = null;
    await page.waitForTimeout(500);
    t = await wx();
    ok(t === '70°F', 'Open-Meteo reading once it arrives: ' + t);
  });
  await run('Old reading', false, 'ok', async ({ page, ctl, seen, wx }) => {
    ctl.mode = 'fail';
    await later(page, 31 * 60000);
    let t = await wx();
    ok(t === '70°F' && seen.https === 2, 'after a failed refresh at 31 min, the last reading stays: ' + t + ' (https=' + seen.https + ')');
    await page.clock.runFor(9 * 60000);
    ok(seen.https === 2, 'no retry within 10 minutes (https=' + seen.https + ')');
    await later(page, 86 * 60000);
    t = await wx();
    ok(t === '12°', 'after 2 hours with no newer reading, Glasshouse stands in: ' + t);
    ctl.mode = 'ok';
    await later(page, 11 * 60000);
    t = await wx();
    ok(t === '70°F', 'Open-Meteo back, its reading returns: ' + t);
  });
  await run('Slow refresh', false, 'ok', async ({ page, ctl, seen }) => {
    let release;
    ctl.hold = new Promise((r) => { release = r; });
    await page.clock.runFor(31 * 60000); // a refresh is due, and its request hangs
    await page.clock.runFor(60000); // four more 15-second ticks while it hangs
    ok(seen.https === 2, 'one request at a time while a slow one runs (https=' + seen.https + ')');
    release(); ctl.hold = null;
    await page.waitForTimeout(500);
    await page.clock.runFor(30000);
    ok(seen.https === 2, 'no extra request after it finishes (https=' + seen.https + ')');
  });
};
