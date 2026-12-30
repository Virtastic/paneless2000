#!/usr/bin/python3
"""Every live control of Tools > Options changes Office: writes another value for each setting, asks Office for it, puts the old one back.
In a throw-away machine, as the user, with an Office program started like this (one document open):
  paneless-office word FILE --accept='pipe,name=probe;urp'
  options.py word|excel|powerpoint
"""
import sys
import time

sys.path[:0] = ['/usr/lib/libreoffice/share/extensions/paneless-office/pythonpath', '/usr/lib/paneless/office-options']
import uno
import paneless_options as mo
import pages

app = sys.argv[1]
local = uno.getComponentContext()
r = local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', local)
for _ in range(60):
    try:
        ctx = r.resolve('uno:pipe,name=probe;urp;StarOffice.ComponentContext')
        break
    except Exception:
        time.sleep(1)
desk = ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', ctx)
frames = desk.Frames
frame = next(f for f in (frames.getByIndex(i) for i in range(frames.Count)) if f.getController() and f.getController().getModel())


def now():
    return mo.Settings(ctx, frame, app).read()['values']


def write(**kw):
    mo.Settings(ctx, frame, app).write(kw)
    time.sleep(0.3)


# the values the window offers for each setting
offer = {}
for content in pages.APPS[app][3].values():
    for kind, key, _x, _y, _w, _h, _t, o in content:
        if kind == pages.COMBO and key and o['items'] != 'formats':
            offer[key] = [v for v, _ in o['items']]
        elif kind == pages.RADIO and key and '.' not in key:
            offer.setdefault(key, []).append(o['val'])
offer['format'] = list(mo.FILTERS[app])
offer['quality'] = [0, 1, 2]
home = 'file://' + __import__('os').path.expanduser('~')
special = {'user': ['Anna Maria Berg', 'Cher'], 'initials': ['AMB'], 'address': ['1 Main Street\nFloor 2\nSpringfield, IL 62701', 'Hauptstrasse 5\n10115 Berlin'],
           'work': [home + '/od'], 'recent': [7, 0], 'autorec_min': [5], 'iter_max': [50], 'iter_change': [0.01], 'sheets': [5], 'undo': [42],
           'marks': [dict(tabs=True, spaces=False, paras=True, hidden=False, hyphens=False, all=False), dict(tabs=False, spaces=False, paras=False, hidden=False, hyphens=False, all=False)],
           }
bad = 0
if app == 'excel':                                              # "Comment & indicator" needs a comment
    sheet = frame.getController().getModel().Sheets.getByIndex(0)
    sheet.Annotations.insertNew(sheet.getCellByPosition(3, 3).CellAddress, 'a comment')
start = now()
for key, old in start.items():
    if key == 'places':
        tries = [[[n, p, home + '/od' if p in ('Work', 'Graphic', 'Template_user') else u] for n, p, u in old]]
    elif key == 'lists':
        tries = [old + ['One,Two,Three'], old]
    elif key in special:
        tries = special[key]
    elif key in offer:
        tries = [v for v in offer[key] if v != old]
    elif isinstance(old, bool):
        tries = [not old]
    else:
        tries = []
    said = []
    for v in tries:
        write(**{key: v})
        got = now().get(key)
        said.append(got == v)
        if got != v:
            print('  %s: wrote %r, Office says %r' % (key, v, got))
    write(**{key: old})
    back = now().get(key)
    if key == 'places':                                         # no folder at all cannot be written back
        back = [b if o[2] else o for b, o in zip(back, old)]
    ok = bool(said) and all(said) and back == old
    if back != old:
        print('  %s: not put back: %r, was %r' % (key, back, old))
    bad += not ok
    print('%-14s %s  (%d values)' % (key, 'ok' if ok else 'FAULT', len(tries)))
print('%s: %d settings, %d faults' % (app, len(start), bad))
