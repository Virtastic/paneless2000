#!/usr/bin/python3
"""dialling rules: what is dialled and shown.  PANELESS_CPL2_SHARE and PYTHONPATH point into the folder; needs no modem"""
import os, tempfile
os.environ['XDG_CONFIG_HOME'] = tempfile.mkdtemp()
import tapi as t
C = t.load()['cards']
def loc(**k): return t.new_location(id=1, name='x', **k)
def ck(got, want):
    print('ok  ' if tuple(got) == tuple(want) else 'BAD ', tuple(got), '' if tuple(got) == tuple(want) else 'wanted %r' % (want,)); bad.append(tuple(got) != tuple(want))
bad = []
us = loc(country=1, area='425')
ck(t.translate('+1 (425) 555-1212', us, C), ('T5551212', '555-1212'))
ck(t.translate('+1 (206) 555-1212', us, C), ('T12065551212', '1 206 555-1212'))
ck(t.translate('+44 (20) 7946 0000', us, C), ('T011442079460000', '011 44 20 7946 0000'))
us2 = loc(country=1, area='425', local='9,', far='8', wait_on=True, wait='*70,', tone=False)
ck(t.translate('+1 (425) 555-1212', us2, C), ('P*70,9,5551212', '*70 9, 555-1212'))
ck(t.translate('+1 (206) 555-1212', us2, C), ('P*70,812065551212', '*70 8 1 206 555-1212'))
r = loc(country=1, area='425', local='9', far='8', rules=[{'area': '206', 'all': False, 'prefixes': ['555'], 'dial_on': False, 'dial': '', 'with_area': True},
                                       {'area': '425', 'all': True, 'prefixes': [], 'dial_on': True, 'dial': '1', 'with_area': True}])
ck(t.translate('+1 (206) 555-1212', r, C), ('T92065551212', '9 206 555-1212'))
ck(t.translate('+1 (206) 666-1212', r, C), ('T812066661212', '8 1 206 666-1212'))
ck(t.translate('+1 (425) 666-1212', r, C), ('T914256661212', '9 1 425 666-1212'))
C[3].update(pin='4321'); card = loc(country=1, area='425', card=3)
ck(t.translate('+1 (206) 555-1212', card, C), ('T18003210288$T2065551212$T4321', '18003210288 $T 206 555-1212 $T [PIN]'))
ck(t.translate('+1 (425) 555-1212', card, C), ('T5551212', '555-1212'))
cy = loc(country=357, area='22')
ck(t.translate('+357 (22) 123456', cy, C), ('T123456', '123456'))
ck(t.translate("555'; reboot;\r\nATD999", us, C), ("T555BTATD999", "555'; reboot;\r\nATD999"))
print(t.parse('+442079460000'), t.parse('+1 (425) 555-1212'), t.parse('555-1212'), t.parse('+357 99123456'))
print([t.steps(c['far']) for c in C[:4]], [t.clean_init(x) for x in ('AT&D2S7=60', 'D911', 'S0=1D911', '+MS=V34', 'A', 'X4&K3', 'L0M1;D123')])
raise SystemExit(any(bad))
