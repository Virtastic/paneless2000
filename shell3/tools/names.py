#!/usr/bin/python3
"""[MODE=cmd] names.py OUT [NAME...]: in the harness, starts each Windows program name through the real execute() of Start > Run
(MODE=cmd: through  cmd /c NAME  in a terminal) and writes which program came up: command line of the window's process, window class, title.  Then closes it."""
import importlib.machinery, importlib.util, json, os, re, signal, subprocess, sys, time
sys.argv, args = [sys.argv[0]], sys.argv[1:]
l = importlib.machinery.SourceFileLoader('sm', '/usr/local/bin/paneless-startmenu')
m = importlib.util.module_from_spec(importlib.util.spec_from_loader('sm', l)); l.exec_module(m)
from gi.repository import GLib, Gtk
Gtk.init([])
NAMES = args[1:] or [n for n in m.programs()]
EXTRA = ['CALC.EXE', 'NotePad.exe C:\\WINNT\\win.ini', r'mspaint "%USERPROFILE%\My Documents\a b.bmp"', r'C:\WINNT\system32\calc.exe',
         r'%SystemRoot%\regedit.exe', r'notepad "%USERPROFILE%\My Documents\100% new.txt"', r'explorer C:\WINNT', 'control main.cpl,1', 'control.exe desk.cpl',
         'dialer', 'mobsync', 'cdplayer', 'secpol.msc', 'nosuchthing', 'mmc'] if len(args) < 2 else []
def sh(*c):
    return subprocess.run(c, capture_output=True, text=True).stdout
def wins():
    t = sh('xprop', '-root', '_NET_CLIENT_LIST'); return re.findall(r'0x[0-9a-f]+', t)
def pids():
    out = {}
    for p in os.listdir('/proc'):
        if p.isdigit():
            try: out[int(p)] = open('/proc/%s/cmdline' % p, 'rb').read().replace(b'\0', b' ').decode(errors='replace').strip()
            except OSError: pass
    return out
def info(w):
    t = sh('xprop', '-id', w, 'WM_CLASS', '_NET_WM_NAME', '_NET_WM_PID')
    g = lambda k: (re.search(k + r'.*? = (.*)', t) or [0, ''])[1]
    pid = g('_NET_WM_PID'); cmd = pids().get(int(pid), '?') if pid.isdigit() else '?'
    return dict(cls=g('WM_CLASS').replace('"', ''), title=g('_NET_WM_NAME').strip('"'), cmd=cmd, pid=int(pid) if pid.isdigit() else 0)
def pump(sec):
    e = time.time() + sec
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.05)
def cmd_run(n):
    import pty, select
    pid, fd = pty.fork()
    if pid == 0:
        os.execv('/usr/local/bin/cmd', ['cmd', '/c', n])
    buf, t = b'', time.time()
    while time.time() - t < 3:
        if select.select([fd], [], [], .3)[0]:
            try: d = os.read(fd, 4096)
            except OSError: break
            if not d: break
            buf += d
    os.waitpid(pid, os.WNOHANG)
    return b'not recognized' not in buf and b'cannot find' not in buf
start = cmd_run if os.environ.get('MODE') == 'cmd' else m.execute
out = open(args[0], 'w')
for n in NAMES + EXTRA:
    b, p0 = set(wins()), set(pids())
    ok = start(n)
    new, t = [], time.time()
    while ok and time.time() - t < 9:
        pump(.3); new = [w for w in wins() if w not in b]
        if new: pump(1.0); new = [w for w in wins() if w not in b]; break
    r = info(new[-1]) if new else {}
    procs = [c for p, c in pids().items() if p not in p0 and c and 'xprop' not in c]
    out.write('%s\t%s\t%s\t%s\t%s\n' % (n, 'started' if ok else 'NOT FOUND', r.get('cls', '-'), r.get('title', '-'), r.get('cmd') or ' | '.join(procs)[:300] or '-')); out.flush()
    for p in pids():
        if p not in p0 and p > os.getpid():      # only what this test started
            try: os.kill(p, signal.SIGTERM)
            except OSError: pass
    pump(.5)
    for p in pids():
        if p not in p0 and p > os.getpid():      # only what this test started
            try: os.kill(p, signal.SIGKILL)
            except OSError: pass
out.write('END\n')
