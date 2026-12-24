"""Minimal PE32 reader (data only, never executes anything): sections, RT_DIALOG templates,
RT_STRING tables, and candidate HELPINFO tables (DWORD pairs ctrlId,helpId ... 0,0)."""
import struct


class PE:
    def __init__(self, path):
        self.b = open(path, 'rb').read()
        b = self.b
        pe = struct.unpack_from('<I', b, 0x3c)[0]
        assert b[pe:pe + 4] == b'PE\0\0'
        nsec, = struct.unpack_from('<H', b, pe + 6)
        optsz, = struct.unpack_from('<H', b, pe + 20)
        opt = pe + 24
        self.imagebase, = struct.unpack_from('<I', b, opt + 28)
        ndd = struct.unpack_from('<I', b, opt + 92)[0]
        self.dd = [struct.unpack_from('<II', b, opt + 96 + 8 * i) for i in range(ndd)]
        self.secs = []
        so = opt + optsz
        for i in range(nsec):
            name, vsz, va, rsz, raw = struct.unpack_from('<8sIIII', b, so + 40 * i)
            self.secs.append((name.rstrip(b'\0').decode('latin1'), va, vsz, raw, rsz))

    def rva2off(self, rva):
        for n, va, vsz, raw, rsz in self.secs:
            if va <= rva < va + max(vsz, rsz):
                return raw + rva - va
        return None

    # -- resources
    def resources(self):
        """yield (type, name, lang, bytes)"""
        rva = self.dd[2][0]
        if not rva:
            return
        base = self.rva2off(rva)
        b = self.b

        def name_of(e):
            if e & 0x80000000:
                o = base + (e & 0x7fffffff)
                n, = struct.unpack_from('<H', b, o)
                return b[o + 2:o + 2 + 2 * n].decode('utf-16le')
            return e

        def walk(off, depth, path):
            nn, ni = struct.unpack_from('<HH', b, off + 12)
            for i in range(nn + ni):
                e, d = struct.unpack_from('<II', b, off + 16 + 8 * i)
                p = path + [name_of(e)]
                if d & 0x80000000:
                    yield from walk(base + (d & 0x7fffffff), depth + 1, p)
                else:
                    drva, sz = struct.unpack_from('<II', b, base + d)
                    o = self.rva2off(drva)
                    yield (p[0], p[1], p[2] if len(p) > 2 else 0, b[o:o + sz])
        yield from walk(base, 0, [])

    def dialogs(self):
        out = {}
        for t, n, l, data in self.resources():
            if t == 5:
                try:
                    out[n] = parse_dialog(data)
                except Exception as e:  # noqa
                    pass
        return out

    def strings(self):
        out = {}
        for t, n, l, data in self.resources():
            if t == 6 and isinstance(n, int):
                o = 0
                for i in range(16):
                    ln, = struct.unpack_from('<H', data, o); o += 2
                    if ln:
                        out[(n - 1) * 16 + i] = data[o:o + 2 * ln].decode('utf-16le', 'replace')
                    o += 2 * ln
        return out

    def help_tables(self, min_pairs=2):
        """Candidate aHelpIds arrays in data sections: [(file_off, [(ctrl, help), ...])]."""
        b = self.b
        res = []
        for name, va, vsz, raw, rsz in self.secs:
            if name.lower() in ('.rsrc', '.reloc'):
                continue
            end = raw + rsz
            o = raw
            while o + 8 <= end:
                a, h = struct.unpack_from('<II', b, o)
                if a == 0 and h == 0:
                    # walk backwards
                    pairs = []
                    p = o - 8
                    while p >= raw:
                        c, hid = struct.unpack_from('<II', b, p)
                        if not (0 < c <= 0xffff or c == 0xffffffff) or not (0 <= hid < 0x10000000 or hid == 0xffffffff) or (c == 0 and hid == 0):
                            break
                        pairs.append((c, hid)); p -= 8
                    pairs.reverse()
                    if len(pairs) >= min_pairs:
                        res.append((p + 8, pairs))
                o += 4
        return res


def _sz(data, o):
    """sz_Or_Ord at o -> (value, new_o)"""
    w, = struct.unpack_from('<H', data, o)
    if w == 0xffff:
        return struct.unpack_from('<H', data, o + 2)[0], o + 4
    s = o
    while struct.unpack_from('<H', data, o)[0]:
        o += 2
    return data[s:o].decode('utf-16le', 'replace'), o + 2


def _al(o):
    return (o + 3) & ~3


CLS = {0x80: 'BUTTON', 0x81: 'EDIT', 0x82: 'STATIC', 0x83: 'LISTBOX', 0x84: 'SCROLLBAR', 0x85: 'COMBOBOX'}


def parse_dialog(d):
    ex = struct.unpack_from('<HH', d, 0) == (1, 0xffff)
    if ex:
        _, _, helpid, exstyle, style, n, x, y, cx, cy = struct.unpack_from('<HHIIIHhhhh', d, 0)
        o = 26
    else:
        style, exstyle, n, x, y, cx, cy = struct.unpack_from('<IIHhhhh', d, 0)
        o = 18
    menu, o = _sz(d, o)
    cls, o = _sz(d, o)
    title, o = _sz(d, o)
    if style & 0x40:
        o += 2 + (4 if ex else 0)
        font, o = _sz(d, o)
    ctrls = []
    for i in range(n):
        o = _al(o)
        if ex:
            hid, cex, cst, x, y, cx, cy, cid = struct.unpack_from('<IIIhhhhI', d, o); o += 24
        else:
            cst, cex, x, y, cx, cy, cid = struct.unpack_from('<IIhhhhH', d, o); o += 18
        c, o = _sz(d, o)
        if isinstance(c, int):
            c = CLS.get(c, c)
        t, o = _sz(d, o)
        extra, = struct.unpack_from('<H', d, o); o += 2 + extra
        if cid in (0xffff, 0xffffffff):
            cid = -1
        ctrls.append({'id': cid, 'cls': c, 'text': t if isinstance(t, str) else '', 'style': cst,
                      'rect': (x, y, cx, cy)})
    return {'title': title, 'style': style, 'ctrls': ctrls}
