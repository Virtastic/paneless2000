"""regedit-model.py : inside a machine, in the user's session. Writes in every place of the Registry Editor and asks the real store."""
import os, subprocess, sys
sys.path.insert(0, '/usr/local/lib/paneless/admintools')
import regedit as R, hives as H
root = R.build_root()
def key(path):
    k = root
    for p in path.split('\\'):
        k = next(s for s in k.subkeys() if s.name.lower() == p.lower())
    return k
def val(k, n): return next((v for v in k.values() if v.name == n), None)
def ask(*a):
    r = subprocess.run(['/usr/lib/paneless/wine/paneless-wine', 'run', 'reg', 'query', *a], capture_output=True, text=True)
    return '' if r.returncode else r.stdout
bad = []
def check(what, ok):
    print('pass' if ok else 'FAIL', what); bad.append(what) if not ok else None
def refused(what, f):
    try: f(); check(what + ' is refused', False)
    except Exception: check(what + ' is refused', True)
CU = 'HKEY_CURRENT_USER\\'
# environment
e = key(CU + 'Environment'); v = R.Value('New Value #1', 'REG_SZ', ''); e.add_value(v); e.rename_value(val(e, 'New Value #1'), 'R20VAR'); e.set_value(val(e, 'R20VAR'), 'some text')
check('new variable is in the Environment Variables window\'s file', 'R20VAR=some text\n' in open(e.own.FILE).read() and 'R20VAR' not in ask('HKCU\\Environment'))
e.rename_value(val(e, 'R20VAR'), 'R20B'); check('renamed', 'R20B=some text' in open(e.own.FILE).read()); refused('LD_PRELOAD as a rename', lambda: e.rename_value(val(e, 'R20B'), 'LD_PRELOAD'))
e.reset_value(val(e, 'R20B')); check('deleted', 'R20' not in open(e.own.FILE).read())
# settings
d = key(CU + 'Control Panel\\Desktop'); old = val(d, 'CursorBlinkRate').data; d.set_value(val(d, 'CursorBlinkRate'), '400')
q = lambda: subprocess.run(['xfconf-query', '-c', 'xsettings', '-p', '/Net/CursorBlinkTime'], capture_output=True, text=True).stdout.strip()
check('cursor rate in xfconf', q() == '800'); d.reset_value(val(d, 'CursorBlinkRate')); refused('letters as cursor rate', lambda: d.set_value(val(d, 'CursorBlinkRate'), 'abc'))
refused('deleting Control Panel', key(CU + 'Control Panel').remove); refused('renaming Software', lambda: key(CU + 'Software').rename('x'))
sv = key('HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Services'); refused('new key in Services', lambda: sv.add_key('x')); refused('changing a service', lambda: sv.subkeys()[0].set_value(sv.subkeys()[0].values()[0], 'x'))
# run
r = key(CU + 'Software\\Microsoft\\Windows\\CurrentVersion\\Run'); r.add_value(R.Value('R20', 'REG_SZ', '')); r.set_value(val(r, 'R20'), 'C:\\WINNT\\notepad.exe "a 100% $b.txt"')
f = r.own.file_of('R20'); check('Run: an entry of the session', bool(f) and val(r, 'R20').data == 'C:\\WINNT\\notepad.exe "a 100% $b.txt"' and 'R20' not in ask('HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run')); print(open(f).read())
r.rename_value(val(r, 'R20'), 'R20x'); check('Run: renamed', r.own.file_of('R20x') is not None); r.reset_value(val(r, 'R20x')); check('Run: deleted', not os.path.exists(f))
# machine and classes
m = key('HKEY_LOCAL_MACHINE\\SOFTWARE').add_key('R20 Co'); m.add_value(R.Value('m', 'REG_MULTI_SZ', ['a', 'b c'])); m.add_key('sub').add_value(R.Value('', 'REG_SZ', 'dflt')); m.rename('R20 Inc')
check('machine key with all below it renamed', 'dflt' in ask('HKLM\\Software\\R20 Inc\\sub') and 'a\\0b c' in ask('HKLM\\Software\\R20 Inc') and not ask('HKLM\\Software\\R20 Co'))
c = key('HKEY_CLASSES_ROOT').add_key('.r20'); c.set_value(R.Value('', 'REG_SZ', None), 'r20file'); check('class', 'r20file' in ask('HKCR\\.r20')); check('HKLM\\SOFTWARE\\Classes shows it too', key('HKEY_LOCAL_MACHINE\\SOFTWARE\\Classes\\.r20'.rsplit('\\', 1)[0]).own is not None and H.find('HKEY_LOCAL_MACHINE\\Software\\Classes\\.r20') is not None)
# files
ops = [('HKEY_CURRENT_USER\\Software\\R20', True, [('t', 'REG_SZ', 'x')]), ('HKEY_CLASSES_ROOT\\.r20', False, []), ('HKEY_CURRENT_USER\\Control Panel\\Mouse', True, [('DoubleClickSpeed', 'REG_SZ', '700')]), ('HKEY_LOCAL_MACHINE\\SOFTWARE\\R20 Inc', False, [])]
root = R.build_root(); check('file: nothing failed', R.enter(H.parse(H.script(ops).encode()), root) == 0)
check('file: all of it is there', 'x' in ask('HKCU\\Software\\R20') and not ask('HKCR\\.r20') and not ask('HKLM\\Software\\R20 Inc') and subprocess.run(['xfconf-query', '-c', 'xsettings', '-p', '/Net/DoubleClickTime'], capture_output=True, text=True).stdout.strip() == '700')
check('file: what belongs to the system is counted', R.enter([('HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Services', False, [])], R.build_root()) == 1)
root = R.build_root()
key('HKEY_CURRENT_USER\\Control Panel\\Mouse').reset_value(val(key('HKEY_CURRENT_USER\\Control Panel\\Mouse'), 'DoubleClickSpeed')); key(CU + 'Software\\R20').remove()
check('nothing left', 'R20' not in open(os.path.expanduser('~/.config/environment.d/50-paneless-user.conf')).read() and not ask('HKCU\\Software\\R20'))
import time
t = time.time(); x = R.export_text(root.subkeys()); print('whole registry: %d lines in %.1f s' % (x.count('\n'), time.time() - t)); check('parses again', len(H.parse(b'\xff\xfe' + x.encode('utf-16-le', 'surrogatepass'))) == x.count('\n['))
sys.exit(bool(bad))
