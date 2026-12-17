'use strict';
// Saving to Glasshouse's storage (#21): a save that fails (Glasshouse not answering, an
// error, or the 256 KB cap) is tried once more 30 seconds later, unless a newer value for
// the same key has been saved since. Glasshouse's storage is faked; each save is answered
// by the test's plan for it.

const START = new Date('2026-12-17T12:00:00').getTime();

module.exports = async (base, { scenario, ok }) => {
  // plan(n, key): how to answer the nth save of key (from 1): 'ok', 'error' (an error
  // reply), 'full' (over the cap) or 'down' (no answer at all). Other keys are saved too
  // (the picture order at start, say), so each key is counted on its own. values: what
  // storage holds at start.
  function run(name, plan, body, values) {
    const st = { saves: [] };
    return scenario(name, base, {
      time: new Date(START).toISOString(),
      config: {},
      route: async (u, route) => {
        if (u.hostname !== 'localhost' || u.pathname !== '/api/home/store') return false;
        const json = (status, o) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(o) });
        if (route.request().method() === 'GET') { await json(200, { ok: true, launcher: 'own', values: values || {} }); return true; }
        const b = JSON.parse(route.request().postData());
        st.saves.push(b);
        const how = plan(st.saves.filter((s) => s.key === b.key).length, b.key);
        if (how === 'down') await route.abort('failed');
        else if (how === 'error') await json(500, { ok: false, error: 'something went wrong' });
        else if (how === 'full') await json(413, { ok: false, error: 'storage is limited to 256 KB' });
        else await json(200, { ok: true });
        return true;
      },
    }, async ({ page }) => {
      const later = async (ms) => { await page.clock.runFor(ms); await page.waitForTimeout(300); };
      const hide = (on) => page.evaluate((on) => {
        Object.defineProperty(document, 'hidden', { configurable: true, get: () => on });
        document.dispatchEvent(new Event('visibilitychange'));
      }, on);
      const of = (key) => st.saves.filter((s) => s.key === key);
      await body({ page, st, later, hide, of });
    });
  }

  await run('A failed save is tried again once, 30 seconds later', (n, key) => (key === 'resume' && n === 1 ? 'error' : 'ok'), async ({ later, hide, of }) => {
    await hide(true);
    await later(1000);
    ok(of('resume').length === 1, 'going away saves the note (' + of('resume').length + ')');
    await later(25000);
    ok(of('resume').length === 1, 'not tried again at once (' + of('resume').length + ')');
    await later(6000);
    ok(of('resume').length === 2, 'tried again after 30 seconds (' + of('resume').length + ')');
    ok(of('resume').length === 2 && JSON.stringify(of('resume')[1].value) === JSON.stringify(of('resume')[0].value), 'with the same value');
    await later(5 * 60000);
    ok(of('resume').length === 2, 'and only once (' + of('resume').length + ')');
  });

  await run('Glasshouse not answering, or over its 256 KB cap: tried once more, then left', (n, key) => (key !== 'resume' ? 'ok' : n === 1 ? 'down' : 'full'), async ({ later, hide, of }) => {
    await hide(true);
    await later(1000);
    await later(31000);
    ok(of('resume').length === 2, 'tried twice (' + of('resume').length + ')');
    await later(5 * 60000);
    ok(of('resume').length === 2, 'and no more (' + of('resume').length + ')');
  });

  await run('A newer save is never overwritten by an older one tried again', (n, key) => (key === 'resume' && n === 1 ? 'error' : 'ok'), async ({ later, hide, of }) => {
    await hide(true);
    await later(1000);
    await hide(false);
    await later(5000);
    await hide(true);
    await later(1000);
    ok(of('resume').length === 2, 'the second trip away saves a newer note (' + of('resume').length + ')');
    const newer = of('resume').length ? JSON.stringify(of('resume').slice(-1)[0].value) : '';
    await later(40000);
    ok(of('resume').length === 2, 'the older note isn\'t sent again (' + of('resume').length + ')');
    ok(JSON.stringify(of('resume').slice(-1)[0].value) === newer, 'the newer note is the last one saved');
  });

  await run('After both tries fail, the same note is saved again when the page closes', (n, key) => (key === 'resume' ? 'error' : 'ok'), async ({ page, later, hide, of }) => {
    await hide(true);
    await later(1000);
    await later(31000);
    ok(of('resume').length === 2, 'tried twice and failed (' + of('resume').length + ')');
    await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
    await later(1000);
    ok(of('resume').length === 3, 'closing saves it again, not skipped as unchanged (' + of('resume').length + ')');
  });

  // Settings from before the volume steps changed (v under 2) are saved again at start.
  await run('Settings that fail both tries are saved again on the way out', (n, key) => (key === 'prefs' && n <= 2 ? 'error' : 'ok'), async ({ later, hide, of }) => {
    await later(1000);
    ok(of('prefs').length === 1, 'the upgraded settings are saved at start (' + of('prefs').length + ')');
    await later(31000);
    ok(of('prefs').length === 2, 'tried again after 30 seconds (' + of('prefs').length + ')');
    await later(5 * 60000);
    ok(of('prefs').length === 2, 'and no more meanwhile (' + of('prefs').length + ')');
    await hide(true);
    await later(1000);
    ok(of('prefs').length === 3, 'going away saves them again (' + of('prefs').length + ')');
    const last = of('prefs').slice(-1)[0];
    ok(last && last.value && last.value.v === 2 && last.value.sfxVol === 'medium', 'with the upgraded settings');
    await hide(false);
    await later(5000);
    await hide(true);
    await later(1000);
    ok(of('prefs').length === 3, 'once saved, not again on the next trip (' + of('prefs').length + ')');
  }, { prefs: { v: 1, sfxVol: 'low' } });
};
