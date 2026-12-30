"""Windows Explorer Commands (.scf): a small text file that names a command of Explorer.  Only the fixed words below do something; a file can
never name a program."""
import configparser
import subprocess
import sys


def command(path):
    """('taskbar', 'toggledesktop') of the file, or None"""
    ini = configparser.RawConfigParser(strict=False, allow_no_value=True)
    try:
        with open(path, 'rb') as f:
            raw = f.read(65536)
        ini.read_string(raw.decode('utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'latin-1'))
        part = {'2': 'Taskbar', '1': 'Taskbar'}.get((ini.get('Shell', 'Command', fallback='') or '').strip())
        return part and (part.lower(), (ini.get(part, 'Command', fallback='') or '').strip().lower())
    except (OSError, ValueError, configparser.Error):
        return None


def main(path):
    what = command(path)
    if what == ('taskbar', 'toggledesktop'):
        import gi
        gi.require_version('Wnck', '3.0')
        gi.require_version('Gtk', '3.0')
        from gi.repository import Gtk, Gdk, Wnck
        Gtk.init_check([])
        screen = Wnck.Screen.get_default()
        screen.force_update()
        screen.toggle_showing_desktop(not screen.get_showing_desktop())
        Gdk.Display.get_default().sync()
    elif what == ('taskbar', 'explorer'):
        subprocess.Popen(['paneless-explorer', 'mycomputer'], start_new_session=True)


if __name__ == '__main__' and len(sys.argv) > 1:
    main(sys.argv[1])
