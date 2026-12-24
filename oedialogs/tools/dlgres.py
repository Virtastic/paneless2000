#!/usr/bin/env python3
"""Read the dialog templates and string tables of a Windows DLL as data (nothing is executed).

usage: python3 -I dlgres.py <dll> dialogs            all dialogs as JSON {id: {title,x,y,w,h,style,font,items:[...]}}
       python3 -I dlgres.py <dll> strings            string table as JSON {id: text}
       python3 -I dlgres.py <dll> list               resource types and names
       python3 -I dlgres.py <dll> bitmap <id> <out.bmp>
       python3 -I dlgres.py <dll> icon <group-id> <out.ico>
Only used at development time to measure the real layouts; no Windows file is shipped.
"""
import json, struct, sys

RT = {1: "cursor", 2: "bitmap", 3: "icon", 4: "menu", 5: "dialog", 6: "string", 9: "accel", 12: "gcursor",
      14: "gicon", 16: "version", 23: "html", 240: "dlginit"}
CLS = {0x80: "BUTTON", 0x81: "EDIT", 0x82: "STATIC", 0x83: "LISTBOX", 0x84: "SCROLLBAR", 0x85: "COMBOBOX"}


class PE:
    def __init__(self, path):
        d = self.d = open(path, "rb").read()
        pe = struct.unpack_from("<I", d, 0x3c)[0]
        nsec, opt = struct.unpack_from("<H", d, pe + 6)[0], struct.unpack_from("<H", d, pe + 20)[0]
        o = pe + 24
        magic = struct.unpack_from("<H", d, o)[0]
        dd = o + (96 if magic == 0x10b else 112)
        self.rva = struct.unpack_from("<I", d, dd + 16)[0]
        self.secs = [struct.unpack_from("<IIII", d, o + opt + 40 * i + 8) for i in range(nsec)]
        self.base = self.off(self.rva)
        self.res = {}
        for t, sub in self.dir(self.base):
            for n, sub2 in self.dir(sub):
                for lang, leaf in self.dir(sub2):
                    r, size = struct.unpack_from("<II", d, leaf)
                    p = self.off(r)
                    self.res.setdefault(t, {})[n] = d[p:p + size]
                    break

    def off(self, rva):
        for vs, va, rs, rp in self.secs:
            if va <= rva < va + max(vs, rs):
                return rva - va + rp
        raise ValueError(hex(rva))

    def dir(self, p):
        d = self.d
        n = sum(struct.unpack_from("<HH", d, p + 12))
        for i in range(n):
            name, ptr = struct.unpack_from("<II", d, p + 16 + 8 * i)
            if name & 0x80000000:
                q = self.base + (name & 0x7fffffff)
                ln = struct.unpack_from("<H", d, q)[0]
                name = d[q + 2:q + 2 + 2 * ln].decode("utf-16le")
            yield name, self.base + (ptr & 0x7fffffff)


def sz(b, p):
    e = p
    while b[e:e + 2] != b"\0\0":
        e += 2
    return b[p:e].decode("utf-16le"), e + 2


def szord(b, p):
    if b[p:p + 2] == b"\xff\xff":
        return struct.unpack_from("<H", b, p + 2)[0], p + 4
    return sz(b, p)


def dialog(b):
    ex = b[:4] == b"\x01\0\xff\xff"
    if ex:
        _, _, helpid, exs, st, n, x, y, w, h = struct.unpack_from("<HHIIIHhhhh", b, 0)
        p = 26
    else:
        st, exs, n, x, y, w, h = struct.unpack_from("<IIHhhhh", b, 0)
        p = 18
    menu, p = szord(b, p)
    cls, p = szord(b, p)
    title, p = sz(b, p)
    font = None
    if st & 0x40:
        size = struct.unpack_from("<H", b, p)[0]
        p += 6 if ex else 2
        face, p = sz(b, p)
        font = [face, size]
    items = []
    for _ in range(n):
        p = (p + 3) & ~3
        if ex:
            hid, iex, ist, ix, iy, iw, ih, iid = struct.unpack_from("<IIIhhhhi", b, p)
            p += 24
        else:
            ist, iex, ix, iy, iw, ih, iid = struct.unpack_from("<IIhhhhH", b, p)
            p += 18
        c, p = szord(b, p)
        t, p = szord(b, p)
        extra = struct.unpack_from("<H", b, p)[0]
        p += 2 + extra
        items.append({"id": iid, "cls": CLS.get(c, c), "text": t, "x": ix, "y": iy, "w": iw, "h": ih,
                      "style": "%08x" % ist, "ex": "%x" % iex})
    return {"title": title, "x": x, "y": y, "w": w, "h": h, "style": "%08x" % st, "font": font, "items": items}


def main():
    pe = PE(sys.argv[1])
    cmd = sys.argv[2]
    if cmd == "list":
        for t, v in pe.res.items():
            print(RT.get(t, t), len(v), " ".join(str(k) for k in v))
    elif cmd == "dialogs":
        print(json.dumps({str(k): dialog(v) for k, v in pe.res.get(5, {}).items()}, ensure_ascii=False, indent=1))
    elif cmd == "strings":
        out = {}
        for blk, b in pe.res.get(6, {}).items():
            p = 0
            for i in range(16):
                ln = struct.unpack_from("<H", b, p)[0]
                if ln:
                    out[(blk - 1) * 16 + i] = b[p + 2:p + 2 + 2 * ln].decode("utf-16le", "replace")
                p += 2 + 2 * ln
        print(json.dumps(out, ensure_ascii=False, indent=0))
    elif cmd == "bitmap":
        k = sys.argv[3]
        b = pe.res[2][int(k) if k.isdigit() else k]
        hs, w, h, planes, bpp, comp, isz, xp, yp, used, imp = struct.unpack_from("<IiiHHIIiiII", b, 0)
        pal = 4 * (used or (1 << bpp if bpp <= 8 else 0))
        open(sys.argv[4], "wb").write(b"BM" + struct.pack("<IHHI", 14 + len(b), 0, 0, 14 + hs + pal) + b)
        print(w, h, bpp)
    elif cmd == "icon":
        k = sys.argv[3]
        g = pe.res[14][int(k) if k.isdigit() else k]
        n = struct.unpack_from("<H", g, 4)[0]
        hdr, data, off = b"\0\0\1\0" + struct.pack("<H", n), b"", 6 + 16 * n
        for i in range(n):
            e = g[6 + 14 * i:6 + 14 * i + 14]
            iid = struct.unpack_from("<H", e, 12)[0]
            im = pe.res[3][iid]
            hdr += e[:8] + struct.pack("<II", len(im), off + len(data))
            data += im
        open(sys.argv[4], "wb").write(hdr + data)
        print(n)


main()
