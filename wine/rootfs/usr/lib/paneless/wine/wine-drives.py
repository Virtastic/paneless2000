#!/usr/bin/python3 -I
"""wine-drives - the drives of My Computer are the drives of Windows programs.

  wine-drives.py PREFIX        called by paneless-wine before a Windows program starts

The letters of sticks and discs come from /run/paneless-drives (branding/ drive-letter); Wine's mount manager reads them itself.
Here: a stick or disc that was in the computer when it was switched on becomes usable (Windows does not ask to open it in
Explorer first; what is plugged in later is mounted by the desktop anyway), and mapped network drives get their letter.
"""
import json
import os
import re
import subprocess
import sys

PFX = os.path.realpath(sys.argv[1])
DOS = os.path.join(PFX, 'dosdevices')
GIVEN = '/run/paneless-drives'
RUN = os.environ.get('XDG_RUNTIME_DIR') or '/run/user/%d' % os.getuid()
MAPPED = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless', 'mapped-drives.json')
QUIET = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def text(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ''


def sticks():
    """mounts what is removable and has a file system; the user's own right, never a password box"""
    try:
        os.close(os.open(os.path.join(RUN, 'paneless-wine-drives'), os.O_CREAT | os.O_EXCL, 0o600))      # once after logging on
    except OSError:
        return
    with open('/proc/self/mounts') as f:
        mounted = {l.split(' ', 1)[0] for l in f}
    for letter in sorted(os.listdir(GIVEN)) if os.path.isdir(GIVEN) else []:
        dev = text(os.path.join(GIVEN, letter)) if len(letter) == 1 else ''
        if not re.fullmatch(r'[a-z0-9]+', dev) or '/dev/' + dev in mounted:
            continue
        disk = os.path.realpath('/sys/class/block/' + dev)
        if text(os.path.join(disk if os.path.exists(disk + '/removable') else os.path.dirname(disk), 'removable')) != '1':
            continue
        kind = subprocess.run(['lsblk', '-dno', 'FSTYPE', '/dev/' + dev], capture_output=True, text=True).stdout.strip()
        if kind and 'crypt' not in kind.lower():
            subprocess.Popen(['udisksctl', 'mount', '--no-user-interaction', '-b', '/dev/' + dev], start_new_session=True, **QUIET)


def network():
    """x: -> the folder of the connected share. Z: stays Wine's own way to files outside drive C."""
    try:
        with open(MAPPED, encoding='utf-8') as f:
            mapped = json.load(f)
    except (OSError, ValueError):
        mapped = {}
    have = {}
    for n in os.listdir(DOS):
        p = os.path.join(DOS, n)
        if len(n) == 2 and os.path.islink(p) and re.match(r'/run/user/\d+/(gvfs|net)/', os.readlink(p)):
            have[n] = os.readlink(p)
    if not mapped and not have:
        return
    want = {}
    if isinstance(mapped, dict) and mapped:
        sys.path.append('/usr/lib/paneless-explorer')
        import netpath                                                       # with offline files: one path, whether the server is there or not
        for k, v in mapped.items():
            if re.fullmatch(r'[D-Y]:', k) and isinstance(v, dict) and isinstance(v.get('uri'), str):
                path = netpath.connected(v['uri'])                           # only when it is connected
                if path:
                    want[k.lower()] = path
    news = []
    for n in set(have) - set(want):
        os.unlink(os.path.join(DOS, n))
        news += ['[-HKEY_CURRENT_USER\\Network\\%s]' % n[0].upper(), '[HKEY_LOCAL_MACHINE\\Software\\Wine\\Drives]', '"%s"=-' % n]
    for n, path in want.items():
        p = os.path.join(DOS, n)
        if have.get(n) == path:
            continue
        if n in have:
            os.unlink(p)
        elif os.path.lexists(p) or os.path.lexists(p + ':'):
            continue                                                         # taken
        os.symlink(path, p)
        share = re.match(r'smb://(?:[^/@]*@)?([^/:]+)(?::\d+)?/(.+?)/*$', mapped[n.upper()]['uri'])
        if share:
            from urllib.parse import unquote
            unc = '\\\\%s\\%s' % (share.group(1), unquote(share.group(2)).replace('/', '\\'))
            news += ['[HKEY_CURRENT_USER\\Network\\%s]' % n[0].upper(), '"RemotePath"="%s"' % unc.replace('\\', '\\\\').replace('"', '')]
        news += ['[HKEY_LOCAL_MACHINE\\Software\\Wine\\Drives]', '"%s"="network"' % n]
    if news:                                                                 # a network drive by its name and picture, from the next start of Wine on
        reg = os.path.join(PFX, 'drive_c', 'windows', 'temp', 'drives.reg')
        with open(reg, 'w', encoding='utf-16') as f:
            f.write('Windows Registry Editor Version 5.00\r\n\r\n' + '\r\n'.join(news) + '\r\n')
        subprocess.Popen(['wine', 'regedit', '/S', 'C:\\windows\\temp\\drives.reg'], start_new_session=True, env=dict(os.environ, WINEPREFIX=PFX), **QUIET)


if __name__ == '__main__':
    for step in (sticks, network):
        try:
            step()
        except Exception as e:                                               # a program must start all the same
            print('wine-drives: %s' % e, file=sys.stderr)
