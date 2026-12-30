#!/usr/bin/env python3
"""Render one admin tool headless under Xvfb and screenshot it (host test harness).

usage: <venv>/bin/python -I shoot.py <admintools dir> <tool> <out.png> [autotest.py] [scale]

Needs on the host: Xvfb, python3-gobject (GTK3, system python), and the PANELESS GTK theme +
wine Tahoma from the build tree (/var/tmp/paneless-build/upper).  There is no marco on the
host, so GTK_CSD=1 makes GTK draw the PANELESS (Win2K) title bar itself.  The tool runs on
the host's REAL data (sysfs, systemd, journal, dconf) with a throw-away HOME/dconf.
"""
import os
import shutil
import subprocess
import sys
import time

from PIL import ImageGrab

A = os.path.abspath(sys.argv[1])
TOOL = sys.argv[2]
OUT = os.path.abspath(sys.argv[3])
AUTO = os.path.abspath(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4] != '-' else ''
SCALE = int(sys.argv[5]) if len(sys.argv) > 5 else 1
DISP = os.environ.get('SHOOT_DISPLAY', ':97')
if os.path.exists('/tmp/.X%s-lock' % DISP.lstrip(':')):      # :97 taken by another session
    DISP = ':197'
UPPER = '/var/tmp/paneless-build/upper'
T = '/tmp/paneless-scratch/atenv'
WS = os.path.dirname(A)


def setup():
    for d in ('share/themes', 'share/icons', 'config/gtk-3.0', 'home', 'cache', 'runtime'):
        os.makedirs(os.path.join(T, d), exist_ok=True)
    os.chmod(os.path.join(T, 'runtime'), 0o700)

    def link(src, dst):
        dst = os.path.join(T, dst)
        if os.path.lexists(dst):
            os.remove(dst)
        os.symlink(src, dst)
    link(UPPER + '/usr/share/themes/PANELESS', 'share/themes/PANELESS')
    link(UPPER + '/usr/share/icons/Idk2k', 'share/icons/Idk2k')
    # Win2K theme + this workstream's launcher icons merged
    w = os.path.join(T, 'share/icons/Win2K')
    if os.path.lexists(w):
        shutil.rmtree(w) if os.path.isdir(w) and not os.path.islink(w) else os.remove(w)
    shutil.copytree(os.path.join(WS, 'icons/theme/Win2K'), w, symlinks=True)
    shutil.copytree(os.path.join(A, 'rootfs/usr/share/icons/Win2K'), w, symlinks=True,
                    dirs_exist_ok=True)
    with open(os.path.join(T, 'config/gtk-3.0/settings.ini'), 'w') as f:
        f.write('[Settings]\ngtk-theme-name=PANELESS\ngtk-icon-theme-name=Win2K\n'
                'gtk-font-name=Tahoma 8\ngtk-xft-antialias=0\ngtk-xft-hinting=1\n'
                'gtk-xft-hintstyle=hintfull\ngtk-decoration-layout=menu:minimize,maximize,close\n')
    with open(os.path.join(T, 'fonts.conf'), 'w') as f:
        f.write('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
                '<include ignore_missing="yes">/etc/fonts/fonts.conf</include>'
                '<dir>%s/usr/share/fonts/truetype/wine</dir>'
                '<match target="font"><edit name="antialias" mode="assign"><bool>false</bool>'
                '</edit><edit name="hinting" mode="assign"><bool>true</bool></edit></match>'
                '</fontconfig>' % UPPER)


def main():
    setup()
    w, h = (1024 * SCALE, 768 * SCALE)
    xv = subprocess.Popen(['Xvfb', DISP, '-screen', '0', '%dx%dx24' % (w, h), '-nolisten', 'tcp'],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sock = '/tmp/.X11-unix/X' + DISP.lstrip(':')
    for _ in range(50):
        if os.path.exists(sock):
            break
        time.sleep(0.1)
    time.sleep(0.5)
    env = dict(os.environ)
    env.update({
        'DISPLAY': DISP, 'GDK_BACKEND': 'x11', 'GTK_CSD': '1',
        'XDG_DATA_DIRS': '%s/share:/usr/share' % T,
        'XDG_CONFIG_HOME': os.path.join(T, 'config'),
        'XDG_CACHE_HOME': os.path.join(T, 'cache'),
        'XDG_RUNTIME_DIR': os.path.join(T, 'runtime'),
        'FONTCONFIG_FILE': os.path.join(T, 'fonts.conf'),
        'GTK_THEME': 'PANELESS', 'NO_AT_BRIDGE': '1',
        'GDK_SCALE': str(SCALE),
        'PANELESS_ADMIN_SHOT': OUT,
    })
    env.pop('WAYLAND_DISPLAY', None)
    if AUTO:
        env['PANELESS_ADMIN_AUTOTEST'] = AUTO
    p = subprocess.Popen(['/usr/bin/python3', os.path.join(A, 'rootfs/usr/local/lib/paneless/admintools/main.py'),
                          TOOL], env=env, cwd=T)
    deadline = time.time() + float(os.environ.get('SHOOT_TIMEOUT', '25'))
    done = OUT + '.done'
    if os.path.exists(done):
        os.remove(done)
    try:
        while time.time() < deadline and p.poll() is None:
            if os.path.exists(done):
                break
            time.sleep(0.3)
        time.sleep(0.5 if os.path.exists(done) else 4)
        ImageGrab.grab(xdisplay=DISP).save(OUT)
        print('saved', OUT)
    finally:
        p.terminate()
        try:
            p.wait(3)
        except subprocess.TimeoutExpired:
            p.kill()
        xv.terminate()
        xv.wait()
        if os.path.exists(done):
            os.remove(done)


if __name__ == '__main__':
    main()
