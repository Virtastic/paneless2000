#!/usr/bin/python3 -I
"""Accessibility Options > General, Administrative options: "Apply all settings to logon desktop" and "... to defaults for new users".

/etc/paneless/access-logon.json      what the logon screen does with the keyboard: StickyKeys, FilterKeys, MouseKeys and their shortcuts
/etc/paneless/access-newusers.json   everything of the window; a new user gets it once, at the first logon
Root writes them (paneless-access-helper, after the administrator's password), everybody reads them; without them nothing is different.

  accessdefaults.py first-logon    called by paneless-session-setup"""
import ctypes
import json
import os
import re
import subprocess
import sys

DIR = '/etc/paneless'
WHERE = {'logon': 'access-logon.json', 'newusers': 'access-newusers.json'}
SCHEMER = '/usr/local/lib/paneless/schemes/apply'
YESNO = ('sticky', 'latch', 'twokeys', 'bounce', 'slow', 'mouse', 'toggle', 'keyhelp', 'showsounds', 'bell', 'hc', 'timeout', 'warn', 'sound',
         'hotsticky', 'hotfilter', 'hotmouse', 'hottoggle', 'hothc', 'showsticky', 'showfilter', 'showmouse', 'soundsticky')
NUMBER = {'slowdelay': (0, 20000), 'bouncedelay': (0, 20000), 'mousemax': (10, 1000), 'mousetime': (100, 10000), 'minutes': (5, 30)}
BELLS = ('fullscreen', 'frame_flash')
XFCONF = (('latch', '/StickyKeys/LatchToLock'), ('twokeys', '/StickyKeys/TwoKeysDisable'), ('sticky', '/StickyKeys'),
          ('slowdelay', '/SlowKeys/Delay'), ('bouncedelay', '/BounceKeys/Delay'), ('bounce', '/BounceKeys'), ('slow', '/SlowKeys'),
          ('mousemax', '/MouseKeys/MaxSpeed'), ('mousetime', '/MouseKeys/TimeToMax'), ('mouse', '/MouseKeys'))
TRAY = {'hotsticky': 'hotkey.sticky', 'hotfilter': 'hotkey.filter', 'hotmouse': 'hotkey.mouse', 'hottoggle': 'hotkey.toggle', 'hothc': 'hotkey.contrast',
        'toggle': 'togglekeys', 'showsticky': 'status.sticky', 'showfilter': 'status.filter', 'showmouse': 'status.mouse', 'soundsticky': 'sound.sticky',
        'warn': 'access.warn', 'sound': 'access.sound', 'timeout': 'timeout', 'minutes': 'timeout.minutes'}


def check(d):
    """Only these names, with values that can be what they say; anything else: ValueError."""
    if not isinstance(d, dict) or len(d) > 64:
        raise ValueError('settings')
    out = {}
    for k, v in d.items():
        if k in YESNO and isinstance(v, bool):
            out[k] = v
        elif k in NUMBER and type(v) is int and NUMBER[k][0] <= v <= NUMBER[k][1]:
            out[k] = v
        elif k == 'belltype' and v in BELLS or k == 'hcname' and isinstance(v, str) and re.fullmatch(r'[A-Za-z][\w (),-]{0,60}', v, re.A):
            out[k] = v
        else:
            raise ValueError(str(k)[:40])
    return out


def load(which):
    try:
        with open(os.path.join(DIR, WHERE[which]), encoding='utf-8') as f:
            return check(json.loads(f.read(20000)))
    except (OSError, ValueError):
        return {}


def store(which, d):
    """Root only."""
    path = os.path.join(DIR, WHERE[which])
    os.makedirs(DIR, exist_ok=True)
    with open(path + '.new', 'w', encoding='utf-8') as f:
        json.dump(check(d), f, indent=1, sort_keys=True)
        f.write('\n')
        os.fchmod(f.fileno(), 0o644)
    os.replace(path + '.new', path)


# ---------------------------------------------------------------- a new user
def first_logon():
    d = load('newusers')
    if not d:
        return
    run = lambda *a: subprocess.run(a, stdin=subprocess.DEVNULL, timeout=60, check=False)
    for k, prop in XFCONF:
        if k in d:
            run('xfconf-query', '-c', 'accessibility', '-p', prop, '--create', '-t', 'bool' if k in YESNO else 'int', '-s',
                str(d[k]).lower())
    sys.path[:0] = ['/usr/local/lib/paneless/tray', '/usr/lib/paneless/cpl2']
    import cues
    import trayconf
    for k, name in TRAY.items():
        if k in d:
            trayconf.put(name, d[k])
    cues.put(keyboard=d.get('keyhelp', False), sounds=d.get('showsounds', False))
    if d.get('bell'):
        run('gsettings', 'set', 'org.mate.Marco.general', 'visual-bell-type', d.get('belltype', 'fullscreen'))
        run('gsettings', 'set', 'org.mate.Marco.general', 'visual-bell', 'true')
    if d.get('hcname'):
        p = os.path.expanduser('~/.config/paneless/high-contrast')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(d['hcname'] + '\n')
    if d.get('hc'):
        run(SCHEMER, '--high-contrast', 'on')


# ---------------------------------------------------------------- the logon screen
SLOW, BOUNCE, STICKY, MOUSE, ACCEL, KEYS, ENABLED = 1 << 1, 1 << 2, 1 << 3, 1 << 4, 1 << 5, 1 << 6, 1 << 31    # XkbSlowKeysMask ...
ALL = SLOW | BOUNCE | STICKY | MOUSE | ACCEL | KEYS


def keyboard(d):
    """The X server's own features, as xfsettingsd sets them for a user; {}: all off. -> True if the server has them"""
    x = ctypes.CDLL('libX11.so.6')
    p, u, m = ctypes.c_void_p, ctypes.c_uint, ctypes.c_ulong
    x.XOpenDisplay.restype = x.XkbGetMap.restype = p
    for f, a in (('XkbGetMap', [p, u, u]), ('XkbGetControls', [p, m, p]), ('XkbSetControls', [p, m, p]), ('XkbFreeKeyboard', [p, u, ctypes.c_int]),
                 ('XkbQueryExtension', [p] * 6), ('XSync', [p, ctypes.c_int]), ('XCloseDisplay', [p])):
        getattr(x, f).argtypes = a
    dpy = x.XOpenDisplay(None)
    if not dpy:
        return False
    try:
        k = x.XkbQueryExtension(dpy, None, None, None, None, None) and x.XkbGetMap(dpy, 0, 0x100)
        if not k:
            return False
        ok = not x.XkbGetControls(dpy, ALL | ENABLED, k)
        c = ctypes.c_void_p.from_address(k + 16).value if ok else None      # XkbDescRec: Display*, 2 shorts, 2 KeyCodes, ctrls*
        if c:
            on, which = ctypes.c_uint.from_address(c + 12), ENABLED         # XkbControlsRec: enabled_ctrls at 12, then shorts from 16
            short = lambda n: ctypes.c_ushort.from_address(c + 16 + 2 * n)
            on.value &= ~ALL
            for key, bit in (('slow', SLOW), ('bounce', BOUNCE), ('sticky', STICKY), ('mouse', MOUSE | ACCEL)):
                if d.get(key):
                    on.value |= bit
                    which |= bit
            if d and (d.get('hotsticky') or d.get('hotfilter')):            # Shift five times, Shift for eight seconds
                on.value |= KEYS
            if d.get('sticky'):
                opt = short(9)
                opt.value = opt.value & ~0xC0 | (0x40 if d.get('twokeys', True) else 0) | (0x80 if d.get('latch', True) else 0)
            if d.get('slow'):
                short(2).value = d.get('slowdelay') or 1000
            if d.get('bounce'):
                short(3).value = d.get('bouncedelay') or 500
            if d.get('mouse'):
                step = 20                                                   # ms; the speeds are those of a step, as in xfsettingsd
                short(4).value, short(5).value = 160, step
                short(6).value = max(1, d.get('mousetime', 3000) // step)
                short(7).value = max(1, d.get('mousemax', 200) * step // 1000)
            ok = bool(x.XkbSetControls(dpy, which, k))
        x.XkbFreeKeyboard(k, 0, 1)
        x.XSync(dpy, 0)
        return bool(c) and ok
    finally:
        x.XCloseDisplay(dpy)


def greeter(backend):
    """The settings of the logon screen, until somebody has logged on: the user's own begin with none of them (the same X server)."""
    d = load('logon')
    if not d or not keyboard(d):
        return
    start = backend.start_session

    def start_session(*a, **k):
        try:
            keyboard({})
        except Exception:                                                   # never in the way of a logon
            pass
        return start(*a, **k)
    backend.start_session = start_session


if __name__ == '__main__':
    if sys.argv[1:] != ['first-logon']:
        sys.exit(__doc__)
    first_logon()
