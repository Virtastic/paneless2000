"""A picture of GIMP (.xcf, versions 0 to 25), its visible layers put together the way GIMP does it. Written after GIMP's own description of the
format (devel-docs/xcf.txt). Modes that need another colour space (Hue, Color, ...) are drawn as Normal."""
import struct
import zlib

import numpy as np
from PIL import Image

BAND, TILE = 256, 64
KIND = {1: 'u1', 2: 'u2', 3: 'u4', 5: 'f2', 6: 'f4', 7: 'f8'}
BASES = {0: (3, 0), 1: (3, 1), 2: (1, 0), 3: (1, 1), 4: (1, 0), 5: (1, 1)}


def linear(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4).astype('f4')


def curve(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055).astype('f4')


def soft(b, s):
    return (1 - b) * b * s + b * (1 - (1 - b) * (1 - s))


MODES = {'multiply': lambda b, s: b * s, 'screen': lambda b, s: 1 - (1 - b) * (1 - s), 'difference': lambda b, s: abs(b - s), 'add': lambda b, s: b + s,
         'subtract': lambda b, s: b - s, 'darken': np.minimum, 'lighten': np.maximum, 'divide': lambda b, s: b / np.maximum(s, 1e-5),
         'dodge': lambda b, s: b / np.maximum(1 - s, 1e-5), 'burn': lambda b, s: 1 - (1 - b) / np.maximum(s, 1e-5),
         'hard': lambda b, s: np.where(s > .5, 1 - (1 - b) * (1 - 2 * (s - .5)), 2 * b * s), 'soft': soft,
         'overlay': lambda b, s: np.where(b < .5, 2 * b * s, 1 - 2 * (1 - b) * (1 - s)), 'extract': lambda b, s: b - s + .5, 'merge': lambda b, s: b + s - .5,
         'exclusion': lambda b, s: b + s - 2 * b * s, 'linearburn': lambda b, s: b + s - 1}
NUMBER = {3: 'multiply', 4: 'screen', 5: 'soft', 6: 'difference', 7: 'add', 8: 'subtract', 9: 'darken', 10: 'lighten', 15: 'divide', 16: 'dodge', 17: 'burn', 18: 'hard',
          19: 'soft', 20: 'extract', 21: 'merge', 23: 'overlay', 30: 'multiply', 31: 'screen', 32: 'difference', 33: 'add', 34: 'subtract', 35: 'darken', 36: 'lighten',
          41: 'divide', 42: 'dodge', 43: 'burn', 44: 'hard', 45: 'soft', 46: 'extract', 47: 'merge', 52: 'exclusion', 53: 'linearburn'}


class Picture:
    def __init__(self, path):
        with open(path, 'rb') as f:
            self.b = f.read()
        if self.b[:9] != b'gimp xcf ':
            raise ValueError('no XCF')
        v = self.b[9:13]
        self.version = 0 if v == b'file' else int(v[1:])
        self.w, self.h, self.base = struct.unpack_from('>3I', self.b, 14)
        if not (0 < self.w <= 32768 and 0 < self.h <= 32768 and self.w * self.h <= 100_000_000):
            raise ValueError('too large')
        at, prec = 26, 150
        if self.version >= 4:
            prec = struct.unpack_from('>I', self.b, 26)[0]
            at = 30
            if self.version == 4:
                prec = {0: 150, 1: 250, 2: 300, 3: 500, 4: 600}.get(prec, prec)
        self.linear = prec % 100 == 0
        self.type = np.dtype(('>' if self.version >= 12 else '<') + KIND[prec // 100])
        self.wide = self.version >= 11
        self.packing, self.map = 0, None
        for k, d in self.props(at):
            if k == 17:
                self.packing = d[0]
            elif k == 1:
                n = struct.unpack_from('>I', d)[0]
                self.map = np.zeros((256, 3), 'f4')
                self.map[:n] = np.frombuffer(d, 'u1', min(n, 256) * 3, 4).reshape(-1, 3) / 255
        self.tree, top = {}, 0
        for p in self.pointers(self.end):
            y = self.layer(p)
            if y['path'] is None:
                y['path'] = (top,)
                top += 1
            self.tree[y['path']] = y

    def props(self, at):
        while True:
            k, n = struct.unpack_from('>2I', self.b, at)
            at += 8
            if k == 0:
                self.end = at
                return
            if at + n > len(self.b):
                raise ValueError('cut off')
            yield k, self.b[at:at + n]
            at += n

    def pointers(self, at):
        size, form = (8, '>Q') if self.wide else (4, '>I')
        out = []
        while True:
            p = struct.unpack_from(form, self.b, at)[0]
            at += size
            if not p:
                self.end = at
                return out
            out.append(p)

    def pointer(self, at):
        return struct.unpack_from('>Q' if self.wide else '>I', self.b, at)[0]

    def layer(self, p):
        w, h, kind, n = struct.unpack_from('>4I', self.b, p)
        y = {'w': w, 'h': h, 'kind': kind, 'x': 0, 'y': 0, 'opacity': 1., 'mode': 0, 'visible': True, 'group': False, 'path': None, 'masked': True, 'comp': 0, 'space': 2, 'blend': 2}
        for k, d in self.props(p + 16 + n):
            if k == 6 and 'exact' not in y:
                y['opacity'] = struct.unpack('>I', d)[0] / 255
            elif k == 33:
                y['opacity'] = y['exact'] = struct.unpack('>f', d)[0]
            elif k == 7:
                y['mode'] = struct.unpack('>I', d)[0]
            elif k == 8:
                y['visible'] = d[-1] != 0
            elif k == 11:
                y['masked'] = d[-1] != 0
            elif k == 15:
                y['x'], y['y'] = struct.unpack('>2i', d)
            elif k == 29:
                y['group'] = True
            elif k == 30:
                y['path'] = struct.unpack('>%dI' % (len(d) // 4), d)
            elif k in (35, 36, 37):
                y[{35: 'comp', 36: 'space', 37: 'blend'}[k]] = abs(struct.unpack('>i', d)[0])
        end = self.end
        y['tiles'] = self.level(self.pointer(end))
        m = self.pointer(end + (8 if self.wide else 4))
        y['mask'] = None
        if m and y['masked']:
            mw, mh, n = struct.unpack_from('>3I', self.b, m)
            for _ in self.props(m + 12 + n):
                pass
            if (mw, mh) == (w, h):
                y['mask'] = self.level(self.pointer(self.end))
        return y

    def level(self, p):
        _w, _h, bpp = struct.unpack_from('>3I', self.b, p)
        return bpp, self.pointers(self.pointer(p + 12) + 8)

    def tile(self, p, n, bpp):
        """n pixels of one tile as an array (n, channels) of the file's own numbers"""
        size = n * bpp
        if self.packing == 0:
            raw = self.b[p:p + size]
        elif self.packing == 2:
            raw = zlib.decompressobj().decompress(self.b[p:p + size + 65536], size)
        else:
            b, planes = self.b, []
            for _ in range(bpp):
                out = bytearray()
                while len(out) < n:
                    c = b[p]
                    if c < 128:
                        k, p = (c + 1, p + 1) if c < 127 else (b[p + 1] << 8 | b[p + 2], p + 3)
                        out += b[p:p + 1] * k
                        p += 1
                    else:
                        k, p = (256 - c, p + 1) if c > 128 else (b[p + 1] << 8 | b[p + 2], p + 3)
                        out += b[p:p + k]
                        p += k
                    if not k:
                        raise ValueError('damaged')
                planes.append(np.frombuffer(bytes(out[:n]), 'u1'))
            raw = np.stack(planes, 1).tobytes()
        if len(raw) != size:
            raise ValueError('cut off')
        return np.frombuffer(raw, self.type).reshape(n, -1)

    def region(self, lev, w, h, y0, y1, raw=False):
        """rows y0..y1 of a layer or mask, as numbers from 0 to 1"""
        bpp, tiles = lev
        across = (w + TILE - 1) // TILE
        out = np.zeros((y1 - y0, w, bpp // self.type.itemsize), 'f4')
        whole = np.iinfo(self.type).max if self.type.kind == 'u' else 1
        for r in range(y0 // TILE, (y1 + TILE - 1) // TILE):
            th = min(TILE, h - r * TILE)
            a, e = max(y0, r * TILE), min(y1, r * TILE + th)
            for c in range(across):
                tw = min(TILE, w - c * TILE)
                t = self.tile(tiles[r * across + c], tw * th, bpp).reshape(th, tw, -1)[a - r * TILE:e - r * TILE]
                out[a - y0:e - y0, c * TILE:c * TILE + tw] = t if raw else t.astype('f4') / whole
        return out

    def pixels(self, y, y0, y1):
        """(colour as sRGB, alpha) of the rows y0..y1 of a layer"""
        v = self.region(y['tiles'], y['w'], y['h'], y0, y1, y['kind'] in (4, 5))
        n, alpha = BASES[y['kind']]
        a = v[..., n] if alpha else np.ones(v.shape[:2], 'f4')
        if y['kind'] in (4, 5):
            if alpha:
                a = a / 255
            c = self.map[v[..., 0].astype('u1')]
        else:
            c = v[..., :n]
            c = curve(c) if self.linear else np.clip(c, 0, 1)
            c = np.repeat(c, 3, 2) if n == 1 else c
        return c, np.clip(a, 0, 1)

    def draw(self, under, at, top, bottom):
        """the layers below 'at' in the tree, onto (colour, alpha) of the picture's rows top..bottom"""
        for p in sorted((p for p in self.tree if p[:-1] == at), reverse=True):
            y = self.tree[p]
            if not y['visible'] or y['opacity'] <= 0:
                continue
            a, e = max(top, y['y']), min(bottom, y['y'] + y['h'])
            left, right = max(0, y['x']), min(self.w, y['x'] + y['w'])
            if y['group'] and y['mode'] == 61 and y['opacity'] >= 1 and not y['mask']:
                self.draw(under, p, top, bottom)
                continue
            if a >= e or left >= right:
                continue
            here = (slice(a - top, e - top), slice(left, right))
            inner = (slice(None), slice(left - y['x'], right - y['x']))
            if y['group']:
                own = (np.zeros_like(under[0]), np.zeros_like(under[1]))
                self.draw(own, p, top, bottom)
                c, al = own[0][here], own[1][here]
            else:
                c, al = self.pixels(y, a - y['y'], e - y['y'])
                c, al = c[inner], al[inner]
            al = al * y['opacity']
            if y['mask']:
                m = self.region(y['mask'], y['w'], y['h'], a - y['y'], e - y['y'])[..., 0][inner]
                al = al * np.clip(m, 0, 1)
            under[0][here], under[1][here] = self.mix(y, under[0][here], under[1][here], c, al)

    @staticmethod
    def mix(y, cb, ab, cl, al):
        f = MODES.get(NUMBER.get(y['mode']))
        ab, al = ab[..., None], al[..., None]
        lin = y['space'] == 1
        if f:
            blend = curve(np.clip(f(linear(cb), linear(cl)), 0, 1)) if y['blend'] == 1 else np.clip(f(cb, cl), 0, 1).astype('f4')
        else:
            blend = cl
        if lin:
            cb, cl, blend = linear(cb), linear(cl), linear(blend)
        how = y['comp'] or (2 if f else 1)
        if how == 2:
            out, a = cb * (1 - al) + blend * al, ab
        elif how == 3:
            out, a = cl * (1 - ab) + blend * ab, al
        elif how == 4:
            out, a = blend, ab * al
        else:
            a = ab + al - ab * al
            out = ((1 - al) * ab * cb + al * (1 - ab) * cl + al * ab * blend) / np.maximum(a, 1e-6)
        return (curve(out) if lin else out), a[..., 0]

    def image(self):
        out = np.zeros((self.h, self.w, 4), 'u1')
        for top in range(0, self.h, BAND):
            bottom = min(self.h, top + BAND)
            under = (np.zeros((bottom - top, self.w, 3), 'f4'), np.zeros((bottom - top, self.w), 'f4'))
            self.draw(under, (), top, bottom)
            out[top:bottom, :, :3] = np.rint(np.clip(under[0], 0, 1) * 255)
            out[top:bottom, :, 3] = np.rint(np.clip(under[1], 0, 1) * 255)
        if (out[..., 3] == 255).all():
            return Image.fromarray(out[..., :3])
        return Image.fromarray(out)
