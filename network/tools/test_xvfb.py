#!/usr/bin/env python3
"""Headless screenshots of the PANELESS network/Bluetooth tools.

usage: <venv>/bin/python -I tools/test_xvfb.py <network dir> [mock|real] [scale] [display]

  mock : PANELESS_NET_MOCK=1, fake adapters/networks/devices (every dialog, pairing flow)
  real : this host's NetworkManager + BlueZ over the system bus, PANELESS_NET_READONLY=1
         (lists only: no connect/disconnect/scan/radio/pair calls are made)

Starts Xvfb (default :97; :99 is held by a stale root lock on the test host), the build tree's marco with Redmond97 Millennium frames if it
can run, a private session bus, and saves PNGs into <network>/screenshots/.
"""
import os
import shutil
import subprocess
import sys
import time

from PIL import ImageGrab

NET = os.path.abspath(sys.argv[1])
MODE = sys.argv[2] if len(sys.argv) > 2 else 'mock'
SCALE = int(sys.argv[3]) if len(sys.argv) > 3 else 1
DISP = sys.argv[4] if len(sys.argv) > 4 else ':97'   # :99 has a stale root-owned lock here
WS = os.path.dirname(NET)
T = '/tmp/paneless-scratch/netenv'
UPPER = '/var/tmp/paneless-build/upper'
OUT = os.path.join(NET, 'screenshots')
W, H = 1024 * SCALE, 768 * SCALE
BIN = os.path.join(NET, 'rootfs/usr/local/bin')


def setup():
    for d in ('share/icons', 'share/themes', 'config/gtk-3.0', 'home', 'data', 'cache',
              'config/glib-2.0/settings', 'runtime'):
        os.makedirs(os.path.join(T, d), exist_ok=True)
    os.chmod(os.path.join(T, 'runtime'), 0o700)

    def link(src, dst):
        dst = os.path.join(T, dst)
        if os.path.lexists(dst):
            os.remove(dst)
        os.symlink(src, dst)
    link(os.path.join(WS, 'icons/theme/Win2K'), 'share/icons/Win2K')
    link(UPPER + '/usr/share/icons/Idk2k', 'share/icons/Idk2k')
    link(UPPER + '/usr/share/themes/PANELESS', 'share/themes/PANELESS')
    link(UPPER + '/usr/share/themes/Redmond97 Millennium', 'share/themes/Redmond97 Millennium')
    open(os.path.join(T, 'config/gtk-3.0/settings.ini'), 'w').write(
        '[Settings]\ngtk-theme-name=PANELESS\ngtk-icon-theme-name=Win2K\ngtk-font-name=Tahoma 8\n'
        'gtk-xft-antialias=0\ngtk-xft-hinting=1\ngtk-xft-hintstyle=hintfull\n')
    open(os.path.join(T, 'fonts.conf'), 'w').write(
        '<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
        '<include ignore_missing="yes">/etc/fonts/fonts.conf</include>'
        '<dir>%s/usr/share/fonts/truetype/wine</dir>'
        '<match target="font"><edit name="antialias" mode="assign"><bool>false</bool></edit>'
        '<edit name="hintstyle" mode="assign"><const>hintfull</const></edit></match>'
        '</fontconfig>' % UPPER)
    open(os.path.join(T, 'config/glib-2.0/settings/keyfile'), 'w').write(
        "[org/mate/marco/general]\ntheme='Redmond97 Millennium'\n"
        "titlebar-font='Tahoma Bold 8'\ncompositing-manager=false\n")
    env = {
        'DISPLAY': DISP, 'HOME': os.path.join(T, 'home'),
        'XDG_CONFIG_HOME': os.path.join(T, 'config'), 'XDG_DATA_HOME': os.path.join(T, 'data'),
        'XDG_CACHE_HOME': os.path.join(T, 'cache'), 'XDG_RUNTIME_DIR': os.path.join(T, 'runtime'),
        'XDG_DATA_DIRS': ':'.join([os.path.join(T, 'share'), os.path.join(NET, 'rootfs/usr/share'),
                                   '/usr/local/share', '/usr/share']),
        'XDG_CURRENT_DESKTOP': 'XFCE', 'FONTCONFIG_FILE': os.path.join(T, 'fonts.conf'),
        'GDK_BACKEND': 'x11', 'GDK_SCALE': str(SCALE), 'NO_AT_BRIDGE': '1', 'LANG': 'C.UTF-8',
        'GSETTINGS_BACKEND': 'keyfile',
        'PANELESS_NET_SHARE': os.path.join(NET, 'rootfs/usr/share/paneless/network'),
        'PATH': BIN + ':/usr/bin:/bin',
    }
    if MODE == 'mock':
        env['PANELESS_NET_MOCK'] = '1'
    else:
        env['PANELESS_NET_READONLY'] = '1'
        env['DBUS_SYSTEM_BUS_ADDRESS'] = 'unix:path=/run/dbus/system_bus_socket'
    return env


def main():
    os.makedirs(OUT, exist_ok=True)
    env = setup()
    if os.environ.get('INNER') != '1':
        xvfb = subprocess.Popen(['Xvfb', DISP, '-screen', '0', '%dx%dx24' % (W, H), '-nolisten',
                                 'tcp', '-dpi', '96'], stderr=subprocess.DEVNULL)
        try:
            time.sleep(1.0)
            r = subprocess.run(['dbus-run-session', '--', sys.executable, '-I'] + sys.argv,
                               env=dict(env, INNER='1'))
            return r.returncode
        finally:
            xvfb.terminate()
    return inner(env)


def inner(env):
    env = dict(env, DBUS_SESSION_BUS_ADDRESS=os.environ['DBUS_SESSION_BUS_ADDRESS'])
    procs = []
    tag = '%s-%dx' % (MODE, SCALE)

    def start(*cmd):
        p = subprocess.Popen(list(cmd), env=env, stdout=open(os.path.join(T, 'app.log'), 'a'),
                             stderr=subprocess.STDOUT)
        procs.append(p)
        return p

    def xdo(*a):
        return subprocess.run(['xdotool'] + [str(x) for x in a], env=env, capture_output=True,
                              text=True).stdout

    def wid(name, timeout=8):
        end = time.time() + timeout
        while time.time() < end:
            out = xdo('search', '--onlyvisible', '--name', '^%s$' % name).split()
            if out:
                return out[-1]
            time.sleep(0.3)
        print('window not found:', name)
        return None

    def geom(w):
        out = xdo('getwindowgeometry', '--shell', w)
        d = dict(l.split('=') for l in out.split() if '=' in l)
        return int(d['X']), int(d['Y']), int(d['WIDTH']), int(d['HEIGHT'])

    def shot(name, w=None, pad=None):
        time.sleep(0.6)
        im = ImageGrab.grab(xdisplay=DISP)
        if w:
            x, y, ww, hh = geom(w)
            p = pad if pad is not None else (30 if marco_ok else 0) * SCALE
            im = im.crop((max(0, x - 4 * SCALE), max(0, y - p), min(W, x + ww + 4 * SCALE),
                          min(H, y + hh + 4 * SCALE)))
        path = os.path.join(OUT, '%s-%s.png' % (name, tag))
        im.save(path)
        print('saved', path)

    def close(w):
        if w:
            xdo('windowclose', w) if 'windowclose' in xdo('help') else xdo('windowkill', w)
            time.sleep(0.4)

    subprocess.run(['xsetroot', '-solid', '#3a6ea5'], env=env) if shutil.which('xsetroot') else None
    marco_ok = False
    if os.path.exists(UPPER + '/usr/bin/marco'):
        extra = os.path.join(T, 'marcolibs')
        os.makedirs(extra, exist_ok=True)
        dirs = [d for d in (os.environ.get('PANELESS_EXTRA_LIBS', ''),
                            '/var/tmp/paneless-apps-work/full/usr/lib/x86_64-linux-gnu',
                            os.path.join(os.path.dirname(T), 'sysroot/usr/lib/x86_64-linux-gnu')) if d]
        for lib in ('libstartup-notification-1.so.0', 'libXRes.so.1', 'libgtop-2.0.so.11',
                    'libXpresent.so.1'):
            dst = os.path.join(extra, lib)
            if os.path.lexists(dst) and not os.path.exists(dst):
                os.unlink(dst)                      # dangling link from an old run
            for full in dirs:
                if os.path.exists(os.path.join(full, lib)) and not os.path.lexists(dst):
                    os.symlink(os.path.realpath(os.path.join(full, lib)), dst)
        menv = dict(env, LD_LIBRARY_PATH=UPPER + '/usr/lib/x86_64-linux-gnu:' + extra,
                    GSETTINGS_SCHEMA_DIR=os.path.join(T, 'schemas'))
        os.makedirs(os.path.join(T, 'schemas'), exist_ok=True)
        import glob
        for x in glob.glob(UPPER + '/usr/share/glib-2.0/schemas/org.mate.*.xml') + \
                glob.glob('/usr/share/glib-2.0/schemas/org.gnome.desktop.*.xml'):
            shutil.copy(x, os.path.join(T, 'schemas'))
        subprocess.run(['glib-compile-schemas', os.path.join(T, 'schemas')])
        m = subprocess.Popen([UPPER + '/usr/bin/marco', '--no-composite'], env=menv,
                             stdout=subprocess.DEVNULL, stderr=open(os.path.join(T, 'marco.log'), 'w'))
        time.sleep(1.5)
        marco_ok = m.poll() is None
        procs.append(m)
    print('marco frames:', marco_ok)
    S = SCALE
    try:
        # ---- tray (demo strip with the same icons/tooltips/menus as the StatusIcons)
        start(os.path.join(BIN, 'paneless-nettray'), '--demo')
        time.sleep(2.5)
        # icons sit at the right end: [..., net icons, bt icon] [clock]
        xdo('mousemove', W - 95 * S, H - 14 * S)
        time.sleep(0.3)
        for x in range(W - 140 * S, W - 60 * S, 4 * S):
            xdo('mousemove', x, H - 14 * S)
        time.sleep(0.1)
        shot('tray-strip', None)
        # find each icon by sampling: hover positions right-to-left before the clock
        trayshots = []
        for i, x in enumerate(range(W - 70 * S, W - 140 * S, -18 * S)):
            xdo('mousemove', x, H - 14 * S)
            time.sleep(1.6)
            im = ImageGrab.grab(xdisplay=DISP).crop((W - 360 * S, H - 160 * S, W, H))
            trayshots.append(im)
        for i, im in enumerate(trayshots):
            im.save(os.path.join(OUT, 'tray-tooltip%d-%s.png' % (i, tag)))
        xdo('mousemove', W - 88 * S, H - 14 * S)
        xdo('click', 3)
        time.sleep(0.8)
        ImageGrab.grab(xdisplay=DISP).crop((W - 360 * S, H - 200 * S, W, H)).save(
            os.path.join(OUT, 'tray-menu-a-%s.png' % tag))
        xdo('key', 'Escape')
        xdo('mousemove', W - 70 * S, H - 14 * S)
        xdo('click', 3)
        time.sleep(0.8)
        ImageGrab.grab(xdisplay=DISP).crop((W - 360 * S, H - 200 * S, W, H)).save(
            os.path.join(OUT, 'tray-menu-b-%s.png' % tag))
        xdo('key', 'Escape')
        time.sleep(0.3)

        # ---- folder
        start(os.path.join(BIN, 'paneless-ncpa'))
        w = wid('Network and Dial-up Connections')
        if w:
            xdo('windowmove', w, 20 * S, 20 * S)
            time.sleep(0.5)
            shot('ncpa-folder', w)
            x, y, ww, hh = geom(w)
            # right-click the third icon (first adapter after Make New Connection)
            xdo('mousemove', x + 378 * S, y + 100 * S)
            xdo('click', 1)
            time.sleep(0.3)
            shot('ncpa-folder-selected', w)
            xdo('click', 3)
            time.sleep(0.6)
            im = ImageGrab.grab(xdisplay=DISP).crop((x, y, x + ww + 60 * S, y + hh))
            im.save(os.path.join(OUT, 'ncpa-context-%s.png' % tag))
            xdo('key', 'Escape')
            close(w)

        # ---- status
        a = 'wlan0'
        start(os.path.join(BIN, 'paneless-netstatus'), a)
        w = wid('Wireless Network Connection Status')
        if w:
            time.sleep(1.5)
            shot('status-general', w)
            xdo('key', 'ctrl+Page_Down')
            time.sleep(0.5)
            shot('status-support', w)
            close(w)

        # ---- wireless chooser
        start(os.path.join(BIN, 'paneless-wireless'))
        w = wid('Connect to Wireless Network')
        if w:
            time.sleep(1.0)
            shot('wireless-chooser', w)
            if MODE == 'mock':
                x, y, ww, hh = geom(w)
                xdo('mousemove', x + 80 * S, y + 143 * S)   # 2nd row (NETGEAR47, WPA3)
                xdo('click', 1)
                time.sleep(0.4)
                xdo('type', 'secret1234')
                xdo('key', 'Tab')
                xdo('type', 'secret1234')
                time.sleep(0.3)
                shot('wireless-chooser-key', w)
            close(w)

        # ---- Bluetooth
        start(os.path.join(BIN, 'paneless-bluetooth'))
        w = wid('Bluetooth Devices')
        if w:
            time.sleep(1.0)
            shot('bt-devices', w)
            xdo('key', 'ctrl+Page_Down')
            shot('bt-options', w)
            xdo('key', 'ctrl+Page_Down')
            shot('bt-hardware', w)
            close(w)
        start(os.path.join(BIN, 'paneless-bluetooth'), '--add')
        w = wid('Add Bluetooth Device Wizard')
        if w:
            time.sleep(1.0)
            shot('bt-wizard-1-welcome', w)
            xdo('key', 'alt+m')          # "My device is set up..."
            xdo('key', 'alt+n')
            time.sleep(2.5 if MODE == 'mock' else 1.0)
            shot('bt-wizard-2-select', w)
            if MODE == 'mock':
                x, y, ww, hh = geom(w)
                # select "Pixel 7" (rows are 40px: MX Master, Pixel 7, Logitech) and Next
                xdo('mousemove', x + 120 * S, y + 100 * S + 60 * S)
                xdo('click', 1)
                time.sleep(0.3)
                xdo('key', 'alt+n')
                time.sleep(0.6)
                shot('bt-wizard-3-passkey', w)
                xdo('key', 'alt+n')
                time.sleep(1.4)
                shot('bt-wizard-4-confirm', None)
                cw = wid('Bluetooth Devices', 4)
                if cw:
                    xdo('windowactivate', cw)
                    xdo('key', 'alt+y')
                time.sleep(2.5)
                shot('bt-wizard-5-finish', w)
            close(w)
    finally:
        for p in procs:
            p.terminate()
        time.sleep(0.5)
    return 0


if __name__ == '__main__':
    sys.exit(main())
