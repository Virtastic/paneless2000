#!/usr/bin/env python3
"""Onboard theme, colours and layout after the Windows 2000 On-Screen Keyboard, measured on a real screen
(refs/osk-real.png, guidebookgallery.org): flat keys of 24x21 pixels, 3 apart, on dark blue; black bold letters on light keys;
Shift, Ctrl, Alt, Lock, the Windows keys and the arrows grey; osk.exe's short names (esc, bksp, shft, lock, psc, ...).
A pressed key turns black. Writes rootfs/usr/share/onboard/."""
import os
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, 'rootfs/usr/share/onboard')
LIGHT, GREY = [], []
rects, keys = [], []
Y = [0, 29, 53, 77, 101, 125]           # tops of the six rows, pixels of the real window
P, W1, H1 = 27, 24, 21                  # pitch, key width, key height


def key(kid, x, row, w=W1, label=None, grey=False, h=H1, pic=None):
    rects.append('<rect id="%s" x="%g" y="%g" width="%g" height="%g"/>' % (kid, x + 3, Y[row] + 3, w, h))
    extra = " label='' image='%s'" % pic if pic else " label='%s' image=''" % label if label is not None else ''
    keys.append("        <key id='%s' group='keys'%s label_x_align='0.5'/>" % (kid, extra))
    (GREY if grey else LIGHT).append(kid)


def row(r, x, ids):
    for i in ids:
        key(i, x, r)
        x += P


key('ESC', 0, 0, label='esc')
for i in range(12):
    key('F%d' % (i + 1), (2 + i + (i // 4) * 0.5) * P, 0, label='F%d' % (i + 1))
row(1, 0, ['TLDE'] + ['AE%02d' % i for i in range(1, 13)]); key('BKSP', 351, 1, 54, 'bksp')
key('TAB', 0, 2, 39, 'tab'); row(2, 42, ['AD%02d' % i for i in range(1, 13)]); key('BKSL', 366, 2, 39)
key('CAPS', 0, 3, 51, 'lock', True); row(3, 54, ['AC%02d' % i for i in range(1, 12)]); key('RTRN', 351, 3, 54, 'ent')
key('LFSH', 0, 4, 63, 'shft', True); row(4, 66, ['AB%02d' % i for i in range(1, 11)]); key('RTSH', 336, 4, 69, 'shft', True)
key('LCTL', 0, 5, 39, 'ctrl', True); key('LWIN', 42, 5, pic='w2k-flag.svg', grey=True); key('LALT', 69, 5, 39, 'alt', True)
key('SPCE', 111, 5, 156, '')
key('RALT', 270, 5, 39, 'alt', True); key('RWIN', 312, 5, pic='w2k-flag.svg', grey=True); key('MENU', 339, 5, pic='w2k-menu.svg', grey=True)
key('RCTL', 366, 5, 39, 'ctrl', True)
N = 411
for r, ks in ((0, (('Prnt', 'psc'), ('Scroll', 'slk'), ('Pause', 'brk'))), (1, (('INS', 'ins'), ('HOME', 'hm'), ('PGUP', 'pup'))),
              (2, (('DELE', 'del'), ('END', 'end'), ('PGDN', 'pdn')))):
    for i, (k, l) in enumerate(ks):
        key(k, N + i * P, r, label=l)
key('hide', N + 2 * P, 3, grey=True)      # osk.exe has nothing here; docked to the edge in tablet mode there is no title bar to close it by
key('UP', N + P, 4, grey=True); key('LEFT', N, 5, grey=True); key('DOWN', N + P, 5, grey=True); key('RGHT', N + 2 * P, 5, grey=True)
K = 495                                   # number pad: the digits' names come from the keyboard map, so they are right with Num Lock off too
key('NMLK', K, 1, label='nlk'); key('KPDV', K + P, 1, label='/'); key('KPMU', K + 2 * P, 1, label='*'); key('KPSU', K + 3 * P, 1, label='-')
row(2, K, ['KP7', 'KP8', 'KP9']); row(3, K, ['KP4', 'KP5', 'KP6']); row(4, K, ['KP1', 'KP2', 'KP3'])
key('KPAD', K + 3 * P, 2, h=45, label='+'); key('KPEN', K + 3 * P, 4, h=45, label='ent'); key('KP0', K, 5, 51); key('KPDL', K + 2 * P, 5)

for d in ('themes', 'layouts/images'):
    os.makedirs(os.path.join(OUT, d), exist_ok=True)
W, H = K + 3 * P + W1 + 6, Y[5] + H1 + 6
open(OUT + '/layouts/Windows 2000-Alpha.svg', 'w').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="%g" height="%g" version="1.0">\n%s\n</svg>\n' % (W, H, '\n'.join(rects)))
open(OUT + '/layouts/Windows 2000.onboard', 'w').write("""<?xml version='1.0' encoding='UTF-8'?>
<!-- PANELESS: osk.exe "Standard Keyboard", written by popups/tools/build_osk.py -->
<keyboard id="Windows 2000" format="3.2" section="system" summary="Windows 2000 On-Screen Keyboard">
    <include file='key_defs.xml'/>
    <keysym_rule keysym='0xffaf' label='/'/>
    <keysym_rule keysym='0xffaa' label='*'/>
    <keysym_rule keysym='0xffad' label='-'/>
    <keysym_rule keysym='0xff95' label='hm'/>
    <keysym_rule keysym='0xff9c' label='end'/>
    <keysym_rule keysym='0xff9a' label='pup'/>
    <keysym_rule keysym='0xff9b' label='pdn'/>
    <keysym_rule keysym='0xff9e' label='ins'/>
    <keysym_rule keysym='0xff9f' label='del'/>
    <box border='0' spacing='0' orientation="vertical">
      <panel layer='alpha' filename='Windows 2000-Alpha.svg'>
%s
      </panel>
    </box>
</keyboard>
""" % '\n'.join(keys))


def pixels(rows, shades):
    """a small picture drawn as pixels, like the real one. Onboard paints pictures in the key's label colour and keeps only
    their transparency, so the flag's four colours can only be shades"""
    out = []
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c in shades:
                out.append('<path fill-opacity="%g" d="M%d %dh1v1h-1z"/>' % (shades[c], x, y))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" shape-rendering="crispEdges">%s</svg>\n'
            % (len(rows[0]), len(rows), len(rows[0]), len(rows), ''.join(out)))


FLAG = ['.........kkkkk...', '........krrkggkkk', 'k....kkkrrrkggggk', '..kk....rrrkggggk', 'r..rr.kkrrrkggggk', '..rr....rrrkggggk', 'r.kk..kkkkkkkkkkk',
        'k..kk...bbbkyyyyk', '..bb..kkbbbkyyyyk', 'b..bb...bbbkyyyyk', '..bb..kkbbbkyyyyk', 'b.kk....kkkkkyyyk', 'k..kk.kkk...kkkkk']
MENU = ['kkkkkkkkkkkkkk', '..............', 'kkkkkkkkkkkkkk', 'kkkkkkkkkkkkkk', 'kk..........kk', 'kk..........kk', 'kkkkkkkkkkkkkk', 'kkkkkkkkkkkkkk',
        'k............k', 'k............k', 'k.kkkkkkkkkk.k', 'k............k', 'k............k', 'k.kkkkkkkkkk.k', 'k............k', 'k............k', 'kkkkkkkkkkkkkk']
open(OUT + '/layouts/images/w2k-flag.svg', 'w').write(pixels(FLAG, dict(k=1, r=.55, g=.2, b=.75, y=.05)))
open(OUT + '/layouts/images/w2k-menu.svg', 'w').write(pixels(MENU, dict(k=1)))
open(OUT + '/themes/Windows 2000.theme', 'w').write("""<?xml version="1.0"?>
<!-- PANELESS: Windows 2000 On-Screen Keyboard, written by popups/tools/build_osk.py -->
<theme name="Windows 2000" format="1.3">
    <color_scheme>Windows 2000</color_scheme>
    <background_gradient>0</background_gradient>
    <key_style>flat</key_style>
    <roundrect_radius>8</roundrect_radius>
    <key_size>100</key_size>
    <key_stroke_width>0</key_stroke_width>
    <key_fill_gradient>0</key_fill_gradient>
    <key_stroke_gradient>0</key_stroke_gradient>
    <key_gradient_direction>0</key_gradient_direction>
    <key_label_font></key_label_font>
    <key_label_overrides></key_label_overrides>
    <key_shadow_strength>0</key_shadow_strength>
    <key_shadow_size>0</key_shadow_size>
</theme>
""")


def group(fill, label, ids=''):
    states = ''.join('        <color element="fill" rgb="#000000" opacity="1.0" %s="true"/>\n        <color element="label" rgb="#ffffff" opacity="1.0" %s="true"/>\n' % (s, s)
                     for s in ('pressed', 'active', 'locked', 'scanned'))
    return (states +                              # first match wins, so the special states come before the plain colours
            '        <color element="fill" rgb="%s" opacity="1.0"/>\n        <color element="fill" rgb="%s" opacity="1.0" prelight="true"/>\n'
            '        <color element="label" rgb="%s" opacity="1.0"/>\n        <color element="label" rgb="%s" opacity="1.0" prelight="true"/>\n        %s\n'
            % (fill, fill, label, label, ids))


PICS = ['LWIN', 'RWIN', 'MENU']
BACK = '    <layer><color element="background" rgb="#0a246a" opacity="1.0"/></layer>\n' * 3
open(OUT + '/themes/Windows 2000.colors', 'w').write("""<?xml version="1.0"?>
<!-- PANELESS: osk.exe key colours, written by popups/tools/build_osk.py -->
<color_scheme name="Windows 2000" format="2.1">
    <window type="key-popup"><color element="border" rgb="#000000" opacity="1.0"/></window>
%s    <key_group>
%s        <color element="stroke" rgb="#0a246a" opacity="1.0"/>
        <key_group>
%s        </key_group>
        <key_group>
%s        </key_group>
    </key_group>
</color_scheme>
""" % (BACK, group('#d4d0c8', '#000000'), group('#808080', '#d4d0c8', ', '.join(k for k in GREY if k not in PICS)),
       group('#808080', '#000000', ', '.join(PICS))))
print(len(LIGHT), 'light keys,', len(GREY), 'grey keys; %g x %g' % (W, H))
