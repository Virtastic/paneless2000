#!/usr/bin/python3
"""Runs in the harness: presses the Calculator's buttons and compares with the answers of calc.exe (5.0, 32 digits)."""
import sys, time
sys.path.insert(0, '/usr/lib/paneless-accessories')
from w2k import calc
from w2k.common import Gtk
c = calc.Calculator(); ok = bad = 0
def spin(t=.05):
    e = time.time() + t
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.005)
def go(keys):
    for k in keys.split():
        if k == 'INV': c.cb_inv.set_active(True); spin(.01)
        elif k == 'HYP': c.cb_hyp.set_active(True); spin(.01)
        elif k in ('HEX', 'DEC', 'OCT', 'BIN'): c.radix[{'HEX': 16, 'DEC': 10, 'OCT': 8, 'BIN': 2}[k]].set_active(True); spin(.01)
        elif k.startswith('W'): c.word_btns[int(k[1:])].set_active(True); spin(.01)
        elif k.startswith('ANG'): c.angle_btns[int(k[3:])].set_active(True); spin(.01)
        elif len(k) > 1 and k != 'CE' and all(x in '0123456789.ABCDEF' for x in k): [c.press(x) for x in k]
        else: c.press(k)
def t(view, keys, want):
    global ok, bad
    c.set_view(view); c.press('Clear'); go(keys); got = c.eng.display().strip(); g = got.rstrip('.')
    good = g == want or got == want; ok += good; bad += not good
    print('PASS' if good else 'FAIL', 'Scientific' if view else 'Standard  ', keys, '->', got, '' if good else 'calc.exe: ' + want)
S, X = False, True
print('radix', list(c.radix) if hasattr(c, 'radix') else '')
for k, w in (('2 + 3 * 4 =', '20'), ('100 + 10 %', '10'), ('100 + 10 % =', '110'), ('50 * 25 %', '12.5'), ('1 / 3 * 3 =', '1'), ('5 + =', '10'), ('5 + = =', '15'), ('2 + 3 = =', '8'), ('10 - 4 = = =', '-2'),
             ('1 / 0 =', 'Cannot divide by zero.'), ('0 1/x', 'Cannot divide by zero.'), ('9 +/- sqrt', 'Invalid input for function.'), ('2 sqrt', '1.4142135623730950488016887242097'), ('4 1/x', '0.25'), ('1 / 3 =', '0.33333333333333333333333333333333'),
             ('0.1 + 0.2 - 0.3 =', '0'), ('123 Backspace', '12'), ('5 MS Clear 3 M+ MR', '8'), ('5 + 3 CE 4 =', '9'), ('2 + * 3 =', '6'), ('9999999999999999 * 9999999999999999 =', '99999999999999980000000000000001'), ('2 +/- + 5 =', '3'), ('MC MR', '0')): t(S, k, w)
for k, w in (('2 + 3 * 4 =', '14'), ('2 x^y 3 x^y 2 =', '64'), ('( 2 + 3 ) * 4 =', '20'), ('5 n!', '120'), ('0.5 n!', '0.88622692545275801364908374167057'), ('30 sin', '0.5'), ('1 INV sin', '90'), ('60 cos', '0.5'), ('45 tan', '1'), ('90 tan', 'Invalid input for function.'), ('1 HYP sin', '1.1752011936438014568823818505956'),
             ('ANG1 pi / 6 = sin', '0.5'), ('ANG2 100 sin', '1'), ('ANG0 0 ln', 'Invalid input for function.'), ('1 INV ln', '2.7182818284590452353602874713527'), ('1000 log', '3'), ('2 INV log', '100'), ('27 INV x^y 3 =', '3'), ('2 x^y 10 =', '1024'), ('3 x^3', '27'), ('27 INV x^3', '3'), ('16 INV x^2', '4'), ('INV pi', '6.283185307179586476925286766559'),
             ('3.7 Int', '3'), ('3.7 INV Int', '0.7'), ('1.5 dms', '1.3'), ('1.3 INV dms', '1.5'), ('7 +/- Mod 3 =', '-1'), ('12 And 10 =', '8'), ('12 Or 3 =', '15'), ('12 Xor 10 =', '6'), ('1 Lsh 4 =', '16'), ('16 INV Lsh 2 =', '4'), ('255 HEX', 'FF'), ('DEC 255 BIN', '11111111'), ('HEX W0 FF + 1 =', '100'), ('HEX W0 0 Not', 'FFFFFFFFFFFFFFFF'), ('HEX W3 FF + 1 =', '0'), ('HEX W1 0 Not', 'FFFFFFFF'),
             ('HEX W0 1 +/-', 'FFFFFFFFFFFFFFFF'), ('HEX W2 FFFF DEC', '-1'), ('W0 OCT 17 DEC', '15'), ('DEC 1.5 Exp 3 =', '1500'), ('12345 F-E', '1.2345e+4'), ('200 n!', '7.8865786736479050355236321393219e+374'), ('F-E 2 * ( 3 + 4 =', '14'), ('10 / 4 =', '2.5')): t(X, k, w)
c.set_view(True); c.press('Clear'); c.press('Sta'); spin(.3)
for n in '1234': c.press(n); c.press('Dat')
for k, w in (('Ave', '2.5'), ('Sum', '10'), ('s', '1.2909944487358056283930884665941'), ('INV s', '1.1180339887498948482045868343656'), ('INV Sum', '30'), ('INV Ave', '7.5')):
    go(k); g = c.eng.display().strip().rstrip('.'); good = g == w; ok += good; bad += not good; print('PASS' if good else 'FAIL', 'Statistics', k, g, '' if good else w)
print(ok, 'passed', bad, 'failed')
