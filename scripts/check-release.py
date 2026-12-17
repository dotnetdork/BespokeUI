#!/usr/bin/env python3
"""Builds the release zip as a release does (build.py --release) and checks what's in it.

It fails when:
  - launcher/config.js is tracked by git: your own settings stay on your computer;
  - config.example.js, which every release installs as config.js, differs from the empty
    template below in anything but comments, spacing and the fahrenheit choice (a new
    setting means adding it to TEMPLATE);
  - the zip has no index.html at the top, or a file git doesn't track;
  - the zip is over 45 MB (Glasshouse takes up to 50);
  - two builds of the same commit differ (the catalog checks the zip's SHA-256).

Run it from a clean checkout: build.py --release stops on uncommitted changes in launcher/.
"""
import hashlib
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
TEMPLATE = ('window.BESPOKE={place:{lat:null,lon:null,fahrenheit:(true|false),plainHttp:false},'
            'indoor:null,pihole:null,start:{},packs:[]};')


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
    if not re.fullmatch(re.escape(TEMPLATE).replace(re.escape('(true|false)'), '(true|false)'), code):
        problems.append('config.example.js ships as everyone\'s config.js, so its settings must stay '
                        'empty: %s (a new setting goes in TEMPLATE in this script)' % code)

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
