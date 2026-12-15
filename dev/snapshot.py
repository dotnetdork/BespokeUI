#!/usr/bin/env python3
"""Copies what the launcher needs from the TV into dev/snapshot/, for dev/serve.py.

    py dev/snapshot.py --host <the TV's IP address>

Only reads, over Glasshouse's web port: the apps and inputs as arranged on the
dashboard's Home tab, their icons, the launcher's saved settings, Glasshouse's
weather reading, and its home-kit.js. Nothing on the TV is changed. The TV must
be on (in Quick Start+ standby it does not answer).

dev/snapshot/ is left out of git: it holds other companies' icons and this
TV's own settings.
"""
import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.join(HERE, 'snapshot')
EXT = {'image/png': '.png', 'image/jpeg': '.jpg', 'image/gif': '.gif', 'image/webp': '.webp', 'image/svg+xml': '.svg'}


def get(base, path):
    with urllib.request.urlopen(base + path, timeout=15) as r:
        return r.read(), r.headers.get_content_type()


def save(name, data):
    path = os.path.join(SNAP, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--host', required=True, help="the TV's IP address")
    ap.add_argument('--port', type=int, default=8080, help="Glasshouse's port")
    args = ap.parse_args()
    base = 'http://%s:%d' % (args.host, args.port)

    try:
        raw, _ = get(base, '/api/home/catalogue')
    except (urllib.error.URLError, OSError) as e:
        sys.exit('The TV did not answer at %s (%s). Is it on, not in standby?' % (base, e))
    cat = json.loads(raw)
    apps, devices = cat.get('apps') or [], cat.get('devices') or []

    # Icons: kept by app id, served back at the same /api/home/icon?id= address.
    index, missing = {}, 0
    for a in apps:
        icon = a.get('icon')
        if not icon:
            continue
        try:
            data, ctype = get(base, icon if icon.startswith('/') else '/' + icon)
        except (urllib.error.URLError, OSError):
            missing += 1
            continue
        name = hashlib.sha1(a['id'].encode('utf-8')).hexdigest()[:16] + EXT.get(ctype, '.png')
        save(os.path.join('icons', name), data)
        index[a['id']] = name
    save(os.path.join('icons', 'index.json'), json.dumps(index, indent=1).encode('utf-8'))
    save('catalogue.json', json.dumps(cat, indent=1).encode('utf-8'))

    store, _ = get(base, '/api/home/store')
    values = (json.loads(store) or {}).get('values') or {}
    save('store.tv.json', json.dumps(values, indent=1).encode('utf-8'))
    # The working copy starts again from the TV's settings.
    save('store.json', json.dumps(values, indent=1).encode('utf-8'))

    try:
        weather, _ = get(base, '/api/home/weather')
        save('weather.json', weather)
    except (urllib.error.URLError, OSError):
        pass

    kit, _ = get(base, '/assets/home-kit.js')
    save('home-kit.js', kit)

    print('Saved to dev/snapshot: %d apps, %d inputs, %d icons%s, the saved settings and home-kit.js.'
          % (len(apps), len(devices), len(index), (' (%d icons missing)' % missing) if missing else ''))


if __name__ == '__main__':
    main()
