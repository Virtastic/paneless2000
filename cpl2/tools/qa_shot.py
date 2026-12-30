#!/usr/bin/env python3
"""QA screenshot of one cpl2 window on a private Xvfb (free display via -displayfd; never touches
existing displays) with marco (Redmond97 Millennium frames) and the PANELESS GTK theme from the build tree.
Always runs paneless-cpl2 with PANELESS_CPL_DRYRUN=1 (no system change).

usage: qa_shot.py OUT.png "WINDOW TITLE" -- paneless-cpl2 ARGS...   [options before --]
  --act "xdotool args with {x} {y} = window client origin"   (repeatable, run in order, 0.6 s apart)
  --scale 2      GDK_SCALE (default 1)
  --env K=V      extra environment (repeatable)
  --all          also save the whole screen as OUT-full.png
Needs: Xvfb, xdotool, dbus-run-session, the marco binary + libs of the test sysroot (see ENV below), Pillow.
"""
import os, subprocess, sys, time, signal
from PIL import ImageGrab, Image

S = '/tmp/paneless-scratch'
E = S + '/cpl2env'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # cpl2/
PROJ = os.path.dirname(ROOT)

args = sys.argv[1:]
out, title = args.pop(0), args.pop(0)
acts, scale, extra, full = [], '1', {}, False
while args and args[0] != '--':
    a = args.pop(0)
    if a == '--act':
        acts.append(args.pop(0))
    elif a == '--scale':
        scale = args.pop(0)
    elif a == '--env':
        k, v = args.pop(0).split('=', 1); extra[k] = v
    elif a == '--all':
        full = True
args.pop(0)
cmd = args

r, w = os.pipe()
res = '1000x760' if scale == '1' else '2000x1520'
xvfb = subprocess.Popen(['Xvfb', '-displayfd', str(w), '-screen', '0', res + 'x24', '-nolisten', 'tcp', '-br'],
                        pass_fds=(w,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
os.close(w)
disp = ':' + os.read(r, 32).decode().strip()
os.close(r)
env = dict(os.environ)
for k in ('WAYLAND_DISPLAY', 'DBUS_SESSION_BUS_ADDRESS'):
    env.pop(k, None)
env.update({
    'DISPLAY': disp, 'HOME': E + '/home', 'USER': 'User', 'LOGNAME': 'User', 'GTK_THEME': 'PANELESS',
    'GTK_OVERLAY_SCROLLING': '0', 'NO_AT_BRIDGE': '1', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
    'GSETTINGS_BACKEND': 'keyfile', 'GSETTINGS_SCHEMA_DIR': E + '/share/glib-2.0/schemas',
    'XDG_RUNTIME_DIR': E + '/run', 'XDG_DATA_DIRS': E + '/share:' + ROOT + '/rootfs/usr/share:' + PROJ + '/apps/rootfs/usr/share:/usr/local/share:/usr/share',
    'XDG_CONFIG_HOME': E + '/home/.config', 'XDG_CURRENT_DESKTOP': 'XFCE', 'GDK_SCALE': scale, 'GDK_BACKEND': 'x11',
    'PANELESS_CPL': PROJ + '/apps/rootfs/usr/local/bin/paneless-cpl',
    'PANELESS_CPL2_LIB': ROOT + '/rootfs/usr/lib/paneless/cpl2',
    'PANELESS_CPL2_SHARE': ROOT + '/rootfs/usr/share/paneless/cpl2',
    'PANELESS_CPL_DRYRUN': '1', 'PANELESS_CPL_NOSPAWN': '1',
    'PATH': ROOT + '/rootfs/usr/local/bin:' + E + '/fakebin:' + env.get('PATH', ''),
})
env.update(extra)
os.makedirs(E + '/run', exist_ok=True); os.chmod(E + '/run', 0o700)
marco = 'LD_LIBRARY_PATH=%s/sysroot/usr/lib/x86_64-linux-gnu %s/exp/bin/marco --no-composite >%s/marco.log 2>&1 &' % (S, S, E)
inner = marco + ' sleep 1.2; exec ' + ' '.join("'%s'" % c.replace("'", "'\\''") for c in cmd)
app = subprocess.Popen(['dbus-run-session', '--', 'bash', '-c', inner], env=env, start_new_session=True,
                       stdout=open(E + '/app.log', 'w'), stderr=subprocess.STDOUT)


def xdo(*a):
    return subprocess.run(['xdotool'] + list(a), env=env, capture_output=True, text=True).stdout.strip()


try:
    wid = ''
    for _ in range(60):
        time.sleep(0.25)
        wid = xdo('search', '--name', '^%s$' % title.replace('(', '\\(').replace(')', '\\)').replace('/', '\\/'))
        if wid:
            wid = wid.split()[-1]
            break
    if not wid:
        print('no window', title); print(open(E + '/app.log').read()[-3000:]); sys.exit(1)
    time.sleep(0.6)
    xdo('windowmove', wid, '20', '20')
    time.sleep(0.8)
    geo = dict(l.split('=') for l in xdo('getwindowgeometry', '--shell', wid).splitlines() if '=' in l)
    x, y = int(geo['X']), int(geo['Y'])
    for a in acts:
        a = a.replace('{x}', str(x)).replace('{y}', str(y))
        if a.startswith('sleep '):
            time.sleep(float(a.split()[1])); continue
        subprocess.run(['bash', '-c', 'xdotool ' + a], env=env)
        time.sleep(0.6)
    time.sleep(0.8)
    im = ImageGrab.grab(xdisplay=disp)
    if full:
        im.save(out.replace('.png', '-full.png'))
    bb = im.convert('RGB').point(lambda v: 255 if v > 8 else 0).convert('L').getbbox()
    im = im.crop(bb) if bb else im
    im.save(out)
    print(out, im.size, 'client at', x, y)
finally:
    try:
        os.killpg(app.pid, signal.SIGTERM)
    except OSError:
        pass
    time.sleep(0.2)
    xvfb.terminate()
    log = open(E + '/app.log').read()
    errs = [l for l in log.splitlines() if ('Error' in l or 'Traceback' in l or 'line ' in l or 'dry-run' in l) and 'Theme parsing' not in l]
    if errs:
        print('\n'.join(errs[-30:]))
