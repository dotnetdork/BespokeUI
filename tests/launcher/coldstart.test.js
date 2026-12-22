'use strict';
// Picking up where it left off (#16): a standalone TV closes the page two minutes behind an
// app, so on the way out the launcher saves a note in Glasshouse's storage. A cold start
// shows the saved weather, Nest and Pi-hole readings at once (when still recent enough),
// and within 10 minutes keeps the same picture and carries the music on without its intro.
// Just after a wake, failed requests are tried again on the next 15-second round.
// Glasshouse's storage, a theme pack, Open-Meteo and the Pi's helper are all faked.

const START = new Date('2026-12-17T12:00:00').getTime();
const MIN = 60000;
const READING = { current: { temperature_2m: 70.4, weather_code: 0, is_day: 1 },
  daily: { temperature_2m_max: [75], temperature_2m_min: [60], precipitation_probability_max: [0] } };
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64');
const PACK = "(window.THEMES = window.THEMES || []).push({ id: 'testpack', name: 'Test', change: 'fade', pictures: ['one', 'two', 'three', 'four'] });";

module.exports = async (base, { scenario, ok }) => {
  // values: what Glasshouse's storage holds at start. net: 'fail' (every outside request
  // fails) or 'ok' (Open-Meteo and the helper answer).
  function run(name, values, net, body, init, covered) {
    const st = { net, seen: { meteo: 0, nest: 0, pi: 0, intro: 0, loop: 0, glass: 0 }, pictures: [], saved: [], covered: covered === undefined ? null : covered };
    // st.covered true or false: Glasshouse's heartbeat says so, and storage answers only after
    // the first one, so the launcher knows before it starts. null: the preview's own.
    let beaten, beat = new Promise((r) => { beaten = r; });
    return scenario(name, base, {
      time: new Date(START).toISOString(),
      args: ['--autoplay-policy=no-user-gesture-required'],
      init,
      config: { place: { lat: 1.5, lon: 2.5, fahrenheit: true }, indoor: 'http://pi.test/indoor', pihole: 'http://pi.test/pihole', packs: ['testpack'] },
      route: async (u, route) => {
        const json = (o) => route.fulfill({ contentType: 'application/json', headers: { 'Access-Control-Allow-Origin': '*' }, body: JSON.stringify(o) });
        if (u.hostname === 'api.open-meteo.com') {
          st.seen.meteo++;
          if (st.net === 'ok') await json(READING); else await route.abort('failed');
          return true;
        }
        if (u.hostname === 'pi.test') {
          const what = u.pathname === '/indoor' ? 'nest' : 'pi';
          st.seen[what]++;
          if (st.net !== 'ok') await route.abort('failed');
          else await json(what === 'nest' ? { temp: 22, mode: 'heat', running: 'idle', age: 1 } : { total: 5000, blocked: 900, blocking: true, age: 1 });
          return true;
        }
        if (u.hostname !== 'localhost') return false;
        if (u.pathname === '/api/home/beat' && st.covered !== null) {
          await json({ ok: true, launcher: 'own', build: 'dev', covered: st.covered, saver: false, standalone: false, enabled: true, layoutVersion: 1 });
          beaten();
          return true;
        }
        if (u.pathname === '/api/home/store') {
          if (route.request().method() === 'GET') { if (st.covered !== null) await beat; await json({ ok: true, launcher: 'own', values }); }
          else { st.saved.push(JSON.parse(route.request().postData())); await json({ ok: true }); }
          return true;
        }
        if (u.pathname === '/api/home/weather') {
          st.seen.glass++;
          await json({ ok: true, condition: 'rainy', temp: 12, unit: 'C', city: 'Test' });
          return true;
        }
        if (u.pathname.endsWith('/themes/testpack/theme.js')) {
          await route.fulfill({ contentType: 'application/javascript', body: PACK });
          return true;
        }
        const pic = /\/themes\/testpack\/([a-z]+)\.jpg$/.exec(u.pathname);
        if (pic) { st.pictures.push(pic[1]); await route.fulfill({ contentType: 'image/png', body: PNG }); return true; }
        if (u.pathname.endsWith('/intro.wav')) st.seen.intro++;
        if (u.pathname.endsWith('/loop.wav')) st.seen.loop++;
        return false;
      },
    }, async ({ page }) => {
      const later = async (ms) => { await page.clock.runFor(ms); await page.waitForTimeout(300); };
      const wid = (id) => page.evaluate((i) => document.getElementById(i).className, id);
      const temp = () => page.evaluate(() => { const e = document.querySelector('#weather .temp'); return e ? e.textContent : ''; });
      const hide = (hidden) => page.evaluate((h) => {
        Object.defineProperty(document, 'hidden', { configurable: true, get: () => h });
        Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (h ? 'hidden' : 'visible') });
        document.dispatchEvent(new Event('visibilitychange'));
      }, hidden);
      const notes = () => st.saved.filter((s) => s.key === 'resume').map((s) => s.value);
      // Waits (in real time, up to 8 s) for test() to hold: the music files load and decode
      // in real time, whatever the page's clock says.
      const until = async (test) => { for (let i = 0; i < 40 && !test(); i++) await page.waitForTimeout(200); };
      await body({ page, st, later, wid, temp, hide, notes, until });
    });
  }
  // A note as the launcher saves it, left ago ms before the start.
  function note(ago, o) {
    return Object.assign({ at: START - ago, bg: 'three', music: null }, o);
  }
  const PREFS = { theme: 'testpack', soundPack: 'heroic', musicWait: 3, v: 2 };
  const DECK = JSON.stringify({ theme: 'testpack', left: ['four', 'one'] });

  await run('Saved readings show at once while the network is down', {
    prefs: PREFS,
    resume: note(3 * MIN, { meteoAt: START - 20 * MIN, meteoFor: '1.5,2.5,F', meteo: READING,
      nest: { data: { temp: 21, mode: 'heat', running: 'idle', age: 0 }, got: START - 1 * MIN },
      pi: { data: { total: 1000, blocked: 100, blocking: true, age: 0 }, got: START - 15 * MIN } }),
  }, 'fail', async ({ st, wid, temp }) => {
    ok(await temp() === '70°F', 'the saved weather, not Glasshouse\'s: ' + await temp());
    ok(st.seen.meteo === 0, 'a 20-minute-old reading is fresh enough: Open-Meteo not asked (' + st.seen.meteo + ')');
    const n = await wid('indoor'), p = await wid('pihole');
    ok(/\bon\b/.test(n) && !/stale|gone/.test(n), 'the Nest corner shows its 1-minute-old reading: ' + n);
    ok(/\bon\b/.test(p) && /stale/.test(p), 'the Pi-hole corner shows its 15-minute-old reading, dimmed: ' + p);
    ok(st.seen.nest >= 1 && st.seen.pi >= 1, 'fresh readings asked for at once');
  });

  await run('A saved reading for another place or unit is left out', {
    prefs: PREFS,
    resume: note(3 * MIN, { meteoAt: START - 5 * MIN, meteoFor: '1.5,2.5,C', meteo: READING }),
  }, 'fail', async ({ temp }) => {
    ok(await temp() === '12°', 'a reading in °C isn\'t shown as °F: ' + await temp());
  });

  await run('Readings too old to show are left out', {
    prefs: PREFS,
    resume: note(3 * MIN, { meteoAt: START - 3 * 60 * MIN, meteoFor: '1.5,2.5,F', meteo: READING,
      nest: { data: { temp: 21, age: 0 }, got: START - 40 * MIN }, pi: { data: { total: 1000, blocked: 100, age: 0 }, got: START + 5 * MIN } }),
  }, 'fail', async ({ wid, temp }) => {
    ok(await temp() === '12°', 'a 3-hour-old weather gives way to Glasshouse\'s: ' + await temp());
    ok(!/\bon\b/.test(await wid('indoor')), 'a 40-minute-old Nest reading isn\'t shown: ' + await wid('indoor'));
    ok(!/\bon\b/.test(await wid('pihole')), 'a reading from the future isn\'t shown: ' + await wid('pihole'));
  });

  await run('Within 10 minutes: the same picture, and the music carries on without its intro', {
    prefs: PREFS, lastBackground: 'three', backgroundsLeft: DECK,
    resume: note(3 * MIN, { music: { files: 'music/superheroes/', pos: 5, at: START - 3 * MIN } }),
  }, 'ok', async ({ page, st, later, hide, notes, until }) => {
    await later(4000);
    await until(() => st.seen.loop > 0);
    await later(0); await later(1500);
    ok(st.pictures[0] === 'three', 'the picture from before: ' + st.pictures.join(','));
    ok(st.seen.loop === 1 && st.seen.intro === 0, 'the loop played, the intro never asked for (loop ' + st.seen.loop + ', intro ' + st.seen.intro + ')');
    const before = notes().length;
    await hide(true);
    await later(2000);
    const saved = notes().slice(before);
    ok(saved.length === 1, 'going away saves one note (' + saved.length + ')');
    const n = saved[0] || {};
    ok(n.at > START && n.at < START + 20000, 'stamped when it left (' + (n.at - START) + ' ms in)');
    ok(n.bg === 'three' && n.meteo && n.nest && n.pi, 'with the picture and all three readings');
    ok(n.music && n.music.files === 'music/superheroes/' && typeof n.music.pos === 'number', 'and where the music was');
    ok(JSON.stringify(n).length < 1024, 'under 1 KB (' + JSON.stringify(n).length + ' bytes)');
    await hide(false);
    await later(4000);
    await page.waitForTimeout(1500);
    ok(st.seen.intro === 0, 'back within 10 minutes: still no intro (' + st.seen.intro + ')');
  });

  await run('Opened behind an app: the note it started from is kept', {
    prefs: PREFS, lastBackground: 'three', backgroundsLeft: DECK,
    resume: note(3 * MIN, { music: { files: 'music/superheroes/', pos: 5, at: START - 3 * MIN } }),
  }, 'ok', async ({ st, later, notes, hide }) => {
    await later(4000);
    ok(notes().length === 0, 'nothing saved before it has been in front (' + notes().length + ')');
    ok(st.pictures.length === 0, 'no picture loaded while hidden: ' + st.pictures.join(','));
    await hide(false);
    await later(1000);
    ok(st.pictures[0] === 'three', 'shown, it loads the picture from before: ' + st.pictures.join(','));
  }, () => Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }));

  await run('Started behind an app: no music or picture until the app is gone', {
    prefs: PREFS, lastBackground: 'three', backgroundsLeft: DECK,
  }, 'ok', async ({ st, later }) => {
    await later(6000);
    ok(st.pictures.length === 0, 'no picture loaded while covered: ' + st.pictures.join(','));
    ok(st.seen.intro + st.seen.loop === 0, 'and no music (intro ' + st.seen.intro + ', loop ' + st.seen.loop + ')');
    st.covered = false;
    await later(6000);
    ok(st.pictures.length === 1, 'uncovered: one picture loads: ' + st.pictures.join(','));
  }, null, true);

  // Glasshouse 0.188 and later load the page ahead where Home is an app of its own (webOS 2
  // to 6): launched with { preload: true }, behind whatever is on screen, until Home is
  // pressed, which may be hours later.
  const AHEAD = () => { window.webOSSystem = { launchParams: JSON.stringify({ preload: true }) }; };
  const relaunch = (page, detail) => page.evaluate((d) => document.dispatchEvent(new CustomEvent('webOSRelaunch', { detail: d })), detail || {});
  const saved = (key) => (st) => st.saved.filter((s) => s.key === key).length;

  await run('Loaded ahead: nothing starts until Home, then the picture and music from before', {
    prefs: PREFS, lastBackground: 'three', backgroundsLeft: DECK,
    resume: note(3 * MIN, { music: { files: 'music/superheroes/', pos: 5, at: START - 3 * MIN } }),
  }, 'ok', async ({ page, st, later, notes, until }) => {
    await later(6000);
    ok(st.pictures.length === 0, 'no picture loaded while unseen: ' + st.pictures.join(','));
    ok(st.seen.intro === 0 && st.seen.loop === 0, 'no music while unseen (intro ' + st.seen.intro + ', loop ' + st.seen.loop + ')');
    ok(notes().length === 0 && saved('backgroundsLeft')(st) === 0, 'neither the note nor the round saved');
    await relaunch(page, { preload: true });
    await later(6000);
    ok(st.pictures.length === 0 && st.seen.intro + st.seen.loop === 0, 'loaded ahead again: still nothing starts');
    await relaunch(page);
    await later(4000);
    await until(() => st.seen.loop > 0);
    ok(st.pictures[0] === 'three', 'Home pressed within 10 minutes of leaving: the picture from before: ' + st.pictures.join(','));
    ok(st.seen.loop === 1 && st.seen.intro === 0, 'and the music carries on (loop ' + st.seen.loop + ', intro ' + st.seen.intro + ')');
  }, AHEAD);

  await run('Loaded ahead and first seen an hour later: a new picture and the intro', {
    prefs: PREFS, lastBackground: 'three', backgroundsLeft: DECK,
    resume: note(3 * MIN, { music: { files: 'music/superheroes/', pos: 5, at: START - 3 * MIN } }),
  }, 'ok', async ({ page, st, later, until }) => {
    await later(60 * MIN);
    ok(st.pictures.length === 0, 'an hour unseen: no picture loaded: ' + st.pictures.join(','));
    await relaunch(page);
    await later(4000);
    await until(() => st.seen.intro > 0);
    ok(st.pictures[0] === 'four', 'the next picture in the round, not the one from before: ' + st.pictures.join(','));
    ok(st.seen.intro === 1, 'the music starts with its intro (' + st.seen.intro + ')');
    ok(saved('backgroundsLeft')(st) === 1, 'the round saved once, for the picture shown (' + saved('backgroundsLeft')(st) + ')');
  }, AHEAD);

  await run('After 10 minutes: a new picture and the intro', {
    prefs: PREFS, lastBackground: 'three', backgroundsLeft: DECK,
    resume: note(20 * MIN, { music: { files: 'music/superheroes/', pos: 5, at: START - 20 * MIN } }),
  }, 'ok', async ({ st, later, until }) => {
    await later(4000);
    await until(() => st.seen.intro > 0);
    ok(st.pictures[0] === 'four', 'the next picture in the round: ' + st.pictures.join(','));
    ok(st.seen.intro === 1, 'the music starts with its intro (' + st.seen.intro + ')');
  });

  await run('Just after a wake, a failed request is tried again within 15 seconds', { prefs: PREFS }, 'fail', async ({ st, later }) => {
    const m0 = st.seen.meteo, n0 = st.seen.nest;
    await later(15000);
    ok(st.seen.meteo > m0, 'weather asked again on the next round (' + m0 + ' then ' + st.seen.meteo + ')');
    ok(st.seen.nest > n0, 'the Nest asked again on the next round (' + n0 + ' then ' + st.seen.nest + ')');
    // Well past the 2-minute window (2.5 minutes in), retries space out again.
    await later(135000);
    const m1 = st.seen.meteo, n1 = st.seen.nest;
    await later(4 * MIN);
    ok(st.seen.meteo === m1, 'after 2 minutes, weather back to every 10 minutes (' + (st.seen.meteo - m1) + ' more in 4 minutes)');
    const nn = st.seen.nest - n1;
    ok(nn >= 6 && nn <= 9, 'and the Nest back to every 30 seconds or so (' + nn + ' in 4 minutes)');
    st.net = 'ok';
  });
};
