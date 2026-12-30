#!/usr/bin/python3
"""PANELESS perf: last pass over the image (chroot-setup.sh, after every theme, icon and program is in place).

 1. PNG colour profiles. gdk-pixbuf 2.44 decodes images through glycin, which runs a colour-management
    transform for every PNG with an embedded ICC profile: ~21 ms of CPU for a 16x16 scrollbar arrow
    instead of <1 ms, about eight of them in every GTK3 program's start-up. The profiles are plain sRGB
    (ImageMagick/GIMP default), so dropping the iCCP chunk leaves every decoded pixel the same.
    Only profiles that call themselves sRGB are dropped; image data is never re-encoded.
 2. Python programs start through /usr/lib/paneless/pyrun (cached bytecode, no asyncio; see there).
 3. Bytecode for all of our Python code: users cannot write __pycache__ in /usr, so without this
    every start compiles every module again.
 4. Icon caches of our two icon themes, made again after the last change to them: GTK ignores a cache older
    than its theme folder and then reads every folder of the theme in every program.
Idempotent. A file that cannot be handled is left as it was. Exit status is always 0.

usage: finalize.py [--root DIR] [--no-icc] [--no-pyrun] [--no-compile] [--no-icons]
"""
import importlib.util
import os
import py_compile
import re
import shutil
import struct
import subprocess
import sys
import zlib

ROOT = '/'
if '--root' in sys.argv:
    ROOT = sys.argv[sys.argv.index('--root') + 1]


def r(p):
    return os.path.join(ROOT, p.lstrip('/'))


PNG_DIRS = ['/usr/share/themes/PANELESS', '/usr/share/themes/Redmond97 Millennium', '/usr/share/icons/Win2K',
            '/usr/share/icons/Idk2k', '/usr/share/paneless', '/usr/local/lib/paneless', '/usr/lib/paneless',
            '/usr/lib/paneless-explorer', '/usr/lib/paneless-accessories', '/usr/lib/paneless-wordpad',
            '/usr/lib/paneless-shell2', '/usr/lib/paneless-systools']
PY_DIRS = ['/usr/local/lib/paneless', '/usr/lib/paneless', '/usr/lib/paneless-explorer', '/usr/lib/paneless-accessories',
           '/usr/lib/paneless-wordpad', '/usr/lib/paneless-shell2', '/usr/lib/paneless-systools']
PY_FILES = ['/usr/lib/python3/dist-packages/paneless_helpbtn.py', '/usr/lib/python3/dist-packages/paneless_whatsthis.py']
# programs that keep plain python3: they run as root (pkexec/systemd), guard the login or ask for a password,
# belong to the installer or the image build, or their owner has not tested them with pyrun yet
KEEP = re.compile(r'(systools|admintools)-helper|/helper$|greeter|security/(lockscreen|changepw)|polkit-agent|'
                  r'installer/|paneless-setup$|pixelbook|perf/|theme-fixes/(patch|recolor)|xcursor-add|gtk-theme-add|'
                  r'marco-vectorize|notepad-patch|branding/uca-merge|'
                  r'/wine/|arp\.d/|office|powerpoint|pkgsetup|pkginstall|update-notifier|winupdate/|updatesafe|offline/offlined|paneless-mobsync')
PYRUN = '/usr/lib/paneless/pyrun'


def walk(dirs):
    for d in dirs:
        for base, sub, files in os.walk(r(d)):
            sub[:] = [s for s in sub if s != '__pycache__']
            for f in files:
                p = os.path.join(base, f)
                if not os.path.islink(p):
                    yield p


def rewrite(p, data):
    st = os.stat(p)
    tmp = p + '.paneless-tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.chmod(tmp, st.st_mode & 0o7777)
    if os.geteuid() == 0:
        os.chown(tmp, st.st_uid, st.st_gid)
    os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
    os.replace(tmp, p)


def strip_icc():
    n = 0
    for p in walk(PNG_DIRS):
        if not p.endswith('.png'):
            continue
        with open(p, 'rb') as f:
            b = f.read()
        if b[:8] != b'\x89PNG\r\n\x1a\n' or b'iCCP' not in b[:4096]:
            continue
        out, i, dropped = [b[:8]], 8, False
        try:
            while i + 12 <= len(b):
                size, typ = struct.unpack('>I4s', b[i:i + 8])
                chunk = b[i:i + 12 + size]
                if typ == b'iCCP':
                    prof = zlib.decompress(chunk[8:-4].split(b'\0', 1)[1][1:])
                    if b'sRGB' in prof or 'sRGB'.encode('utf-16-be') in prof:
                        dropped = True
                        i += 12 + size
                        continue
                out.append(chunk)
                i += 12 + size
        except (struct.error, zlib.error, IndexError):
            continue
        if dropped and i == len(b):
            rewrite(p, b''.join(out))
            n += 1
    print('perf: sRGB profile dropped from %d PNG files' % n)


def scripts():
    for p in walk(['/usr/local/bin', *PY_DIRS]):
        rel = '/' + os.path.relpath(p, ROOT)
        if os.access(p, os.X_OK) or p.endswith('.py'):
            with open(p, 'rb') as f:
                head = f.readline(200)
            if head.startswith(b'#!'):
                yield p, rel, head.rstrip(b'\n').decode('latin-1')


def use_pyrun():
    if not os.access(r(PYRUN), os.X_OK):
        print('perf: no %s, programs keep python3' % PYRUN)
        return
    n = 0
    for p, rel, head in list(scripts()):
        if KEEP.search(rel) or rel == PYRUN:
            continue
        with open(p, 'rb') as f:
            b = f.read()
        if head in ('#!/usr/bin/python3', '#!/usr/bin/python3 -I', '#!/usr/bin/env python3'):
            new = re.sub(rb'^#!/usr/bin/(env )?python3', b'#!' + PYRUN.encode(), b)
        elif re.fullmatch(r'#!/bin/(ba|da)?sh( .*)?', head):
            # wrappers: [exec] [/usr/bin/]python3 "$L/x.py" ...  (not -c/-m/-I, not other people's scripts)
            new = re.sub(rb'(?m)(^\s*exec |\$\(|exec flock -n "\$LOCK" )(?:/usr/bin/)?python3 (?=["$/])',
                         rb'\g<1>' + PYRUN.encode() + b' ', b)
        else:
            continue
        if new != b:
            rewrite(p, new)
            n += 1
    print('perf: %d programs start through pyrun' % n)


def compile_all():
    n = bad = 0
    todo = {r(f) for f in PY_FILES if os.path.exists(r(f))}
    todo |= {p for p in walk(PY_DIRS) if p.endswith('.py')}
    for p, rel, head in scripts():
        if 'python3' in head or PYRUN in head:
            todo.add(p)
    for p in sorted(todo):
        try:
            py_compile.compile(p, cfile=importlib.util.cache_from_source(p), dfile='/' + os.path.relpath(p, ROOT),
                               doraise=True, invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
            n += 1
        except (py_compile.PyCompileError, OSError) as e:
            bad += 1
            print('perf: not compiled: %s: %s' % (p, e), file=sys.stderr)
    print('perf: bytecode for %d Python files (%d failed)' % (n, bad))


def icon_caches():
    tool = shutil.which('gtk-update-icon-cache')
    if ROOT != '/' or not tool:
        return
    for t in ('Win2K', 'Idk2k'):
        d = '/usr/share/icons/' + t
        if os.path.isfile(d + '/index.theme'):
            subprocess.run([tool, '-f', '-t', '-q', d], check=False)
    print('perf: icon caches made')


for flag, step in (('--no-icc', strip_icc), ('--no-pyrun', use_pyrun), ('--no-compile', compile_all),
                   ('--no-icons', icon_caches)):
    if flag not in sys.argv:
        try:
            step()
        except Exception as e:                       # never break the image build
            print('  !! perf/finalize %s: %r' % (step.__name__, e), file=sys.stderr)
