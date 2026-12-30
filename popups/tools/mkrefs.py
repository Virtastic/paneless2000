#!/usr/bin/env python3
"""refs/tpl-*.png: what the Windows 2000 dialog templates give when laid out with Tahoma 8 (4x8 dialog units = 6x13 pixels). No screenshot of these
windows was found; the positions and words are read from the resources of the Windows 2000 files, nothing of those files is copied into rootfs/."""
import os, textwrap
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FD = os.environ.get('FONTS', '/usr/share/fonts/truetype/paneless')
R, B = ImageFont.truetype(FD + '/PANELESS-Tahoma11-Regular.ttf', 11), ImageFont.truetype(FD + '/PANELESS-Tahoma11-Bold.ttf', 11)
FACE, DARK, BLACK, WHITE = (212, 208, 200), (128, 128, 128), (0, 0, 0), (255, 255, 255)
dx, dy = (lambda v: round(v * 6 / 4)), (lambda v: round(v * 13 / 8))


def wrap(d, t, w):
    out = []
    for para in t.split('\n'):
        line = ''
        for word in para.split(' '):
            if d.textlength((line + ' ' + word).strip(), R) > w:
                out.append(line); line = word
            else:
                line = (line + ' ' + word).strip()
        out.append(line)
    return out


def edge(d, x, y, w, h, up=True):
    a, b, c, e = (WHITE, FACE, DARK, BLACK) if up else (DARK, BLACK, FACE, WHITE)
    d.line([(x, y + h - 1), (x, y), (x + w - 1, y)], a); d.line([(x + w - 1, y), (x + w - 1, y + h - 1), (x, y + h - 1)], e)
    d.line([(x + 1, y + h - 2), (x + 1, y + 1), (x + w - 2, y + 1)], b); d.line([(x + w - 2, y + 1), (x + w - 2, y + h - 2), (x + 1, y + h - 2)], c)


def dialog(name, title, w, h, items):
    W, H = dx(w) + 6, dy(h) + 25
    im = Image.new('RGB', (W, H), FACE); d = ImageDraw.Draw(im); d.fontmode = '1'
    edge(d, 0, 0, W, H); ox, oy = 3, 22
    for x in range(3, W - 3):
        f = (x - 3) / (W - 7); d.line([(x, 3), (x, 20)], tuple(round(a + (b - a) * f) for a, b in zip((10, 36, 106), (166, 202, 240))))
    d.text((6, 5), title, WHITE, B)
    bx = W - 21; d.rectangle([bx, 5, bx + 15, 18], FACE); edge(d, bx, 5, 16, 14)
    for i in range(7):
        d.line([(bx + 4 + i, 8 + i), (bx + 5 + i, 8 + i)], BLACK); d.line([(bx + 10 - i, 8 + i), (bx + 11 - i, 8 + i)], BLACK)
    for kind, x, y, cw, ch, text in items:
        x, y, cw, ch = ox + dx(x), oy + dy(y), dx(cw), dy(ch)
        t = text.replace('&', '')
        if kind == 'text':
            for i, l in enumerate(wrap(d, t, cw)):
                d.text((x, y + i * 13), l, BLACK, R)
        elif kind == 'button' or kind == 'default':
            edge(d, x, y, cw, ch); d.text((x + (cw - d.textlength(t, R)) / 2, y + (ch - 13) / 2), t, BLACK, R)
            if kind == 'default':
                d.rectangle([x - 1, y - 1, x + cw, y + ch], outline=BLACK)
        elif kind == 'check':
            d.rectangle([x, y + 3, x + 12, y + 15], WHITE); edge(d, x, y + 3, 13, 13, False); d.text((x + 17, y + 3), t, BLACK, R)
        elif kind == 'list':
            d.rectangle([x, y, x + cw - 1, y + ch - 1], WHITE); edge(d, x, y, cw, ch, False)
        elif kind == 'icon':
            d.rectangle([x, y, x + 31, y + 31], outline=DARK); d.text((x + 6, y + 10), 'icon', DARK, R)
        elif kind == 'line':
            d.line([(x, y), (x + cw, y)], DARK); d.line([(x, y + 1), (x + cw, y + 1)], WHITE)
    im.save(os.path.join(HERE, 'refs', 'tpl-%s.png' % name))


dialog('hotplug', 'Unplug or Eject Hardware', 278, 245, [
    ('icon', 7, 10, 20, 20, ''), ('text', 36, 12, 234, 24, 'Select the device you want to unplug or eject, and then click Stop. When Windows notifies you that it is safe to do so unplug the device from your computer.'),
    ('text', 7, 42, 248, 8, '&Hardware devices:'), ('list', 7, 52, 264, 102, ''), ('button', 158, 178, 55, 14, '&Properties'), ('button', 216, 178, 55, 14, '&Stop'),
    ('line', 7, 200, 264, 1, ''), ('check', 7, 208, 110, 12, '&Display device components'), ('check', 7, 223, 164, 12, 'Show Unplug/Eject &icon on the taskbar'), ('button', 216, 224, 55, 14, '&Close')])
dialog('stop', 'Stop a Hardware device', 256, 148, [
    ('text', 7, 8, 241, 14, 'Confirm devices to be stopped, Choose OK to continue.'), ('text', 7, 22, 240, 18, 'Windows will attempt to stop the following devices. After the devices are stopped they may be removed safely.'),
    ('list', 8, 45, 240, 78, ''), ('button', 144, 127, 50, 14, 'OK'), ('button', 198, 127, 50, 14, 'Cancel')])
dialog('unsafe', 'Unsafe Removal of Device', 256, 250, [
    ('icon', 7, 10, 20, 20, ''), ('text', 37, 12, 211, 24, 'You have unplugged or ejected a device without stopping it. Unplugging or ejecting devices without first stopping them can often cause your computer to crash and lose valuable data.'),
    ('text', 7, 43, 241, 16, 'To safely unplug or eject any of the following devices, first use the Hardware wizard in the Control Panel to stop the device.'), ('list', 7, 62, 241, 60, ''), ('line', 7, 131, 241, 1, ''),
    ('text', 7, 139, 241, 24, 'If you frequently need to unplug this device, Windows can give you an icon on the taskbar to quickly unplug or eject your device. If you would like to use this option, check the following:'),
    ('check', 7, 168, 241, 8, 'Show Unplug/Eject &icon on the taskbar.'), ('default', 197, 232, 50, 14, 'OK')])
dialog('safe', 'Safe To Remove Hardware', 264, 65, [('icon', 6, 8, 20, 20, ''), ('text', 35, 9, 211, 27, "The 'USB Mass Storage Device' device can now be safely removed from the system."), ('default', 106, 45, 50, 14, 'OK')])
dialog('endprogram', 'End Program - Untitled - Notepad', 232, 134, [
    ('icon', 9, 8, 20, 20, ''), ('text', 36, 8, 185, 16, 'This program is not responding.'), ('text', 36, 32, 185, 16, 'To return to Windows and check the status of the program, click Cancel.'),
    ('text', 36, 60, 185, 30, 'If you choose to end the program immediately, you will lose any unsaved data. To end the program now, click End Now.'),
    ('button', 123, 112, 46, 14, '&End Now'), ('default', 175, 112, 46, 14, 'Cancel')])
