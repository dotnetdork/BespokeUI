'use strict';
// The event log (#33): key events and errors are kept in memory and written to the console
// as plain text; the same entry again counts up instead of adding lines; the corner feeds
// log when they stop and start answering, not every miss; and the last errors are saved in
// Glasshouse's storage on the way out and shown as earlier ones at the next start.
// Glasshouse (heartbeat, catalogue, storage), Open-Meteo and the Pi helper are faked.

module.exports = async (base, { scenario, ok }) => {
  function run(name, opts, body) {
    const st = Object.assign({ covered: false, failCat: false, feedsDown: false, meteoDown: false, saves: [], values: opts.values || {} }, opts.st);
    return scenario(name, base, {
      time: '2026-12-17T12:00:50',
      config: opts.config || {},
      // Console lines, as the page writes them.
      init: () => {
        window.__console = [];
        ['log', 'error'].forEach((k) => {
          const was = console[k];
          console[k] = function () { window.__console.push({ k, args: Array.prototype.slice.call(arguments) }); return was.apply(console, arguments); };
        });
      },
      route: async (u, route) => {
        const json = (o, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(o) });
        if (u.hostname === 'pi.test') {
          if (st.feedsDown) { await route.abort('failed'); return true; }
          await json(u.pathname === '/indoor' ? { temp: 70, age: 5 } : { total: 1000, blocked: 100, age: 5 });
          return true;
        }
        if (u.hostname === 'api.open-meteo.com') {
          if (st.meteoDown) { await route.abort('failed'); return true; }
          await json({ current: { temperature_2m: 40, weather_code: 0, is_day: 1 }, daily: {} });
          return true;
        }
        if (u.hostname !== 'localhost') return false;
        if (u.pathname === '/api/home/beat') {
          await json({ ok: true, launcher: 'own', build: 'dev', covered: st.covered, saver: false, standalone: false, enabled: true, layoutVersion: 1 });
          return true;
        }
        if (u.pathname === '/api/home/catalogue' && st.failCat) { await json({ ok: false }, 500); return true; }
        if (u.pathname === '/api/home/store') {
          if (route.request().method() === 'GET') { if (st.holdRead) await st.holdRead; await json({ ok: true, launcher: 'own', values: st.values }); return true; }
          st.saves.push(JSON.parse(route.request().postData()));
          await json({ ok: true });
          return true;
        }
        return false;
      },
    }, async ({ page }) => {
      const later = async (ms) => { await page.clock.runFor(ms); await page.waitForTimeout(250); };
      const lines = async () => (await page.evaluate(() => window.bespokeLog())).split('\n');
      const having = async (text) => (await lines()).filter((l) => l.indexOf(text) !== -1);
      const hide = (hidden) => page.evaluate((h) => {
        Object.defineProperty(document, 'hidden', { configurable: true, get: () => h });
        Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (h ? 'hidden' : 'visible') });
        document.dispatchEvent(new Event('visibilitychange'));
      }, hidden);
      const home = () => page.evaluate(() => document.dispatchEvent(new Event('webOSRelaunch')));
      const consoled = () => page.evaluate(() => window.__console);
      await body({ page, st, later, lines, having, hide, home, consoled });
    });
  }
  // Music off, so its start and stop don't come between the lines a test looks at.
  const quiet = { prefs: { v: 2, music: false } };

  await run('Key events go to the log and the console, as plain text', { values: quiet }, async ({ st, later, having, hide, home, consoled }) => {
    ok((await having('start: BespokeUI v')).length === 1, 'the start is logged: ' + (await having('start: BespokeUI v'))[0]);
    ok(/Glasshouse kit \d+,/.test((await having('start: BespokeUI v'))[0]), 'with the kit version');
    await home();
    await later(500);
    ok((await having(' Home')).length === 1, 'Home is logged');
    st.covered = true;
    await later(8000);
    ok((await having('covered by an app')).length === 1, 'covered is logged');
    st.covered = false;
    await later(8000);
    ok((await having('uncovered')).length === 1, 'uncovered is logged');
    await hide(true);
    await hide(false);
    ok((await having(' hidden')).length === 1 && (await having(' shown')).length === 1, 'hidden and shown are logged');
    const c = await consoled();
    const start = c.filter((m) => m.args.some((a) => String(a).indexOf('start: BespokeUI v') !== -1));
    ok(start.length === 1, 'the start went to the console (' + start.length + ')');
    ok(c.every((m) => m.args.length === 1 && typeof m.args[0] === 'string'), 'every console line is one plain string');
    ok(/^\d\d-\d\d \d\d:\d\d:\d\d /.test(String(start[0] && start[0].args[0])), 'with its date and time: ' + (start[0] && start[0].args[0]));
  });

  // An error made in the page, as the window's error event; not one the page throws.
  const scriptError = (page, text) => page.evaluate((t) => window.dispatchEvent(new ErrorEvent('error', { message: t })), text);

  await run('The same error again counts up instead of adding lines', { values: quiet }, async ({ page, st, later, having, home, consoled }) => {
    st.failCat = true;
    await home();
    // A failing catalogue is asked again every 2 seconds. Each answer comes in real time,
    // so the faked clock goes forward a retry at a time. Other errors and events come
    // between the failures.
    for (let i = 0; i < 12; i++) {
      await later(2100);
      if (i % 4 === 1) await scriptError(page, 'test error');
      if (i % 4 === 3) await home();
    }
    const cat = await having('catalogue:');
    ok(cat.length === 1, 'one line for the failing catalogue (' + cat.length + '): ' + cat.join(' | '));
    ok(/ERROR catalogue: .* \(1\d times since \d\d-\d\d \d\d:\d\d:\d\d\)$/.test(cat[0] || ''), 'marked as an error, with how many times and since when: ' + cat[0]);
    const other = await having('script: test error');
    ok(other.length === 1 && /\(3 times since/.test(other[0]), 'the error taking turns with it has one line too: ' + other.join(' | '));
    const c = (await consoled()).filter((m) => String(m.args[0]).indexOf('catalogue:') !== -1);
    ok(c.length === 2 && c.every((m) => m.k === 'error'), 'the console has it the 1st and 10th time only, as errors (' + c.length + ')');
    st.failCat = false;
    await later(3000);
    await home();
    await later(3000);
    ok((await having('catalogue:')).length === 1, 'nothing more once it answers');
  });

  await run('The corner feeds log when they stop answering and when they answer again', {
    values: quiet, config: { indoor: 'http://pi.test/indoor', pihole: 'http://pi.test/pihole' },
  }, async ({ st, later, having }) => {
    await later(2000);
    ok((await having('nest:')).length === 0 && (await having('pi-hole:')).length === 0, 'nothing while they answer');
    st.feedsDown = true;
    await later(4 * 60000);
    for (const name of ['nest', 'pi-hole']) {
      const miss = await having(name + ": the helper didn't answer");
      ok(miss.length === 1 && miss[0].indexOf('times') === -1, name + ': one line for several misses: ' + miss.join(' | '));
    }
    st.feedsDown = false;
    await later(2 * 60000);
    for (const name of ['nest', 'pi-hole']) ok((await having(name + ': answering again')).length === 1, name + ': answering again is logged once');
  });

  let saved = null, release = null;
  await run('The last errors are saved on the way out', {
    values: quiet, config: { place: { lat: 1.5, lon: 2.5 } }, st: { meteoDown: true },
  }, async ({ st, later, having, hide }) => {
    await later(2000);
    ok((await having("weather: Open-Meteo didn't answer over HTTPS")).length === 1, 'the weather failure is logged');
    await hide(true);
    await later(1000);
    const errs = st.saves.filter((s) => s.key === 'errors');
    ok(errs.length === 1, 'going away saves the errors (' + errs.length + ')');
    saved = errs.length ? errs[0].value : null;
    ok(saved instanceof Array && saved.length === 1 && saved[0].indexOf("ERROR weather: Open-Meteo didn't answer") !== -1, 'as lines of text: ' + JSON.stringify(saved));
    await hide(false);
    await later(2000);
    await hide(true);
    await later(1000);
    ok(st.saves.filter((s) => s.key === 'errors').length === 1, 'not saved again while nothing new went wrong');
  });

  await run('Errors are saved only once the earlier ones have been read', {
    values: { prefs: quiet.prefs, errors: ['12-16 09:00:00 ERROR weather: an old one'] },
    st: { holdRead: new Promise((r) => { release = r; }) },
  }, async ({ page, st, later, hide }) => {
    await scriptError(page, 'before the read');
    await hide(true);
    await later(1000);
    ok(st.saves.filter((s) => s.key === 'errors').length === 0, 'going away before the read answers saves nothing');
    release();
    await later(1000);
    const errs = st.saves.filter((s) => s.key === 'errors');
    ok(errs.length === 1, 'the read answering while away saves them (' + errs.length + ')');
    const v = errs.length ? errs[0].value : [];
    ok(v.length === 2 && v[0] === '12-16 09:00:00 ERROR weather: an old one' && /ERROR script: before the read$/.test(v[1]), 'the earlier one kept, then the new: ' + JSON.stringify(v));
  });

  await run('Saved errors show first at the next start, as earlier ones', {
    values: { prefs: quiet.prefs, errors: (saved || []).concat([42]) },
  }, async ({ lines }) => {
    const l = await lines();
    ok(saved && l[0] === 'earlier: ' + saved[0], 'the saved error comes first: ' + l[0]);
    ok(/start: BespokeUI v/.test(l[1] || ''), 'then this start: ' + l[1]);
    ok(!l.some((x) => x === 'earlier: 42'), 'a saved entry that isn\'t text is passed over');
  });
};
