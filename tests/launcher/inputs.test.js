'use strict';
// The TV's inputs (#24): several devices behind one HDMI port each get a tile; inputs that
// aren't HDMI show by kind, or by the TV's name for a kind BespokeUI doesn't know, and the
// all-inputs entry is left out. A port's id changes with its device's HDMI-CEC name
// (hdmi4:fire-tv-stick, then plain hdmi4, named "HDMI4"): its tile still opens the port, and
// Automatic keeps the device the name last pointed to. Glasshouse's catalogue is faked.

const DEVICES = [
  { id: 'hdmi1', name: 'HDMI 1', port: 1 },
  { id: 'hdmi2:denon-avr', name: 'Denon AVR', port: 2 },
  { id: 'hdmi2:playstation-5', name: 'PlayStation 5', port: 2 },
  { id: 'hdmi4:fire-tv-stick', name: 'Fire TV Stick', port: 4 },
  { id: 'av1', name: 'AV', kind: 'av' },
  { id: 'comp1', name: 'Component', kind: 'component' },
  { id: 'dms:living-room', name: 'Living Room NAS', kind: 'dms' },
  { id: 'screenshare', name: 'Screen Share', kind: 'screenshare' },
  { id: 'allinputs', name: 'All inputs', kind: 'allinputs' },
];

module.exports = async (base, { scenario, ok }) => {
  function run(name, body) {
    const st = { devices: DEVICES.slice(), opened: [] };
    return scenario(name, base, {
      time: '2026-12-17T12:00:50',
      route: async (u, route) => {
        if (u.hostname !== 'localhost') return false;
        const json = (o, status) => route.fulfill({ status: status || 200, contentType: 'application/json', body: JSON.stringify(o) });
        if (u.pathname === '/api/home/catalogue') { await json({ ok: true, apps: [], devices: st.devices, layout: {}, order: {} }); return true; }
        // Like Glasshouse with no fallback: only an input it lists now can be opened.
        if (u.pathname === '/api/home/open') {
          const id = JSON.parse(route.request().postData() || '{}').id;
          st.opened.push(id);
          if (st.devices.some((d) => d.id === id)) await json({ ok: true });
          else await json({ ok: false, error: 'not listed' }, 404);
          return true;
        }
        return false;
      },
    }, async ({ page }) => {
      const later = async (ms) => { await page.clock.runFor(ms); await page.waitForTimeout(300); };
      const home = () => page.evaluate(() => document.dispatchEvent(new Event('webOSRelaunch')));
      // The tiles' names, as Settings' Show/Hide lists them (it names every tile).
      const titles = async () => {
        await page.evaluate(() => document.getElementById('gear').onclick());
        await page.waitForTimeout(500);
        await page.evaluate(() => [].filter.call(document.getElementById('pinner').getElementsByTagName('div'), (d) => /^Show\/Hide/.test(d.textContent))[0].onclick());
        await page.waitForTimeout(500);
        return page.evaluate(() => [].map.call(document.getElementById('pinner').getElementsByTagName('span'), (e) => e.textContent));
      };
      await body({ page, st, later, home, titles });
    });
  }

  await run('Several devices on a port, and inputs that aren\'t HDMI', async ({ titles }) => {
    const t = await titles();
    const want = ['HDMI 1', 'Soundbar or receiver', 'PlayStation 5', 'Fire TV', 'AV 1', 'Component 1', 'Living Room NAS', 'Screen Share'];
    const missing = want.filter((w) => t.indexOf(w) === -1);
    ok(!missing.length, 'a tile for each: the receiver and the PlayStation behind HDMI 2 both' + (missing.length ? '; missing ' + missing.join(', ') : '') + ' (' + t.join(' | ') + ')');
    ok(t.indexOf('PlayStation 5') < t.indexOf('AV 1'), 'the PlayStation with the HDMI tiles, before AV');
    ok(t.indexOf('All inputs') === -1, 'the all-inputs entry is left out');
  });

  await run('A port renamed since the rows were drawn still opens', async ({ page, st, later, home, titles }) => {
    // The Fire TV's name drops over HDMI-CEC: the port is listed as plain hdmi4, "HDMI4".
    st.devices = DEVICES.map((d) => (d.port === 4 ? { id: 'hdmi4', name: 'HDMI4', port: 4 } : d));
    await page.keyboard.press('4'); await later(400);
    await page.keyboard.press('Enter'); await later(1500);
    ok(st.opened.join(' ') === 'hdmi4:fire-tv-stick hdmi4', 'tried the id it had, then the port by its id now: ' + st.opened.join(' '));
    const said = await page.evaluate(() => document.getElementById('status').textContent);
    ok(!/Couldn/.test(said), 'and says nothing went wrong: "' + said + '"');
    ok(/HDMI 4 is listed as hdmi4 now/.test(await page.evaluate(() => window.bespokeLog())), 'the log says so');
    // Drawn again with the plain name: Automatic keeps the Fire TV it last named.
    await home(); await later(1500);
    ok((await titles()).indexOf('Fire TV') !== -1, 'drawn again as "HDMI4", the tile is still the Fire TV');
    // Unplugged: the port forgets it, so whatever is plugged in next isn't shown as the Fire TV.
    st.devices = st.devices.map((d) => (d.port === 4 ? { id: 'hdmi4', name: 'HDMI4', port: 4, unused: true } : d));
    await home(); await later(1500);
    st.devices = st.devices.map((d) => (d.port === 4 ? { id: 'hdmi4', name: 'HDMI4', port: 4 } : d));
    await home(); await later(1500);
    const t = await titles();
    ok(t.indexOf('Fire TV') === -1 && t.indexOf('HDMI 4') !== -1, 'unplugged and plugged in again unnamed, it\'s plain HDMI 4 (' + t.join(' | ') + ')');
  });

  await run('A receiver renamed opens the receiver, not what\'s behind it', async ({ page, st, later }) => {
    st.devices = DEVICES.map((d) => (d.id === 'hdmi2:denon-avr' ? { id: 'hdmi2:denon-x', name: 'Denon X', port: 2 } : d));
    await page.keyboard.press('2'); await later(400);
    await page.keyboard.press('Enter'); await later(1500);
    ok(st.opened.join(' ') === 'hdmi2:denon-avr hdmi2:denon-x', 'tried the id it had, then the port\'s own input now: ' + st.opened.join(' '));
  });

  await run('A device the port\'s tile shows isn\'t shown twice', async ({ st, later, home, titles }) => {
    st.devices = DEVICES.concat([{ id: 'hdmi3', name: 'Roku Ultra', port: 3 }, { id: 'hdmi3:roku', name: 'Roku', port: 3 }]);
    await home(); await later(1500);
    const t = await titles();
    ok(t.filter((x) => x === 'Roku').length === 1, 'one Roku tile (' + t.join(' | ') + ')');
  });

  await run('A number key goes to the port\'s own tile', async ({ page, later }) => {
    await page.keyboard.press('2'); await later(400);
    // The rows go HDMI 1, HDMI 2 (the receiver), Fire TV, then the PlayStation behind HDMI 2.
    const at = await page.evaluate(() => { const on = document.querySelector('.sel'); return on ? [].indexOf.call(on.parentNode.children, on) : -1; });
    ok(at === 1, 'the receiver, HDMI 2\'s own tile, is chosen, not the PlayStation behind it (tile ' + at + ')');
  });
};
