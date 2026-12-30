"""Scanners and cameras for Imaging, through SANE (libsane.so.1). The device's driver runs in a process of its own
(python3 -m w2k.imgscan ...), so a driver that hangs or crashes never takes the document with it.

  list                      one JSON line: [[device, text], ...]
  options DEVICE            one JSON line: {name: {type, unit, values | range, value, ...}}
  scan DEVICE JSON FOLDER   scans with these options; "page N FILE" for every finished sheet, "progress P" meanwhile
"""
import ctypes as C
import json
import os
import sys

STATUS = {1: "The device does not do this.", 3: "The device is busy.", 4: "The device does not accept these settings.",
          6: "The paper is jammed in the scanner.", 7: "There is no paper in the document feeder.",
          8: "The scanner's cover is open.", 9: "The device does not answer. Make sure that it is connected and turned on.",
          10: "There is not enough memory.", 11: "You do not have permission to use this device."}
GOOD, CANCELLED, EOF, NO_DOCS = 0, 2, 5, 7


class Desc(C.Structure):
    _fields_ = [("name", C.c_char_p), ("title", C.c_char_p), ("desc", C.c_char_p), ("type", C.c_int), ("unit", C.c_int),
                ("size", C.c_int), ("cap", C.c_int), ("ctype", C.c_int), ("con", C.c_void_p)]


class Device(C.Structure):
    _fields_ = [("name", C.c_char_p), ("vendor", C.c_char_p), ("model", C.c_char_p), ("type", C.c_char_p)]


class Params(C.Structure):
    _fields_ = [("format", C.c_int), ("last", C.c_int), ("bpl", C.c_int), ("ppl", C.c_int), ("lines", C.c_int), ("depth", C.c_int)]


class Range(C.Structure):
    _fields_ = [("lo", C.c_int), ("hi", C.c_int), ("step", C.c_int)]


class Failed(Exception):
    pass


class Sane:
    def __init__(self):
        try:
            self.l = C.CDLL("libsane.so.1")
        except OSError:
            raise Failed("The scanner support is not installed.")
        self.l.sane_get_option_descriptor.restype = C.POINTER(Desc)
        self.l.sane_get_option_descriptor.argtypes = [C.c_void_p, C.c_int]
        self.l.sane_control_option.argtypes = [C.c_void_p, C.c_int, C.c_int, C.c_void_p, C.POINTER(C.c_int)]
        for f in ("sane_start", "sane_cancel", "sane_close"):
            getattr(self.l, f).argtypes = [C.c_void_p]
        self.l.sane_get_parameters.argtypes = [C.c_void_p, C.POINTER(Params)]
        self.l.sane_read.argtypes = [C.c_void_p, C.c_char_p, C.c_int, C.POINTER(C.c_int)]
        self.ok(self.l.sane_init(C.byref(C.c_int()), None))
        self.h = None

    @staticmethod
    def ok(st):
        if st:
            raise Failed(STATUS.get(st, "The device reports an error (%d)." % st))

    def devices(self):
        lst = C.POINTER(C.POINTER(Device))()
        self.ok(self.l.sane_get_devices(C.byref(lst), 0))
        out, i = [], 0
        while lst[i]:
            d = lst[i].contents
            text = " ".join(x.decode("utf-8", "replace") for x in (d.vendor, d.model) if x and x != b"Noname")
            out.append([d.name.decode("utf-8", "replace"), text or d.name.decode("utf-8", "replace")])
            i += 1
        return out

    def open(self, name):
        h = C.c_void_p()
        self.ok(self.l.sane_open(name.encode(), C.byref(h)))
        self.h = h

    def descs(self):
        n = 1
        while True:
            p = self.l.sane_get_option_descriptor(self.h, n)
            if not p:
                return
            yield n, p.contents
            n += 1

    def options(self):
        out = {}
        for n, d in self.descs():
            if not d.name or d.cap & 32 or d.type > 3:           # inactive, a button or a heading
                continue
            o = {"type": ("bool", "int", "fixed", "string")[d.type], "unit": d.unit, "set": bool(d.cap & 1),
                 "title": (d.title or b"").decode("utf-8", "replace")}
            fx = 65536 if d.type == 2 else 1
            if d.ctype == 1 and d.con:
                r = C.cast(d.con, C.POINTER(Range)).contents
                o["range"] = [r.lo / fx, r.hi / fx, r.step / fx]
            elif d.ctype == 2 and d.con:
                w = C.cast(d.con, C.POINTER(C.c_int))
                o["values"] = [w[i] / fx for i in range(1, w[0] + 1)]
            elif d.ctype == 3 and d.con:
                w, o["values"], i = C.cast(d.con, C.POINTER(C.c_char_p)), [], 0
                while w[i]:
                    o["values"].append(w[i].decode("utf-8", "replace"))
                    i += 1
            if d.size and (d.type == 3 or d.size == 4):
                buf = C.create_string_buffer(max(d.size, 4) + 1)
                if self.l.sane_control_option(self.h, n, 0, buf, None) == GOOD:
                    o["value"] = buf.value.decode("utf-8", "replace") if d.type == 3 else C.cast(buf, C.POINTER(C.c_int))[0] / fx
            out[d.name.decode()] = o
        return out

    def set(self, name, v):
        for n, d in self.descs():
            if d.name and d.name.decode() == name and not d.cap & 32 and d.cap & 1:
                if d.type == 3:
                    b = v.encode()[:d.size - 1]
                    buf = C.create_string_buffer(b, max(d.size, len(b) + 1))
                else:
                    buf = C.c_int(int(round(v * (65536 if d.type == 2 else 1))))
                self.ok(self.l.sane_control_option(self.h, n, 1, C.byref(buf), C.byref(C.c_int())))
                return True
        return False

    def page(self, progress):
        """One sheet -> (mode, width, height, bytes)."""
        planes = []
        while True:
            self.ok(self.l.sane_start(self.h))
            p = Params()
            self.ok(self.l.sane_get_parameters(self.h, C.byref(p)))
            data, buf, n = bytearray(), C.create_string_buffer(65536), C.c_int()
            want = p.bpl * p.lines if p.lines > 0 else 0
            while True:
                st = self.l.sane_read(self.h, buf, 65536, C.byref(n))
                if st == EOF:
                    break
                self.ok(st)
                data += buf.raw[:n.value]
                if want:
                    progress(min(100, len(data) * 100 // want))
            planes.append((p.format, bytes(data)))
            if p.last:
                break
        lines = len(data) // max(1, p.bpl)
        return p, lines, planes


def image(p, lines, planes):
    from PIL import Image
    size = (p.ppl, lines)
    if p.depth == 1:
        return Image.frombytes("1", size, planes[0][1], "raw", "1;I", p.bpl)
    if p.depth == 16:                                     # the high byte of each sample is enough for a page
        step = 1 if sys.byteorder == "little" else 0
        planes = [(f, d[step::2]) for f, d in planes]
        bpl = p.bpl // 2
    else:
        bpl = p.bpl
    if len(planes) == 3:
        by = {f: Image.frombytes("L", size, d, "raw", "L", bpl) for f, d in planes}
        return Image.merge("RGB", (by[2], by[3], by[4]))
    if planes[0][0] == 1:
        return Image.frombytes("RGB", size, planes[0][1], "raw", "RGB", bpl)
    return Image.frombytes("L", size, planes[0][1], "raw", "L", bpl)


def say(*a):
    print(*a, flush=True)


def main(argv):
    s = None
    try:
        s = Sane()
        if argv[1] == "list":
            say(json.dumps(s.devices()))
        else:
            s.open(argv[2])
            if argv[1] == "options":
                say(json.dumps(s.options()))
            elif argv[1] == "scan":
                want = json.loads(argv[3])
                many = want.pop("*many", False)
                have = s.options()
                for k in sorted(want, key=lambda k: ("source", "mode", "depth", "resolution").index(k)
                                if k in ("source", "mode", "depth", "resolution") else 9):
                    if k in have or k in s.options():
                        s.set(k, want[k])
                now = s.options()
                dpi = now.get("resolution", now.get("x-resolution", {})).get("value") or 0
                n, last = 0, [-1]

                def progress(v):
                    if v != last[0]:
                        last[0] = v
                        say("progress", v)
                while True:
                    try:
                        got = s.page(progress)
                    except Failed as e:
                        if n and many and str(e) == STATUS[NO_DOCS]:
                            break                          # the feeder is empty: that was the last sheet
                        raise
                    n += 1
                    fn = os.path.join(argv[4], "page%d.png" % n)
                    image(*got).save(fn, dpi=(dpi or 96,) * 2, compress_level=1)
                    say("page", n, fn)
                    if not many:
                        break
                s.l.sane_cancel(s.h)
    except Failed as e:
        say("error", e)
        return 1
    finally:
        if s and s.h:
            s.l.sane_close(s.h)
        if s:
            s.l.sane_exit()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
