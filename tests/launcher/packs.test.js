'use strict';
// Superheroes, the pack it starts on, comes with its music but no pictures (#52: the ones it
// was made with aren't ours to share), so with no packs of your own it starts there, plain,
// with its music. A Superheroes pack of your own (config.js packs) takes its place.
// Glasshouse's storage and the pack's theme.js are faked; the music files are the real ones.

const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64');
const own = (pictures) => "(window.THEMES = window.THEMES || []).push({ id: 'superheroes', name: 'Superheroes', change: 'punch', pictures: " + JSON.stringify(pictures) + " });";

module.exports = async (base, { scenario, ok }) => {
  function run(name, opts, body) {
    const seen = { intro: 0, pictures: [] };
    return scenario(name, base, {
      time: '2026-12-17T12:00:50',
      args: ['--autoplay-policy=no-user-gesture-required'],
      config: opts.config || {},
      route: async (u, route) => {
        if (u.hostname !== 'localhost') return false;
        if (u.pathname === '/api/home/store') {
          await route.fulfill({ contentType: 'application/json', body: JSON.stringify(route.request().method() === 'GET' ? { ok: true, launcher: 'own', values: {} } : { ok: true }) });
          return true;
        }
        if (u.pathname.endsWith('/themes/superheroes/theme.js')) { await route.fulfill({ contentType: 'application/javascript', body: own(opts.pictures || ['one']) }); return true; }
        if (/\/themes\/superheroes\/[a-z]+\.jpg$/.test(u.pathname)) { seen.pictures.push(u.pathname); await route.fulfill({ contentType: 'image/png', body: PNG }); return true; }
        if (u.pathname.endsWith('/music/superheroes/intro.wav')) seen.intro++;
        return false;
      },
    }, async ({ page }) => {
      const later = async (ms) => { await page.clock.runFor(ms); await page.waitForTimeout(300); };
      // The pack Settings shows (its name, and Empty when it has no pictures).
      const pack = async () => {
        await page.evaluate(() => document.getElementById('gear').onclick());
        await page.waitForTimeout(500);
        return page.evaluate(() => {
          const line = [].filter.call(document.getElementById('pinner').getElementsByTagName('div'), (d) => /^Packs/.test(d.textContent))[0];
          return line ? line.textContent.replace(/^Packs/, '').trim() : '';
        });
      };
      await body({ page, seen, later, pack });
    });
  }

  await run('No packs of your own: Superheroes, plain, with its music', {}, async ({ page, seen, later, pack }) => {
    await later(3500);
    for (let i = 0; i < 40 && !seen.intro; i++) await page.waitForTimeout(200);
    ok(seen.intro === 1, 'its music plays (' + seen.intro + ' intro fetched)');
    ok(seen.pictures.length === 0, 'no pictures asked for');
    ok(/^Superheroes\s*·\s*Empty$/.test(await pack()), 'Settings shows Superheroes, empty: ' + await pack());
  });

  await run('A Superheroes pack of your own takes its place', { config: { packs: ['superheroes'] } }, async ({ seen, later, pack }) => {
    await later(1000);
    ok(seen.pictures.length > 0, 'its pictures are used: ' + seen.pictures.join(' '));
    ok(await pack() === 'Superheroes', 'Settings shows yours, not the empty one: ' + await pack());
  });

  // #32: once the next picture has faded in, the one before is let go, so the TV holds one
  // decoded picture and not two (about 15 MB on a 1080p TV).
  await run('After a picture change, only the new picture is held', { config: { packs: ['superheroes'] }, pictures: ['one', 'two'] }, async ({ page, seen, later }) => {
    await later(1000);
    // Two different pictures asked for: a second fetch of the first one isn't a change.
    const changed = () => new Set(seen.pictures).size >= 2;
    for (let i = 0; i < 12 && !changed(); i++) await later(60000);
    ok(changed(), 'the picture changed: ' + seen.pictures.join(' '));
    await later(3000);
    const held = await page.evaluate(() => [].map.call(document.querySelectorAll('#bg > div > i'), (i) => i.style.backgroundImage).filter((b) => /url\(/.test(b)));
    ok(held.length === 1, 'one picture held, not two: ' + held.join(' '));
  });
};
