#!/usr/bin/python3 -I
"""peinfo - small, seek-based reader for Windows executables (no third-party modules).

  peinfo.py FILE    prints three tab-separated fields: subsystem (2 GUI, 3 console, empty if not PE),
                    clr (1 = a .NET program), product (ProductName or FileDescription, may be empty)

Imported by exe-icon (icons for Explorer) as a module. Only the headers and the resources that are
needed are read, so huge files cost no more than small ones.
"""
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
        self.ok = True

    def off(self, rva):
        for va, sz, ra in self.secs:
            if va <= rva < va + sz:
                return rva - va + ra
        return None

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


def main():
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
