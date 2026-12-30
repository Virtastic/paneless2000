#!/bin/bash
# Login-to-desktop in the harness: xfsettingsd, panel and desktop start, then every autostart entry of ours at once, as
# xfce4-session does. All on 4 efficiency cores. Prints when panel, desktop and tray icons are on screen and the CPU used.
# usage: login.sh LAYER RUNS   (Getting Started is switched off; nettray uses its mock)
S=/tmp/paneless-scratch; export NAME=lg LAYER=$1; R="$(dirname "$0")/run.sh"; D=$S/perf/run-$NAME
for n in $(seq $2); do
$R start >/dev/null
cat > $D/login1.sh <<'E2'
mkdir -p ~/.config/paneless; printf '[welcome]\nshow = false\n' > ~/.config/paneless/welcome.conf; touch ~/.config/paneless/applied-v1
export PANELESS_NET_MOCK=1 USER=${USER:-$(id -un)}
eval "$(paneless-hidpi --env)"
xfsettingsd & sleep 0.3; xfce4-panel & xfdesktop &
for f in /etc/xdg/autostart/paneless-*.desktop; do case $f in *wine*) continue;; esac
  c=$(sed -n 's/^Exec=//p' $f | head -1); sh -c "exec $c" & done
wait
E2
cat > $D/login.py <<'E3'
import os, subprocess, time, re
def tree(top):
    par, cpu = {}, {}
    for q in os.listdir('/proc'):
        if q.isdigit():
            try: f = open('/proc/%s/stat' % q).read()
            except OSError: continue
            f = f[f.rindex(')') + 2:].split(); par[int(q)] = int(f[1]); cpu[int(q)] = sum(map(int, f[11:15])) * 10
    todo = [top]; tot = 0
    while todo:
        q = todo.pop(); tot += cpu.get(q, 0); todo += [c for c, b in par.items() if b == q]
    return tot
import ctypes
t0 = time.time(); p = subprocess.Popen(['bash', '/tmp/t/login1.sh'], stdout=open('/tmp/t/login.log', 'w'), stderr=subprocess.STDOUT)
seen = {}; cpu = {}
while time.time() - t0 < 14:
    o = subprocess.run(['xwininfo', '-root', '-tree'], capture_output=True, text=True).stdout; t = round((time.time() - t0) * 1000)
    if 'desktop' not in seen and re.search(r'"Desktop".*\(?"xfdesktop', o): seen['desktop'] = t
    if 'panel' not in seen and re.search(r'"xfce4-panel".*\("xfce4-panel".* \d{3,}x\d+\+0', o): seen['panel'] = t
    n = len(re.findall(r'\("paneless-(?:net)?tray"[^\n]* (?:16|22|24|2\d)x(?:16|22|24|2\d)\+', o))
    if n: seen['tray icons %d' % n] = seen.get('tray icons %d' % n, t)
    for s in (3, 6, 13):
        if s not in cpu and time.time() - t0 > s: cpu[s] = tree(p.pid)
    time.sleep(0.05)
print('shown at ms', seen, '| CPU ms used after 3/6/13 s', list(cpu.values()), flush=True)
E3
rm -f $D/login.out; $R cmd 'taskset -c 28-31 python3 /tmp/t/login.py > /tmp/t/login.out 2>&1'
for i in $(seq 25); do sleep 1; [ -s $D/login.out ] && break; done; cat $D/login.out; [ $n = $2 ] && [ -n "$SHOT" ] && $R shot $SHOT >/dev/null
$R stop; done
