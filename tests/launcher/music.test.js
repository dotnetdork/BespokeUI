'use strict';
// Memory on the way back from apps (#32): fetching the same music file again keeps about
// its size in the page's memory each time, never given back until the page reloads (1.5 MB
// for superheroes' intro, measured in Chromium). So the intro's bytes are fetched once and
// kept, and each time it plays they're decoded again from a copy. Going away during the
// intro means it starts over with its intro on the way back, so each trip plays it again.
// A short trip (#17: covered flipping while an app is open) doesn't stop the music: it dips
// and comes back up where it was, with nothing started again.
// Glasshouse's storage and the theme pack are faked; the music files are the real ones.

const START = new Date('2026-12-17T12:00:00').getTime();
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64');
const PACK = "(window.THEMES = window.THEMES || []).push({ id: 'testpack', name: 'Test', change: 'fade', pictures: ['one'] });";
const PREFS = { theme: 'testpack', soundPack: 'heroic', musicWait: 3, v: 2 };

// Counts, in the page, every recorded file that starts playing, by its length in seconds.
function countPlays() {
  window.__played = [];
  var start = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function () {
    if (this.buffer) window.__played.push(Math.round(this.buffer.duration));
    return start.apply(this, arguments);
  };
}

module.exports = async (base, { scenario, ok }) => {
  const seen = { intro: 0, loop: 0 };
  await scenario('The intro is fetched once and played on every trip back', base, {
    time: new Date(START).toISOString(),
    args: ['--autoplay-policy=no-user-gesture-required'],
    init: countPlays,
    config: { packs: ['testpack'] },
    route: async (u, route) => {
      if (u.hostname !== 'localhost') return false;
      const json = (o) => route.fulfill({ contentType: 'application/json', body: JSON.stringify(o) });
      if (u.pathname === '/api/home/store') {
        await json(route.request().method() === 'GET' ? { ok: true, launcher: 'own', values: { prefs: PREFS } } : { ok: true });
        return true;
      }
      if (u.pathname.endsWith('/themes/testpack/theme.js')) { await route.fulfill({ contentType: 'application/javascript', body: PACK }); return true; }
      if (/\/themes\/testpack\/[a-z]+\.jpg$/.test(u.pathname)) { await route.fulfill({ contentType: 'image/png', body: PNG }); return true; }
      if (u.pathname.endsWith('/intro.wav')) seen.intro++;
      if (u.pathname.endsWith('/loop.wav')) seen.loop++;
      return false;
    },
  }, async ({ page }) => {
    const later = async (ms) => { await page.clock.runFor(ms); await page.waitForTimeout(300); };
    const hide = (hidden) => page.evaluate((h) => {
      Object.defineProperty(document, 'hidden', { configurable: true, get: () => h });
      Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (h ? 'hidden' : 'visible') });
      document.dispatchEvent(new Event('visibilitychange'));
    }, hidden);
    // The intro is 31 s long and the loop 46 s.
    const intros = () => page.evaluate(() => window.__played.filter((d) => d === 31).length);
    // Waits (in real time, up to 8 s) for n intros: the files load and decode in real time.
    const until = async (n) => { for (let i = 0; i < 40 && await intros() < n; i++) await page.waitForTimeout(200); };

    await later(3500);
    await until(1);
    ok(await intros() === 1, 'the intro plays at the start (' + await intros() + ')');
    // Each trip is longer than the 12 s the music is held for while away.
    for (let trip = 1; trip <= 3; trip++) {
      await hide(true); await later(15000);
      await hide(false); await later(3500);
      await until(1 + trip);
    }
    ok(await intros() === 4, 'and again on each of 3 trips back (' + await intros() + ' in all)');
    ok(seen.intro === 1, 'its file fetched only once (' + seen.intro + ')');
    ok(seen.loop === 1, 'the loop fetched only once (' + seen.loop + ')');
    // A short trip: away 2 s, then back.
    const plays = await page.evaluate(() => window.__played.length);
    await hide(true); await later(2000);
    await hide(false); await later(3500);
    await page.waitForTimeout(1500);
    const after = await page.evaluate(() => window.__played.length);
    ok(after === plays, 'a 2 s trip away starts nothing again: the music carries on (' + (after - plays) + ' started)');
  });
};
