"""Dr. Watson's "Program Error" box (drwtsn32, Windows 2000) for a program of this desktop that crashed. Hosted in paneless-tray.

The kernel starts popups/crash-note, which leaves /run/paneless-crash/<uid>.<pid>; one inotify watch waits for it, nothing else runs.
Only programs a person can start get the box: helpers and services that come back by themselves stay silent, as they have no window.
"""
import os
import time

from gi.repository import Gio, GLib

import crashlog

DIR = '/run/paneless-crash'
TEXT = '%s has generated errors and will be closed by Windows.  You will need to restart the program.'
NAMES = {'firefox': 'iexplore.exe', 'firefox-bin': 'iexplore.exe', 'thunderbird': 'msimn.exe', 'thunderbird-bin': 'msimn.exe',
         'thunar': 'explorer.exe', 'explorer': 'explorer.exe', 'soffice.bin': 'soffice.exe', 'oosplash': 'soffice.exe', 'console': 'cmd.exe',
         'xfce4-terminal': 'cmd.exe', 'outlook-express': 'msimn.exe', 'control-panel': 'control.exe', 'cpl': 'control.exe',
         'ristretto': 'kodakimg.exe', 'parole': 'mplayer2.exe', 'cdplayer': 'cdplayer.exe', 'pinball': 'pinball.exe'}
OFFICE = {'--writer': 'winword.exe', '--calc': 'excel.exe', '--impress': 'powerpnt.exe'}
SILENT = {'xfdesktop', 'xfce4-panel', 'xfsettingsd', 'xfce4-session', 'marco', 'xfwm4', 'tray'}      # the shell itself: restarted at once
HOSTS = {'python3', 'bash', 'sh', 'dash', 'perl', 'env', 'gjs-console', 'node'}


def programs():
    """Every program that has a menu entry, shown or not."""
    out = set()
    for a in Gio.AppInfo.get_all():
        for w in (a.get_commandline() or a.get_executable() or '').split()[:4]:
            if not w.startswith(('-', '%')) and '=' not in w:
                out.add(os.path.basename(w.strip('"\'')))
    return out


def name(exe, args):
    """(program, Windows name), or None for one that gets no box."""
    prog = os.path.basename(exe)
    if any(a in ('-contentproc', '-parentBuildID') or a.startswith('--type_') or a.startswith('--type=') for a in ' '.join(args).split()[1:]):    # these processes keep their whole command line in one string
        return None                                       # a web page's process: the browser shows its own page for that
    if prog.split('.')[0].rstrip('0123456789') in ('python', 'perl') or prog in HOSTS:
        script = next((a for a in args[1:] if a and not a.startswith('-') and not a.endswith('/pyrun')), '')      # pyrun starts all our Python programs
        prog = os.path.basename(script)
    if not prog:
        return None
    short = prog[7:] if prog.startswith('paneless-') else prog
    short = short[:-3] if short.endswith('.py') else short
    if short in SILENT:
        return None
    known = short in NAMES or exe.startswith(('/snap/', '/app/', '/opt/', '/home/')) or prog in programs()
    if not known:
        return None
    win = NAMES.get(short)
    if short == 'soffice.bin':
        win = next((OFFICE[a] for a in args if a in OFFICE), win)
    return prog, win or (short if short.lower().endswith('.exe') else short + '.exe')


class Crashes:
    def __init__(self):
        self.last, self.open = {}, set()
        self.uid = '%d.' % os.getuid()
        self.mon = Gio.File.new_for_path(DIR).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.mon.connect('changed', self.changed)

    def changed(self, _m, f, other, ev):
        if ev == Gio.FileMonitorEvent.RENAMED:
            f = other
        elif ev not in (Gio.FileMonitorEvent.MOVED_IN, Gio.FileMonitorEvent.CREATED):
            return
        base = f.get_basename() if f else ''
        if not base.startswith(self.uid):
            return
        try:
            if os.stat(f.get_path()).st_uid != os.getuid():
                return
            with open(f.get_path(), encoding='ascii', errors='replace') as h:
                exe, args, sig = (h.read(4000).split('\n') + ['', '', ''])[:3]
        except OSError:
            return
        GLib.timeout_add(150, self.show, exe, [a for a in args.split('\t') if a], base.split('.')[-1], int(sig) if sig.isdigit() else 0)     # its window has gone by then

    def show(self, exe, args, pid='', sig=0):
        got = name(exe, args)
        if got and time.monotonic() - self.last.get(got[1], -99) > 5:
            self.last[got[1]] = time.monotonic()
            try:
                # the box comes at once and says that the log is being created; reading the dump takes some seconds
                GLib.spawn_async(['/usr/bin/python3', '-I', crashlog.__file__, 'collect', got[1], pid, str(sig)])
                visual = crashlog.options()['visual']
            except (OSError, ValueError, KeyError):         # a full disk must not hide the box
                visual = True
            if not visual or got[1] in self.open:           # drwtsn32: Visual Notification; one box for a program at a time
                return False
            self.open.add(got[1])
            box(got[1], lambda _w, n=got[1]: self.open.discard(n))
        return False


def box(prog, done=None):
    """drwtsn32.exe's NotifyDialog: its layout, texts and icon; WS_CAPTION without WS_SYSMENU, so no close button."""
    import popdlg
    from gi.repository import Gdk, GdkPixbuf
    d = popdlg.Dialog('Program Error', 252, 71, done, above=True)
    d.connect('realize', lambda w: (w.get_window().set_decorations(Gdk.WMDecoration.BORDER | Gdk.WMDecoration.TITLE),
                                    w.get_window().set_functions(Gdk.WMFunction.MOVE)))
    d.icon(GdkPixbuf.Pixbuf.new_from_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'drwatson.png')))
    d.text(35, 7, 210, 26, TEXT % prog)
    d.text(35, 33, 210, 13, 'An error log is being created.')
    d.button(101, 50, 50, 14, 'OK', 'ok', default=True)
    return d.popup()
