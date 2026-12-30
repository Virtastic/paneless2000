"""Right-click entries of installed Windows programs (7-Zip >, Edit with Notepad++): asks /usr/lib/paneless/wine/wine-shellmenu.py.
Costs nothing while no such program is installed: then there is no list."""
import os
import socket
import subprocess
import time

from gi.repository import Gio, GLib, Gtk

import sendto

LIST = os.path.join(GLib.get_user_data_dir(), 'paneless', 'shellmenu.list')
SOCK = os.path.join(GLib.get_user_runtime_dir(), 'paneless-shellmenu')
HOST = '/usr/lib/paneless/wine/wine-shellmenu.py'


def _ask(lines, wait):
    """the answer's lines; wait: seconds for a cold start of the Windows side"""
    end = time.monotonic() + wait
    started = False
    while True:
        s = socket.socket(socket.AF_UNIX)
        try:
            s.settimeout(max(0.1, end - time.monotonic()))
            s.connect(SOCK)
            s.sendall(('\n'.join(lines) + '\n\n').encode('utf-8', 'surrogateescape'))
            data = b''
            while not data.endswith(b'.\n') or data[-3:-2] not in (b'\n', b''):
                more = s.recv(65536)
                if not more:
                    return []
                data += more
            return data.decode('utf-8', 'replace').split('\n')[:-2]
        except (FileNotFoundError, ConnectionRefusedError):
            if not started:
                started = True
                try:
                    subprocess.Popen([HOST, 'serve'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     start_new_session=True)
                except OSError:
                    return []
            if time.monotonic() > end:
                return []
            time.sleep(0.03)
        except OSError:
            return []
        finally:
            s.close()


def warm():
    """a window was opened: be ready for the first menu"""
    if os.path.exists(LIST):
        GLib.Thread.new('winshell', lambda: _ask(['WARM'], 5))


def fill(menu, paths=(), folder=None, shift=False):
    """adds the entries for the selected PATHS, or for the background of FOLDER; True if there are any"""
    if not os.path.exists(LIST) or not (paths or folder):
        return False
    ask = ['MENU\t%d' % shift] + ['F\t' + p for p in paths] + (['B\t' + folder] if folder else [])
    if any('\n' in x for x in ask):
        return False
    where, some = [menu], False
    for line in _ask(ask, 6):
        f = line.split('\t', 5)
        if len(f) != 6 or int(f[0]) >= len(where):
            continue
        del where[int(f[0]) + 1:]
        if f[1] == 'S':
            where[-1].append(Gtk.SeparatorMenuItem())
            continue
        some = True
        text = f[5].replace('_', '__').replace('&&', '\0').replace('&', '_').replace('\0', '&')
        if 'c' in f[3]:
            mi = Gtk.CheckMenuItem.new_with_mnemonic(text)
            mi.set_active(True)
        elif f[4]:
            mi = sendto.with_icon(text, Gio.FileIcon.new(Gio.File.new_for_path(f[4])))
        else:
            mi = Gtk.MenuItem.new_with_mnemonic(text)
        if 'b' in f[3]:
            mi.get_child().set_markup_with_mnemonic('<b>%s</b>' % GLib.markup_escape_text(text))
        mi.set_sensitive('d' not in f[3])
        where[-1].append(mi)
        if f[1] == 'M':
            sub = Gtk.Menu()
            mi.set_submenu(sub)
            where.append(sub)
        else:
            mi.connect('activate', lambda _m, n=f[2]: GLib.Thread.new('winshell', lambda: _ask(['RUN\t' + n], 6)))
    return some
