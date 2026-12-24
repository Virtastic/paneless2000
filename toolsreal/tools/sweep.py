# exec'd inside interactive.py: starts things one after another, notes which window comes and which program owns it.
import json, re, os
def sweep(jobs, folder, log, wait=45):
    """jobs: [(name, shell command)]"""
    out = open(log, 'a')
    for name, cmd in jobs:
        before = t.g.windows(); t0 = time.time()
        sh('setsid -f sh -c %s >/tmp/sweep.out 2>&1 </dev/null' % __import__('shlex').quote(cmd), True, 20); r = ''
        new = {}
        while time.time() - t0 < wait:
            new = {i: x for i, x in t.g.windows().items() if i not in before}
            if new: break
            time.sleep(0.6)
        dt = time.time() - t0; r = sh('grep -v Deprecat /tmp/sweep.out | tail -5')[-300:]
        time.sleep(2.5)
        new = {i: x for i, x in t.g.windows().items() if i not in before}
        fn = re.sub(r'[^A-Za-z0-9]+', '-', name)[-60:] + '.png'
        t.m.screen(folder + '/' + fn)
        rows = []
        for i, x in new.items():
            own = sh("p=$(xprop -id %s _NET_WM_PID | sed 's/.*= //'); tr '\\0' ' ' < /proc/$p/cmdline | cut -c1-160; echo; xprop -id %s WM_CLASS" % (i, i)).strip().replace('\n', ' | ')
            rows.append((x, own))
        out.write(json.dumps({'name': name, 'seconds': round(dt, 1), 'windows': rows, 'said': r.strip(), 'shot': fn}) + '\n'); out.flush()
        for i in new: t.g.close(i)
        time.sleep(1)
        left = [i for i in t.g.windows() if i not in before]
        for i in left:
            t.m.key('esc'); time.sleep(.5)
            sh("p=$(xprop -id %s _NET_WM_PID | sed 's/.*= //'); [ \"$p\" -gt 1 ] && kill $p" % i)
        time.sleep(.5)
