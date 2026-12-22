'use strict';
// Sealed helper answers (docs/HELPER.md): with helperKey in config.js the launcher sends a
// fresh code with each request and takes only answers sealed with the key, for that code
// and that feed. Anything else (unsealed, another key, an old answer, the other feed's)
// leaves the widget out and says why in the log. The helper is faked here, sealing the way
// PyNaCl's SecretBox does: the 24-byte nonce, then TweetNaCl's secretbox of the JSON.
const path = require('path');
const nacl = require(path.join(__dirname, '..', '..', 'launcher', 'vendor', 'tweetnacl', 'nacl.min.js'));

const b64 = (bytes) => Buffer.from(bytes).toString('base64');
const KEY = nacl.randomBytes(32), OTHER = nacl.randomBytes(32);

function seal(body, key) {
  const nonce = nacl.randomBytes(24);
  const box = nacl.secretbox(Buffer.from(JSON.stringify(body)), nonce, key);
  const out = new Uint8Array(24 + box.length);
  out.set(nonce); out.set(box, 24);
  return { box: b64(out) };
}

module.exports = async (base, { scenario, ok }) => {
  // how(feed, code): the body the fake helper answers with.
  function run(name, key, how, body, noLib) {
    const st = { asked: [] };
    return scenario(name, base, {
      time: '2026-12-17T12:00:50',
      config: { indoor: 'http://pi.test/indoor', pihole: 'http://pi.test/pihole', helperKey: key },
      route: async (u, route) => {
        if (noLib && /nacl\.min\.js$/.test(u.pathname)) { await route.abort(); return true; }
        if (u.hostname !== 'pi.test') return false;
        const feed = u.pathname.slice(1), code = u.searchParams.get('n');
        st.asked.push(u.pathname + u.search);
        const reading = feed === 'indoor' ? { temp: 21, age: 5 } : { total: 1000, blocked: 100, age: 5 };
        await route.fulfill({ contentType: 'application/json', body: JSON.stringify(how(feed, code, reading)) });
        return true;
      },
    }, async ({ page }) => {
      await page.clock.runFor(2000);
      await page.waitForTimeout(300);
      const having = async (text) => (await page.evaluate(() => window.bespokeLog())).split('\n').filter((l) => l.indexOf(text) !== -1);
      const shown = (id) => page.evaluate((i) => document.getElementById(i).textContent, id);
      await body({ page, st, having, shown });
    });
  }
  const right = (feed, code, reading) => seal(Object.assign({}, reading, { feed, n: code }), KEY);

  await run('Sealed answers for this request open and show', b64(KEY), right, async ({ page, st, having, shown }) => {
    ok(st.asked.length >= 2 && st.asked.every((a) => /\?n=[0-9a-f]{32}$/.test(a)), 'each request carries a fresh code: ' + st.asked.join(' '));
    ok(new Set(st.asked).size === st.asked.length, 'no code is used twice');
    ok(/70°/.test(await shown('indoor')), 'the Nest widget shows the sealed reading: ' + (await shown('indoor')));
    ok(/1,?000/.test(await shown('pihole')), 'the Pi-hole widget too: ' + (await shown('pihole')));
    ok((await having('nest:')).length === 0 && (await having('pi-hole:')).length === 0, 'nothing logged against either');
    ok(await page.evaluate(() => !!(window.nacl && window.nacl.secretbox)), 'TweetNaCl loaded');
  });

  const refused = [
    ['An unsealed answer is refused', (feed, code, reading) => reading, "wasn't sealed"],
    ['An answer sealed with another key is refused', (feed, code, reading) => seal(Object.assign({}, reading, { feed, n: code }), OTHER), "didn't open with the key"],
    ['An old answer replayed (another code) is refused', (feed, code, reading) => seal(Object.assign({}, reading, { feed, n: 'ab'.repeat(16) }), KEY), "didn't open with the key"],
    ["The other feed's answer is refused", (feed, code, reading) => seal(Object.assign({ temp: 21, total: 1000, blocked: 100, age: 5 }, { feed: feed === 'indoor' ? 'pihole' : 'indoor', n: code }), KEY), "didn't open with the key"],
    ['A box too short to hold a nonce is refused', () => ({ box: 'AAAA' }), "didn't open with the key"],
  ];
  for (const [name, how, why] of refused) {
    await run(name, b64(KEY), how, async ({ having, shown }) => {
      ok(!/70°/.test(await shown('indoor')) && !/1,?000/.test(await shown('pihole')), 'neither widget shows it');
      ok((await having('nest: ')).some((l) => l.indexOf(why) !== -1), 'the log says why: ' + (await having('nest: ')).join(' | '));
    });
  }

  await run('A key that is not 32 bytes asks nothing and says so', 'c2hvcnQ=', right, async ({ st, having, shown }) => {
    ok(st.asked.length === 0, 'the helper is never asked (' + st.asked.length + ')');
    ok(!/70°/.test(await shown('indoor')), 'the Nest widget stays out');
    ok((await having("isn't a usable key")).length === 2, 'one line for each feed: ' + (await having("isn't a usable key")).join(' | '));
  });

  await run('A good key with TweetNaCl missing asks nothing and blames the library, not the key', b64(KEY), right, async ({ st, having }) => {
    ok(st.asked.length === 0, 'the helper is never asked (' + st.asked.length + ')');
    ok((await having("can't open sealed answers")).length === 2, 'one line for each feed: ' + (await having("can't open sealed answers")).join(' | '));
    ok((await having("isn't a usable key")).length === 0, 'the key is not blamed');
  }, true);

  await run('Without a key, plain answers work as before and TweetNaCl is not loaded', null, (feed, code, reading) => reading, async ({ page, st, shown }) => {
    ok(st.asked.length >= 2 && st.asked.every((a) => a.indexOf('?') === -1), 'requests carry no code: ' + st.asked.join(' '));
    ok(/70°/.test(await shown('indoor')), 'the Nest widget shows the reading');
    ok(await page.evaluate(() => typeof window.nacl === 'undefined'), 'TweetNaCl not loaded');
  });
};
