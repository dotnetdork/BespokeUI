#!/usr/bin/env python3
"""Zips launcher/ into dist/bespokeui.zip, the file Glasshouse takes as a custom launcher.

Glasshouse accepts .html, .zip (Deflate) or .ipk, up to 50 MB. Paths in the zip
use forward slashes, with index.html at the top.

--release zips only the files git tracks, so your config.js and pictures git leaves
out stay home (config.example.js goes in as config.js instead), into
dist/bespokeui-v<version>.zip, and prints its SHA-256 for Glasshouse's catalog. It
stops if launcher/ has changes not yet committed.

--out <folder> writes the zip there instead of dist/.
"""
import hashlib
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'launcher')
OUT = os.path.join(ROOT, 'dist', 'bespokeui.zip')
SKIP = ('preview',)


def git(*args):
    try:
        return subprocess.check_output(('git',) + args, cwd=ROOT).decode('utf-8')
    except (OSError, subprocess.CalledProcessError):
        sys.exit('--release needs git, and a git checkout of BespokeUI.')


def release_files():
    if git('status', '--porcelain', '--', 'launcher').strip():
        sys.exit('launcher/ has changes not yet committed; commit them first, so the release matches a commit.')
    names = git('ls-files', '-z', '--', 'launcher').split('\0')
    files = [zipped(os.path.join(ROOT, n)) for n in names if n and not os.path.basename(n).startswith(SKIP)]
    # The example settings go in as config.js, with everything off, so the page finds one.
    return files + [(os.path.join(SRC, 'config.example.js'), 'config.js')]


def zipped(full):
    return full, os.path.relpath(full, SRC).replace(os.sep, '/')


def working_files():
    out = []
    for base, dirs, files in os.walk(SRC):
        dirs.sort()
        for name in sorted(files):
            if not name.startswith(SKIP):
                out.append(zipped(os.path.join(base, name)))
    return out


def main():
    args = sys.argv[1:]
    release = '--release' in args
    folder = os.path.join(ROOT, 'dist')
    if '--out' in args:
        at = args.index('--out')
        if at + 1 >= len(args) or args[at + 1].startswith('-'):
            sys.exit('--out needs a folder.')
        folder = os.path.abspath(args[at + 1])
    if release:
        html = open(os.path.join(SRC, 'index.html'), encoding='utf-8').read()
        found = re.search(r"var VERSION = '([^']+)'", html)
        if not found:
            sys.exit("No VERSION = '...' line in launcher/index.html.")
        version = found.group(1)
        out = os.path.join(folder, 'bespokeui-v%s.zip' % version)
        files = release_files()
    else:
        out = os.path.join(folder, os.path.basename(OUT))
        files = working_files()
        if not os.path.exists(os.path.join(SRC, 'config.js')):
            print('Note: no launcher/config.js, so no weather location, Nest or Pi-hole (docs/INSTALL.md).')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for full, name in sorted(files, key=lambda f: f[1]):
            if release:
                # A fixed date and mode, so the same commit always gives the same SHA-256.
                info = zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                with open(full, 'rb') as f:
                    z.writestr(info, f.read())
            else:
                z.write(full, name)
    print('%s: %d files, %d bytes' % (out, len(files), os.path.getsize(out)))
    if release:
        with open(out, 'rb') as f:
            print('SHA-256: ' + hashlib.sha256(f.read()).hexdigest())


if __name__ == '__main__':
    sys.exit(main())
