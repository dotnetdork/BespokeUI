'use strict';
// Runs every *.test.js here against one dev/serve.py. node run.js [part of a file name]...
const fs = require('fs');
const path = require('path');
const lib = require('./lib');

(async () => {
  const only = process.argv.slice(2);
  const files = fs.readdirSync(__dirname).filter((f) => f.endsWith('.test.js') && (!only.length || only.some((o) => f.includes(o)))).sort();
  if (!files.length) { console.log('no test file matches ' + only.join(' ')); process.exitCode = 1; return; }
  const server = await lib.startServer();
  try {
    for (const f of files) {
      console.log('# ' + f);
      await require(path.join(__dirname, f))(server.base, lib);
    }
  } catch (e) {
    lib.fail('stopped: ' + (e && e.stack || e));
  } finally {
    server.stop();
  }
  console.log(lib.failures() ? lib.failures() + ' check(s) failed' : 'all checks passed');
  process.exitCode = lib.failures() ? 1 : 0;
})();
