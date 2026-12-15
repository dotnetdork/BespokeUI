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
"""
import base64
import json
import os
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
TIMEOUT = 8
MATTER = ('127.0.0.1', 5580)   # matter-server's WebSocket, on this Pi only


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


class PiHole:
    """One API session, kept and reused; a new one only when Pi-hole says the old one ended."""

    def __init__(self):
        self.sid = None
        self.lock = threading.Lock()
        self.cached = None
        self.cached_at = 0.0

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

    def read(self):
        with self.lock:
            now = time.time()
            if self.cached and now - self.cached_at < CACHE_SECONDS:
                return self.cached, now - self.cached_at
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
            self.cached, self.cached_at = out, now
            return out, 0.0

    def logout(self):
        if self.sid:
            try:
                self._call('DELETE', '/auth')
            except OSError:
                pass


PIHOLE = PiHole()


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
    def __init__(self):
        self.lock = threading.Lock()
        self.cached = None
        self.cached_at = 0.0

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

    def read(self):
        with self.lock:
            now = time.time()
            if self.cached and now - self.cached_at < CACHE_SECONDS:
                return self.cached, now - self.cached_at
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
                self.cached, self.cached_at = out, now
                return out, 0.0
            raise RuntimeError('no thermostat linked to the Matter server')


NEST = Nest()


class Handler(BaseHTTPRequestHandler):
    server_version = 'bespokeui-helper'

    def send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        # The launcher is a page on the TV (another origin), so it needs leave to read this.
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split('?', 1)[0]
        if path == '/pihole':
            try:
                d, age = PIHOLE.read()
                return self.send(200, dict(d, age=round(age)))
            except Exception as e:  # any failure is a miss for the TV, never a crash here
                log('pihole:', e)
                return self.send(503, {'ok': False, 'error': 'Pi-hole not readable'})
        if path == '/indoor':
            try:
                d, age = NEST.read()
                return self.send(200, dict(d, age=round(age)))
            except Exception as e:  # a miss for the TV, never a crash here
                log('nest:', e)
                return self.send(503, {'ok': False, 'error': 'Nest not readable'})
        if path == '/':
            return self.send(200, {'ok': True, 'feeds': ['/pihole', '/indoor']})
        return self.send(404, {'ok': False})

    def log_message(self, fmt, *args):
        pass  # one line per request every 30 seconds would only fill the journal


def main():
    server = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    server.daemon_threads = True
    log('bespokeui-helper listening on port %d' % PORT)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        PIHOLE.logout()


if __name__ == '__main__':
    main()
