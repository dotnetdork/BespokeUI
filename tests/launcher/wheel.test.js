'use strict';
// The Magic Remote's wheel (#13). With onWheel (kit API 4, Glasshouse 0.178 and later), each notch comes with the
// owner's direction: 'horizontal' moves along the row as Left/Right do, 'vertical' between
// rows as Up/Down do, and a notch the browser also reports counts once. Without onWheel
// (older kits, as the tests' own, 0.175), the browser's wheel moves along the row.
// The fake onWheel below stands in for the kit's: it passes the browser's wheel events on,
// and window.__notch(step) sends a notch as the TV's wheel stream would.

module.exports = async (base, { scenario, ok }) => {
  // Which row is on, and which tile is chosen in it.
  const where = (page) => page.evaluate(() => {
    const rows = Array.prototype.slice.call(document.querySelectorAll('.row'));
    const i = rows.findIndex((r) => r.classList.contains('on'));
    const sel = i >= 0 ? rows[i].querySelector('.sel') : null;
    return { row: i, col: sel ? sel.tileCol : -1, rows: rows.length };
  });
  const same = (a, b) => a.row === b.row && a.col === b.col;
  const show = (w) => 'row ' + w.row + ', tile ' + w.col;
  const pause = (page) => page.waitForTimeout(150);
  // Where the test starts. Chrome on some systems sends one pointer move as the page loads,
  // and a pointer away from the chosen tile hides the choice (nothing shows as chosen).
  // The first arrow after that only shows the choice again, without moving.
  const start = async (page) => {
    if ((await where(page)).row < 0) { await page.keyboard.press('ArrowLeft'); await pause(page); }
    return where(page);
  };

  function withOnWheel(direction) {
    return {
      init: new Function(`
        var dir = ${JSON.stringify(direction)}, kit;
        Object.defineProperty(window, 'Glasshouse', {
          configurable: true,
          get: function () { return kit; },
          set: function (g) {
            kit = g;
            g.version = 4;
            g.onWheel = function (fn) {
              window.__notch = function (step) { fn(step, dir); };
              document.addEventListener('wheel', function (e) { e.preventDefault(); fn(e.deltaY > 0 ? 1 : -1, dir); });
            };
          }
        });
      `),
    };
  }

  await scenario('Kit API 4, wheel along the row: a notch is Right or Left', base, withOnWheel('horizontal'), async ({ page }) => {
    const a = await start(page);
    ok(a.row >= 0 && a.col >= 0, 'a tile is chosen at the start: ' + show(a));
    await page.evaluate(() => window.__notch(1)); await pause(page);
    const b = await where(page);
    ok(b.row === a.row && b.col === a.col + 1, 'a notch down moves one tile right: ' + show(b));
    await page.evaluate(() => window.__notch(-1)); await pause(page);
    ok(same(await where(page), a), 'a notch up moves it back');
    await page.mouse.move(960, 300);
    await page.mouse.wheel(0, 100); await pause(page);
    const c = await where(page);
    ok(c.row === a.row && c.col === a.col + 1, 'a notch the browser reports counts once: ' + show(c));
  });

  await scenario('Kit API 4, wheel up and down: a notch is Down or Up', base, withOnWheel('vertical'), async ({ page }) => {
    const a = await start(page);
    await page.keyboard.press('ArrowDown'); await pause(page);
    const byKey = await where(page);
    await page.keyboard.press('ArrowUp'); await pause(page);
    ok(same(await where(page), a), 'back where it started after Down and Up');
    await page.evaluate(() => window.__notch(1)); await pause(page);
    const b = await where(page);
    ok(b.row === a.row + 1 && same(b, byKey), 'a notch down goes where Down goes: ' + show(b));
    await page.evaluate(() => window.__notch(-1)); await pause(page);
    ok(same(await where(page), a), 'a notch up goes back');
    await page.evaluate(() => window.__notch(-1)); await pause(page);
    ok(same(await where(page), a), 'nothing above the first row');
    for (let i = 1; i < a.rows; i++) { await page.evaluate(() => window.__notch(1)); await pause(page); }
    const last = await where(page);
    ok(last.row === a.rows - 1, 'notches down reach the last row: ' + show(last));
    const gear = () => page.evaluate(() => /\bsel\b/.test(document.getElementById('gear') ? document.getElementById('gear').className : ''));
    await page.evaluate(() => window.__notch(1)); await pause(page);
    ok(await gear(), 'one more reaches the gear, as Down does');
    await page.evaluate(() => window.__notch(1)); await pause(page);
    ok(await gear(), 'and stays there');
    await page.evaluate(() => window.__notch(-1)); await pause(page);
    ok(!(await gear()) && same(await where(page), last), 'a notch up goes back to the last row');
  });

  await scenario('Older kits: the browser\'s wheel moves along the row', base, {}, async ({ page }) => {
    const a = await start(page);
    await page.mouse.move(960, 300);
    await page.mouse.wheel(0, 100); await pause(page);
    const b = await where(page);
    ok(b.row === a.row && b.col === a.col + 1, 'a notch down moves one tile right: ' + show(b));
    await page.mouse.wheel(0, -100); await pause(page);
    ok(same(await where(page), a), 'a notch up moves it back');
  });
};
