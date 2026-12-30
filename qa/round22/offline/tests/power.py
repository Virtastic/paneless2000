"""power.py make|run|check BRIEFCASE_PARENT ORIGINALS_PARENT: the machine loses its power in the middle of an update; afterwards every file must be whole, old or new,
and an update must bring everything up to date."""
import hashlib, os, sys
sys.path[:0] = [p for p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), '../rootfs/offline/rootfs/usr/lib/paneless-explorer'), '/usr/lib/paneless-explorer') if os.path.isdir(p)]
import briefcase as B
what, A, H = sys.argv[1:4]
N = 1500
src, bf = os.path.join(H, 'Orig'), os.path.join(A, 'Power Briefcase')


def body(i, v):
    line = ('file %d version %s ' % (i, v)).encode()
    return line * (1 + (i * 7919) % 6000) + b'END%d%s' % (i, v.encode())


def look(p, i, vs):
    try:
        d = open(p, 'rb').read()
    except FileNotFoundError:
        return 'gone'
    return next((v for v in vs if d == body(i, v)), 'BROKEN')


if what == 'make':
    os.makedirs(src)
    for i in range(N):
        open(os.path.join(src, 'f%04d.dat' % i), 'wb').write(body(i, 'one'))
    p = B.create(A)
    os.rename(p, bf)
    b = B.Briefcase(bf)
    b.fill(b.add(src))
    for i in range(N):                                   # half changed here, half there
        open(os.path.join(src if i % 2 else os.path.join(bf, 'Orig'), 'f%04d.dat' % i), 'wb').write(body(i, 'two'))
    os.sync()
    print('made')
elif what == 'run':
    b = B.Briefcase(bf)
    ps = b.pairs(None)
    print('to do', len([p for p in ps if p.action not in (B.OK, B.NOTHERE)]), flush=True)
    b.update([p for p in ps if p.action != B.OK])
    print('finished', flush=True)
elif what == 'check':
    from collections import Counter
    for top in (src, os.path.join(bf, 'Orig')):
        c = Counter(look(os.path.join(top, 'f%04d.dat' % i), i, ('one', 'two')) for i in range(N))
        print(top, dict(c), 'other files:', [n for n in os.listdir(top) if not n.startswith('f')][:5])
        assert not c['BROKEN'] and not c['gone']
    b = B.Briefcase(bf)
    print('database broken:', b.broken)
    ps = [p for p in b.pairs(None) if p.action not in (B.OK, B.NOTHERE)]
    print('still to do', len(ps), dict(Counter(p.action for p in ps)))
    print('messages', b.update(ps))
    for top in (src, os.path.join(bf, 'Orig')):
        c = Counter(look(os.path.join(top, 'f%04d.dat' % i), i, ('two',)) for i in range(N))
        print(top, dict(c), 'other files:', [n for n in os.listdir(top) if not n.startswith('f')][:5])
        assert c['two'] == N
    print('ALL WHOLE')
