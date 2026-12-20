#!/usr/bin/env python3
"""Builds the release zip as a release does (build.py --release) and checks what's in it.

It fails when:
  - launcher/config.js is tracked by git: your own settings stay on your computer;
  - config.example.js, which every release installs as config.js, differs from the empty
    template below in anything but comments and spacing (a new setting means adding it to
    TEMPLATE); a value set there would override the dashboard's for everyone;
  - launcher.json, whose settings Glasshouse's dashboard shows, breaks Glasshouse's rules
    for them (WRITING-LAUNCHERS.md, Launcher settings), which would leave one out;
  - the zip has no index.html at the top, or a file git doesn't track;
  - the zip is over 45 MB (Glasshouse takes up to 50);
  - two builds of the same commit differ (the catalog checks the zip's SHA-256).

Run it from a clean checkout: build.py --release stops on uncommitted changes in launcher/.
"""
import hashlib
import json
import os
import re
import subprocess
import shutil
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = 45 * 1024 * 1024
# config.example.js without its comments and spaces: nothing in it belongs to one home.
TEMPLATE = ('window.BESPOKE={place:{lat:null,lon:null,fahrenheit:null,plainHttp:null},'
            'indoor:null,pihole:null,start:{},packs:[]};')
# Glasshouse's rules for launcher.json's settings (0.180 and later).
KEY = re.compile(r'[A-Za-z][A-Za-z0-9_.-]{0,63}')
TYPES = ('toggle', 'select', 'number', 'text')


def text_ok(v):
    if isinstance(v, str):
        return bool(v.strip())
    return isinstance(v, dict) and isinstance(v.get('en'), str) and bool(v['en'].strip()) and \
        all(isinstance(t, str) for t in v.values())


# What is wrong with launcher.json's settings, as a list of sentences.
def manifest_problems(path):
    raw = open(path, 'rb').read()
    if len(raw) > 64 * 1024:
        return ['launcher.json is over 64 KiB']
    try:
        m = json.loads(raw.decode('utf-8'))
    except ValueError as e:
        return ['launcher.json is not JSON: %s' % e]
    settings = m.get('settings') if isinstance(m, dict) else None
    if not isinstance(settings, list):
        return ['launcher.json has no settings list']
    out, seen = [], set()
    if len(settings) > 30:
        out.append('launcher.json has %d settings; Glasshouse shows up to 30' % len(settings))
    for i, s in enumerate(settings):
        where = 'launcher.json setting %d' % (i + 1)
        if not isinstance(s, dict):
            out.append(where + ' is not an object')
            continue
        key, kind = s.get('key'), s.get('type')
        if not isinstance(key, str) or not KEY.fullmatch(key):
            out.append(where + ' has a bad key')
        elif key in seen:
            out.append(where + ' repeats the key ' + key)
        seen.add(key)
        if kind not in TYPES:
            out.append(where + ' has a type Glasshouse does not know')
        if not text_ok(s.get('label')) or ('help' in s and not text_ok(s['help'])):
            out.append(where + ' needs a label (and any help) as text, or translations with en')
        d = s.get('default')
        if kind == 'toggle' and d is not None and not isinstance(d, bool):
            out.append(where + "'s default is not true or false")
        if kind == 'select':
            opts = s.get('options')
            vals = [o.get('value') for o in opts if isinstance(o, dict)] if isinstance(opts, list) else []
            if not vals or len(vals) != len(opts) or not all(isinstance(v, str) for v in vals) or \
                    not all(text_ok(o.get('label')) for o in opts):
                out.append(where + ' needs options, each a string value with a label')
            elif d is not None and d not in vals:
                out.append(where + "'s default is not one of its options")
        if kind == 'text':
            n = s.get('maxLength', 200)
            if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 500:
                out.append(where + "'s maxLength is not 1 to 500")
            elif d is not None and (not isinstance(d, str) or len(d) > n):
                out.append(where + "'s default is not text within its maxLength")
    return out


def git(*args):
    return subprocess.check_output(('git',) + args, cwd=ROOT).decode('utf-8')


# Built in a folder of its own, so a release zip already in dist/ is never replaced.
def build(folder):
    out = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'build.py'), '--release', '--out', folder],
                         cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if out.returncode:
        sys.exit('build.py --release failed:\n' + out.stdout.decode('utf-8'))
    path = os.path.join(folder, os.listdir(folder)[0])
    with open(path, 'rb') as f:
        return path, hashlib.sha256(f.read()).hexdigest()


def main():
    problems = []
    tracked = set(n for n in git('ls-files', '-z', '--', 'launcher').split('\0') if n)
    if 'launcher/config.js' in tracked:
        problems.append('launcher/config.js is tracked by git; remove it with git rm --cached launcher/config.js')

    example = open(os.path.join(ROOT, 'launcher', 'config.example.js'), encoding='utf-8').read()
    code = re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', example))
    if code != TEMPLATE:
        problems.append('config.example.js ships as everyone\'s config.js, so its settings must stay '
                        'empty: %s (a new setting goes in TEMPLATE in this script)' % code)

    problems += manifest_problems(os.path.join(ROOT, 'launcher', 'launcher.json'))

    tmp = tempfile.mkdtemp()
    try:
        return check(problems, tracked, *[os.path.join(tmp, n) for n in ('a', 'b')])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def check(problems, tracked, a, b):
    os.mkdir(a)
    os.mkdir(b)
    path, first = build(a)
    _, second = build(b)
    if first != second:
        problems.append('two builds of the same commit differ (%s, %s)' % (first[:12], second[:12]))

    size = os.path.getsize(path)
    if size > LIMIT:
        problems.append('the zip is %.1f MB; keep it under 45 (Glasshouse takes up to 50)' % (size / 1048576.0))
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
    if 'index.html' not in names:
        problems.append('no index.html at the top of the zip')
    if 'launcher.json' not in names:
        problems.append('no launcher.json at the top of the zip (the dashboard settings)')
    for name in names:
        if name != 'config.js' and 'launcher/' + name not in tracked:
            problems.append('the zip holds %s, which git does not track' % name)

    print('%s: %d files, %.1f MB, SHA-256 %s' % (os.path.basename(path), len(names), size / 1048576.0, first))
    for p in problems:
        print('problem: ' + p)
    print('%d problem(s)' % len(problems))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
