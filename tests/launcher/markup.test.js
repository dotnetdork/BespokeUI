'use strict';
// Text from outside BespokeUI (app names and the weather from Glasshouse) shows as plain text,
// even when it holds HTML characters (#25).
const fs = require('fs');
const path = require('path');
const EVIL = '<img src="x" onerror="window.__ran=1">Tom & <b>Jerry</b>';
module.exports = async (base, { scenario, ok }) => {
  const cat = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', 'dev', 'snapshot', 'catalogue.json'), 'utf-8'));
  cat.apps.push({ id: 'test.evil', title: EVIL });
  await scenario('An app name and a weather condition with HTML characters', base, {
    route: async (u, route) => {
      if (u.hostname !== 'localhost') return false;
      // Glasshouse's weather shows its condition as given (no place set in config.js).
      const body = u.pathname === '/api/home/catalogue' ? cat :
        u.pathname === '/api/home/weather' ? { ok: true, condition: EVIL, temp: 12, unit: 'C', city: 'Test' } : null;
      if (!body) return false;
      await route.fulfill({ contentType: 'application/json', body: JSON.stringify(body) });
      return true;
    },
  }, async ({ page }) => {
    const tile = await page.evaluate((evil) => [].some.call(document.querySelectorAll('#rows .tile'), (t) => t.textContent.indexOf(evil) !== -1), EVIL);
    ok(tile, 'its tile shows the name as written');
    const wx = await page.textContent('#weather');
    ok(wx.indexOf(EVIL) !== -1, 'the weather shows its condition as written: ' + wx.trim());
    // The Show/Hide list names every tile.
    await page.evaluate(() => document.getElementById('gear').onclick());
    await page.waitForTimeout(500);
    await page.evaluate(() => [].filter.call(document.getElementById('pinner').getElementsByTagName('div'), (d) => /^Show\/Hide/.test(d.textContent))[0].onclick());
    await page.waitForTimeout(500);
    ok((await page.textContent('#panel h2')) === 'Show/Hide', 'Settings opened its Show/Hide list');
    const listed = await page.evaluate((evil) => [].some.call(document.getElementById('pinner').getElementsByTagName('span'), (e) => e.textContent === evil), EVIL);
    ok(listed, 'Settings lists the name as written');
    const made = await page.evaluate(() => ({ img: document.querySelectorAll('img[src="x"]').length, b: [].filter.call(document.querySelectorAll('b'), (b) => b.textContent === 'Jerry').length, ran: window.__ran === 1 }));
    ok(!made.img && !made.b && !made.ran, 'no element made from the name, and nothing in it ran (' + JSON.stringify(made) + ')');
  });
};
