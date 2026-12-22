"""Tests for the helper's sealed answers and its address lock (docs/HELPER.md).

Needs PyNaCl, which the helper needs only with a key: python3-nacl on the Pi, and on this
computer pip install -r tests/helper/requirements.txt (CI does the same). Exits 1 if any
check fails. Run it: python tests/helper/test_sealed.py
"""
import base64
import http.client
import importlib.util
import ipaddress
import json
import os
import sys
import tempfile
import threading

from nacl.secret import SecretBox

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location('helper', os.path.join(ROOT, 'helper', 'bespokeui-helper.py'))
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)

failed = 0


def ok(cond, what):
    global failed
    if not cond:
        failed += 1
    print(('PASS ' if cond else 'FAIL ') + what)


def stops(fn, *args):
    """The message fn stopped the helper with, or None when it didn't."""
    try:
        fn(*args)
    except SystemExit as e:
        return str(e)
    return None


def key_file(text):
    folder = tempfile.mkdtemp()
    if text is not None:
        with open(os.path.join(folder, 'helper-key'), 'w', encoding='ascii') as f:
            f.write(text)
    os.environ['CREDENTIALS_DIRECTORY'] = folder
    return h.read_key


KEY = os.urandom(32)
CODE = '0123456789abcdef' * 2


def main():
    print('-- The key file')
    ok(key_file(None)() is None, 'no file: no key, answers go out plain')
    ok(key_file('\n')() is None, 'an empty file: no key')
    ok(key_file(base64.b64encode(KEY).decode() + '\n')() == KEY, 'a 44-character key is read')
    ok('32 bytes' in (stops(key_file('not base64!')) or ''), 'one that is not base64 stops the helper')
    ok('32 bytes' in (stops(key_file(base64.b64encode(KEY[:16]).decode())) or ''), 'a 16-byte key stops the helper')
    ok(stops(key_file('AAAA====\x00')) is not None, 'junk after the padding stops the helper')
    read = key_file(None)
    with open(os.path.join(os.environ['CREDENTIALS_DIRECTORY'], 'helper-key'), 'wb') as f:
        f.write(b'\xc3\xa9' * 22)
    ok(stops(read) is not None, 'a file that is not ASCII stops the helper')
    read = key_file(None)
    os.mkdir(os.path.join(os.environ['CREDENTIALS_DIRECTORY'], 'helper-key'))
    ok("can't be read" in (stops(read) or ''), 'a key that is there but unreadable stops the helper, not sealing')
    saved = sys.modules.get('nacl.secret')
    sys.modules['nacl.secret'] = None   # as if python3-nacl weren't installed
    ok('python3-nacl' in (stops(h.sealer, KEY) or ''), 'a key without PyNaCl stops the helper and says what to install')
    sys.modules['nacl.secret'] = saved
    ok(h.sealer(None) is None, 'no key: no sealing')

    print('-- The address lock')
    ok('not an address' in (stops(h.allowed_addresses, '192.168.1.20, tv.lan') or ''), 'a name in BESPOKEUI_ALLOW stops the helper')
    h.ALLOW = h.allowed_addresses(' 192.168.1.20 ,')
    ok(h.ALLOW == {ipaddress.ip_address('192.168.1.20')}, 'addresses are read, spaces and empty parts skipped')
    ok(h.client_ok('192.168.1.20'), 'the TV is answered')
    ok(not h.client_ok('192.168.1.21'), 'another device is refused')
    ok(h.client_ok('127.0.0.1') and h.client_ok('::1'), 'the Pi itself is answered')
    ok(h.client_ok('::ffff:192.168.1.20') and not h.client_ok('::ffff:192.168.1.21'), 'IPv4 in IPv6 form is read as IPv4')
    ok(not h.client_ok('junk'), 'an unreadable address is refused')
    h.ALLOW = set()
    ok(h.client_ok('192.168.1.21'), 'with no list, anyone on the network is answered')

    print('-- Sealed answers')
    h.SEAL = h.sealer(KEY)
    h.PIHOLE_FEED.fetch = lambda: {'total': 1000, 'blocked': 100}

    def broken():
        raise RuntimeError('matter down')
    h.NEST_FEED.fetch = broken
    srv = h.Server(('127.0.0.1', 0), h.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def get(p):
        c = http.client.HTTPConnection('127.0.0.1', srv.server_address[1], timeout=10)
        c.request('GET', p, headers={'Host': '192.168.1.10:8099'})
        r = c.getresponse()
        body = json.loads(r.read())
        c.close()
        return r.status, body

    s, body = get('/pihole')
    ok(s == 400 and 'key' in body.get('error', ''), 'no code: refused, not answered plain (%d)' % s)
    ok(get('/pihole?n=XYZ')[0] == 400 and get('/pihole?n=' + CODE[:-1])[0] == 400, 'a malformed code is refused')
    s, body = get('/pihole?n=' + CODE)
    ok(s == 200 and set(body) == {'box'}, 'with a code: only a box goes out (%s)' % sorted(body))
    raw = base64.b64decode(body.get('box', ''))
    inside = json.loads(SecretBox(KEY).decrypt(raw[24:], raw[:24])) if len(raw) > 40 else {}
    ok(inside.get('total') == 1000 and inside.get('n') == CODE and inside.get('feed') == 'pihole', 'it opens with the key, with the code and feed inside: %s' % inside)
    ok(get('/pihole?x=1&n=' + CODE)[0] == 200, 'the code may come after other parts of the query')
    s2, body2 = get('/pihole?n=' + CODE)
    ok(body2.get('box') != body.get('box'), 'the same reading sealed twice differs (a fresh nonce each time)')
    s, body = get('/indoor?n=' + CODE)
    ok(s == 503 and 'box' not in body and set(body) == {'ok', 'error'}, 'a failed read is a plain 503 with no reading in it')
    ok(get('/')[1].get('sealed') is True, '/ says the answers are sealed')
    logged, real_log, real_ok = [], h.log, h.client_ok
    h.log, h.client_ok = (lambda *parts: logged.append(' '.join(map(str, parts)))), (lambda a: False)
    first, second = get('/pihole?n=' + CODE)[0], get('/pihole?n=' + CODE)[0]
    h.log, h.client_ok = real_log, real_ok
    ok(first == 403 and second == 403, 'an address not in BESPOKEUI_ALLOW gets 403')
    ok(len([l for l in logged if 'not in BESPOKEUI_ALLOW' in l]) == 1, 'and is logged once: %s' % logged)
    h.SEAL = None
    s, body = get('/pihole?n=' + CODE)
    ok(s == 200 and body.get('total') == 1000, 'with no key, a request with a code is answered plain (the launcher refuses it)')
    srv.shutdown()


if __name__ == '__main__':
    try:
        main()
    except Exception as e:  # a crash counts as a failure, not a pass
        ok(False, 'stopped: %r' % e)
    print('%d check(s) failed' % failed if failed else 'all checks passed')
    raise SystemExit(1 if failed else 0)
