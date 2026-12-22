'use strict';
// Glasshouse's dashboard settings (launcher.json, Glasshouse 0.180 and later): the weather
// place and its unit, and the Pi helper's addresses, read from the store; what
// config.js sets wins; a bad value counts as none; the log says where each came from but
// never the values; and a dashboard save (kit 6's storage.onChange) is used at once.
// Glasshouse (heartbeat, storage), Open-Meteo and the Pi helper are faked.

module.exports = async (base, { scenario, ok }) => {
  const DEFAULTS = { 'weather.place': '', 'weather.unit': 'f', 'helper.indoor': '', 'helper.pihole': '' };
  function run(name, opts, body) {
    const st = { values: Object.assign({}, DEFAULTS, opts.values), rev: 'own-0', meteo: [], pi: [], held: null };
    // opts.holdGlasshouse: Glasshouse's weather answers only once the scenario calls st.letGo().
    if (opts.holdGlasshouse) st.held = new Promise((resolve) => { st.letGo = resolve; });
    st.served = new Promise((resolve) => { st.didServe = resolve; });
    return scenario(name, base, {
      time: '2026-12-17T12:00:50',
      config: opts.config || {},
      route: async (u, route) => {
        const json = (o) => route.fulfill({ contentType: 'application/json', headers: { 'Access-Control-Allow-Origin': '*' }, body: JSON.stringify(o) });
        if (u.hostname === 'pi.test') {
          st.pi.push(u.pathname);
          await json(u.pathname === '/indoor' ? { temp: 21, age: 5 } : { total: 1000, blocked: 100, age: 5 });
          return true;
        }
        if (u.hostname === 'api.open-meteo.com') {
          st.meteo.push(u.search);
          await json({ current: { temperature_2m: 40, weather_code: 0, is_day: 1 }, daily: {} });
          return true;
        }
        if (u.hostname !== 'localhost') return false;
        if (u.pathname === '/api/home/beat') {
          await json({ ok: true, launcher: 'own', build: 'dev', covered: false, saver: false, standalone: false, enabled: true, layoutVersion: 1, launcherSettings: st.rev });
          return true;
        }
        if (u.pathname === '/api/home/weather') {
          if (st.held) await st.held;
          await json({ ok: true, condition: 'rainy', temp: 12, city: 'Test' });
          st.didServe();
          return true;
        }
        if (u.pathname === '/api/home/store') {
          await json(route.request().method() === 'GET' ? { ok: true, launcher: 'own', values: st.values } : { ok: true });
          return true;
        }
        return false;
      },
    }, async ({ page }) => {
      const later = async (ms) => { await page.clock.runFor(ms); await page.waitForTimeout(300); };
      const log = async () => page.evaluate(() => window.bespokeLog());
      const wx = () => page.evaluate(() => (document.querySelector('#weather .temp') || {}).textContent || '');
      const shown = (id) => page.evaluate((i) => /\bon\b/.test(document.getElementById(i).className), id);
      await body({ page, st, later, log, wx, shown });
    });
  }

  await run('Nothing set: Glasshouse\'s weather, no corners', {}, async ({ st, log, wx }) => {
    ok(st.meteo.length === 0, 'Open-Meteo is not asked');
    ok(await wx() === '12°', 'Glasshouse\'s reading: ' + await wx());
    ok(st.pi.length === 0, 'no helper is asked');
    ok(/settings: place from none, Nest from none, Pi-hole from none/.test(await log()), 'the log says none came from anywhere');
  });

  await run('The dashboard\'s place in Celsius, and its helpers', {
    values: { 'weather.place': ' 1.5 , -2.25 ', 'weather.unit': 'c', 'helper.indoor': 'http://pi.test/indoor', 'helper.pihole': 'http://pi.test/pihole' },
  }, async ({ st, log, wx, shown }) => {
    ok(st.meteo.length === 1 && /latitude=1\.5&longitude=-2\.25&/.test(st.meteo[0]), 'Open-Meteo is asked for that place: ' + st.meteo[0]);
    ok(st.meteo.length === 1 && st.meteo[0].indexOf('fahrenheit') === -1, 'in Celsius');
    ok(await wx() === '40°C', 'its reading: ' + await wx());
    ok(st.pi.indexOf('/indoor') !== -1 && st.pi.indexOf('/pihole') !== -1, 'both helpers are asked: ' + st.pi.join(' '));
    ok(await shown('indoor') && await shown('pihole'), 'both corners show');
    const l = await log();
    ok(/settings: place from dashboard, Nest from dashboard, Pi-hole from dashboard/.test(l), 'the log says they came from the dashboard');
    ok(l.indexOf('1.5') === -1 && l.indexOf('pi.test') === -1, 'without the place or the addresses');
  });

  await run('config.js wins over the dashboard', {
    config: { place: { lat: 3, lon: 4, fahrenheit: true }, indoor: 'http://pi.test/indoor' },
    values: { 'weather.place': '1.5, 2.5', 'weather.unit': 'c', 'helper.indoor': 'http://other.test/indoor' },
  }, async ({ st, log, wx }) => {
    ok(st.meteo.length === 1 && /latitude=3&longitude=4&/.test(st.meteo[0]) && /fahrenheit/.test(st.meteo[0]), 'config.js\'s place and unit: ' + st.meteo[0]);
    ok(await wx() === '40°F', 'in Fahrenheit: ' + await wx());
    ok(st.pi.length > 0 && st.pi.every((p) => p === '/indoor'), 'config.js\'s helper is asked, not the dashboard\'s');
    ok(/place from config\.js, Nest from config\.js, Pi-hole from none/.test(await log()), 'the log says so');
  });

  await run('config.js\'s nulls leave it to the dashboard', {
    config: { place: { lat: null, lon: null, fahrenheit: null }, indoor: null, pihole: null },
    values: { 'weather.place': '1.5, 2.5', 'weather.unit': 'c' },
  }, async ({ st }) => {
    ok(st.meteo.length === 1 && /latitude=1\.5&/.test(st.meteo[0]) && st.meteo[0].indexOf('fahrenheit') === -1, 'the dashboard\'s place in Celsius: ' + st.meteo[0]);
  });

  await run('A config.js copied from the old example doesn\'t hide the dashboard\'s unit', {
    // The old config.example.js's exact shape, plainHttp included: it's ignored now.
    config: { place: { lat: null, lon: null, fahrenheit: true, plainHttp: false } },
    values: { 'weather.place': '1.5, 2.5', 'weather.unit': 'c' },
  }, async ({ st, wx }) => {
    ok(st.meteo.length === 1 && st.meteo[0].indexOf('fahrenheit') === -1, 'the dashboard\'s Celsius: ' + st.meteo[0]);
    ok(await wx() === '40°C', 'its reading: ' + await wx());
  });

  await run('Without a place in config.js, its Celsius still wins', {
    config: { place: { lat: null, lon: null, fahrenheit: false } },
    values: { 'weather.place': '1.5, 2.5', 'weather.unit': 'f' },
  }, async ({ st }) => {
    ok(st.meteo.length === 1 && st.meteo[0].indexOf('fahrenheit') === -1, 'Celsius: ' + st.meteo[0]);
  });

  await run('Glasshouse\'s weather answering after Open-Meteo\'s doesn\'t cover it', {
    values: { 'weather.place': '1.5, 2.5' },
    holdGlasshouse: true,
  }, async ({ st, later, wx }) => {
    ok(st.meteo.length === 1 && await wx() === '40°F', 'Open-Meteo\'s reading shows: ' + await wx());
    st.letGo();
    await st.served;
    await later(1000);
    ok(await wx() === '40°F', 'still, once Glasshouse\'s answers: ' + await wx());
  });

  await run('Bad values count as none', {
    values: { 'weather.place': '91, 10', 'helper.indoor': 'javascript:alert(1)', 'helper.pihole': 'pi.test/pihole' },
  }, async ({ st, log, wx, shown }) => {
    ok(st.meteo.length === 0 && await wx() === '12°', 'a latitude past 90 is no place: Glasshouse\'s weather');
    ok(st.pi.length === 0 && !(await shown('indoor')) && !(await shown('pihole')), 'an address that isn\'t http or https is none');
    ok(/settings: place from none, Nest from none, Pi-hole from none/.test(await log()), 'the log says none');
  });

  // Kit 6 (Glasshouse 0.182 and later) reads the store again when a beat says the dashboard saved.
  const kit = (k) => fetch(base + '/dev/state', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ kit: k }) });
  const was = await (await fetch(base + '/dev/state')).json();
  await kit('0.183');
  try {
    await run('A dashboard save is used at once (kit 6)', {}, async ({ page, st, later, log, wx, shown }) => {
      ok(st.meteo.length === 0 && await wx() === '12°', 'starts with Glasshouse\'s weather');
      st.values = Object.assign({}, DEFAULTS, { 'weather.place': '1.5, 2.5', 'helper.pihole': 'http://pi.test/pihole' });
      st.rev = 'own-1';
      await later(12000);
      ok(st.meteo.length === 1 && /latitude=1\.5&/.test(st.meteo[0]), 'Open-Meteo is asked for the new place: ' + st.meteo.join(' '));
      ok(await wx() === '40°F', 'its reading shows: ' + await wx());
      ok(st.pi.indexOf('/pihole') !== -1 && await shown('pihole'), 'the new Pi-hole helper is asked and shows');
      st.values = Object.assign({}, DEFAULTS);
      st.rev = 'own-2';
      await later(12000);
      ok(await wx() === '12°', 'cleared again: back to Glasshouse\'s weather: ' + await wx());
      ok(!(await shown('pihole')), 'and the Pi-hole corner goes');
      const reads = (await log()).split('\n').filter((l) => l.indexOf('settings: ') !== -1);
      ok(reads.length === 3 && /from dashboard/.test(reads[1]) && /from none, Nest from none, Pi-hole from none/.test(reads[2]),
        'each read is logged: ' + reads.map((l) => l.replace(/^.*settings: /, '')).join(' | '));
    });
  } finally {
    await kit(was.kit || '0.175');
  }
};
