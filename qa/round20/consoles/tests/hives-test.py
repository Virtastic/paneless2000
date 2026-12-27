"""hives-test.py FOLDER-OF-HIVES.PY : what a registration file says comes back the same, in both formats"""
import sys, tempfile, os
os.environ['WINEPREFIX'] = tempfile.mkdtemp()
sys.path[:0] = sys.argv[1:]
import hives as H
v = [('', 'REG_SZ', 'a "b" \\ c'), ('n"\\x', 'REG_SZ', 'line\nend'), ('e', 'REG_EXPAND_SZ', '%TEMP%\\x'), ('d', 'REG_DWORD', 0xfffffffe), ('q', 'REG_QWORD', 2**63 + 5),
     ('m', 'REG_MULTI_SZ', ['one', 'two \u00e9']), ('m0', 'REG_MULTI_SZ', []), ('b', 'REG_BINARY', bytes(range(100))), ('b0', 'REG_BINARY', b''), ('x', 'REG_NONE', b'ab'), ('gone', None, None)]
ops = [('HKEY_CURRENT_USER\\Software\\T [1] ]x', True, v), ('HKEY_LOCAL_MACHINE\\Software\\Old', False, [])]
for narrow in (False, True):
    t = H.script(ops, narrow)
    raw = t.encode('cp1252') if narrow else b'\xff\xfe' + t.encode('utf-16-le')
    got = H.parse(raw)
    assert got == ops, [(a, b) for a, b in zip(got[0][2], v) if a != b]
    assert max(map(len, t.split('\r\n'))) <= 80
for bad in (b'', b'REGEDIT5\r\n', b'hello'):
    try:
        H.parse(bad); raise SystemExit('taken: %r' % bad)
    except ValueError:
        pass
got = H.parse(b'REGEDIT4\n\n; "c"="d"\n[HKEY_CURRENT_USER\\A]\n"x"=dword:1\n "y" = "z"\n"h"=hex:01,\\\n  02,03\n')
assert got == [('HKEY_CURRENT_USER\\A', True, [('x', 'REG_DWORD', 1), ('y', 'REG_SZ', 'z'), ('h', 'REG_BINARY', b'\1\2\3')])], got
print('ok')
