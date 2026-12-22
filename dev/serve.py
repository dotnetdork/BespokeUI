#!/usr/bin/env python3
"""Runs the launcher on this computer, the way Glasshouse serves it on the TV.

    py dev/serve.py                 then open http://localhost:8765/
    py dev/serve.py --port 9000
    py dev/serve.py --kit 0.175     start with an older Glasshouse's kit (or tv: the TV's own)

The launcher page gets Glasshouse's own home-kit.js first in its <head>, as on
the TV (Glasshouse 0.189's unless --kit or the preview chooses another), and
this server answers the requests home-kit.js makes (/api/home/...)
from dev/snapshot/, which dev/snapshot.py copies from the TV. Nothing here
talks to the TV: opening a tile only logs it. Without a snapshot it uses a
small demo list of apps and inputs.

Standard library only. Serves on localhost only.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LAUNCHER = os.path.join(ROOT, 'launcher')
SNAP = os.path.join(HERE, 'snapshot')
STORE = os.path.join(SNAP, 'store.json')          # the working copy the launcher writes
STORE_TV = os.path.join(SNAP, 'store.tv.json')    # as copied from the TV, for Reset
KIT_TV = os.path.join(SNAP, 'home-kit.js')     # the TV's own, as dev/snapshot.py copies it
# Glasshouse's home-kit.js from its releases (MIT licence, github.com/rorygallagher2024/glasshouse),
# fetched once into dev/snapshot/kits/ and checked against these SHA-256 sums. 0.189 is the
# latest (kit API 7: setHidden and setOrder, and a page loaded ahead isn't closed behind an
# app until it has been shown); 0.183 the first with onBeat, IPTV and launcher settings
# (API 6); 0.178 the first with onWheel (API 4); 0.175 the one before it (API 3), for the
# older path.
KITS = {
    '0.189': ('v0.189.0', '63eae275b1c170c1f61a101afbfce26b5f8981f5894a67a654c9aeafc6a1d556'),
    '0.183': ('v0.183.0', 'e96dca8b6116a3978f5714ab5dae37ee0a242e4aa295ee7067ff7fc4c71a1a12'),
    '0.178': ('v0.178.0', 'b5da33bc309bb98083ff56311775a0fa160aeb62d333a783a84276508a10bda0'),
    '0.175': ('v0.175.0', '6958329ce192c1a3dfdaf0968d396bb1a44fa63a31be8a0a4117c180d2b8d40d'),
}
KIT_URL = 'https://raw.githubusercontent.com/rorygallagher2024/glasshouse/%s/server/assets/home-kit.js'
KIT_LOCK = threading.Lock()  # one fetch of a kit at a time
STORE_LIMIT = 256 * 1024

# The only kinds of file the preview serves: what the launcher, its packs and the
# snapshot's icons use. Anything else is answered 404.
TYPES = {
    '.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8',
    '.txt': 'text/plain; charset=utf-8',
    '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
    '.gif': 'image/gif', '.svg': 'image/svg+xml', '.ico': 'image/x-icon',
    '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.otf': 'font/otf',
    '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg',
    '.mp4': 'video/mp4', '.webm': 'video/webm',
}

# Used until dev/snapshot.py has copied the TV's own list.
DEMO = {
    'ok': True,
    'apps': [{'id': i, 'title': t, 'icon': None} for i, t in [
        ('netflix', 'Netflix'), ('amazon', 'Amazon Prime Video'), ('hulu', 'Hulu'),
        ('youtube.leanback.v4', 'YouTube'), ('org.webosbrew.hbchannel', 'Homebrew Channel'),
        ('com.webos.app.browser', 'Web Browser'), ('com.webos.app.music', 'Music'),
        ('com.webos.app.photovideo', 'Photo & Video'), ('com.webos.app.tvuserguide', 'User Guide')]],
    'devices': [{'id': 'hdmi%d' % n, 'name': 'HDMI %d' % n, 'port': n, 'kind': 'hdmi', 'unused': n == 3}
                for n in (1, 2, 3, 4)],
    'layout': {}, 'order': {}, 'text': {}, 'layoutVersion': 1,
}
# Added to the list while "Fill System row" is on, to see a System row longer than the screen.
MORE_SYSTEM = [{'id': i, 'title': t, 'icon': None} for i, t in [
    ('com.webos.app.livetv', 'Live TV'), ('com.webos.app.tvguide', 'TV Guide'),
    ('com.webos.app.miracast', 'Screen Share'), ('com.webos.app.discovery', 'LG Content Store'),
    ('com.webos.app.gallery', 'Gallery'), ('com.webos.app.search', 'Search'),
    ('com.webos.app.dvrpopup', 'Recordings'), ('com.webos.app.sportsalert', 'Sports Alert'),
    ('com.webos.app.connectionmanager', 'Device Connector'), ('com.webos.app.stbsetup', 'Set-Top Box Setup')]]

LOCK = threading.Lock()
STORE_LOCK = threading.RLock()  # one reader or writer of store.json at a time (Windows can't replace an open file)


def helper_url(name):
    """The Pi helper's address for 'indoor' or 'pihole', as launcher/config.js sets it."""
    try:
        with open(os.path.join(LAUNCHER, 'config.js'), encoding='utf-8') as f:
            text = '\n'.join(l for l in f.read().splitlines() if not l.lstrip().startswith('//'))
            m = re.search(r"['\"]?%s['\"]?\s*:\s*['\"]([^'\"]+)['\"]" % name, text)
        return m.group(1) if m else None
    except OSError:
        return None

STATE = {
    'covered': False,       # an app is "open" over the launcher
    'layoutVersion': 1,     # raised to make home-kit.js call onChanged
    'off': {},              # input id -> True/False, overriding "nothing plugged in"
    'weather': 'live',      # live | glasshouse (a place in °F) | glasshouse-c (a place in °C) | none
    'indoor': 'live',       # live (the real helper on the Pi) | heating | cooling | idle | none (not answering)
    'pihole': 'live',       # live (the real helper on the Pi) | on | off (blocking turned off) | none (not answering)
    'opened': [],           # what the launcher asked to open, newest last
    'fullSystem': False,    # add MORE_SYSTEM to the app list
    'kit': '0.189',         # which home-kit.js: a key of KITS, or 'tv' for dev/snapshot's (set by --kit)
    'wheelDirection': 'horizontal',  # the dashboard's Magic Remote wheel: horizontal | vertical
    'close': 'off',         # Glasshouse closing the page while covered: off | 120 (2 minutes) | 10 (seconds)
    'settingsAt': 0,        # raised by a dashboard save (/dev/state settings), which kit 5's storage.onChange sees
}


def snapshot_ok():
    return os.path.exists(os.path.join(SNAP, 'catalogue.json'))


def read_json(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(value, f, indent=1)
    os.replace(tmp, path)


def catalogue():
    cat = read_json(os.path.join(SNAP, 'catalogue.json'), None) or json.loads(json.dumps(DEMO))
    with LOCK:
        cat['layout'] = dict(cat.get('layout') or {}, wheelDirection=STATE['wheelDirection'])
        for d in cat.get('devices') or []:
            if d.get('id') in STATE['off']:
                d['unused'] = STATE['off'][d['id']]
        cat['layoutVersion'] = STATE['layoutVersion']
        if STATE['fullSystem']:
            have = set(a.get('id') for a in cat.get('apps') or [])
            cat['apps'] = (cat.get('apps') or []) + [dict(a) for a in MORE_SYSTEM if a['id'] not in have]
    return cat


def store_values():
    with STORE_LOCK:
        return _store_values()


# launcher.json's settings: { key: default }, filled in as Glasshouse does (settingfields.js).
def setting_specs():
    m = read_json(os.path.join(LAUNCHER, 'launcher.json'), {})
    return {s['key']: s for s in ((m.get('settings') or []) if isinstance(m, dict) else [])
            if isinstance(s, dict) and isinstance(s.get('key'), str)}


# Whether the dashboard would take v for this setting: of its type, one of a select's
# options, within a text's length or a number's range.
def setting_ok(s, v):
    kind = s.get('type')
    if kind == 'toggle':
        return isinstance(v, bool)
    if kind == 'select':
        return any(isinstance(o, dict) and o.get('value') == v for o in s.get('options') or []) and isinstance(v, str)
    if kind == 'text':
        return isinstance(v, str) and len(v) <= (s.get('maxLength') or 200)
    if kind == 'number':
        return (type(v) in (int, float) and (not isinstance(s.get('min'), (int, float)) or v >= s['min'])
                and (not isinstance(s.get('max'), (int, float)) or v <= s['max']))
    return False


def setting_defaults():
    out = {}
    for s in setting_specs().values():
        kind, d = s.get('type'), s.get('default')
        if kind == 'toggle':
            out[s['key']] = d is True
        elif kind == 'select':
            vals = [o.get('value') for o in s.get('options') or [] if isinstance(o, dict)]
            out[s['key']] = d if d in vals else (vals[0] if vals else '')
        elif kind == 'number':
            out[s['key']] = d if isinstance(d, (int, float)) else (s.get('min') or 0)
        elif kind == 'text':
            out[s['key']] = d if isinstance(d, str) else ''
    return out


# What a launcher reads from the store: a setting the owner hasn't changed reads as its default.
def store_with_defaults():
    values = store_values()
    for k, d in setting_defaults().items():
        values.setdefault(k, d)
    return values


def _store_values():
    if not os.path.exists(STORE):
        values = read_json(STORE_TV, {})
        write_json(STORE, values)
        return values
    return read_json(STORE, {})


def kit_bytes(which):
    """The chosen home-kit.js, as Glasshouse serves it."""
    if which == 'tv':
        with open(KIT_TV, 'rb') as f:
            return f.read()
    tag, sha = KITS[which]
    path = os.path.join(SNAP, 'kits', 'home-kit-%s.js' % tag)
    with KIT_LOCK:
        if not os.path.exists(path):
            print('home-kit.js: fetching Glasshouse %s\'s from GitHub' % tag)
            with urllib.request.urlopen(KIT_URL % tag, timeout=20) as r:
                data = r.read()
            if hashlib.sha256(data).hexdigest() != sha:
                raise OSError('Glasshouse %s\'s home-kit.js from GitHub is not the expected file' % tag)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + '.tmp', 'wb') as f:
                f.write(data)
            os.replace(path + '.tmp', path)
    with open(path, 'rb') as f:
        data = f.read()
    if hashlib.sha256(data).hexdigest() != sha:
        raise OSError('dev/snapshot/kits/home-kit-%s.js has changed: delete it to fetch it again' % tag)
    return data


def kit():
    """The kit, with Glasshouse's two-minute close shortened for the quick test."""
    with LOCK:
        which, close = STATE['kit'], STATE['close']
    data = kit_bytes(which)
    if close == '10':
        quick = re.sub(rb'CLOSE_BEHIND_MS\s*=\s*120000\b', b'CLOSE_BEHIND_MS = 10000', data, count=1)
        if quick == data:
            print('home-kit.js: this kit has no two-minute close to shorten; it closes after its own time')
        data = quick
    return data


def tv_kit():
    """True when dev/snapshot.py has copied the TV's own kit. (The preview once fetched
    0.175's to the same place when there was no snapshot, so a kit without the rest of a
    snapshot isn't taken for the TV's.)"""
    return os.path.exists(KIT_TV) and snapshot_ok()


def kit_version(which):
    """The kit's API version (Glasshouse.version), read from its text."""
    try:
        m = re.search(rb'\bversion: (\d+),', kit_bytes(which))
        return int(m.group(1)) if m else None
    except (OSError, KeyError):
        return None


# Dev-only additions to the launcher page, after home-kit.js:
# Backspace or Escape stand in for the remote's Back (461), and in the weather
# test modes Open-Meteo is made unreachable, as it can be on the TV.
SHIM = r'''(function () {
  var BLOCK_METEO = %s;
  function back(e) {
    if (e.keyCode !== 8 && e.keyCode !== 27) return;
    e.preventDefault(); e.stopImmediatePropagation();
    var ev = document.createEvent('Event');
    ev.initEvent(e.type, true, true);
    ev.keyCode = ev.which = 461;
    document.dispatchEvent(ev);
  }
  window.addEventListener('keydown', back, true);
  window.addEventListener('keyup', back, true);
  // Glasshouse's kit closes a standalone launcher after two minutes behind an app. A page in
  // the preview's frame can't close itself, so it tells the preview, which stands in for that.
  window.close = function () {
    if (window.parent !== window) window.parent.postMessage({ bespokePreview: 'closed' }, location.origin);
  };
  // The Nest helper lives on the home network; here this server stands in for it. Without
  // a config.js, these addresses turn the corner widgets on, for the buttons to drive.
  if (!window.BESPOKE) window.BESPOKE = { indoor: 'http://helper:8099/indoor', pihole: 'http://helper:8099/pihole' };
  var open0 = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (m, url) {
    var a = [].slice.call(arguments);
    if (/:8099\/indoor/.test(String(url))) a[1] = '/dev/indoor';
    if (/:8099\/pihole/.test(String(url))) a[1] = '/dev/pihole';
    return open0.apply(this, a);
  };
  if (BLOCK_METEO) {
    var open = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function (m, url) {
      var a = [].slice.call(arguments);
      if (/open-meteo\.com/.test(String(url))) a[1] = 'http://127.0.0.1:9/blocked-for-test';
      return open.apply(this, a);
    };
  }
})();
'''


class Handler(BaseHTTPRequestHandler):
    server_version = 'bespokeui-dev'

    def log_message(self, fmt, *args):
        pass  # quiet: only opens and errors are printed

    def send(self, code, body, ctype='application/json; charset=utf-8'):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode('utf-8')
        elif isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        try:
            return json.loads(self.rfile.read(n) or b'{}')
        except ValueError:
            return {}

    def file(self, base, rel):
        path = os.path.normpath(os.path.join(base, rel))
        ext = os.path.splitext(path)[1].lower()
        ctype = TYPES.get(ext)
        if not path.startswith(base + os.sep) or not os.path.isfile(path):
            return self.send(404, {'ok': False, 'error': 'not found'})
        if not ctype:
            print('not served: %s (add its type to TYPES in dev/serve.py)' % (ext or 'a file with no extension'))
            return self.send(404, {'ok': False, 'error': 'the preview does not serve %s files' % (ext or 'extensionless')})
        with open(path, 'rb') as f:
            data = f.read()
        self.send(200, data, ctype)

    def local(self):
        """True for a request from this computer's own pages. Being bound to 127.0.0.1 keeps
        other machines out, but not a page in this computer's browser, so a request must pass
        all of these:
        - Host: a site that points its own name at 127.0.0.1 (DNS rebinding) still arrives
          under that name, so any other Host is refused.
        - Origin: a cross-site fetch or POST carries the other site's Origin.
        - Sec-Fetch-Site: a page elsewhere that loads a file here with <script src> or <img>
          sends no Origin at all, but the browser marks the request cross-site (or same-site,
          from another port on localhost). Only same-origin (the preview's own pages) and none
          (typed in the address bar) pass. Tools like curl send none of these headers.
        - Referer: the page it came from, when given, must be the preview's own.
        - A browser (any User-Agent starting Mozilla, as every browser's does) must also send
          Sec-Fetch-Site and have it say same-origin or none: a browser too old to send it
          (before about 2023 for Safari) or a page that hides its Referer can't otherwise be
          told apart from another site's page, so it is refused. Use a current browser.
        Checked in parse_request, so every request is checked, whatever its method."""
        port = self.server.server_address[1]
        mine = ('127.0.0.1:%d' % port, 'localhost:%d' % port) + (('127.0.0.1', 'localhost') if port == 80 else ())
        pages = ['http://' + h for h in mine]
        h = self.headers
        origin, site, referer = h.get('Origin'), h.get('Sec-Fetch-Site'), h.get('Referer')
        browser = (h.get('User-Agent') or '').startswith('Mozilla')
        if ((h.get('Host') or '').lower() in mine
                and not (browser and site is None)
                and (origin is None or origin.lower() in pages)
                and (site is None or site.lower() in ('same-origin', 'none'))
                and (referer is None or any(referer.lower() == p or referer.lower().startswith(p + '/') for p in pages))):
            return True
        self.send(403, {'ok': False, 'error': 'open the preview at http://localhost:%d/ in a current browser' % port})
        return False

    def parse_request(self):
        # Every request passes local() before any do_* method sees it.
        if not super().parse_request():
            return False
        if not self.local():
            self.close_connection = True
            return False
        return True

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        p, q = url.path, urllib.parse.parse_qs(url.query)
        if p in ('/', '/preview', '/preview.html'):
            return self.file(HERE, 'preview.html')
        if p in ('/home/launcher', '/home/launcher/', '/home/launcher/index.html'):
            if p == '/home/launcher':
                self.send_response(302); self.send_header('Location', '/home/launcher/'); self.end_headers(); return
            with open(os.path.join(LAUNCHER, 'index.html'), encoding='utf-8') as f:
                html = f.read()
            tags = '<script src="/assets/home-kit.js"></script><script src="/dev/shim.js"></script>'
            if q.get('preload', [''])[0] == '1':
                # Loaded ahead (the preview's Load ahead): webOS's launch parameters say so,
                # set before the kit and the launcher read them.
                tags = '<script src="/dev/preload.js"></script>' + tags
            html = re.sub(r'(<head[^>]*>)', lambda m: m.group(1) + tags, html, count=1, flags=re.I)
            return self.send(200, html, 'text/html; charset=utf-8')
        if p.startswith('/home/launcher/'):
            return self.file(LAUNCHER, urllib.parse.unquote(p[len('/home/launcher/'):]))
        if p == '/assets/home-kit.js':
            try:
                return self.send(200, kit(), 'application/javascript; charset=utf-8')
            except OSError as e:
                print('home-kit.js: %s' % e)
                return self.send(503, 'console.error(%s);' % json.dumps('home-kit.js: ' + str(e)), 'application/javascript; charset=utf-8')
        if p == '/dev/shim.js':
            with LOCK:
                block = STATE['weather'] != 'live'
            return self.send(200, SHIM % ('true' if block else 'false'), 'application/javascript; charset=utf-8')
        if p == '/dev/preload.js':
            # Not PalmSystem: the kit takes that for the TV and opens its wheel stream.
            return self.send(200, 'window.webOSSystem = { launchParams: \'{"preload":true}\' };', 'application/javascript; charset=utf-8')
        if p == '/dev/state':
            with LOCK:
                s = dict(STATE, opened=STATE['opened'][-20:])
            s['snapshot'] = snapshot_ok()
            s['kits'] = [{'id': k, 'label': 'Glasshouse ' + k} for k in KITS]
            if tv_kit():
                s['kits'].append({'id': 'tv', 'label': "The TV's (kit %s)" % (kit_version('tv') or '?')})
            return self.send(200, s)
        if p == '/dev/pihole':
            with LOCK:
                how = STATE['pihole']
            if how == 'none':
                return self.send(503, {'ok': False})
            if how == 'live':
                # The real numbers, from the helper on the Pi-hole box (helper/).
                try:
                    u = helper_url('pihole')
                    if not u:
                        return self.send(503, {'ok': False, 'error': 'no pihole helper address in launcher/config.js'})
                    with urllib.request.urlopen(u, timeout=8) as r:
                        return self.send(200, json.loads(r.read()))
                except (OSError, ValueError):
                    return self.send(503, {'ok': False, 'error': 'the helper on the Pi did not answer'})
            # Numbers like the real Pi-hole's on a normal day.
            on = how == 'on'
            return self.send(200, {'total': 60388, 'blocked': 7240 if on else 1, 'blocking': on, 'cached': 42854,
                                   'clients': 13, 'domains': 4074, 'gravity': 360072, 'replyMs': 31.3, 'age': 30})
        if p == '/dev/indoor':
            with LOCK:
                how = STATE['indoor']
            if how == 'none':
                return self.send(503, {'ok': False})
            if how == 'live':
                # The Nest's real numbers, from the helper on the Pi-hole box (helper/).
                try:
                    u = helper_url('indoor')
                    if not u:
                        return self.send(503, {'ok': False, 'error': 'no indoor helper address in launcher/config.js'})
                    with urllib.request.urlopen(u, timeout=8) as r:
                        return self.send(200, json.loads(r.read()))
                except (OSError, ValueError):
                    return self.send(503, {'ok': False, 'error': 'the helper on the Pi did not answer'})
            if how == 'cooling':
                return self.send(200, {'temp': 24.4, 'humidity': 55, 'mode': 'cool', 'coolTo': 22.8, 'running': 'cool', 'age': 42})
            return self.send(200, {'temp': 21.7, 'humidity': 41, 'mode': 'heat', 'heatTo': 22.2,
                                   'running': 'heat' if how == 'heating' else 'idle', 'age': 42})
        if p == '/api/home/catalogue':
            return self.send(200, catalogue())
        if p == '/api/home/icon':
            index = read_json(os.path.join(SNAP, 'icons', 'index.json'), {})
            name = index.get((q.get('id') or [''])[0])
            if not name:
                return self.send(404, {'ok': False, 'error': 'no icon'})
            return self.file(os.path.join(SNAP, 'icons'), name)
        if p == '/api/home/store':
            return self.send(200, {'ok': True, 'launcher': 'own', 'values': store_with_defaults()})
        if p == '/api/home/weather':
            with LOCK:
                mode = STATE['weather']
            if mode == 'none':
                return self.send(200, {'ok': False})
            if mode == 'glasshouse-c':
                # A place where Glasshouse reads in Celsius: its kit passes the number on without the unit.
                return self.send(200, {'ok': True, 'condition': 'rainy', 'temp': 12, 'city': 'Demo', 'unit': 'C', 'source': 'internet'})
            w = read_json(os.path.join(SNAP, 'weather.json'), None)
            if not (w and w.get('ok')):
                w = {'ok': True, 'condition': 'partlycloudy', 'temp': 41, 'city': 'Demo'}
            return self.send(200, w)
        if p == '/api/home/channels':
            return self.send(200, {'ok': True, 'channels': []})
        self.send(404, {'ok': False, 'error': 'not found'})

    def do_POST(self):
        p = urllib.parse.urlsplit(self.path).path
        b = self.body()
        if p == '/api/home/beat':
            with LOCK:
                return self.send(200, {'ok': True, 'launcher': 'own', 'build': 'dev', 'covered': STATE['covered'],
                                       'saver': False, 'standalone': STATE['close'] != 'off', 'enabled': True,
                                       'wheelDirection': STATE['wheelDirection'],
                                       'layoutVersion': STATE['layoutVersion'],
                                       'launcherSettings': 'own-%d' % STATE['settingsAt']})
        if p == '/api/home/open':
            kind, ident = b.get('kind'), b.get('id')
            what = {'app': 'app', 'dev': 'input', 'ch': 'channel', 'lg': "LG's Home"}.get(kind, kind)
            print('open: %s %s' % (what, ident or ''))
            with LOCK:
                STATE['opened'].append({'kind': what, 'id': ident, 'at': time.strftime('%H:%M:%S')})
                STATE['covered'] = True  # as on the TV: the app now covers the launcher
            return self.send(200, {'ok': True})
        if p == '/api/home/store':
            key, value = str(b.get('key', '')), b.get('value')
            if not key:
                return self.send(400, {'ok': False, 'error': 'key is required'})
            with STORE_LOCK:
                values = store_values()
                if value is None:
                    values.pop(key, None)
                else:
                    values[key] = value
                too_big = len(json.dumps(values).encode('utf-8')) > STORE_LIMIT
                if not too_big:
                    write_json(STORE, values)
            if too_big:
                return self.send(413, {'ok': False, 'error': 'storage is limited to 256 KB'})
            return self.send(200, {'ok': True})
        if p == '/dev/state':
            with LOCK:
                if 'covered' in b:
                    STATE['covered'] = bool(b['covered'])
                if b.get('changed'):
                    STATE['layoutVersion'] += 1
                if isinstance(b.get('off'), dict):
                    STATE['off'].update({str(k): bool(v) for k, v in b['off'].items()})
                if b.get('weather') in ('live', 'glasshouse', 'glasshouse-c', 'none'):
                    STATE['weather'] = b['weather']
                if b.get('indoor') in ('live', 'heating', 'cooling', 'idle', 'none'):
                    STATE['indoor'] = b['indoor']
                if b.get('pihole') in ('live', 'on', 'off', 'none'):
                    STATE['pihole'] = b['pihole']
                if 'fullSystem' in b:
                    STATE['fullSystem'] = bool(b['fullSystem'])
                    STATE['layoutVersion'] += 1
                if isinstance(b.get('kit'), str) and (b['kit'] in KITS or (b['kit'] == 'tv' and tv_kit())):
                    STATE['kit'] = b['kit']
                if b.get('wheelDirection') in ('horizontal', 'vertical'):
                    STATE['wheelDirection'] = b['wheelDirection']
                if b.get('close') in ('off', '120', '10'):
                    STATE['close'] = b['close']
                if b.get('clearLog'):
                    STATE['opened'] = []
            # A dashboard save: { key: value } for launcher.json's settings, null putting one
            # back to its default. Unlike the launcher's own writes, Glasshouse marks it on the
            # heartbeat, so the page reads them again.
            if isinstance(b.get('settings'), dict):
                known = setting_specs()
                with STORE_LOCK:
                    values = store_values()
                    for k, v in b['settings'].items():
                        if k not in known:
                            continue
                        if v is None:
                            values.pop(k, None)
                        elif setting_ok(known[k], v):
                            values[k] = v
                    write_json(STORE, values)
                with LOCK:
                    STATE['settingsAt'] += 1
            if b.get('resetStore'):
                with STORE_LOCK:
                    write_json(STORE, read_json(STORE_TV, {}))
            return self.send(200, {'ok': True})
        self.send(404, {'ok': False, 'error': 'not found'})


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--kit', choices=sorted(KITS) + ['tv'], default='0.189',
                    help="which Glasshouse home-kit.js to start with (tv: dev/snapshot's, from the TV)")
    args = ap.parse_args()
    if args.kit == 'tv' and not tv_kit():
        sys.exit('No home-kit.js in dev/snapshot yet: run dev/snapshot.py with the TV on, or choose a --kit version.')
    STATE['kit'] = args.kit
    sys.stdout.reconfigure(line_buffering=True)
    try:
        httpd = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    except OSError as e:
        sys.exit('Could not use port %d (%s). On Windows the port may be reserved: try --port with another.' % (args.port, e))
    print('BespokeUI preview: http://localhost:%d/' % args.port)
    print('Using %s.' % ('the snapshot in dev/snapshot' if snapshot_ok() else 'a demo list (run dev/snapshot.py with the TV on for its own)'))
    print('Ctrl+C to stop.')
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
