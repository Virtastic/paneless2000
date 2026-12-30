"""Presses the input-method menu's On-Screen Keyboard switch twice (tray/ime.py's own function) and says whether the program ends and starts."""
import ast, os, signal, subprocess, sys, time
import gi
from gi.repository import Gio, GLib
F = '/usr/local/lib/paneless/tray/ime.py'
t = ast.parse(open(F).read())
body = next(n for n in ast.walk(t) if isinstance(n, ast.Try) and 'org.paneless.OnScreenKeyboard' in ast.dump(n))
code = compile(ast.Module([body], []), F, 'exec')
on = lambda: subprocess.run(['pgrep', '-f', 'bin/[o]sk'], stdout=subprocess.DEVNULL).returncode == 0
for i in range(2):
    a = on(); exec(code); time.sleep(5); b = on()
    print('PASS' if a != b else 'FAIL', 'before', a, 'after', b)
