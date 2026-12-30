#!/usr/bin/env python3
"""screenshots/compare-*.png: ours (left) | real Windows 2000 (right), same 1:1 pixel scale.
usage: <venv>/bin/python -I tools/compare.py <network dir>"""
import os
import sys

from PIL import Image, ImageDraw

NET = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
S, R = os.path.join(NET, 'screenshots'), os.path.join(NET, 'refs')

PAIRS = [
    ('folder', 'ncpa-folder-mock-1x.png', 'ms-cc977296.prcg_02.gif', None),
    ('folder-context-menu', 'ncpa-context-mock-1x.png', 'ms-cc977313.prcg_13.gif', (0, 0, 520, 330)),
    ('folder-selected-details', 'ncpa-folder-selected-mock-1x.png', 'ms-cc977313.prcg_13.gif', (0, 0, 800, 330)),
    ('status-general', 'status-general-mock-1x.png', 'beatty-2000scr9-connection-props-general.gif', None),
    ('status-support', 'status-support-mock-1x.png', 'ms-cc977313.prcg_15.gif', None),
    ('wireless-chooser', 'wireless-chooser-key-mock-1x.png', 'ms-cc977313.prcg_14.gif', None),
    ('bt-devices', 'bt-devices-mock-1x.png', 'ms-cc977313.prcg_14.gif', None),
    ('bt-options', 'bt-options-mock-1x.png', 'ms-cc978190.prcg_05.gif', None),
    ('bt-wizard-welcome', 'bt-wizard-1-welcome-mock-1x.png', 'beatty-2000scr3-wizard-welcome.gif', None),
    ('bt-wizard-finish', 'bt-wizard-5-finish-mock-1x.png', 'beatty-2000scr7-wizard-completing.gif', None),
    ('bt-wizard-interior', 'bt-wizard-2-select-mock-1x.png', 'beatty-2000scr4-wizard-interior.gif', None),
    ('bt-pairing-msgbox', 'bt-wizard-4-confirm-mock-1x.png', 'gbg_interface_misc_wrongpassword_win2000pro.png', None),
    ('folder-make-new-selected', 'ncpa-folder-selected-mock-1x.png', 'beatty-2000scr2-folder-makenew.gif', None),
    ('status-vs-lan-properties', 'status-general-mock-1x.png', 'ms-cc977313.prcg_14.gif', None),
    ('bt-devices-vs-networking-tab', 'bt-devices-mock-1x.png', 'beatty-2000scr10-networking-tab.gif', None),
    ('tray', 'tray-tooltip0-mock-1x.png', 'ms-cc977313.prcg_13.gif', (440, 560, 800, 600)),
]


def label(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, im.width, 14), fill=(255, 255, 225))
    d.text((4, 2), text, fill=(0, 0, 0))


def main():
    for name, ours, ref, crop in PAIRS:
        po, pr = os.path.join(S, ours), os.path.join(R, ref)
        if not (os.path.exists(po) and os.path.exists(pr)):
            print('skip', name)
            continue
        a = Image.open(po).convert('RGB')
        b = Image.open(pr).convert('RGB')
        if crop:
            b = b.crop(crop)
        if name == 'bt-pairing-msgbox':       # crop our message box region out of the full screen
            a = a.crop((a.width // 2 - 280, a.height // 2 - 200, a.width // 2 + 280, a.height // 2 + 180))
        h = max(a.height, b.height) + 16
        out = Image.new('RGB', (a.width + b.width + 12, h), (255, 0, 255))
        out.paste(a, (0, 16))
        out.paste(b, (a.width + 12, 16))
        label(out, 'PANELESS: %s   |   real Windows 2000: refs/%s' % (ours, ref))
        p = os.path.join(S, 'compare-%s.png' % name)
        out.save(p)
        print('wrote', p)


if __name__ == '__main__':
    main()
