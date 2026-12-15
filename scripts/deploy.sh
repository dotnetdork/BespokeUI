#!/bin/sh
# Builds the launcher and installs it as Glasshouse's custom launcher on the TV.
#
#   scripts/deploy.sh [ssh-host]      (default: tv, an alias in ~/.ssh/config)
#
# The upload is made from the TV itself (to 127.0.0.1:8080), which Glasshouse
# allows without sideloading being switched on or a token. Glasshouse keeps the
# launcher chosen if it already is; otherwise choose it under Home > Launcher.
set -e
HOST=${1:-tv}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
python3 "$ROOT/scripts/check-es5.py" "$ROOT/launcher/index.html" 2>/dev/null || python "$ROOT/scripts/check-es5.py" "$ROOT/launcher/index.html"
python3 "$ROOT/scripts/build.py" 2>/dev/null || python "$ROOT/scripts/build.py"
ZIP="$ROOT/dist/bespokeui.zip"

ssh -o BatchMode=yes "$HOST" 'cat > /media/developer/temp/bespokeui.zip' < "$ZIP"
ssh -o BatchMode=yes "$HOST" 'cat > /media/developer/temp/bespokeui-upload.js' <<'JS'
var http = require('http'), fs = require('fs');
var buf = fs.readFileSync(process.argv[2]);
var req = http.request({ host: '127.0.0.1', port: 8080, method: 'POST',
  path: '/api/home/launcher/upload?name=' + encodeURIComponent(process.argv[3]),
  headers: { 'Content-Type': 'application/octet-stream', 'Content-Length': buf.length, 'Origin': 'http://127.0.0.1:8080' } },
  function (res) { var d = ''; res.on('data', function (c) { d += c; }); res.on('end', function () {
    console.log(res.statusCode === 200 && /"ok":true/.test(d) ? 'uploaded' : 'upload failed: ' + res.statusCode + ' ' + d.slice(0, 200));
    process.exitCode = res.statusCode === 200 ? 0 : 1;
  }); });
req.on('error', function (e) { console.log('upload failed: ' + e.message); process.exitCode = 1; });
req.end(buf);
JS
ssh -o BatchMode=yes "$HOST" 'cd /media/developer/temp && node bespokeui-upload.js bespokeui.zip bespokeui.zip; s=$?; rm -f bespokeui-upload.js bespokeui.zip; exit $s'
