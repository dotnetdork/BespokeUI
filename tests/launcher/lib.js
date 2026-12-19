'use strict';
// Shared by the launcher tests. Starts dev/serve.py on a free port and opens the launcher in
// headless Chromium, with config.js, saved settings and every site outside this computer
// faked, so a test never depends on your own settings or the internet.
const path = require('path');
const net = require('net');
const http = require('http');
const { spawn, spawnSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..', '..');
let failed = 0;

function ok(cond, what) {
  if (!cond) failed++;
  console.log((cond ? 'PASS ' : 'FAIL ') + what);
}
function fail(what) { ok(false, what); }
function failures() { return failed; }

// Playwright from this folder (npm ci), or a copy elsewhere named by PLAYWRIGHT_MODULE.
function playwright() {
  try { return require('playwright'); } catch (e) {
    if (process.env.PLAYWRIGHT_MODULE) return require(process.env.PLAYWRIGHT_MODULE);
    throw e;
  }
}

function sleep(ms) { return new Promise((r) => setTimeout(r, ms)); }

function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.on('error', reject);
    s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => resolve(p)); });
  });
}

function answers(port) {
  return new Promise((resolve) => {
    const req = http.get({ host: '127.0.0.1', port, path: '/', headers: { Host: 'localhost:' + port } }, (res) => { res.resume(); resolve(true); });
    req.on('error', () => resolve(false));
    req.setTimeout(1000, () => { req.destroy(); resolve(false); });
  });
}

// PYTHON names the Python to run it with; otherwise py on Windows, python3 elsewhere. The tests
// use Glasshouse 0.175's kit (API 3, before onWheel), so the same kit runs here and on GitHub
// whatever the preview's default; tests of API 4 fake what they need on top of it. KIT runs
// them with another of dev/serve.py's kits instead, as a check (KIT=0.183 node run.js).
async function startServer() {
  const port = await freePort();
  const py = process.env.PYTHON || (process.platform === 'win32' ? 'py' : 'python3');
  const proc = spawn(py, [path.join(ROOT, 'dev', 'serve.py'), '--port', String(port), '--kit', process.env.KIT || '0.175'], { cwd: ROOT, stdio: ['ignore', 'pipe', 'pipe'] });
  let log = '';
  proc.stdout.on('data', (d) => { log += d; });
  proc.stderr.on('data', (d) => { log += d; });
  for (let i = 0; i < 150; i++) {
    if (proc.exitCode !== null) throw new Error('dev/serve.py stopped:\n' + log);
    if (await answers(port)) return { base: 'http://localhost:' + port, stop: () => stop(proc), log: () => log };
    await sleep(100);
  }
  stop(proc);
  throw new Error('dev/serve.py did not answer:\n' + log);
}

// On Windows, py starts python as a second process; end both.
function stop(proc) {
  if (process.platform === 'win32') spawnSync('taskkill', ['/pid', String(proc.pid), '/T', '/F'], { stdio: 'ignore' });
  else proc.kill();
}

// Opens the launcher. opts: config (the object config.js sets), time (a fixed start time
// for page.clock), route(url, route) for a test's own fakes (return true when handled),
// settle (ms to wait after loading), args (more browser flags), init (a script run before
// the page's own). CHROMIUM names a browser to
// use instead of Playwright's.
async function open(base, opts) {
  opts = opts || {};
  const { chromium } = playwright();
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined, args: ['--mute-audio'].concat(opts.args || []) });
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  const t = { page, browser, external: [], errors: [] };
  page.on('pageerror', (e) => t.errors.push(e.message));
  if (opts.time) await page.clock.install({ time: new Date(opts.time) });
  if (opts.init) await page.addInitScript(opts.init);
  await page.route('**/*', async (route) => {
    const u = new URL(route.request().url());
    if (opts.route && await opts.route(u, route)) return;
    if (u.hostname !== 'localhost') { t.external.push(u.hostname); return route.abort(); }
    if (u.pathname.endsWith('/config.js')) {
      return route.fulfill({ contentType: 'application/javascript', body: 'window.BESPOKE = ' + JSON.stringify(opts.config || {}) + ';' });
    }
    // Settings start empty and are never written to dev/snapshot.
    if (u.pathname === '/api/home/store') {
      const body = route.request().method() === 'GET' ? { ok: true, launcher: 'own', values: {} } : { ok: true };
      return route.fulfill({ contentType: 'application/json', body: JSON.stringify(body) });
    }
    return route.continue();
  });
  await page.goto(base + '/home/launcher/');
  await page.waitForTimeout(opts.settle || 1500);
  return t;
}

// One scenario: opens the launcher, runs body(t), then checks that no script error was
// thrown and no other site was asked.
async function scenario(name, base, opts, body) {
  console.log('-- ' + name);
  const t = await open(base, opts);
  try {
    await body(t);
  } catch (e) {
    fail('scenario stopped: ' + (e && e.stack || e));
  } finally {
    ok(t.errors.length === 0, 'no script errors' + (t.errors.length ? ': ' + t.errors.join(' | ') : ''));
    ok(t.external.length === 0, 'no other site asked' + (t.external.length ? ': ' + [...new Set(t.external)].join(', ') : ''));
    await t.browser.close();
  }
}

module.exports = { ok, fail, failures, sleep, startServer, open, scenario };
