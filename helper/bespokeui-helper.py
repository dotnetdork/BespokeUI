#!/usr/bin/python3
"""BespokeUI helper: serves the numbers for the launcher's corner widgets.

Runs on the Pi-hole box and answers the TV on port 8099 (docs/HELPER.md):
  GET /pihole  ->  { total, blocked, blocking, cached, clients, domains, gravity, replyMs, age }
  GET /indoor  ->  { temp, mode or modeRaw, heatTo, coolTo, running, humidity, age } from the Nest
"age" is how many seconds old the helper's own reading is (it keeps one for 30 seconds).

Pi-hole is read through its own API (v6) with an app password, read from the file
systemd hands over as the credential "pihole-password" (see bespokeui-helper.service).
The Nest is read from the Matter server on this Pi (matter-server.service), which keeps
the thermostat's latest readings; asking it doesn't wake the Nest. Both are only read,
never changed. Python's standard library only.

Only the TV's launcher page may read the answers in a browser: it's served from
http://localhost:<Glasshouse's port> on the TV, so only a localhost Origin gets leave
(CORS). A request must name the Pi by its address, so a web page can't reach the helper
by pointing a name of its own at the Pi (DNS rebinding); to use a name in config.js
instead, list it in BESPOKEUI_HOSTNAMES (docs/HELPER.md).

With a key (the credential "helper-key", docs/HELPER.md) every reading goes out sealed with
it (PyNaCl's SecretBox, from the python3-nacl package), so nothing else on the network can
read the numbers or slip in numbers of its own. The launcher sends a fresh random code with
each request (?n=), and the helper seals it in with the reading, so an old answer replayed
later doesn't pass either. With BESPOKEUI_ALLOW set, only those addresses (the TV's) and the
Pi itself, at 127.0.0.1 or ::1, get an answer at all.
"""
import base64
import ipaddress
import json
import os
import re
import signal
import socket
import struct
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8099
PIHOLE_API = 'http://127.0.0.1/api'
CACHE_SECONDS = 30        # the TV asks every 30 seconds; this only guards against bursts
RETRY_SECONDS = 15        # after a failed reading, how long to answer 503 before trying again
TIMEOUT = 8
MATTER = ('127.0.0.1', 5580)   # matter-server's WebSocket, on this Pi only
MAX_CLIENTS = 16          # requests handled at once; more are closed (the TV asks again in 30 s)
IDLE_SECONDS = 10         # a connection whose request isn't in by then is closed
STALE_SECONDS = 90        # while a refresh runs, older readings than this aren't handed out
# The launcher page on the TV, whatever port Glasshouse uses.
LAUNCHER_ORIGIN = re.compile(r'^http://(localhost|127\.0\.0\.1)(:\d{1,5})?$')
LAUNCHER_HOSTS = {'localhost': 'http://localhost', '127.0.0.1': 'http://127.0.0.1'}
# Names (not addresses) the TV may use for this Pi, from the service file, e.g. "pi.hole,pihole".
HOSTNAMES = set(n.strip().lower().rstrip('.') for n in os.environ.get('BESPOKEUI_HOSTNAMES', '').split(',') if n.strip())
# The launcher's code for one request: 16 random bytes, as 32 lowercase hex digits.
CHALLENGE = re.compile(r'(?:^|&)n=([0-9a-f]{32})(?:&|$)')


def log(*parts):
    print(*parts, file=sys.stderr, flush=True)


def read_password():
    """The app password, or '' when none is set (Pi-hole may then not need one)."""
    folder = os.environ.get('CREDENTIALS_DIRECTORY')
    path = os.path.join(folder, 'pihole-password') if folder else os.environ.get('PIHOLE_PASSWORD_FILE', '')
    try:
        with open(path, encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return ''


def read_key():
    """The 32-byte key, or None when the file is missing or empty (answers then go out plain).
    A file that holds something else, or can't be read, stops the helper: a typo or a wrong
    permission mustn't turn encryption off."""
    folder = os.environ.get('CREDENTIALS_DIRECTORY')
    path = os.path.join(folder, 'helper-key') if folder else os.environ.get('BESPOKEUI_KEY_FILE', '')
    try:
        with open(path, encoding='ascii') as f:
            text = f.read().strip()
    except FileNotFoundError:
        return None
    except OSError as e:
        raise SystemExit('helper-key at %s can\'t be read (%s); see docs/HELPER.md' % (path, e.strerror or e))
    except ValueError:
        text = '?'
    if not text:
        return None
    try:
        key = base64.b64decode(text, validate=True)
    except ValueError:
        key = b''
    if len(key) != 32:
        raise SystemExit('helper-key must be 32 bytes in base64 (44 characters); see docs/HELPER.md')
    return key


def sealer(key):
    """A function that seals a reading for the launcher, or None with no key."""
    if key is None:
        return None
    try:
        from nacl.secret import SecretBox
    except ImportError:
        raise SystemExit('helper-key is set but PyNaCl is missing: sudo apt install python3-nacl')
    box = SecretBox(key)
    # encrypt() picks a random nonce and puts it in front, as the launcher expects.
    return lambda body: {'box': base64.b64encode(bytes(box.encrypt(json.dumps(body).encode()))).decode()}


def allowed_addresses(text):
    """The addresses in BESPOKEUI_ALLOW (comma-separated), or an empty set for anyone on the
    network. One that isn't an address stops the helper, rather than locking out the TV."""
    out = set()
    for part in text.split(','):
        if part.strip():
            try:
                out.add(ipaddress.ip_address(part.strip()))
            except ValueError:
                raise SystemExit('BESPOKEUI_ALLOW holds %r, which is not an address' % part.strip()[:60])
    return out


SEAL = None                   # set in main() from the key
ALLOW = set()                 # set in main() from BESPOKEUI_ALLOW


def client_ok(address):
    """True when ALLOW is empty, or the request comes from one of its addresses or from this Pi
    over loopback (a request to the Pi's own network address comes from that address instead)."""
    if not ALLOW:
        return True
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    if getattr(ip, 'ipv4_mapped', None):
        ip = ip.ipv4_mapped
    return ip.is_loopback or ip in ALLOW


class Feed:
    """One reading (Pi-hole's or the Nest's), kept for CACHE_SECONDS.

    Only one request at a time fetches a new reading, and nothing else waits on it:
    the others get the last reading, with its age, while the fetch runs (or wait for
    the very first one, or one that's grown too old). A failed fetch is remembered for RETRY_SECONDS, so a Pi-hole
    or Matter server that's down isn't asked again by every request."""

    def __init__(self, fetch):
        self.fetch = fetch
        self.fetching = threading.Lock()    # held by the one request fetching
        # (reading, when, error, when it failed): replaced whole, so a reader never sees half
        self.state = (None, 0.0, None, 0.0)

    def _fresh(self):
        """The kept reading and its age if it's still good, else None; raises a recent failure."""
        value, at, error, failed_at = self.state
        now = time.time()
        if value is not None and now - at < CACHE_SECONDS:
            return value, now - at
        if error is not None and now - failed_at < RETRY_SECONDS:
            raise RuntimeError('%s (remembered from %ds ago)' % (error, now - failed_at))
        return None

    def read(self):
        """(reading, age in seconds); raises when there's no reading to give."""
        fresh = self._fresh()
        if fresh:
            return fresh
        if not self.fetching.acquire(blocking=False):
            value, at = self.state[0], self.state[1]
            if value is not None and time.time() - at < STALE_SECONDS:
                return value, time.time() - at          # being refreshed: the last one meanwhile
            if not self.fetching.acquire(timeout=TIMEOUT * 4):
                raise RuntimeError('still waiting for a reading')
        try:
            fresh = self._fresh()                       # another request may have just fetched it
            if fresh:
                return fresh
            try:
                value = self.fetch()
            except Exception as e:
                self.state = (self.state[0], self.state[1], e, time.time())
                raise
            self.state = (value, time.time(), None, 0.0)
            return value, 0.0
        finally:
            self.fetching.release()


class PiHole:
    """One API session, kept and reused; a new one only when Pi-hole says the old one ended.
    Called by one Feed, so by one request at a time."""

    def __init__(self):
        self.sid = None

    def _call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(PIHOLE_API + path, data=data, method=method)
        req.add_header('Accept', 'application/json')
        if data is not None:
            req.add_header('Content-Type', 'application/json')
        if self.sid:
            req.add_header('X-FTL-SID', self.sid)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                raw = r.read()
                return r.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b'{}')
            except ValueError:
                return e.code, {}

    def _login(self):
        self.sid = None
        password = read_password()
        if not password:
            log('pihole: no app password saved yet')
            return False
        status, d = self._call('POST', '/auth', {'password': password})
        s = d.get('session') or {}
        if status == 200 and s.get('valid'):
            self.sid = s.get('sid')
            return True
        log('pihole: login refused (%s): %s' % (status, s.get('message') or (d.get('error') or {}).get('message', '')))
        return False

    def _get(self, path):
        status, d = self._call('GET', path)
        if status == 401 and self._login():
            status, d = self._call('GET', path)
        if status != 200:
            raise RuntimeError('%s answered %s' % (path, status))
        return d

    def fetch(self):
        summary = self._get('/stats/summary')
        blocking = self._get('/dns/blocking')
        q = summary.get('queries') or {}
        out = {
            'total': q.get('total'),
            'blocked': q.get('blocked'),
            'blocking': blocking.get('blocking') == 'enabled',
            'cached': q.get('cached'),
            'clients': (summary.get('clients') or {}).get('active'),
            'domains': q.get('unique_domains'),
            'gravity': (summary.get('gravity') or {}).get('domains_being_blocked'),
        }
        # Average answer time from the upstream servers, weighted by how often each was
        # used; the cache and blocklist entries (no real upstream) are left out.
        try:
            ups = self._get('/stats/upstreams').get('upstreams') or []
            n = t = 0
            for u in ups:
                resp = (u.get('statistics') or {}).get('response') or 0
                if (u.get('port') or -1) > 0 and resp > 0 and u.get('count'):
                    n += u['count']
                    t += u['count'] * resp
            if n:
                out['replyMs'] = round(t / n * 1000, 1)
        except (RuntimeError, OSError, ValueError) as e:
            log('pihole: no answer times:', e)
        return out

    def logout(self):
        if self.sid:
            try:
                self._call('DELETE', '/auth')
            except OSError:
                pass


PIHOLE = PiHole()
PIHOLE_FEED = Feed(PIHOLE.fetch)


class MatterSocket:
    """Just enough of a WebSocket client (RFC 6455) for one question to matter-server."""

    def __init__(self):
        self.sock = socket.create_connection(MATTER, timeout=TIMEOUT)
        try:
            self._handshake()
        except Exception:
            self.sock.close()
            raise

    def _handshake(self):
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall(('GET /ws HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\n'
                           'Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n'
                           'Sec-WebSocket-Version: 13\r\n\r\n' % (MATTER[0], MATTER[1], key)).encode())
        head = b''
        while b'\r\n\r\n' not in head:
            part = self.sock.recv(1024)
            if not part:
                raise OSError('matter-server closed the connection')
            head += part
        head, self.buf = head.split(b'\r\n\r\n', 1)
        if b' 101 ' not in head.split(b'\r\n', 1)[0]:
            raise OSError('matter-server refused the WebSocket')

    def _take(self, n):
        while len(self.buf) < n:
            part = self.sock.recv(65536)
            if not part:
                raise OSError('matter-server closed the connection')
            self.buf += part
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _frame(self, op, data):
        # A client's frames are masked; the server's are not.
        mask = os.urandom(4)
        n = len(data)
        head = bytes([0x80 | op])
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack('>H', n)
        else:
            head += bytes([0x80 | 127]) + struct.pack('>Q', n)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def send(self, obj):
        self._frame(0x1, json.dumps(obj).encode())

    def recv(self):
        """The next whole text message, as JSON."""
        parts = []
        while True:
            b1, b2 = self._take(2)
            n = b2 & 0x7f
            if n == 126:
                n = struct.unpack('>H', self._take(2))[0]
            elif n == 127:
                n = struct.unpack('>Q', self._take(8))[0]
            mask = self._take(4) if b2 & 0x80 else None
            data = self._take(n)
            if mask:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            op = b1 & 0x0f
            if op == 0x8:
                raise OSError('matter-server closed the connection')
            if op == 0x9:
                self._frame(0xA, data)
                continue
            if op in (0x0, 0x1):
                parts.append(data)
                if b1 & 0x80:
                    return json.loads(b''.join(parts))

    def close(self):
        try:
            self._frame(0x8, b'')
        except OSError:
            pass
        self.sock.close()


# The Matter thermostat's numbers (cluster 513, Thermostat; 1029, relative humidity),
# by attribute: temperatures in hundredths of a degree Celsius.
SYSTEM_MODE = {0: 'off', 1: 'heatcool', 3: 'cool', 4: 'heat', 5: 'heat'}   # 5: emergency heat


class Nest:
    def _nodes(self):
        ws = MatterSocket()
        try:
            ws.send({'message_id': 'nodes', 'command': 'get_nodes', 'args': {'only_available': False}})
            # matter-server also sends its own news (events) on the socket: give up on the
            # answer after TIMEOUT in all, not per message.
            give_up = time.time() + TIMEOUT
            while True:
                if time.time() > give_up:
                    raise OSError('matter-server did not answer get_nodes in time')
                d = ws.recv()
                if d.get('message_id') == 'nodes':
                    if 'error_code' in d:
                        raise RuntimeError('get_nodes: %s' % d.get('details'))
                    return d.get('result') or []
        finally:
            ws.close()

    def fetch(self):
        for node in self._nodes():
            a = node.get('attributes') or {}
            ep = next((k.split('/')[0] for k in a if k.endswith('/513/0')), None)
            if ep is None:
                continue  # not a thermostat
            # matter-server keeps a live subscription to the Nest and marks it unavailable
            # when that lapses, so a Nest that goes quiet answers 503 here, not old numbers.
            if not node.get('available'):
                raise RuntimeError('the thermostat is not answering Matter')
            at = lambda c, n: a.get('%s/%d/%d' % (ep, c, n))
            hundredths = lambda v: round(v / 100.0, 2) if isinstance(v, (int, float)) else None
            temp = hundredths(at(513, 0))
            if temp is None:
                raise RuntimeError('the thermostat has no temperature')
            out = {'temp': temp, 'age': 0}
            raw = at(513, 28)
            mode = SYSTEM_MODE.get(raw)
            if mode:
                out['mode'] = mode
            elif raw is not None:
                out['modeRaw'] = raw   # a mode not in SYSTEM_MODE: the TV shows NEST-2
            if mode in ('heat', 'heatcool') and hundredths(at(513, 18)) is not None:
                out['heatTo'] = hundredths(at(513, 18))
            if mode in ('cool', 'heatcool') and hundredths(at(513, 17)) is not None:
                out['coolTo'] = hundredths(at(513, 17))
            running = at(513, 41)   # heat stages are bits 0 and 3, cool stages 1 and 4
            if isinstance(running, int):
                out['running'] = 'heat' if running & 0x09 else 'cool' if running & 0x12 else 'idle'
            humidity = hundredths(a.get('%s/1029/0' % ep))
            if humidity is not None:
                out['humidity'] = humidity
            return out
        raise RuntimeError('no thermostat linked to the Matter server')


NEST_FEED = Feed(Nest().fetch)


def host_ok(host):
    """True when the Host header names this Pi by address (or localhost, or a name listed in
    BESPOKEUI_HOSTNAMES). A web page that points a name of its own at the Pi (DNS rebinding)
    sends that name, so it's refused. No Host at all (HTTP/1.0, not a browser) is let through."""
    if not host:
        return True
    name = host.strip().lower()
    if name.startswith('[') and ']' in name:
        name = name[1:name.index(']')]          # [IPv6]:port
    elif name.count(':') == 1:
        name = name.rsplit(':', 1)[0]           # name:port or IPv4:port
    name = name.rstrip('.')                     # 'pi.hole.' is 'pi.hole'
    if name == 'localhost' or name in HOSTNAMES:
        return True
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return False


REFUSED_ORIGINS = set()   # page addresses refused leave so far, each logged once
REFUSED_CLIENTS = set()   # addresses not in BESPOKEUI_ALLOW refused so far, each logged once


class Handler(BaseHTTPRequestHandler):
    server_version = 'bespokeui-helper'
    timeout = IDLE_SECONDS   # closes a connection that goes quiet while sending its request

    def handle(self):
        # And one that sends its request a byte at a time: the whole request has IDLE_SECONDS.
        self.deadline = threading.Timer(IDLE_SECONDS, self.cut)
        self.deadline.daemon = True
        self.deadline.start()
        try:
            super().handle()
        except OSError:
            pass                 # cut off, or the TV hung up: nothing to answer
        finally:
            self.deadline.cancel()

    def cut(self):
        try:
            self.connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        # The launcher is a page on the TV (another origin), so it needs leave to read this,
        # and only it gets that leave: other pages' browsers keep the answer from them.
        # The header is rebuilt from fixed text and a number, never copied from the request.
        origin = self.headers.get('Origin') or ''
        allowed = LAUNCHER_ORIGIN.fullmatch(origin)
        if allowed:
            port = allowed.group(2)
            self.send_header('Access-Control-Allow-Origin', LAUNCHER_HOSTS[allowed.group(1)] +
                             (':%d' % int(port[1:]) if port else ''))
        elif origin and origin not in REFUSED_ORIGINS and len(REFUSED_ORIGINS) < 20:
            REFUSED_ORIGINS.add(origin)   # if this is the launcher, the widgets stay empty
            log('refused a page at', origin[:100], '(only the launcher at http://localhost may read this)')
        self.send_header('Vary', 'Origin')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.deadline.cancel()   # the request is in; the answer may take longer
        if not client_ok(self.client_address[0]):
            client = self.client_address[0]
            if client not in REFUSED_CLIENTS and len(REFUSED_CLIENTS) < 20:
                REFUSED_CLIENTS.add(client)   # if this is the TV, its address changed
                log('refused', client[:60], '(not in BESPOKEUI_ALLOW)')
            return self.send(403, {'ok': False, 'error': 'this helper answers only the addresses in BESPOKEUI_ALLOW'})
        if not host_ok(self.headers.get('Host')):
            return self.send(403, {'ok': False, 'error': 'use the Pi\'s address, or list this name in BESPOKEUI_HOSTNAMES'})
        path, _, query = self.path.partition('?')
        if path in ('/pihole', '/indoor'):
            code = CHALLENGE.search(query)
            if SEAL and not code:
                return self.send(400, {'ok': False, 'error': 'this helper seals its answers: give the launcher its key (docs/HELPER.md)'})
            feed, name = (PIHOLE_FEED, 'pihole') if path == '/pihole' else (NEST_FEED, 'nest')
            try:
                d, age = feed.read()
            except Exception as e:  # any failure is a miss for the TV, never a crash here
                log(name + ':', e)
                return self.send(503, {'ok': False, 'error': ('Pi-hole' if name == 'pihole' else 'Nest') + ' not readable'})
            body = dict(d, age=round(age))
            if SEAL:
                # Which feed and which request it answers, sealed in with the numbers.
                body = SEAL(dict(body, feed=path[1:], n=code.group(1)))
            return self.send(200, body)
        if path == '/':
            return self.send(200, {'ok': True, 'feeds': ['/pihole', '/indoor'], 'sealed': bool(SEAL)})
        return self.send(404, {'ok': False})

    def log_message(self, fmt, *args):
        pass  # one line per request every 30 seconds would only fill the journal


class Server(ThreadingHTTPServer):
    """At most MAX_CLIENTS requests at once, so stuck connections can't pile up threads."""
    daemon_threads = True

    def __init__(self, *args):
        self.slots = threading.BoundedSemaphore(MAX_CLIENTS)
        super().__init__(*args)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)   # busy: drop it; the TV asks again in 30 seconds
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()             # the thread never started
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


def main():
    global SEAL, ALLOW
    SEAL = sealer(read_key())
    ALLOW = allowed_addresses(os.environ.get('BESPOKEUI_ALLOW', ''))
    server = Server(('0.0.0.0', PORT), Handler)
    # systemd's stop (SIGTERM): end serve_forever from another thread (shutdown waits for it),
    # then log out below. A second signal does the same again, so it can't cut the logout short.
    signal.signal(signal.SIGTERM, lambda signum, frame: threading.Thread(target=server.shutdown, daemon=True).start())
    log('bespokeui-helper listening on port %d, answers %s, %s' % (
        PORT, 'sealed' if SEAL else 'NOT sealed (no helper-key)',
        'for %d address(es) only' % len(ALLOW) if ALLOW else 'for anyone on the network'))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        PIHOLE.logout()   # ends the Pi-hole session rather than leaving it open


if __name__ == '__main__':
    main()
