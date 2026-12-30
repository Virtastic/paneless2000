#!/usr/bin/python3 -I
"""peinfo - small, seek-based reader for Windows executables (no third-party modules).

  peinfo.py FILE    prints three tab-separated fields: subsystem (2 GUI, 3 console, empty if not PE),
                    clr (1 = a .NET program), product (ProductName or FileDescription, may be empty)

  peinfo.py --kind FILE          what Windows says before it starts: ok, dos (MS-DOS program), win16 (Windows 3.1 program),
                                 machine (for another processor), bad
  peinfo.py --missing FILE PFX   the first library the program needs and that is nowhere to be found (empty: all there)

Imported by exe-icon (icons for Explorer) as a module. Only the headers and the resources that are
needed are read, so huge files cost no more than small ones.
"""
import os
import struct
import sys

MAX_RES = 4 << 20          # a single resource bigger than this is not an icon or a version block


class PE:
    def __init__(self, path):
        self.f = open(path, 'rb')
        h = self.f.read(4096)
        self.ok = False
        self.subsystem = None
        self.clr = False
        self.secs = []
        self.res = None
        if h[:2] != b'MZ' or len(h) < 0x40:
            return
        pe = struct.unpack_from('<I', h, 0x3c)[0]
        if pe + 24 > len(h):
            self.f.seek(pe)
            h = h[:pe] + self.f.read(4096)
        if h[pe:pe + 4] != b'PE\0\0':
            return
        self.machine, = struct.unpack_from('<H', h, pe + 4)
        nsec, = struct.unpack_from('<H', h, pe + 6)
        optsz, = struct.unpack_from('<H', h, pe + 20)
        opt = pe + 24
        magic, = struct.unpack_from('<H', h, opt)
        self.subsystem, = struct.unpack_from('<H', h, opt + 68)
        ddir = opt + (96 if magic == 0x10b else 112)
        ndirs, = struct.unpack_from('<I', h, ddir - 4)

        def dirent(i):
            return struct.unpack_from('<II', h, ddir + 8 * i) if i < ndirs else (0, 0)
        st = opt + optsz
        if st + 40 * nsec > len(h):
            self.f.seek(0)
            h = self.f.read(st + 40 * nsec)
        for i in range(min(nsec, 96)):
            vsize, vaddr, rsize, raddr = struct.unpack_from('<IIII', h, st + i * 40 + 8)
            self.secs.append((vaddr, max(vsize, rsize), raddr))
        self.clr = dirent(14)[0] != 0          # COM descriptor: managed (.NET) code
        rva = dirent(2)[0]
        self.res = self.off(rva) if rva else None
        self.imports_at = dirent(1)[0]
        self.ok = True

    def off(self, rva):
        for va, sz, ra in self.secs:
            if va <= rva < va + sz:
                return rva - va + ra
        return None

    def imports(self):
        """names of the libraries in the import table"""
        out, o = [], self.off(self.imports_at) if self.imports_at else None
        while o is not None and len(out) < 512:
            d = self.read(o, 20)
            if len(d) < 20 or not any(d[12:16]):
                break
            n = self.off(struct.unpack_from('<I', d, 12)[0])
            if n is None:
                break
            out.append(self.read(n, 260).split(b'\0')[0].decode('latin-1'))
            o += 20
        return out

    def read(self, o, n):
        self.f.seek(o)
        return self.f.read(n)

    def entries(self, o):
        hdr = self.read(o, 16)
        if len(hdr) < 16:
            return []
        named, ids = struct.unpack_from('<HH', hdr, 12)
        n = min(named + ids, 4096)
        raw = self.read(o + 16, 8 * n)
        return [struct.unpack_from('<II', raw, 8 * i) for i in range(len(raw) // 8)]

    def subdir(self, ptr):
        return self.res + (ptr & 0x7fffffff)

    def leaf(self, ptr):
        depth = 0
        while ptr & 0x80000000 and depth < 4:
            ents = self.entries(self.subdir(ptr))
            if not ents:
                return None
            ptr = ents[0][1]
            depth += 1
        drva, dsz = struct.unpack_from('<II', self.read(self.res + ptr, 8))
        o = self.off(drva)
        if o is None or dsz > MAX_RES:
            return None
        return self.read(o, dsz)

    def types(self):
        return dict(self.entries(self.res)) if self.res is not None else {}

    def icon_group(self, index=0):
        """[(width, height, bpp, image bytes)] of the index-th RT_GROUP_ICON (Explorer uses the first)."""
        t = self.types()
        if 14 not in t or 3 not in t:
            return []
        groups = self.entries(self.subdir(t[14]))
        if not groups:
            return []
        grp = self.leaf(groups[min(max(index, 0), len(groups) - 1)][1])
        if not grp or len(grp) < 6:
            return []
        icons = dict(self.entries(self.subdir(t[3])))
        out = []
        count, = struct.unpack_from('<H', grp, 4)
        for i in range(min(count, 64)):
            if 6 + i * 14 + 14 > len(grp):
                break
            w, h, cc, r, planes, bpp, bsize, nid = struct.unpack_from('<BBBBHHIH', grp, 6 + i * 14)
            if nid in icons:
                data = self.leaf(icons[nid])
                if data:
                    out.append((w or 256, h or 256, bpp or (8 if cc else 32), data))
        return out

    def version_string(self, *keys):
        t = self.types()
        if 16 not in t:
            return ''
        ents = self.entries(self.subdir(t[16]))
        blk = self.leaf(ents[0][1]) if ents else None
        if not blk:
            return ''
        for key in keys:
            k = key.encode('utf-16-le') + b'\0\0'
            i = blk.find(k)
            while i >= 0 and i % 2:
                i = blk.find(k, i + 1)
            if i < 0:
                continue
            j = i + len(k)
            j += (-j) % 4                       # value starts on a 32-bit boundary
            end = j
            while end + 1 < len(blk) and blk[end:end + 2] != b'\0\0':
                end += 2
            v = blk[j:end].decode('utf-16-le', 'replace').strip()
            if v:
                return v
        return ''


def kind(path):
    try:
        with open(path, 'rb') as f:
            h = f.read(64)
            if h[:2] != b'MZ':
                return 'bad'
            size = os.fstat(f.fileno()).st_size
            at = struct.unpack_from('<I', h, 0x3c)[0] if len(h) == 64 else 0
            f.seek(at)
            sig = f.read(4) if 64 <= at < size else b''
    except OSError:
        return 'ok'
    if sig == b'PE\0\0':
        # 0x14c = 32 bit, 0x8664 = 64 bit; the rest are ARM, Itanium, Alpha, MIPS, PowerPC (all of them had Windows once)
        try:
            return 'ok' if PE(path).machine in (0x14c, 0x8664) else 'machine'
        except (struct.error, AttributeError):
            return 'bad'                        # cut off in the middle of its headers
    if sig[:2] in (b'NE', b'LE', b'LX'):
        return 'win16' if sig[:2] == b'NE' else 'dos'
    # an MS-DOS program: its own header has to make sense, else it is no program at all
    last, pages, relocs, para = struct.unpack_from('<4H', h, 2) if len(h) == 64 else (0, 0, 0, 0)
    return 'dos' if pages and para and (pages - 1) * 512 + (last or 512) <= size and para * 16 <= size else 'bad'


def missing(path, pfx):
    pe = PE(path)
    if not pe.ok:
        return ''
    win = os.path.join(pfx, 'drive_c', 'windows')
    folders = [os.path.dirname(os.path.abspath(path)), os.path.join(win, 'syswow64' if pe.machine == 0x14c else 'system32'), win]
    have = set()
    for d in folders:
        try:
            have.update(n.lower() for n in os.listdir(d))
        except OSError:
            pass
    side = None
    for n in pe.imports():
        low = n.lower() if '.' in n else n.lower() + '.dll'
        if low in have or low.startswith(('api-ms-', 'ext-ms-')):
            continue
        if side is None:                        # side by side assemblies (Visual C++ 2005 and 2008)
            side = {f.lower() for _r, _d, fs in os.walk(os.path.join(win, 'winsxs')) for f in fs}
        if low not in side:
            return n
    return ''


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--kind':
        print(kind(sys.argv[2]))
        return
    if len(sys.argv) == 4 and sys.argv[1] == '--missing':
        try:
            print(missing(sys.argv[2], sys.argv[3]))
        except (OSError, struct.error, IndexError):
            print()
        return
    try:
        pe = PE(sys.argv[1])
    except OSError:
        print('\t\t')
        return
    if not pe.ok:
        print('\t\t')
        return
    prod = ''
    try:
        prod = pe.version_string('ProductName', 'FileDescription')
    except Exception:
        pass
    print('%s\t%d\t%s' % (pe.subsystem, 1 if pe.clr else 0, prod.replace('\t', ' ').replace('\n', ' ')))


if __name__ == '__main__':
    main()
