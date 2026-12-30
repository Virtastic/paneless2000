import glob, hashlib, os, re, signal, subprocess as sp, threading, time
L, K, OK, KEEP = '/usr/lib/x86_64-linux-gnu/wine/', '/usr/lib/paneless/wine/stock/', '/usr/lib/ment2k/wine/stock/', '/usr/lib/paneless/wine/stock.keep'
def run(*a, **k): return sp.run(a, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, **k)
def sums(deb):
    d = '/tmp/x'; run('rm', '-rf', d); run('dpkg-deb', '-x', deb, d); r = {}
    for a, _, fs in os.walk(d + L):
        for f in fs: p = a + '/' + f; r[os.path.relpath(p, d + L)] = hashlib.md5(open(p, 'rb').read()).hexdigest()
    return r
def md(p):
    try: return hashlib.md5(open(p, 'rb').read()).hexdigest()
    except OSError: return None
CUTS = int(os.environ.get('CUTS', 12)); STOCK = {}
for d in glob.glob('/mnt/libwine_*.deb') + glob.glob('/mnt/wine64_*.deb'): STOCK.update(sums(d))
NEW = sums('/mnt/new.deb')
def divs(): return re.findall(r'^diversion of (\S+) to (\S+) by (\S+)$', run('dpkg-divert', '--list', '*x86_64-linux-gnu/wine/*').stdout, re.M)
def st(p): return run('dpkg-query', '-W', '-f', '${db:Status-Abbrev}${Version}', p).stdout.strip()
fails = 0
def ok(what, c, more=''):
    global fails
    if not c: fails += 1
    print('  ', 'ok  ' if c else 'FAIL', what, '' if c else more, flush=True)
def gone(): return st('wine-ment2k-look')[1:2] in ('', 'n', 'c')      # c: only its name in dpkg's list, until dpkg --purge
def is_new(tag):
    ok(tag + ': new package installed, old one gone', st('wine-paneless-look').startswith('ii') and gone(), st('wine-paneless-look') + '|' + st('wine-ment2k-look'))
    ok(tag + ': our files in place', all(md(L + f) == s for f, s in NEW.items()), [f for f, s in NEW.items() if md(L + f) != s][:3])
    ok(tag + ': stock files aside, unchanged', all(md(K + f) == STOCK[f] for f in NEW), [f for f in NEW if md(K + f) != STOCK[f]][:3])
    d = divs(); ok(tag + ': one diversion each, ours', len(d) == len(NEW) and all(p == 'wine-paneless-look' and t == K + f[len(L):] for f, t, p in d), d[:2])
    clean(tag)
def clean(tag):
    left = [p for p in (OK, KEEP) if os.path.exists(p)] + glob.glob(L + '**/*.ubuntu', recursive=True) + glob.glob(L + '**/*.dpkg-*', recursive=True) + glob.glob(K + '**/*.part', recursive=True)
    ok(tag + ': nothing left over', not left, left[:4]); v = run('dpkg', '--verify', 'libwine', 'wine64', *(['wine-paneless-look'] if st('wine-paneless-look').startswith('ii') else [])).stdout
    ok(tag + ': dpkg --verify clean', not [l for l in v.split('\n') if 'x86_64-linux-gnu/wine' in l or 'paneless' in l], v[:300]); a = run('dpkg', '--audit').stdout; ok(tag + ': dpkg --audit has nothing of ours', 'look' not in a, a[:300])
def is_stock(tag):
    ok(tag + ': stock files in place', all(md(L + f) == STOCK[f] for f in NEW), [f for f in NEW if md(L + f) != STOCK[f]][:3]); ok(tag + ': no diversions', not divs(), divs()[:2]); ok(tag + ': no folder left', not os.path.exists(K)); clean(tag)
def is_old(tag, old):
    ok(tag + ': old package still works', st('wine-ment2k-look').startswith('ii') and all(md(L + f) == s for f, s in old.items()), st('wine-ment2k-look')); d = divs()
    ok(tag + ': its diversions and stock files', len(d) == len(old) and all(p == 'wine-ment2k-look' and md(t) == STOCK[f[len(L):]] for f, t, p in d), d[:2]); ok(tag + ': nothing of the new one', not os.path.exists(K) and not os.path.exists(KEEP))
class Watch(threading.Thread):                 # is any file of Wine missing at any moment?
    def __init__(s): super().__init__(daemon=True); s.on, s.n, s.gone = True, 0, set(); s.start()
    def run(s):
        while s.on:
            s.gone |= {f for f in NEW if not os.path.exists(L + f)}; s.n += 1
    def end(s): s.on = False; s.join(); return s.gone
def dpkg(*a): return run('dpkg', '--force-depends', '--force-unsafe-io', *a)
def old_in(o):
    if st('wine-paneless-look')[:1] in 'ihpr': dpkg('--purge', 'wine-paneless-look')
    dpkg('--purge', 'wine-ment2k-look'); r = dpkg('-i', o); ok('start: ' + st('wine-ment2k-look'), st('wine-ment2k-look').startswith('ii'), r.stdout[-300:])
r = dpkg('--force-overwrite', '-i', *[d for d in sorted(glob.glob('/mnt/*.deb')) if not re.search(r'/(new|old\d)\.deb', d)]); print(len(STOCK), 'stock files', st('libwine'), st('wine64'))
ok('stock Wine', all(md(L + f) == STOCK[f] for f in NEW), r.stdout[-500:])
print('new package alone'); w = Watch(); r = dpkg('-i', '/mnt/new.deb'); g = w.end(); ok(f'no file missing at any moment ({w.n} looks)', not g, list(g)[:3]); is_new('fresh')
r = dpkg('-i', '/mnt/new.deb'); is_new('again'); r = dpkg('--remove', 'wine-paneless-look'); is_stock('removed')
for o in sorted(glob.glob('/mnt/old*.deb')):
    old = sums(o); print(o, run('dpkg-deb', '-f', o, 'Version').stdout.strip(), len(old), 'files')
    old_in(o); w = Watch(); r = dpkg('-i', '/mnt/new.deb'); g = w.end(); ok(f'no file missing at any moment ({w.n} looks)', not g, list(g)[:3]); ok('dpkg -i', r.returncode == 0, r.stdout[-600:]); is_new('over'); print('    ' + r.stdout.replace('\n', '\n    '))
    dpkg('--purge', 'wine-ment2k-look'); is_new('old name purged'); ok('no trace in dpkg', not st('wine-ment2k-look')[1:2].strip('n'))
    dpkg('--remove', 'wine-paneless-look'); is_stock('over, removed')
    # cut off (kill -9 of dpkg and its scripts) at many moments, then what an update does: configure -a, install again
    t0 = time.time(); old_in(o); t1 = time.time(); dpkg('-i', '/mnt/new.deb'); whole = time.time() - t1; bad = []
    for k in range(CUTS):
        old_in_quiet = dpkg('--purge', 'wine-paneless-look'); dpkg('--purge', 'wine-ment2k-look'); dpkg('-i', o)
        p = sp.Popen(['dpkg', '--force-depends', '--force-unsafe-io', '-i', '/mnt/new.deb'], stdout=sp.DEVNULL, stderr=sp.DEVNULL, start_new_session=True); time.sleep(whole * (k + 0.5) / CUTS)
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        p.wait(); time.sleep(.05); miss = [f for f in NEW if not os.path.exists(L + f)]
        dpkg('--configure', '-a'); r = dpkg('-i', '/mnt/new.deb')
        good = r.returncode == 0 and all(md(L + f) == s for f, s in NEW.items()) and all(md(K + f) == STOCK[f] for f in NEW) and len(divs()) == len(NEW) and not os.path.exists(KEEP) and not os.path.exists(OK) and not glob.glob(L + '**/*.ubuntu', recursive=True) and gone()
        if not good or miss: bad.append((k, miss[:2], r.stdout[-300:], st('wine-ment2k-look'), os.path.exists(OK), os.path.exists(KEEP)))
    ok(f'{CUTS} power cuts over {whole:.1f} s: no Wine file missing after any, all finished by the next run', not bad, bad[:3]); is_new('after cuts'); dpkg('--remove', 'wine-paneless-look'); is_stock('after cuts, removed')
    # unpacking fails (a package that breaks off in the middle of its data)
    old_in(o); b = open('/mnt/new.deb', 'rb').read(); open('/tmp/broken.deb', 'wb').write(b[:len(b) * 2 // 3] + b'\0' * (len(b) - len(b) * 2 // 3)); r = dpkg('-i', '/tmp/broken.deb'); ok('broken package is refused', r.returncode != 0, r.stdout[-300:]); is_old('failed', old)
    r = dpkg('-i', '/mnt/new.deb'); is_new('after a failure'); dpkg('--purge', 'wine-paneless-look'); r = dpkg('-i', o); is_old('back to the old one', old); dpkg('--purge', 'wine-ment2k-look'); is_stock('old one removed')
print('FAILS', fails)
