#!/usr/bin/env python3
"""List menus, dialogs, accelerators and strings of a Windows resource DLL as text (reference only, never shipped).
usage: python3 -I peres.py <file.dll> <out-dir> <prefix>"""
import json, os, struct, sys
dll, out, pre = sys.argv[1:4]
d = open(dll, "rb").read()
pe = struct.unpack_from("<I", d, 0x3c)[0]
nsec, optsz = struct.unpack_from("<H", d, pe + 6)[0], struct.unpack_from("<H", d, pe + 20)[0]
opt = pe + 24
ddir = opt + (96 if struct.unpack_from("<H", d, opt)[0] == 0x10b else 112)
rva = struct.unpack_from("<I", d, ddir + 16)[0]
secs = [struct.unpack_from("<8sIIII", d, opt + optsz + 40 * i) for i in range(nsec)]
off = lambda r: next(r - va + raw for _, vs, va, rs, raw in secs if va <= r < va + max(vs, rs))
base = off(rva)
def walk(o, path=()):
    n = sum(struct.unpack_from("<HH", d, o + 12))
    for i in range(n):
        name, ptr = struct.unpack_from("<II", d, o + 16 + 8 * i)
        if name & 0x80000000:
            p = base + (name & 0x7fffffff); ln = struct.unpack_from("<H", d, p)[0]
            name = d[p + 2:p + 2 + 2 * ln].decode("utf-16le")
        if ptr & 0x80000000: yield from walk(base + (ptr & 0x7fffffff), path + (name,))
        else:
            r, sz = struct.unpack_from("<II", d, base + ptr)
            yield path + (name,), d[off(r):off(r) + sz]
def wstr(b, o):
    e = o
    while b[e:e + 2] != b"\0\0": e += 2
    return b[o:e].decode("utf-16le"), e + 2
al = lambda o: (o + 3) & ~3
def menuex(b, o):
    items = []
    while True:
        o = al(o)
        typ, st, mid, fl = struct.unpack_from("<IIIH", b, o); t, o = wstr(b, o + 14)
        it = {"id": mid, "text": t} if not typ & 0x800 else {"sep": True, "id": mid}
        if typ & 0x200: it["radio"] = True
        if st & 3: it["disabled"] = True
        if fl & 1:
            o = al(o) + 4; it["items"], o = menuex(b, o)
        items.append(it)
        if fl & 0x80: return items, o
def menu(b, o):
    items = []
    while True:
        fl = struct.unpack_from("<H", b, o)[0]; o += 2; it = {}
        if not fl & 0x10: it["id"] = struct.unpack_from("<H", b, o)[0]; o += 2
        t, o = wstr(b, o); it.update({"text": t} if t or fl & 0x10 else {"sep": True})
        if fl & 0x10: it["items"], o = menu(b, o)
        items.append(it)
        if fl & 0x80: return items, o
def ordstr(b, o):
    if struct.unpack_from("<H", b, o)[0] == 0xffff: return "#%d" % struct.unpack_from("<H", b, o + 2)[0], o + 4
    return wstr(b, o)
CLS = {"#128": "BUTTON", "#129": "EDIT", "#130": "STATIC", "#131": "LISTBOX", "#132": "SCROLLBAR", "#133": "COMBOBOX"}
def dialog(b):
    ex = struct.unpack_from("<HH", b, 0) == (1, 0xffff)
    if ex: _, _, hid, exs, st, n, x, y, w, h = struct.unpack_from("<HHIIIHhhhh", b, 0); o = 26
    else: st, exs, n, x, y, w, h = struct.unpack_from("<IIHhhhh", b, 0); o = 18
    m, o = ordstr(b, o); c, o = ordstr(b, o); title, o = wstr(b, o); font = ""
    if st & 0x40:
        pt = struct.unpack_from("<H", b, o)[0]; o += 6 if ex else 2
        face, o = wstr(b, o); font = "%s %d" % (face, pt)
    L = ["%dx%d style=%08x title=%r font=%s" % (w, h, st, title, font)]
    for _ in range(n):
        o = al(o)
        if ex: _, exs, st, x, y, w, h, i = struct.unpack_from("<IIIhhhhI", b, o); o += 24
        else: st, exs, x, y, w, h, i = struct.unpack_from("<IIhhhhH", b, o); o += 18
        c, o = ordstr(b, o); t, o = ordstr(b, o); xn = struct.unpack_from("<H", b, o)[0]; o += 2 + xn
        L.append("  %-18s id=%-6d %4d,%4d %4dx%-4d style=%08x ex=%08x %r" % (CLS.get(c, c), i, x, y, w, h, st, exs, t))
    return "\n".join(L)
menus, dlgs, strs, acc = {}, [], [], {}
for (typ, name, *_), b in walk(base):
    try:
        if typ == 4:
            v, hs = struct.unpack_from("<HH", b, 0)
            menus[str(name)] = (menuex(b, al(4 + hs) if v else 4) if v else menu(b, 4 + hs))[0]
        elif typ == 5: dlgs.append("DIALOG %s  %s" % (name, dialog(b)))
        elif typ == 6:
            o = 0
            for k in range(16):
                ln = struct.unpack_from("<H", b, o)[0]
                if ln: strs.append("%5d %r" % ((name - 1) * 16 + k, b[o + 2:o + 2 + 2 * ln].decode("utf-16le")))
                o += 2 + 2 * ln
        elif typ == 9:
            L = []
            for o in range(0, len(b), 8):
                f, k, i = struct.unpack_from("<HHH", b, o)
                L.append({"id": i, "key": k if k > 90 or k < 48 or not f & 1 else chr(k), "virt": bool(f & 1),
                          "mods": "".join(c for c, m in (("S", 4), ("C", 8), ("A", 16)) if f & m)})
            acc[str(name)] = L
    except Exception as e: print("skip", typ, name, e)
os.makedirs(out, exist_ok=True)
w = lambda n, t: open(os.path.join(out, pre + n), "w").write(t)
w("-menus.json", json.dumps(menus, indent=1, ensure_ascii=False)); w("-dialogs.txt", "\n\n".join(dlgs))
w("-strings.txt", "\n".join(strs)); w("-accel.json", json.dumps(acc))
print(pre, len(menus), "menus", len(dlgs), "dialogs", len(strs), "strings", len(acc), "accelerator tables")
