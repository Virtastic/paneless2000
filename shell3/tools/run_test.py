#!/usr/bin/python3
"""Which program each Start > Run command starts (runs in the harness; nothing is launched)."""
import runpy, sys
sys.argv = ['x']
m = runpy.run_path(sys.argv[1] if len(sys.argv) > 1 else '/usr/local/bin/paneless-startmenu', run_name='runtest')
g = m['execute'].__globals__
got = []
g['spawn'] = lambda a, *x: got.append(a) or True
class AI:
    @staticmethod
    def create_from_commandline(cmd, *_):
        got.append(cmd); return type('L', (), {'launch': lambda *a: True})()
g['Gio'].AppInfo.create_from_commandline = AI.create_from_commandline
g['open_path'] = lambda p: got.append('OPEN ' + p) or True
for c in ('control', 'control desk.cpl', 'desk.cpl', 'main.cpl', 'control mouse', 'control printers', 'printers', 'timedate.cpl', 'access.cpl', 'powercfg.cpl', 'appwiz.cpl', 'intl.cpl',
          'sysdm.cpl', 'mmsys.cpl', 'ncpa.cpl', 'taskmgr', 'taskmgr.exe', 'utilman', 'control keyboard', 'control admintools', 'fonts', 'cmd', '%TEMP%', '%USERPROFILE%', 'nosuchthing'):
    got.clear(); r = m['execute'](c); print('%-20s -> %s %s' % (c, r, got))
