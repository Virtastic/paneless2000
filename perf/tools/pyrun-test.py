#!/usr/bin/python3
"""pyrun must behave like python3 for our programs: same output, exit status and signals. Run inside the harness."""
import os, signal, subprocess, sys, tempfile, time
PY, RUN = ['/usr/bin/python3'], ['/usr/lib/paneless/pyrun']
GI = "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk, Gio, GLib\n"
CASES = {
 'argv, file, name, doc': ("'''doc'''\nimport sys,os\nprint(sys.argv[1:], os.path.basename(__file__), __name__, __doc__, sys.path[0]==os.path.dirname(os.path.realpath(__file__)))", ['a b', '-x', '--', '-I'], None),
 'exit status': ("import sys\nsys.exit(7)", [], None),
 'exit text': ("raise SystemExit('bye')", [], None),
 'exception': ("def f(): 1/0\nf()", [], None),
 'sibling import': ("import helper_mod; print(helper_mod.X)", [], None),
 'future import': ("'''d'''\nfrom __future__ import annotations\nprint(1)", [], None),
 'pickle/dataclass of __main__': ("import pickle, dataclasses\n@dataclasses.dataclass\nclass A: x:int=1\nprint(pickle.loads(pickle.dumps(A(3))))", [], None),
 'multiprocessing': ("import multiprocessing as m\ndef f(x): return x*2\nif __name__=='__main__':\n p=m.get_context('fork').Pool(2); print(p.map(f,[1,2])); p.close()", [], None),
 'real asyncio after gi': (GI + "import asyncio\nasync def f():\n await asyncio.sleep(0.05); return 5\nprint(asyncio.run(f()), asyncio.Queue.__name__, issubclass(asyncio.CancelledError, BaseException))", [], None),
 'from asyncio import': (GI + "from asyncio import sleep, run\nasync def f(): await sleep(0.01); return 6\nprint(run(f()))", [], None),
 'Gtk.main': (GI + "GLib.timeout_add(100,Gtk.main_quit); Gtk.main(); print('left')", [], None),
 'nested Dialog.run': (GI + "d=Gtk.Dialog(); GLib.timeout_add(150, d.response, 42); print(d.run())\nGLib.timeout_add(50,Gtk.main_quit); Gtk.main(); print('ok')", [], None),
 'Application.run': (GI + "a=Gtk.Application(application_id='org.t.T%d')\na.connect('activate', lambda a:(a.hold(), GLib.timeout_add(100,a.quit)))\nprint(a.run([]))" .replace('%d', 'x'), [], None),
 'exception in callback': (GI + "GLib.timeout_add(50, lambda: 1/0); GLib.timeout_add(150,Gtk.main_quit); Gtk.main(); print('still here')", [], None),
 'Gio async callback': (GI + "l=GLib.MainLoop()\ndef cb(f,r): print(f.load_contents_finish(r)[0]); l.quit()\nGio.File.new_for_path('/etc/debian_version').load_contents_async(None,cb); l.run()", [], None),
 'threads + idle_add': (GI + "import threading\nthreading.Thread(target=lambda: GLib.idle_add(Gtk.main_quit)).start(); Gtk.main(); print('done')", [], None),
 'Ctrl+C in Gtk.main': (GI + "print('up',flush=True)\ntry: Gtk.main()\nexcept KeyboardInterrupt: print('KI')", [], signal.SIGINT),
 'Ctrl+C in MainLoop.run': (GI + "print('up',flush=True)\nGLib.MainLoop().run()", [], signal.SIGINT),
 'Ctrl+C in Application.run': (GI + "a=Gio.Application(application_id='org.t.Ty',flags=Gio.ApplicationFlags.FLAGS_NONE); a.connect('activate',lambda a:(a.hold(),print('up',flush=True))); print(a.run([]))", [], signal.SIGINT),
 'SIGTERM': (GI + "print('up',flush=True)\nGtk.main()", [], signal.SIGTERM),
}
import re
bad = 0
with tempfile.TemporaryDirectory() as t:
    open(t + '/helper_mod.py', 'w').write('X = 5\n')
    for name, (src, args, sig) in CASES.items():
        f = t + '/case'; open(f, 'w').write(src + '\n'); os.chmod(f, 0o755); r = []
        for flags in ([], ['-I']):
            if flags and 'sibling' in name: continue
            for pre in (PY, RUN):
                p = subprocess.Popen(pre + flags + [f] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                     preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
                if sig: p.stdout.readline(); time.sleep(0.25); p.send_signal(sig)
                try: o, e = p.communicate(timeout=10)
                except subprocess.TimeoutExpired: p.kill(); o, e = 'TIMEOUT', ''
                e = [l for l in e.splitlines() if l and not re.search(r'Locale|fallback|pyrun|^exec\(|\^\^|~~|WARNING|get_code', l)]
                r.append((p.returncode, o, e[-1] if e else ''))
        same = all(r[i] == r[i + 1] for i in range(0, len(r), 2)); bad += not same
        print('%-5s %-32s %s' % ('same' if same else 'DIFF', name, r[1] if same else r))
print('%d cases, %d different' % (len(CASES), bad))
