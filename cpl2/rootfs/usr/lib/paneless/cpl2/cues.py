#!/usr/bin/python3 -I
"""Switches of Control Panel that programs have to know. ~/.config/paneless/cues, one "name=0|1" a line; no file: Windows 2000's defaults.

  always     Display > Effects, "Hide keyboard navigation indicators until I use the Alt key" cleared
  keyboard   Accessibility Options > Keyboard, "Show extra keyboard help in programs"
  snap       Mouse > Motion, "Move pointer to the default button in dialog boxes"
  sounds     Accessibility Options > Sound, "Use ShowSounds"

libpaneless-cues.so reads the first three in every GTK program. Windows programs ask Windows (SystemParametersInfo), so the answers are
written into the registry of the user's drive C too, High Contrast among them.

  cues.py wine      write them there again (a new drive C)"""
import os
import subprocess
import sys

CONF = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless')
PATH = os.path.join(CONF, 'cues')
NAMES = ('always', 'keyboard', 'snap', 'sounds')


def load():
    d = dict.fromkeys(NAMES, False)
    try:
        with open(PATH, encoding='utf-8') as f:
            for line in f:
                k, eq, v = line.strip().partition('=')
                if eq and k in d:
                    d[k] = v == '1'
    except (OSError, ValueError):
        pass
    return d


def put(**new):
    d, base = load(), sys.modules.get('cplbase')
    if getattr(base, 'DRY', False):
        return base.log('would set', PATH, new)
    if all(d[k] == bool(v) for k, v in new.items()):
        return
    d.update({k: bool(v) for k, v in new.items()})
    os.makedirs(CONF, exist_ok=True)
    with open(PATH + '.new', 'w', encoding='utf-8') as f:
        f.writelines('%s=%d\n' % (k, d[k]) for k in NAMES)
    os.replace(PATH + '.new', PATH)
    wine()


def registry():
    d, hc = load(), os.path.exists(os.path.join(CONF, 'before-high-contrast.json'))
    # Windows 2000 Professional's own mask, 9e 3e 05 80; bit 5 of the first byte: the letters and the focus are always shown
    mask = '%02x,3e,05,80' % (0x9e | (0x20 if d['always'] or d['keyboard'] else 0))
    yes = lambda k: '1' if d[k] else '0'
    return '\r\n'.join([
        'Windows Registry Editor Version 5.00', '',
        '[HKEY_CURRENT_USER\\Control Panel\\Desktop]', '"UserPreferencesMask"=hex:' + mask, '',
        '[HKEY_CURRENT_USER\\Control Panel\\Mouse]', '"SnapToDefaultButton"="%s"' % yes('snap'), '',
        '[HKEY_CURRENT_USER\\Control Panel\\Accessibility\\ShowSounds]', '"On"="%s"' % yes('sounds'), '',
        '[HKEY_CURRENT_USER\\Control Panel\\Accessibility\\Keyboard Preference]', '"On"="%s"' % yes('keyboard'), '',
        '[HKEY_CURRENT_USER\\Control Panel\\Accessibility\\HighContrast]', '"Flags"="%d"' % (126 + hc), ''])


def wine(wait=False):
    prefix = os.environ.get('WINEPREFIX') or os.path.expanduser('~/.wine')
    if not os.path.isfile(os.path.join(prefix, 'system.reg')):
        return
    reg = os.path.join(prefix, 'drive_c', 'windows', 'temp', 'paneless-cues.reg')
    try:
        os.makedirs(os.path.dirname(reg), exist_ok=True)
        with open(reg, 'w', encoding='utf-16') as f:
            f.write(registry())
        p = subprocess.Popen(['wine', 'regedit', '/S', 'C:\\windows\\temp\\paneless-cues.reg'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True,
                             env=dict(os.environ, WINEDEBUG='-all', WINEDLLOVERRIDES='mscoree,mshtml='))
        if wait:
            p.wait(60)
    except (OSError, subprocess.SubprocessError):
        pass


if __name__ == '__main__':
    if sys.argv[1:] != ['wine']:
        sys.exit(__doc__)
    wine(True)
