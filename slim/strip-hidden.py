#!/usr/bin/env python3
"""strip-hidden.py LOWER UPPER: delete from the unpacked stock layer LOWER every file that our layer UPPER deletes or replaces.

Nobody can ever see those files, they only take room in the image. LOWER is a copy that build.sh packs again; build.sh then
compares the finished system with and without this step (same-tree.py). Prints the bytes freed on an installed disk."""
import os, shutil, stat, sys

low, up = (os.path.abspath(x) for x in sys.argv[1:])
KEEP = ('var/lib/dpkg',)                   # update/make-update and qa/smoke read the stock package lists from here
freed, count = 0, 0


def drop(p):
    global freed, count
    for d, ds, fs in os.walk(p) if os.path.isdir(p) and not os.path.islink(p) else [(os.path.dirname(p), [], [os.path.basename(p)])]:
        for n in fs:
            s = os.lstat(os.path.join(d, n)); count += 1
            if s.st_nlink == 1: freed += s.st_blocks * 512
            os.unlink(os.path.join(d, n))                    # one by one: a second name of the same file then has nlink 1
    if os.path.isdir(p) and not os.path.islink(p): shutil.rmtree(p)


def walk(rel):
    for e in sorted(os.scandir(os.path.join(up, rel)), key=lambda e: e.name):
        r = os.path.join(rel, e.name)
        if r in KEEP: continue
        p, s = os.path.join(low, r), e.stat(follow_symlinks=False)
        if not os.path.lexists(p): continue
        isdir = os.path.isdir(p) and not os.path.islink(p)
        if stat.S_ISDIR(s.st_mode) and isdir:
            try: opaque = os.getxattr(e.path, 'trusted.overlay.opaque') == b'y'
            except OSError: opaque = False
            if opaque:
                for n in os.listdir(p): drop(os.path.join(p, n))
            else: walk(r)
        else: drop(p)


walk('')
print('strip-hidden: %d files' % count, file=sys.stderr)
print(freed)
