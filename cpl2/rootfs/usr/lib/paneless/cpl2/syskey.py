"""syskey.exe: is the database with the passwords encrypted?  Here that is the encryption of the disk, chosen in Setup (LUKS), so this window only
says how it is: a disk that is in use cannot be encrypted, and once encrypted it stays so."""
import json
import subprocess

import w2kdlg
from cplbase import Gtk


def encrypted():
    """is the disk below /etc/shadow encrypted, whatever lies in between (LVM)?"""
    try:
        dev = subprocess.run(['findmnt', '-no', 'SOURCE', '-T', '/etc/shadow'], capture_output=True, text=True, timeout=10).stdout.split('[')[0].strip()
        up = json.loads(subprocess.run(['lsblk', '-Jso', 'NAME,TYPE', dev], capture_output=True, text=True, timeout=10).stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return False

    def look(rows):
        return any(r.get('type') == 'crypt' or look(r.get('children') or []) for r in rows)
    return look(up.get('blockdevices') or [])


def show():
    d = w2kdlg.dialog(None, 'syskey', 100)
    p, on = d.page, encrypted()
    p.icon(101, 'syskey-64')
    p.check(105 if on else 104, True)
    p.sensitive(104 if on else 105, False)
    p.sensitive(106, False)
    d.connect('response', lambda *_: Gtk.main_quit())
    d.show_all()
    return d
