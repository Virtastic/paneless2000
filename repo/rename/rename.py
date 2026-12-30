#!/usr/bin/python3 -I
"""rename.py TREE [--dry]: the internal name ment2k -> paneless in every path and text file of TREE. Can be run again (does nothing then).
Not touched: the credit and the download of the original theme (its licence asks for the credit), the lists of released images
(update/releases: they say what is on installed computers), compiled files (reported: they are built again from their source)."""
import os, re, sys
OLD, NEW = 'ment2k', 'paneless'
SKIP_DIR = re.compile(r'(^|/)(\.git|__pycache__|node_modules)(/|$)|^update/releases(/|$)|^repo/rename(/|$)')
KEEP = [re.compile(x) for x in (rb'User738git/MENT2K', rb'\[MENT2K\]', rb'MENT2K by User738git', rb'src/MENT2K(?=[/"\' `,;)]|$)', rb'fetch User738git/MENT2K\s+\w+ MENT2K')]
KEEP_LINE = re.compile(rb'original MENT2K|upstream MENT2K|MENT2K gtk-3\.0 assets', re.I)
def case(s): return NEW.upper() if s.isupper() else NEW.capitalize() if s[0].isupper() else NEW
BPAT, SPAT = re.compile(rb'ment2k', re.I), re.compile('ment2k', re.I)
def text(b):
    b = b.replace(b'[m]' + OLD[1:].encode(), b'[p]' + NEW[1:].encode())      # how scripts write it so that grep and pkill do not find themselves
    out = []
    for line in b.split(b'\n'):
        if BPAT.search(line) and not KEEP_LINE.search(line):
            held = []
            for k in KEEP: line = k.sub(lambda m: held.append(m[0]) or b'\0%d\0' % (len(held) - 1), line)
            line = BPAT.sub(lambda m: case(m[0].decode()).encode(), line)
            while re.search(rb'\0\d+\0', line): line = re.sub(rb'\0(\d+)\0', lambda m: held[int(m[1])], line)
        out.append(line)
    return b'\n'.join(out)
def main():
    top, dry = os.path.abspath(sys.argv[1]), '--dry' in sys.argv; n = dict(texts=0, words=0, links=0, paths=0); binary, clash = [], []
    for d, ds, fs in os.walk(top, topdown=False):
        r = os.path.relpath(d, top); r = '' if r == '.' else r
        if SKIP_DIR.search(r): continue
        for f in fs + [x for x in ds if os.path.islink(d + '/' + x)]:
            p = d + '/' + f
            if os.path.islink(p):
                t = os.readlink(p); u = SPAT.sub(lambda m: case(m[0]), t)
                if t != u:
                    n['links'] += 1
                    if not dry: os.unlink(p); os.symlink(u, p)
            elif os.path.isfile(p):
                b = open(p, 'rb').read()
                if BPAT.search(b) or b'[m]' + OLD[1:].encode() in b or 'ment2k'.encode('utf-16le') in b.lower():
                    if b'\0' in b: binary.append(os.path.relpath(p, top))
                    else:
                        c = text(b)
                        if c != b:
                            n['texts'] += 1; n['words'] += len(BPAT.findall(b)) - len(BPAT.findall(c))
                            if not dry:
                                s = os.stat(p); open(p, 'wb').write(c); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns))
        for f in fs + ds:
            q = SPAT.sub(lambda m: case(m[0]), f)
            if q != f and not SKIP_DIR.search((r + '/' + f).lstrip('/')):
                if os.path.lexists(d + '/' + q): clash.append(os.path.join(r, f)); continue
                n['paths'] += 1
                if not dry: os.rename(d + '/' + f, d + '/' + q)
    print(n); print('compiled, to be built again:', len(binary))
    for b in sorted(binary): print('  B', b)
    for c in clash: print('  CLASH', c)
    sys.exit(bool(clash))
main()
