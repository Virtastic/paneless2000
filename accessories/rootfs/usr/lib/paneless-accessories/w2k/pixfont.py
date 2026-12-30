"""TrueType fonts out of dots, without any library: what Private Character Editor saves (EUDC.TTE), and the System font of the programs that
draw with no font selected. Every glyph is the exact outline of its dots, so at the size it was drawn for it comes out dot for dot."""
import struct


def outlines(rows):
    """rows: list of rows (top first) of 0/1 -> closed contours of (x, y), y downwards from the top, ink on the right-hand side"""
    h = len(rows)
    w = max((len(r) for r in rows), default=0)

    def on(x, y):
        return 0 <= y < h and 0 <= x < len(rows[y]) and rows[y][x]
    nxt = {}
    for y in range(h):
        for x in range(w):
            if on(x, y):
                for empty, a, b in ((not on(x, y - 1), (x, y), (x + 1, y)), (not on(x + 1, y), (x + 1, y), (x + 1, y + 1)),
                                    (not on(x, y + 1), (x + 1, y + 1), (x, y + 1)), (not on(x - 1, y), (x, y + 1), (x, y))):
                    if empty:
                        nxt.setdefault(a, []).append(b)
    out = []
    while nxt:
        start = min(nxt)
        path, p, d = [start], start, None
        while True:
            ends = nxt[p]
            # where two dots touch at a corner: turn right, so that each keeps an outline of its own
            q = ends[0] if len(ends) == 1 or d is None else next((e for e in ends if (e[0] - p[0], e[1] - p[1]) == (-d[1], d[0])), ends[0])
            ends.remove(q)
            if not ends:
                del nxt[p]
            d2 = (q[0] - p[0], q[1] - p[1])
            if d2 == d:
                path[-1] = q
            else:
                path.append(q)
            p, d = q, d2
            if p == start:
                break
        path.pop()
        if len(path) > 2 and (path[0][0] == path[1][0] == path[-1][0] or path[0][1] == path[1][1] == path[-1][1]):
            path.pop(0)
        out.append(path)
    return out


def _glyph(contours):
    """contours of integer points in font units, y upwards -> a simple glyph"""
    if not contours:
        return b""
    pts = [p for c in contours for p in c]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    d = struct.pack(">hhhhh", len(contours), min(xs), min(ys), max(xs), max(ys))
    n = -1
    for c in contours:
        n += len(c)
        d += struct.pack(">H", n)
    d += struct.pack(">H", 0) + b"\x01" * len(pts)
    for v in (xs, ys):
        d += b"".join(struct.pack(">h", b - a) for a, b in zip([0] + v, v))
    return d + b"\0" * (-len(d) % 4)


def build(family, glyphs, dots, ascent, unit=None, bold=False):
    """glyphs: {character code: (width in dots, rows)} -> the bytes of a TrueType font whose em is `dots` high"""
    unit = unit or max(1, 2048 // dots)
    em, up = dots * unit, ascent * unit
    codes = sorted(c for c in glyphs if 0 < c < 0xFFFF)
    box = [[1] * (dots // 2)] + [[1] + [0] * (dots // 2 - 2) + [1]] * max(1, ascent - 2) + [[1] * (dots // 2)]
    table = [(dots // 2 + 1, box)] + [glyphs[c] for c in codes]
    glyf, loca, hmtx, most, far = b"", [0], b"", (0, 0), [0, 0, 0, 0]
    for wide, rows in table:
        cs = [[(x * unit, up - y * unit) for x, y in c] for c in outlines(rows)]
        g = _glyph(cs)
        x0 = 0
        if cs:
            xs, ys = [p[0] for c in cs for p in c], [p[1] for c in cs for p in c]
            x0 = min(xs)
            far = [min(far[0], x0), min(far[1], min(ys)), max(far[2], max(xs)), max(far[3], max(ys))]
            most = max(most[0], sum(map(len, cs))), max(most[1], len(cs))
        glyf += g
        loca.append(len(glyf))
        hmtx += struct.pack(">Hh", wide * unit, x0)
    n = len(table)
    runs = []
    for i, c in enumerate(codes, 1):
        if runs and runs[-1][1] == c - 1:
            runs[-1][1] = c
        else:
            runs.append([c, c, i])
    segs = [(a, b, (i - a) & 0xFFFF) for a, b, i in runs] + [(0xFFFF, 0xFFFF, 1)]
    k = len(segs)
    p2 = 1 << (k.bit_length() - 1)
    sub = struct.pack(">HHHH", k * 2, p2 * 2, p2.bit_length() - 1, (k - p2) * 2)
    sub += b"".join(struct.pack(">H", s[1]) for s in segs) + b"\0\0" + b"".join(struct.pack(">H", s[0]) for s in segs)
    sub += b"".join(struct.pack(">H", s[2]) for s in segs) + b"\0\0" * k
    cmap = struct.pack(">HHHHI", 0, 1, 3, 1, 12) + struct.pack(">HHH", 4, len(sub) + 6, 0) + sub
    style = "Bold" if bold else "Regular"
    names = [(1, family), (2, style), (3, family + " " + style), (4, family if not bold else family + " Bold"), (5, "Version 1.0"),
             (6, "".join(c for c in family if c.isalnum() and c.isascii()) + "-" + style)]
    rec, text = b"", b""
    for i, s in names:
        s = s.encode("utf-16-be")
        rec += struct.pack(">HHHHHH", 3, 1, 0x409, i, len(s), len(text))
        text += s
    widths = [w * unit for w, _r in table]
    down = em - up
    tables = {
        b"OS/2": struct.pack(">HhHHHhhhhhhhhhhh10s4I4sHHHhhhHHII", 3, sum(widths) // n, 700 if bold else 400, 5, 0, em // 2, em // 2, 0, em // 7, em // 2, em // 2,
                             0, em // 3, unit, up // 3, 0, b"\0" * 10, 3, 1 << 28, 0, 0, b"    ", 0x20 if bold else 0x40, min(codes, default=0),
                             max(codes, default=0), up, -down, 0, up, down, 1, 0) + struct.pack(">hhHHH", up // 2, up * 3 // 4, 0, 32, 1),
        b"cmap": cmap, b"glyf": glyf or b"\0", b"hmtx": hmtx, b"loca": b"".join(struct.pack(">I", v) for v in loca),
        b"head": struct.pack(">IIIIHHQQhhhhHHhhh", 0x10000, 0x10000, 0, 0x5F0F3CF5, 0x3, em, 3029529600, 3029529600, *far, 1 if bold else 0, 8, 2, 1, 0),
        b"hhea": struct.pack(">IhhhHhhhhhhhhhhhH", 0x10000, up, -down, 0, max(widths), 0, 0, far[2], 1, 0, 0, 0, 0, 0, 0, 0, n),
        b"maxp": struct.pack(">IHHHHHHHHHHHHHH", 0x10000, n, max(1, most[0]), max(1, most[1]), 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0),
        b"name": struct.pack(">HHH", 0, len(names), 6 + 12 * len(names)) + rec + text,
        b"post": struct.pack(">IIhhIIIII", 0x30000, 0, -unit, unit, 0, 0, 0, 0, 0),
    }

    def total(b):
        b += b"\0" * (-len(b) % 4)
        return sum(struct.unpack(">%dI" % (len(b) // 4), b)) & 0xFFFFFFFF
    k = len(tables)
    p2 = 1 << (k.bit_length() - 1)
    head = struct.pack(">IHHHH", 0x10000, k, p2 * 16, p2.bit_length() - 1, (k - p2) * 16)
    pos, body = 12 + 16 * k, b""
    where = {}
    for t in sorted(tables):
        d = tables[t]
        head += struct.pack(">4sIII", t, total(d), pos + len(body), len(d))
        where[t] = len(body)
        body += d + b"\0" * (-len(d) % 4)
    adjust = (0xB1B0AFBA - total(head + body)) & 0xFFFFFFFF
    i = where[b"head"] + 8
    return head + body[:i] + struct.pack(">I", adjust) + body[i + 4:]
