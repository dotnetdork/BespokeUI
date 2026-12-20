'use strict';
// Away and back: an app covers the launcher (Glasshouse's heartbeat says covered) or hides
// it (document.hidden, as on webOS 7 and later). While away the timers stop; back in front,
// the clock is right at once and everything starts again. Home sent twice, or a catalogue
// that keeps failing, doesn't make things run twice. The heartbeat and the catalogue are faked.

module.exports = async (base, { scenario, ok }) => {
  function run(name, body) {
    const st = { covered: false, failCat: false, hold: null, seen: { catalogue: 0, weather: 0 } };
    return scenario(name, base, {
      time: '2026-12-17T12:00:50',
      route: async (u, route) => {
        if (u.hostname !== 'localhost') return false;
        if (u.pathname === '/api/home/beat') {
          await route.fulfill({ contentType: 'application/json', body: JSON.stringify({ ok: true, launcher: 'own', build: 'dev',
            covered: st.covered, saver: false, standalone: false, enabled: true, layoutVersion: 1 }) });
          return true;
        }
        if (u.pathname === '/api/home/catalogue') {
          st.seen.catalogue++;
          if (st.hold) await st.hold;
          if (st.failCat) { await route.fulfill({ status: 500, contentType: 'application/json', body: '{"ok":false}' }); return true; }
          return false;
        }
        if (u.pathname === '/api/home/weather') st.seen.weather++;
        return false;
      },
    }, async ({ page }) => {
      const clock = () => page.evaluate(() => document.getElementById('clock').textContent.trim());
      // What the clock should say now, by the page's own (faked) time.
      const now = () => page.evaluate(() => { const d = new Date(), h = d.getHours();
        return (h % 12 || 12) + ':' + ('0' + d.getMinutes()).slice(-2) + (h < 12 ? 'AM' : 'PM'); });
      const later = async (ms) => { await page.clock.runFor(ms); await page.waitForTimeout(250); };
      const hide = (hidden) => page.evaluate((h) => {
        Object.defineProperty(document, 'hidden', { configurable: true, get: () => h });
        Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (h ? 'hidden' : 'visible') });
        document.dispatchEvent(new Event('visibilitychange'));
      }, hidden);
      const home = () => page.evaluate(() => document.dispatchEvent(new Event('webOSRelaunch')));
      await body({ page, st, clock, now, later, hide, home });
    });
  }

  await run('The clock turns over at the minute', async ({ clock, later }) => {
    ok(await clock() === '12:00PM', 'starts at 12:00: ' + await clock());
    await later(10000);
    ok(await clock() === '12:01PM', 'shows 12:01 within a second of the minute: ' + await clock());
  });

  await run('Hidden: timers stop, and the time is right the moment it shows again', async ({ st, clock, now, later, hide }) => {
    await hide(true);
    const before = st.seen.weather;
    await later(3 * 60000);
    ok(st.seen.weather === before, 'no weather asked while hidden (' + (st.seen.weather - before) + ')');
    ok(await clock() === '12:00PM', 'the clock stopped while hidden: ' + await clock());
    await hide(false);
    await later(0);
    ok(await clock() === await now() && await now() !== '12:00PM', 'right time at once when shown: ' + await clock());
    ok(st.seen.weather > before, 'weather asked again when shown');
  });

  await run('Covered: Home shows the right time before the heartbeat catches up', async ({ st, clock, now, later, home }) => {
    st.covered = true;
    await later(6000);
    const before = st.seen.weather;
    await later(4 * 60000);
    ok(st.seen.weather === before, 'no weather asked while covered (' + (st.seen.weather - before) + ')');
    await home();
    await later(0);
    ok(await clock() === await now() && await now() !== '12:00PM', 'right time at once on Home: ' + await clock());
    st.covered = false;
    await later(6000);
    ok(st.seen.weather > before, 'weather asked again once uncovered');
  });

  await run('Home twice in a row asks for the catalogue once', async ({ st, later, home }) => {
    await later(3000);
    const before = st.seen.catalogue;
    await home(); await home();
    await later(500);
    ok(st.seen.catalogue - before === 1, 'one catalogue request (' + (st.seen.catalogue - before) + ')');
  });

  await run('A slow catalogue: a second ask waits for the first', async ({ st, later, home }) => {
    await later(3000);
    let release;
    st.hold = new Promise((r) => { release = r; });
    const before = st.seen.catalogue;
    await home(); await later(1500); await home(); await later(1500);
    ok(st.seen.catalogue - before === 1, 'one request out at a time (' + (st.seen.catalogue - before) + ')');
    st.hold = null; release();
    await later(1000);
    ok(st.seen.catalogue - before === 2, 'asked once more after it came back (' + (st.seen.catalogue - before) + ')');
  });

  await run('A failing catalogue has one retry, however many asked', async ({ st, later, home }) => {
    st.failCat = true;
    for (let i = 0; i < 3; i++) { await home(); await later(1200); }
    const before = st.seen.catalogue;
    // A second at a time, so each reply (which comes in real time) is back before the faked
    // clock moves on: in one 10 s jump, how many fit depended on how busy the page was.
    for (let i = 0; i < 10; i++) await later(1000);
    const n = st.seen.catalogue - before;
    ok(n >= 4 && n <= 6, 'about one request every 2 s over 10 s (' + n + ')');
    st.failCat = false;
    await later(2500);
    const after = st.seen.catalogue;
    await later(10000);
    ok(st.seen.catalogue === after, 'stops once it works (' + (st.seen.catalogue - after) + ' more)');
  });
};
