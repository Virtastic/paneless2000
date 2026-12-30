#!/usr/bin/python3 -I
"""discordwin art: writes src/art/*.png (16 px picture set for the page) and the program icon.
Authentic Windows 2000 icons come from icons/theme/Win2K; the rest is drawn here pixel by pixel in the 16 VGA colours.
usage: src/make-art.py        (needs ImageMagick for reading PNGs and rasterising the Discord mark)"""
import os, re, struct, subprocess, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); TOP = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, 'art'); WIN = os.path.join(TOP, 'icons/theme/Win2K/16x16')
ROOT = os.path.join(os.path.dirname(HERE), 'rootfs/usr/share')
PAL = {'.': (0, 0, 0, 0), 'K': '000000', 'W': 'ffffff', 'G': '808080', 'g': 'c0c0c0', 'F': 'd4d0c8', 'Y': 'ffff00', 'y': '808000', 'B': '0000ff', 'b': '000080',
       'R': 'ff0000', 'r': '800000', 'N': '00ff00', 'n': '008000', 'C': '00ffff', 'c': '008080', 'M': 'ff00ff', 'm': '800080', 'S': 'ffcc99', 'O': 'ff9900',
       'P': '5865f2', 'p': '3a44a8', 'Q': '9aa3ff', 'D': '404040', 'E': '99cc99'}
PAL = {k: v if isinstance(v, tuple) else (int(v[:2], 16), int(v[2:4], 16), int(v[4:], 16), 255) for k, v in PAL.items()}


def png(path, rows):
    h, w = len(rows), len(rows[0])
    raw = b''.join(b'\0' + b''.join(bytes(p) for p in r) for r in rows)
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw, 9)) + ch(b'IEND', b''))


def read(path, size=None):
    a = ['magick', path] + (['-filter', 'point', '-resize', size] if size else []) + ['-depth', '8', 'rgba:-']
    w, h = map(int, subprocess.run(['magick', 'identify', '-format', '%w %h', path], capture_output=True, text=True).stdout.split()[:2])
    d = subprocess.run(a, capture_output=True).stdout
    return [[tuple(d[(y * w + x) * 4:(y * w + x) * 4 + 4]) for x in range(w)] for y in range(h)]


def art(s):
    r = [l for l in s.strip('\n').split('\n')]
    w = max(map(len, r)); return [[PAL[c] for c in l.ljust(w, '.')] for l in r]


def double(rows): return [[p for p in r for _ in (0, 1)] for r in rows for _ in (0, 1)]


def over(a, b, dx=0, dy=0):
    a = [list(r) for r in a]
    for y, r in enumerate(b):
        for x, p in enumerate(r):
            if p[3] and 0 <= y + dy < len(a) and 0 <= x + dx < len(a[0]): a[y + dy][x + dx] = p
    return a


AUTH = {'lock': 'changes-prevent', 'mic': 'audio-input-microphone', 'speaker': 'audio-card', 'speaker-off': 'audio-volume-muted-blocking', 'phone': 'hexchat', 'camera': 'camera-photo',
        'find': 'catfish', 'user': 'avatar-default', 'users': 'config-users', 'help': 'help-browser', 'mail': 'evolution', 'folder': 'folder', 'folder-open': 'folder-drag-accept', 'text': 'text-plain',
        'picture': 'image-gif', 'video': 'video-mp4', 'sound': 'audio-flac', 'key': 'dialog-password', 'desktop': 'computer', 'settings': 'org.xfce.settings.default-applications',
        'info': 'dialog-information', 'warning': 'dialog-warning', 'error': 'dialog-error', 'question': 'dialog-question', 'program': 'application-x-desktop', 'trash': 'trashcan_empty',
        'world': 'gnome-language-selector', 'games': 'input-gaming', 'notes': 'accessories-text-editor', 'network': 'gnome-fs-network', 'server': 'network-server', 'calendar': 'org.xfce.panel.clock',
        'cd': 'media-optical-cd-audio', 'keyboard': 'input-keyboard', 'brush': 'image-bmp', 'access': 'org.xfce.settings.accessibility', 'pc-off': 'network-error', 'archive': 'xfce4-clipman-plugin'}

ART = {}
exec(open(os.path.join(HERE, 'pixels.py')).read())

if __name__ == '__main__':
    import glob
    os.makedirs(OUT, exist_ok=True)
    pics = {}
    for n, f in AUTH.items():
        hit = glob.glob(os.path.join(WIN, '*', f + '*.png'))
        if not hit: print('missing', f); continue
        pics[n] = read(hit[0])
    wide = lambda r: r[:2] + [r[2]] * 28 + r[3:]           # borders: a 32 px picture, so no renderer has to stretch one pixel
    for n, s in ART.items(): pics[n] = art(s) if not n.startswith('edge-') else wide([wide(r) for r in art(s)])
    # combinations
    off = art('\n'.join('R......R|.R....R.|..R..R..|...RR...|...RR...|..R..R..|.R....R.|R......R'.split('|')))
    for n in ('mic', 'camera'): pics[n + '-off'] = over(pics[n], art(ART['no']), 0, 0)
    pics['user-add'] = over(pics['on'], [r[3:13] for r in pics['plus'][2:14]], 6, 4)
    # 32 px: the real Windows 2000 icons where there is one
    W32 = os.path.join(TOP, 'icons/theme/Win2K/32x32')
    for n, f in {'users32': 'config-users', 'find32': 'catfish', 'text32': 'text-plain', 'user32': 'avatar-default', 'server32': 'network-server', 'info32': 'dialog-information', 'warning32': 'dialog-warning', 'error32': 'dialog-error', 'question32': 'dialog-question'}.items():
        hit = glob.glob(os.path.join(W32, '*', f + '.png'))
        pics[n] = read(hit[0]) if hit else double(pics[n[:-2]]); print('' if hit else 'doubled ' + n, end=' ')
    pics['server-add32'] = over(pics['server32'], pics['plus'], 17, 17)
    for n, p in pics.items(): png(os.path.join(OUT, n + '.png'), p)
    for n in ('lock', 'mic'): png(os.path.join(ROOT, 'paneless/discord/art', n + '-16.png'), pics[n]); png(os.path.join(ROOT, 'paneless/discord/art', n + '-32.png'), double(pics[n]))
    # the program icon: Discord's mark drawn the Windows 2000 way (black outline, light from the top left)
    MARK = ('M20.317 4.3698a19.7913 19.7913 0 00-4.8851-1.5152.0741.0741 0 00-.0785.0371c-.211.3753-.4447.8648-.6083 1.2495-1.8447-.2762-3.68-.2762-5.4868 0-.1636-.3933-.4058-.8742-.6177-1.2495a.077.077 0 00-.0785-.037 '
            '19.7363 19.7363 0 00-4.8852 1.515.0699.0699 0 00-.0321.0277C.5334 9.0458-.319 13.5799.0992 18.0578a.0824.0824 0 00.0312.0561c2.0528 1.5076 4.0413 2.4228 5.9929 3.0294a.0777.0777 0 00.0842-.0276c.4616-.6304.8731-1.2952 1.226-1.9942a.076.076 0 00-.0416-.1057'
            'c-.6528-.2476-1.2743-.5495-1.8722-.8923a.077.077 0 01-.0076-.1277c.1258-.0943.2517-.1923.3718-.2914a.0743.0743 0 01.0776-.0105c3.9278 1.7933 8.18 1.7933 12.0614 0a.0739.0739 0 01.0785.0095c.1202.099.246.1981.3728.2924a.077.077 0 01-.0066.1276 '
            '12.2986 12.2986 0 01-1.873.8914.0766.0766 0 00-.0407.1067c.3604.698.7719 1.3628 1.225 1.9932a.076.076 0 00.0842.0286c1.961-.6067 3.9495-1.5219 6.0023-3.0294a.077.077 0 00.0313-.0552c.5004-5.177-.8382-9.6739-3.5485-13.6604a.061.061 0 00-.0312-.0286z')
    EYES = 'M8.02 15.3312c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9555-2.4189 2.157-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.9555 2.4189-2.1569 2.4189zm7.9748 0c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9554-2.4189 2.1569-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.946 2.4189-2.1568 2.4189Z'

    def cover(path, n, m):
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{n * 8}" height="{n * 8}" viewBox="0 0 24 24"><rect width="24" height="24" fill="#000"/><g transform="translate(12 12) scale({(n - 2 * m) / n}) translate(-12 -12.1)"><path fill="#fff" d="{path}"/></g></svg>'
        d = subprocess.run(['magick', 'svg:-', '-colorspace', 'Gray', '-filter', 'box', '-resize', f'{n}x{n}!', '-depth', '8', 'gray:-'], input=svg.encode(), capture_output=True).stdout
        return [[d[y * n + x] for x in range(n)] for y in range(n)]

    def icon(n):
        if n == 16: return pics['discord16']
        body, eyes = cover(MARK, n, 1), cover(EYES, n, 1)
        on = [[body[y][x] > 110 for x in range(n)] for y in range(n)]
        g = lambda y, x: 0 <= y < n and 0 <= x < n and on[y][x]
        rows = []
        for y in range(n):
            r = []
            for x in range(n):
                if not on[y][x]: p = PAL['K'] if any(g(y + a, x + b) for a, b in ((0, 1), (1, 0), (0, -1), (-1, 0))) else PAL['.']
                elif eyes[y][x] > 120: p = PAL['W']
                elif not g(y - 1, x) or not g(y, x - 1): p = PAL['Q']
                elif not g(y + 1, x) or not g(y, x + 1): p = PAL['p']
                else: p = PAL['P']
                r.append(p)
            rows.append(r)
        return rows
    for n in (16, 32, 48):
        i = icon(n); d = os.path.join(ROOT, 'icons/hicolor', f'{n}x{n}')
        png(d + '/apps/paneless-discord.png', i); png(d + '@2/apps/paneless-discord.png', double(i))
    png(os.path.join(OUT, 'discord32.png'), icon(32)); png(os.path.join(OUT, 'discord48.png'), icon(48))
    names = sorted(os.path.join(OUT, f) for f in os.listdir(OUT) if f.endswith('.png'))
    subprocess.run(['magick', 'montage', '-label', '%t', '-pointsize', '9', '-font', 'DejaVu-Sans', '-tile', '14x', '-geometry', '48x48+14+2', '-filter', 'point', '-resize', '300%', '-background', '#d4d0c8', *names, os.path.join(HERE, 'art-sheet.png')])
