#!/usr/bin/env python3
"""same-tree.py A B: both folders must hold exactly the same system (names, kinds, rights, owners, times, links, extended attributes, contents)."""
import concurrent.futures as cf, os, stat, sys


def table(root):
    out = {}
    def go(d, rel):
        for e in os.scandir(d):
            r = rel + '/' + e.name; s = e.stat(follow_symlinks=False); k = stat.S_IFMT(s.st_mode)
            x = tuple((n, os.getxattr(e.path, n, follow_symlinks=False)) for n in sorted(os.listxattr(e.path, follow_symlinks=False)) if not n.startswith('trusted.overlay.'))
            out[r] = (s.st_mode, s.st_uid, s.st_gid, int(s.st_mtime), s.st_size if k == stat.S_IFREG else 0, s.st_rdev, os.readlink(e.path) if k == stat.S_IFLNK else '', x)
            if k == stat.S_IFDIR: go(e.path, r)
    go(root, ''); return out


def content(job):
    a, b = job
    with open(a, 'rb') as f, open(b, 'rb') as g:
        while True:
            x, y = f.read(1 << 20), g.read(1 << 20)
            if x != y: return b
            if not x: return None


def main():
    a, b = sys.argv[1:]
    A, B = table(a), table(b)
    bad = sorted(p for p in A.keys() | B.keys() if A.get(p) != B.get(p))
    if not bad:
        with cf.ProcessPoolExecutor(12) as ex:
            bad = [x for x in ex.map(content, ((a + p, b + p) for p in A if stat.S_ISREG(A[p][0])), chunksize=200) if x]
    if bad:
        print('!! the finished system would change:', len(bad), 'files, e.g.', *bad[:10]); sys.exit(1)
    print('same-tree: %d files and folders, all the same' % len(A))


if __name__ == '__main__':        # the worker processes read this file again
    main()
