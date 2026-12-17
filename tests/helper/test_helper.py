"""Tests for the Pi helper (helper/bespokeui-helper.py), run on this computer with no Pi.

The Pi-hole and Nest reads are faked and every wait is shrunk to seconds, so it takes about
20 seconds. It exits 1 if any check fails. Run it: python tests/helper/test_helper.py
"""
import http.client
import importlib.util
import json
import os
import socket
import threading
import time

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


# Seconds instead of minutes, and fake readings: a slow Pi-hole and a Nest that always fails.
h.CACHE_SECONDS, h.RETRY_SECONDS, h.MAX_CLIENTS, h.IDLE_SECONDS, h.STALE_SECONDS = 2, 2, 3, 2, 3
h.Handler.timeout = 2
calls = {'pi': 0, 'nest': 0}


def slow_pi():
    calls['pi'] += 1
    time.sleep(1.5)
    return {'total': calls['pi']}


def broken_nest():
    calls['nest'] += 1
    raise RuntimeError('matter down')


h.PIHOLE_FEED.fetch = slow_pi
h.NEST_FEED.fetch = broken_nest
srv = h.Server(('127.0.0.1', 0), h.Handler)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()


def get(path, host=None, origin=None):
    """Returns (status, Access-Control-Allow-Origin, body)."""
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    c.putrequest('GET', path, skip_host=bool(host))
    if host:
        c.putheader('Host', host)
    if origin:
        c.putheader('Origin', origin)
    c.endheaders()
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, r.getheader('Access-Control-Allow-Origin'), body


def main():
    print('-- Which names and pages it answers')
    ok(get('/', host='evil.example:8099')[0] == 403, 'rebinding name refused')
    ok(get('/', host='192.168.1.10:8099')[0] == 200, 'Pi address accepted')
    ok(get('/', host='[fe80::1]:8099')[0] == 200, 'IPv6 address accepted')
    ok(get('/', host='localhost:8099')[0] == 200, 'localhost accepted')
    h.HOSTNAMES.add('pi.hole')
    ok(get('/', host='pi.hole:8099')[0] == 200, 'listed name accepted')
    ok(get('/', origin='http://localhost:8080')[1] == 'http://localhost:8080', 'TV launcher origin may read')
    ok(get('/', origin='http://localhost:9000')[1] == 'http://localhost:9000', 'other Glasshouse port may read')
    ok(get('/', origin='http://evil.example')[1] is None, 'other site may not read')
    ok(get('/', origin='http://localhost.evil.example')[1] is None, 'look-alike origin may not read')
    ok(h.LAUNCHER_ORIGIN.fullmatch('http://localhost\n') is None, 'origin with a newline refused')
    ok(h.host_ok('pi.hole.:8099') and not h.host_ok('other.hole.:8099'), 'trailing-dot name matches listed name')
    ok(h.host_ok('::1') and h.host_ok('localhost.:8099'), 'bare IPv6 and localhost. accepted')
    ok(h.host_ok('evil.example') is False, 'unlisted name still refused')

    print('-- Readings')
    t = time.time()
    s, _, _ = get('/pihole')
    ok(s == 200 and time.time() - t >= 1.4, 'first Pi-hole read fetches')
    time.sleep(2.1)  # now due for a refresh
    res = []
    th = [threading.Thread(target=lambda: res.append(get('/pihole'))) for _ in range(2)]
    [x.start() for x in th]
    [x.join() for x in th]
    ok(calls['pi'] == 2, 'due reading refreshed once, not per request (fetches=%d)' % calls['pi'])
    ok(len(res) == 2 and all(r[0] == 200 for r in res), 'both requests at once answered')
    s1, s2 = get('/indoor')[0], get('/indoor')[0]
    ok(s1 == 503 and s2 == 503 and calls['nest'] == 1, 'failed Nest read remembered (fetches=%d)' % calls['nest'])
    time.sleep(2.1)
    get('/indoor')
    ok(calls['nest'] == 2, 'tried again after RETRY_SECONDS')

    print('-- Connections')
    socks = [socket.create_connection(('127.0.0.1', port)) for _ in range(3)]
    time.sleep(0.3)
    extra = socket.create_connection(('127.0.0.1', port))
    extra.settimeout(3)
    extra.sendall(b'GET / HTTP/1.0\r\n\r\n')
    try:
        data = extra.recv(100)
    except OSError:
        data = b'ERR'
    ok(data == b'', 'a 4th connection is closed while 3 idle ones hold every slot')
    time.sleep(2.5)  # the idle ones time out
    ok(get('/')[0] == 200, 'slots free again after idle connections time out')
    for x in socks + [extra]:
        x.close()
    # A request sent a byte at a time is cut off at IDLE_SECONDS in all.
    tr = socket.create_connection(('127.0.0.1', port))
    tr.settimeout(6)
    t = time.time()
    got = b'x'
    try:
        for ch in b'GET / HTTP/1.0\r\nX-Pad: ' + b'a' * 20:
            tr.sendall(bytes([ch]))
            time.sleep(0.25)
            if time.time() - t > 5:
                break
        got = tr.recv(100)
    except OSError:
        got = b''
    ok(time.time() - t < 4 and got == b'', 'slow sender cut off after %.1fs' % (time.time() - t))
    tr.close()

    print('-- A reading too old to hand out')
    h.STALE_SECONDS = 0.5
    time.sleep(2.1)
    res = []
    th = [threading.Thread(target=lambda: res.append(get('/pihole'))) for _ in range(2)]
    [x.start() for x in th]
    [x.join() for x in th]
    ages = [json.loads(r[2]).get('age') for r in res]
    ok(all(a == 0 for a in ages), 'waits for the refresh instead (ages %s)' % ages)

    print('-- Stopping')
    done = threading.Event()
    srv2 = h.Server(('127.0.0.1', 0), h.Handler)

    def runner():
        try:
            srv2.serve_forever()
        finally:
            done.set()
    threading.Thread(target=runner, daemon=True).start()
    time.sleep(0.2)
    for _ in range(2):
        threading.Thread(target=srv2.shutdown, daemon=True).start()
    ok(done.wait(3), 'a stop signal (twice) ends serving cleanly')
    srv.shutdown()


if __name__ == '__main__':
    try:
        main()
    except Exception as e:  # a crash counts as a failure, not a pass
        ok(False, 'stopped: %r' % e)
    print('%d check(s) failed' % failed if failed else 'all checks passed')
    raise SystemExit(1 if failed else 0)
