"""Runs in the test machine: every program shortcut (.desktop) through Properties > Shortcut's translation, without a window.
Prints the ones that would show the old name, and the ones whose command does not come back the same."""
import glob, shlex, sys, types
sys.path.insert(0, '/usr/lib/paneless-explorer')
import props
from gi.repository import GLib
n = bad = fixed = 0
for f in sorted(glob.glob('/usr/share/applications/*.desktop') + glob.glob('/usr/local/share/applications/*.desktop') +
                glob.glob('/usr/share/paneless/*/*.desktop') + glob.glob('/home/*/Desktop/*.desktop')):
    kf = GLib.KeyFile()
    try:
        kf.load_from_file(f, 0)
        ex = kf.get_string('Desktop Entry', 'Exec')
    except GLib.Error:
        continue
    o = types.SimpleNamespace(place=None)
    shown = props.Shortcut._command(o, ex)
    n += 1
    if 'paneless' in shown.lower():
        fixed += 1
        print('read-only name:', f.rsplit('/', 1)[1], '|', ex[:90])
        continue
    if 'paneless' in ex:
        print('   ', shown, '|', o.place)
    want = [w for w in shlex.split(ex) if not (len(w) == 2 and w[0] == '%' and w[1] != '%')]
    if props.Shortcut._real_command(o, shown) != want:
        bad += 1
        print('NOT THE SAME', f, want, props.Shortcut._real_command(o, shown))
print(n, 'shortcuts,', bad, 'wrong,', fixed, 'with the shortcut\'s own name')
o = types.SimpleNamespace(place=None)
props.Shortcut._command(o, 'paneless-calc')
for t in ('notepad C:\\x.txt', '%SystemRoot%\\system32\\MSPAINT.EXE', 'control mouse', 'nosuch.exe', '"C:\\Program Files\\Internet Explorer\\IEXPLORE.EXE" http://a.b/', '%SystemRoot%\\system32\\calc.exe /x'):
    print(t, '->', props.Shortcut._real_command(o, t))
