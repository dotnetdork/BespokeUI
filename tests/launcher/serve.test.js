'use strict';
// The preview server (dev/serve.py) answers only this computer's own pages: requests that
// another site's page could make (DNS rebinding, a cross-site fetch or POST, a <script src>
// or <img> that sends no Origin) are refused. Sent straight to the server, as a browser
// would send each one.
const http = require('http');

function ask(base, method, path, headers, body) {
  const u = new URL(base);
  return new Promise((resolve) => {
    const req = http.request({ host: '127.0.0.1', port: u.port, method, path,
      headers: Object.assign({ Host: u.host }, headers) }, (res) => { res.resume(); resolve(res.statusCode); });
    req.on('error', () => resolve(0));
    req.end(body);
  });
}

module.exports = async (base, { ok }) => {
  console.log('-- Preview server: who it answers');
  const own = base;                          // http://localhost:<port>
  // Any file works: every request passes the same check first. index.html is always there
  // (config.js is private and git-ignored, so CI has none).
  const cfg = '/home/launcher/index.html';
  const cases = [
    ['a tool such as curl (no browser headers)', 'GET', cfg, {}, 200],
    ['at 127.0.0.1 instead of localhost', 'GET', cfg, { Host: '127.0.0.1:' + new URL(base).port, 'Sec-Fetch-Site': 'same-origin' }, 200],
    ['typed in the address bar', 'GET', cfg, { 'Sec-Fetch-Site': 'none' }, 200],
    ['the preview\'s own page', 'GET', cfg, { 'Sec-Fetch-Site': 'same-origin', Referer: own + '/home/launcher/' }, 200],
    ['the preview\'s own POST', 'POST', '/dev/state', { 'Sec-Fetch-Site': 'same-origin', Origin: own, 'Content-Type': 'application/json' }, 200],
    ['DNS rebinding (another Host)', 'GET', cfg, { Host: 'evil.test:' + new URL(base).port }, 403],
    ['cross-site fetch (another Origin)', 'GET', cfg, { Origin: 'http://evil.test' }, 403],
    ['cross-site <script src> (no Origin)', 'GET', cfg, { 'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Dest': 'script', Referer: 'http://evil.test/' }, 403],
    ['another port on localhost (same-site)', 'GET', cfg, { 'Sec-Fetch-Site': 'same-site', Referer: 'http://localhost:1/' }, 403],
    ['an old browser: another page as Referer', 'GET', cfg, { Referer: 'http://evil.test/' }, 403],
    ['a Referer that only starts like ours', 'GET', cfg, { Referer: own + '.evil.test/' }, 403],
    ['cross-site form POST', 'POST', '/dev/state', { Origin: 'http://evil.test', 'Content-Type': 'text/plain' }, 403],
    ['sandboxed POST (Origin null)', 'POST', '/dev/state', { Origin: 'null' }, 403],
    ['a browser that sends no Sec-Fetch-Site, Origin or Referer', 'GET', cfg, { 'User-Agent': 'Mozilla/5.0 (old)' }, 403],
    ['a browser on its own page, typed in', 'GET', cfg, { 'User-Agent': 'Mozilla/5.0', 'Sec-Fetch-Site': 'none' }, 200],
    ['another method (OPTIONS) from another Host', 'OPTIONS', cfg, { Host: 'evil.test:' + new URL(base).port }, 403],
    ['another method (PUT) from another site', 'PUT', '/dev/state', { 'Sec-Fetch-Site': 'cross-site' }, 403],
  ];
  for (const [what, method, path, headers, want] of cases) {
    const got = await ask(base, method, path, headers, method === 'POST' ? '{}' : undefined);
    ok(got === want, what + ': ' + got + (got === want ? '' : ' (want ' + want + ')'));
  }
};
