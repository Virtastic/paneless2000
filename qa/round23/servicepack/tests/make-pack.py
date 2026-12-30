#!/usr/bin/env python3
"""make-pack.py UPDATE_FOLDER N OUT [--says M]: a tiny update file of release N for tests, built by update/target/debfile.py with the real setup program in it.
It adds one file and changes one. --says M: the setup program's own note names release M instead (must be refused)."""
import hashlib, io, json, sys, tarfile
here, n, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]; says = int(sys.argv[sys.argv.index('--says') + 1]) if '--says' in sys.argv else n
sys.path[:0] = [here + '/target', here + '/../cpl2/rootfs/usr/lib/python3/dist-packages']; sys.dont_write_bytecode = True
import debfile, paneless_release                                                          # noqa: E402
h = lambda b: hashlib.sha256(b).hexdigest()
old, new, more = b'as before\n', b'release %d\n' % n, b'new in release %d\n' % n
f = lambda b, was: {'t': 'f', 's': h(b), 'n': len(b), 'mt': 1766800000, 'm': 0o644, 'u': 'root', 'g': 'root', 'c': 'program', 'old': {str(r): was for r in range(18, n)}}
index = {'format': 1, 'release': n, 'name': paneless_release.name(n), 'built': '2026-12-27', 'os': '26.04', 'from': list(range(18, n)), 'files': {'/usr/share/paneless/sp-test-changed.txt': f(new, h(old)), '/usr/share/paneless/sp-test-new.txt': f(more, '-')},
         'debs': [], 'drop': [], 'divert': {'add': [], 'drop': []}, 'alts': {}, 'users': [], 'groups': [], 'reapply': [], 'steps': [], 'eve': json.load(open(here + '/eve-copies.json')), 'bytes': len(new + more)}
buf, idx = io.BytesIO(), json.dumps(index, sort_keys=True).encode()
with tarfile.open(fileobj=buf, mode='w:xz') as t:
    def put(name, b): i = tarfile.TarInfo(name); i.size = len(b); i.mode = 0o600; t.addfile(i, io.BytesIO(b))
    put('index.json', idx); [put('b/' + h(b), b) for b in (new, more)]
if says != n:
    write = debfile.write
    def other(o, ctl, data, *a):        # only the note differs
        a1, b1 = b'RELEASE=%d\n' % n, b'RELEASE=%d\n' % says; assert len(a1) == len(b1) and a1 in data; return write(o, ctl, data.replace(a1, b1), *a)
    debfile.write = other
debfile.build_setup(out, here, buf.getvalue(), h(idx), index); print(out, len(open(out, 'rb').read()))
