#!/usr/bin/env python3
"""Minimal PE resource dumper (no pefile dependency).

Usage: peres.py <file.exe|dll> <outdir>
Writes bitmaps (RT_BITMAP -> .bmp), icon groups (-> .ico), dialogs (-> .txt with the
DLU geometry of every control), string tables (-> strings.txt) and raw custom
resources (-> .bin). Used to read the original Windows 2000 layouts (welcome.exe,
sndvol32.exe, batmeter.dll, hhctrl.ocx) so the GTK replicas can be built 1:1.
"""
import os
import struct
import sys

RT = {1: "CURSOR", 2: "BITMAP", 3: "ICON", 4: "MENU", 5: "DIALOG", 6: "STRING",
      10: "RCDATA", 12: "GROUP_CURSOR", 14: "GROUP_ICON", 16: "VERSION", 23: "HTML", 24: "MANIFEST"}


def u16(d, o): return struct.unpack_from("<H", d, o)[0]
def u32(d, o): return struct.unpack_from("<I", d, o)[0]


def sections(d):
    pe = u32(d, 0x3C)
    nsec = u16(d, pe + 6)
    opt = u16(d, pe + 20)
    magic = u16(d, pe + 24)
    ddir = pe + 24 + (96 if magic == 0x10B else 112)
    rsrc_rva = u32(d, ddir + 2 * 8)
    secs = []
    so = pe + 24 + opt
    for i in range(nsec):
        o = so + 40 * i
        va, vs, raw, rs = u32(d, o + 12), u32(d, o + 8), u32(d, o + 20), u32(d, o + 16)
        secs.append((va, max(vs, rs), raw))
    return rsrc_rva, secs


def rva2off(secs, rva):
    for va, sz, raw in secs:
        if va <= rva < va + sz:
            return rva - va + raw
    raise ValueError(rva)


def name_at(d, base, off):
    n = u16(d, base + off)
    return d[base + off + 2: base + off + 2 + 2 * n].decode("utf-16le")


def walk(d):
    rva, secs = sections(d)
    base = rva2off(secs, rva)
    out = []

    def rec(off, path):
        nn, ni = u16(d, off + 12), u16(d, off + 14)
        for i in range(nn + ni):
            e = off + 16 + 8 * i
            nid, ptr = u32(d, e), u32(d, e + 4)
            key = name_at(d, base, nid & 0x7FFFFFFF) if nid & 0x80000000 else nid
            if ptr & 0x80000000:
                rec(base + (ptr & 0x7FFFFFFF), path + [key])
            else:
                de = base + ptr
                drva, dsz = u32(d, de), u32(d, de + 4)
                o = rva2off(secs, drva)
                out.append((path + [key], d[o:o + dsz]))
    rec(base, [])
    return out


def sz_or_ord(d, o):
    if u16(d, o) == 0xFFFF:
        return "#%d" % u16(d, o + 2), o + 4
    s = o
    while u16(d, o):
        o += 2
    return d[s:o].decode("utf-16le"), o + 2


def align4(o): return (o + 3) & ~3


def dialog_txt(d):
    lines = []
    ex = u16(d, 2) == 0xFFFF
    if ex:
        style = u32(d, 12); n = u16(d, 16); x, y, cx, cy = struct.unpack_from("<hhhh", d, 18); o = 26
    else:
        style = u32(d, 0); n = u16(d, 8); x, y, cx, cy = struct.unpack_from("<hhhh", d, 10); o = 18
    menu, o = sz_or_ord(d, o)
    cls, o = sz_or_ord(d, o)
    title, o = sz_or_ord(d, o)
    font = ""
    if style & 0x40:
        pt = u16(d, o); o += 2
        if ex:
            o += 4
        face, o = sz_or_ord(d, o)
        font = "%s %d" % (face, pt)
    lines.append("DIALOG %d,%d %dx%d style=%08x title=%r font=%s" % (x, y, cx, cy, style, title, font))
    for _ in range(n):
        o = align4(o)
        if ex:
            _help, exst, st = struct.unpack_from("<III", d, o); o += 12
            x, y, cx, cy = struct.unpack_from("<hhhh", d, o); o += 8
            cid = u32(d, o); o += 4
        else:
            st, exst = struct.unpack_from("<II", d, o); o += 8
            x, y, cx, cy = struct.unpack_from("<hhhh", d, o); o += 8
            cid = u16(d, o); o += 2
        c, o = sz_or_ord(d, o)
        c = {"#128": "BUTTON", "#129": "EDIT", "#130": "STATIC", "#131": "LISTBOX",
             "#132": "SCROLLBAR", "#133": "COMBOBOX"}.get(c, c)
        t, o = sz_or_ord(d, o)
        extra = u16(d, o); o += 2 + extra
        lines.append("  %-18s id=%-5d %4d,%4d %4dx%-4d style=%08x ex=%08x %r" % (c, cid, x, y, cx, cy, st, exst, t))
    return "\n".join(lines)


def main():
    src, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    d = open(src, "rb").read()
    res = walk(d)
    icons = {p[1]: b for p, b in res if p[0] == 3}
    strings = []
    for path, blob in res:
        t = RT.get(path[0], str(path[0]))
        name = "%s_%s" % (t, path[1])
        if path[0] == 2:
            hdr = struct.unpack_from("<I", blob, 0)[0]
            bpp = u16(blob, 14); clr = u32(blob, 32)
            ncol = clr or (1 << bpp if bpp <= 8 else 0)
            off = 14 + hdr + 4 * ncol
            fh = b"BM" + struct.pack("<IHHI", 14 + len(blob), 0, 0, off)
            open(os.path.join(outdir, name + ".bmp"), "wb").write(fh + blob)
        elif path[0] == 14:
            cnt = u16(blob, 4)
            ents, datas = [], []
            for i in range(cnt):
                e = blob[6 + 14 * i: 20 + 14 * i]
                w, h, cc, r, pl, bc, sz, nid = struct.unpack("<BBBBHHIH", e)
                data = icons.get(nid, b"")
                ents.append((w, h, cc, r, pl, bc, len(data)))
                datas.append(data)
            o = 6 + 16 * cnt
            buf = struct.pack("<HHH", 0, 1, cnt)
            for (w, h, cc, r, pl, bc, sz), data in zip(ents, datas):
                buf += struct.pack("<BBBBHHII", w, h, cc, r, pl, bc, sz, o); o += sz
            buf += b"".join(datas)
            open(os.path.join(outdir, name + ".ico"), "wb").write(buf)
        elif path[0] == 5:
            try:
                open(os.path.join(outdir, name + ".txt"), "w").write(dialog_txt(blob) + "\n")
            except Exception as e:  # noqa
                print("dialog parse failed", name, e)
        elif path[0] == 6:
            o = 0
            for i in range(16):
                n = u16(blob, o); o += 2
                if n:
                    strings.append("%5d %s" % ((path[1] - 1) * 16 + i, blob[o:o + 2 * n].decode("utf-16le").replace("\n", "\\n")))
                o += 2 * n
        elif path[0] in (3, 1, 12, 16):
            pass
        else:
            open(os.path.join(outdir, name + ".bin"), "wb").write(blob)
    if strings:
        open(os.path.join(outdir, "strings.txt"), "w").write("\n".join(strings) + "\n")


if __name__ == "__main__":
    main()
