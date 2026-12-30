"""shots.py OUTDIR [scale] -- in a running harness (NAME=..., started with EXTRA_BINDS for /tmp/x/wtt and the
given scale): for each scenario open the window under tools/audit.py (AUDIT_KEEP), switch tab, click "?",
click the control by its caption, grab the screen region around the window (popup included)."""
import json
import os
import subprocess
import sys
import time

H = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(H, 'run.sh')
OUT = sys.argv[1]
K = int(sys.argv[2]) if len(sys.argv) > 2 else 1
T = '/tmp/paneless-scratch/wt2-%s' % os.environ.get('NAME', 'main')
ENV = 'PANELESS_CPL_DRYRUN=1 PANELESS_CPL_NOSPAWN=1 PANELESS_POWER_LAPTOP=1 AUDIT_KEEP=1 AUDIT_DELAY=3'

# name, command, window title, tab index (Ctrl+PageDown count), control caption substring
SCEN = [
    # regression: inline {bmc} bitmap and the 2-line Mouse capture metrics (whatsthis/)
    ('mouse-motion-groupbox', '/usr/local/bin/paneless-cpl2 mouse', 'Mouse Properties', 2, '@Acceleration'),
    ('mouse-motion-speed', '/usr/local/bin/paneless-cpl2 mouse', 'Mouse Properties', 2, '[Scale] Slow'),
    ('folderoptions-adv-hideext', '/usr/local/bin/paneless-folderoptions --tab view', 'Folder Options', 0,
     '[item] Hide file extensions'),
    ('folderoptions-adv-hidden', '/usr/local/bin/paneless-folderoptions --tab view', 'Folder Options', 0,
     '[item] Hidden files and folders'),
    ('taskbar-sm-cpanel', '/usr/local/bin/paneless-taskbar-props --tab advanced', 'Taskbar and Start Menu Properties', 0,
     '[item] Expand Control Panel'),
    ('driveprops-label', '/usr/local/bin/paneless-drive-properties /home/User', 'Properties', 0, '[Entry]'),
    ('driveprops-hardware', '/usr/local/bin/paneless-drive-properties /home/User', 'Properties', 2, '[TreeView] All disk'),
    ('fileprops-name', '/tmp/db/tools/fileprops.py /home/User/Desktop', 'Properties', 0, '[Entry]'),
    ('fileprops-readonly', '/tmp/db/tools/fileprops.py /home/User/Desktop', 'Properties', 0, '_Read-only'),
]


def run(*a):
    return subprocess.run([RUN] + list(a), capture_output=True, text=True).stdout.strip()


def x(*a):
    return run('x', *a)


only = os.environ.get('ONLY')
os.makedirs(OUT, exist_ok=True)
for name, cmd, title, tab, cap in SCEN:
    if only and only not in name:
        continue
    j = '%s/aud/shot-%s.json' % (T, name)
    if os.path.exists(j):
        os.remove(j)
    run('cmd', '%s python3 /tmp/x/wtt/audit.py /tmp/t/aud/shot-%s.json %s' % (ENV, name, cmd))
    for _ in range(40):
        time.sleep(0.5)
        if os.path.exists(j):
            break
    time.sleep(1)
    for _ in range(tab):
        x('xdotool', 'key', 'ctrl+Next')
        time.sleep(0.4)
    time.sleep(1.5)
    recs = json.load(open(j))
    if cap.startswith('@'):           # group box caption: a Gtk.Frame label isn't in the audit list
        tgt = None
    else:
        tgt = next((r for r in recs if cap in r['control'] and 'xy' in r), None)
        if tgt is None:
            print('NOT FOUND', name, cap)
            x('xdotool', 'key', 'Escape'); run('cmd', 'pkill -f "[a]udit.py /tmp/t/aud/shot-"')
            continue
    for _ in range(20):
        geo = run('geom', title).split()
        if len(geo) >= 4:
            break
        time.sleep(0.5)
    if len(geo) < 4:
        print('NO WINDOW', name); run('cmd', 'pkill -f "[a]udit.py /tmp/t/aud/shot-"'); continue
    X, Y, W, Hh = map(int, geo[:4])
    run('help', title)
    time.sleep(0.7)
    if tgt:
        cx, cy = tgt['xy'][0] * K, tgt['xy'][1] * K
        text = tgt['text']
    else:                              # group box caption: 30 px right of the frame's left, first frame
        cx, cy = X + 46 * K, Y + 133 * K   # the Acceleration group box caption
        text = '(group box)'
    x('xdotool', 'mousemove', str(cx), str(cy), 'click', '1')
    time.sleep(0.9)
    shot = os.path.join(OUT, '%s.png' % name)
    run('shot', shot + '.full.png')
    pad = 160 * K
    subprocess.run(['magick', shot + '.full.png', '-crop',
                    '%dx%d+%d+%d' % (W + 2 * pad, Hh + 40 * K + pad, max(0, X - pad), max(0, Y - 30 * K - pad // 2)),
                    '+repage', shot])
    os.remove(shot + '.full.png')
    print(name, '->', (text or '')[:70].replace('\n', ' '))
    x('xdotool', 'mousemove', '5', '5', 'click', '1')
    time.sleep(0.3)
    run('cmd', 'pkill -f "[a]udit.py /tmp/t/aud/shot-"')
    x('xdotool', 'search', '--name', title, 'windowkill')
    time.sleep(1.5)
