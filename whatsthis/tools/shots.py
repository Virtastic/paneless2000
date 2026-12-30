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
T = '/tmp/paneless-scratch/wt-%s' % os.environ.get('NAME', 'main')
ENV = 'PANELESS_CPL_DRYRUN=1 PANELESS_CPL_NOSPAWN=1 PANELESS_POWER_LAPTOP=1 AUDIT_KEEP=1 AUDIT_DELAY=3'

# name, command, window title, tab index (Ctrl+PageDown count), control caption substring
SCEN = [
    ('mouse-motion-speed', '/usr/local/bin/paneless-cpl2 mouse', 'Mouse Properties', 2, '[Scale] Slow'),
    ('mouse-motion-groupbox', '/usr/local/bin/paneless-cpl2 mouse', 'Mouse Properties', 2, '@Acceleration'),
    ('display-background-browse', '/usr/local/bin/paneless-cpl2 display', 'Display Properties', 0, '_Browse...'),
    ('display-screensaver-wait', '/usr/local/bin/paneless-cpl2 display screensaver', 'Display Properties', 0, '[Entry] Wait:'),
    ('display-apply', '/usr/local/bin/paneless-cpl2 display', 'Display Properties', 0, '_Apply'),
    ('power-schemes', '/usr/local/bin/paneless-cpl2 power', 'Power Options Properties', 0, '[ComboBoxText] Select the po'),
    ('timedate-timezone', '/usr/local/bin/paneless-cpl2 timedate', 'Date/Time Properties', 1, 'Automatically adjust'),
    ('access-stickykeys', '/usr/local/bin/paneless-cpl2 access', 'Accessibility Options', 0, '_Use StickyKeys'),
    ('intl-locale', '/usr/local/bin/paneless-cpl2 intl', 'Regional Options', 0, '[ComboBoxText] Your locale'),
    ('taskbar-ontop', '/usr/local/bin/paneless-taskbar-props', 'Taskbar and Start Menu Properties', 0, 'Always on _top'),
    ('folderoptions-general', '/usr/local/bin/paneless-folderoptions', 'Folder Options', 0, 'Open each folder in the sa_m'),
    ('run-open', '/usr/local/bin/paneless-startmenu --run', 'Run', 0, '[ComboBoxText]'),
    ('driveprops-cleanup', '/usr/local/bin/paneless-drive-properties /home/User', 'Properties', 0, 'Disk Cleanup'),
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
