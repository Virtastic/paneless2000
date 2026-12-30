#!/usr/bin/env python3
"""Icons of the shell folders (hicolor, 16/32/48 px and @2 = nearest-neighbour doubled).

usage: python3 -I make_icons.py <paneless-pixelbook dir>     (needs ImageMagick; no Pillow)

Only artwork that is already in the build tree is used:
  icons/sources/.../shell32.dll_14_17.ico   printer          -> paneless-printer[-default|-paused]
  icons/sources/.../shell32.dll_14_139.ico  Add Printer      -> paneless-printer-add
  apps/icon-sources/.../mstask.dll_14_100.ico (folder)       -> clock window / clock for the task icons
  icons/sources/.../shell32.dll_14_3.ico    generic program  -> paneless-task
  cpl2/.../ico/fontext-*.png                font documents   -> paneless-font-*
The default-printer tick is drawn here (black disc, white tick), as is the 16 px clock.
"""
import os, struct, subprocess, sys, zlib

P = os.path.abspath(sys.argv[1])
SYS = P + '/icons/sources/icons_win2k_sp4_en/WINNT/system32/'
APP = P + '/apps/icon-sources/WINNT/system32/'
ICO = P + '/cpl2/rootfs/usr/share/paneless/cpl2/ico/'
OUT = P + '/shellfolders/rootfs/usr/share/icons/hicolor'


class Im:
    def __init__(self, w, h, data=None):
        self.w, self.h = w, h
        self.d = bytearray(data if data is not None else bytes(w * h * 4))

    def get(self, x, y):
        i = (y * self.w + x) * 4
        return tuple(self.d[i:i + 4])

    def put(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 4
            self.d[i:i + 4] = bytes(c)

    def paste(self, o, x, y):
        for yy in range(o.h):
            for xx in range(o.w):
                c = o.get(xx, yy)
                if c[3] > 127:
                    self.put(x + xx, y + yy, c)

    def crop(self, x, y, w, h):
        o = Im(w, h)
        for yy in range(h):
            for xx in range(w):
                o.put(xx, yy, self.get(x + xx, y + yy))
        return o

    def copy(self):
        return Im(self.w, self.h, self.d)

    def double(self):
        o = Im(self.w * 2, self.h * 2)
        for y in range(o.h):
            for x in range(o.w):
                o.put(x, y, self.get(x // 2, y // 2))
        return o

    def save(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        raw = b''.join(b'\0' + bytes(self.d[y * self.w * 4:(y + 1) * self.w * 4]) for y in range(self.h))

        def chunk(t, b):
            return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
        with open(path, 'wb') as f:
            f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', self.w, self.h, 8, 6, 0, 0, 0)) +
                    chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def load(path, idx=0):
    w, h = map(int, subprocess.check_output(['magick', 'identify', '-format', '%w %h', '%s[%d]' % (path, idx)]).split())
    return Im(w, h, subprocess.check_output(['magick', '%s[%d]' % (path, idx), '-depth', '8', 'rgba:-']))


def ico(path):
    """{size: image}, the frame with the most colours for each size (the 8 bpp one in these files)"""
    best = {}
    for k, l in enumerate(subprocess.check_output(['magick', 'identify', '-format', '%w %k\n', path], text=True).splitlines()):
        w, n = map(int, l.split())
        if w not in best or n > best[w][0]:
            best[w] = (n, k)
    return {w: load(path, k) for w, (n, k) in best.items()}


BLACK, WHITE = (0, 0, 0, 255), (255, 255, 255, 255)
TICK = {16: ['.####.', '#####o', '#o##oo', '#oooo#', '.#oo#.', '.####.'],
        32: ['...#####...', '..#######..', '.########o.', '########oo#', '#######ooo#', '##o###ooo##', '##oo#ooo###',
             '##ooooo####', '.##ooo####.', '..##o####..', '...#####...'],
        48: ['....######....', '..##########..', '.############.', '.###########o.', '###########oo#', '##########ooo#',
             '#########ooo##', '###o####ooo###', '###oo##ooo####', '###oooooo#####', '.###oooo#####.', '.####oo######.',
             '..##########..', '....######....']}


def stamp(im, rows, x, y):
    im = im.copy()
    for yy, r in enumerate(rows):
        for xx, c in enumerate(r):
            if c != '.':
                im.put(x + xx, y + yy, BLACK if c == '#' else WHITE)
    return im


def write(name, frames, ctx='apps'):
    for s, im in frames.items():
        im.save('%s/%dx%d/%s/%s.png' % (OUT, s, s, ctx, name))
        im.double().save('%s/%dx%d@2/%s/%s.png' % (OUT, s, s, ctx, name))


def main():
    pr = ico(SYS + 'shell32.dll_14_17.ico')
    write('paneless-printer', pr)
    write('paneless-printer-default', {s: stamp(im, TICK[s], 0, 0) for s, im in pr.items()})
    pad = ico(SYS + 'shell32.dll_14_139.ico')
    write('paneless-printer-add', pad)
    # Add Scheduled Task: the same note pad with the Scheduled Tasks clock window on it
    fol = ico(APP + 'mstask.dll_14_100.ico')
    out = {}
    for s, im in pad.items():
        im = im.copy()
        x0, y0, x1, y1, col = PRN[s]
        for y in range(y0, y1 + 1):          # take the printer off: repeat the paper's left column
            for x in range(x0, x1 + 1):
                im.put(x, y, im.get(col, y))
        clip = fol[s].crop(*WIN[s])
        im.paste(clip, *AT[s])
        out[s] = im
    write('paneless-task-add', out)
    # a task: the generic program window with the clock at the bottom left
    prog = ico(SYS + 'shell32.dll_14_3.ico')
    task = {}
    for s, im in prog.items():
        im = im.copy()
        if s == 16:
            R, D = (255, 0, 0, 255), (153, 0, 0, 255)
            for yy, r in enumerate(['.DDD.', 'DwwwD', 'DwkkD', 'DwwwD', '.DDD.']):
                for xx, c in enumerate(r):
                    if c != '.':
                        im.put(xx, 11 + yy, {'D': R if (xx + yy) % 2 else D, 'w': WHITE, 'k': (0, 0, 128, 255)}[c])
        else:
            c = fol[s].crop(*CLOCK[s])
            n = c.w
            for yy in range(n):          # round it off
                for xx in range(n):
                    if (xx - (n - 1) / 2) ** 2 + (yy - (n - 1) / 2) ** 2 <= (n / 2) ** 2:
                        im.put(xx, s - n + yy, c.get(xx, yy))
        task[s] = im
    write('paneless-task', task)
    for name, src in (('truetype', 2), ('bitmap', 3), ('type1', 5), ('opentype', 6)):
        write('paneless-font-' + name, {s: load(ICO + 'fontext-%d-%d.png' % (src, s)) for s in (16, 32)
                                      if os.path.exists(ICO + 'fontext-%d-%d.png' % (src, s))})


def dial():
    """dial-up / VPN / PPPoE connections: Win2K's own grey icon when disconnected; connected = its arrow with the two lit
    monitors of the LAN icon (32), the screens coloured (16)"""
    NS = P + '/network/sources/icons_win2k_sp4_en/WINNT/system32/netshell.dll_14_%d.ico'
    off = {16: load(NS % 100), 32: load(NS % 101)}
    write('paneless-conn-dial-off', off)
    on = {s: im.copy() for s, im in off.items()}
    on[32].paste(load(NS % 122).crop(0, 0, 22, 18), 0, 0)
    for x0, y0, x1, y1 in ((2, 3, 6, 6), (9, 2, 12, 5)):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if on[16].get(x, y)[3] and (x0 > 2 or on[16].get(x, y)[:3] != (128, 128, 128)):
                    on[16].put(x, y, (255, 255, 255, 255) if (x, y) in ((2, 3), (9, 2)) else (0, 255, 255, 255))
    write('paneless-conn-dial', on)


# measured on the icons: clock window / clock of the Scheduled Tasks folder; the printer on the pad
# (x0, y0, x1, y1, clean paper column) and where the window goes instead
WIN = {32: (8, 9, 16, 16), 48: (11, 14, 24, 24), 16: (5, 6, 5, 5)}
CLOCK = {32: (11, 13, 10, 10), 48: (16, 20, 14, 14)}
PRN = {32: (6, 8, 25, 24, 5), 48: (8, 11, 36, 36, 7), 16: (5, 5, 12, 11, 4)}
AT = {32: (7, 7), 48: (10, 11), 16: (6, 5)}

if __name__ == '__main__':
    if sys.argv[2:] != ['dial']:
        main()
    dial()
