#!/usr/bin/python3
# Round-trip test of explorer's shellns path mapping (real path -> Win2K text -> real path).
# usage: PANELESS_DRIVE_C=<branding drive-c> python3 test_shellns.py <dir containing shellns.py>
import os, sys
sys.path.insert(0, sys.argv[1])
import shellns as ns
from gi.repository import Gio

H = ns.HOME
fails = 0


def chk(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print('%-4s %-44s %r%s' % ('ok' if ok else 'FAIL', label, got, '' if ok else '   (want %r)' % want))


def show(p):
    return ns.to_win(p)


PF = os.path.join(H, '.wine/drive_c/Program Files')      # once Wine has its folder, C:\Program Files is that one
PF = PF if os.path.isdir(PF) else '/opt'
print('aliases:', [(r, w) for r, w in ns.ALIASES])
for p in [H, ns.DOCS, os.path.join(ns.DOCS, 'Projects'), '/usr/bin', '/usr/share/fonts', PF, '/var/tmp',
          '/usr/share/paneless', '/etc/fstab', '/home', os.path.join(H, '.config'), '/']:
    if not os.path.exists(p):
        continue
    w = show(p)
    back = ns.from_win(w)
    chk('%s -> %s' % (p, w), os.path.realpath(back or ''), os.path.realpath(p))
U = ns.USER
PROJECTS = os.path.join(ns.DOCS, 'Projects')
chk('home folder shows C:\\home', show(H), 'C:\\home\\' + U)
for typed, want in [('%USERPROFILE%', H), ('%userprofile%\\My Documents', ns.DOCS), ('%SystemRoot%\\system32', '/usr/bin'),
                    ('c:\\winnt\\SYSTEM32', '/usr/bin'), ('C:\\Program Files', PF), ('My Documents', ns.DOCS),
                    ('my documents\\projects', PROJECTS if os.path.isdir(PROJECTS) else os.path.join(ns.DOCS, 'projects')), ('/usr/share', '/usr/share'),
                    ('~', H), ('C:\\', '/'), ('C:\\home\\%s\\Desktop' % U, ns.DESKDIR),
                    ('C:\\Documents and Settings\\%s\\Desktop' % U, ns.DESKDIR),       # the real Windows name still works when typed
                    ('"C:\\usr\\share"', '/usr/share'), ('%WINDIR%', None), ('%APPDATA%', os.path.join(H, '.config'))]:
    got = ns.from_win(typed)
    if want is None:
        print('info %-44s %r' % (typed, got))
        continue
    chk('typed %s' % typed, os.path.realpath(got or '-'), os.path.realpath(want))
print('display_name(/usr/bin) =', ns.display_name(Gio.File.new_for_path('/usr/bin').get_uri()))
print('parent_of(/usr/bin)    =', ns.parent_of(Gio.File.new_for_path('/usr/bin').get_uri()))
print('parent_of(/opt)        =', ns.parent_of(Gio.File.new_for_path('/opt').get_uri()))
print('FAILURES:', fails)
sys.exit(1 if fails else 0)
