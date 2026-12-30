"""The contents of the Whiteboard, without a window: pages, objects, and how several people change them at the same time.

Every object and every page has an identification and a version (counter, author). The larger version wins and what was deleted stays deleted, so all copies
end up the same in whatever order the changes arrive. Everything from outside is checked before it is taken."""
import base64
import json
import secrets
import struct

from .store import clean

W, H = 1024, 768                                                        # the size of a page
MAX_PAGES, MAX_OBJECTS, MAX_POINTS, MAX_TEXT = 256, 10000, 1500, 4000
MAX_PIC, MAX_PICS, MAX_SIDE, PART = 6 << 20, 96 << 20, 4096, 400000
MAX_AREA, MAX_SHOWN, MAX_SHOWS, MAX_INK = 64 << 20, 128 << 20, 500, 1000000   # points of all pictures, of all places where they are shown, these places, numbers of all lines and signs of all texts
JUMP = 1 << 32                                                          # how far ahead of ours a version may be: else one message could use the numbers up
SHAPES = ("pen", "hi", "line", "rect", "frect", "ell", "fell", "text", "pic")


def new_id():
    return secrets.token_hex(6)


def num(v, lo=-20000, hi=20000):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        raise ValueError
    return round(min(hi, max(lo, v)), 1)


def ident(v):
    if not isinstance(v, str) or not 1 <= len(v) <= 16 or not v.isalnum():
        raise ValueError
    return v


def version(v):
    n, who = v
    if type(n) is not int or not 0 <= n < 1 << 62:
        raise ValueError
    return [n, ident(who)]


def png_size(b):
    """width and height of a PNG without unpacking it"""
    if b[:8] != b"\x89PNG\r\n\x1a\n" or b[12:16] != b"IHDR":
        raise ValueError
    if len(b) < 33:
        raise ValueError
    w, h = struct.unpack(">II", b[16:24])
    if not 0 < w <= MAX_SIDE or not 0 < h <= MAX_SIDE:
        raise ValueError
    return w, h


def check(o):
    """an object as it came from outside -> one that is safe to draw. ValueError, TypeError, KeyError: not one"""
    k = o["k"]
    if k not in SHAPES:
        raise ValueError
    r = {"id": ident(o["id"]), "k": k, "z": num(o.get("z", 0), 0, 1e12), "v": version(o["v"]), "x": num(o["x"]), "y": num(o["y"])}
    if k == "pic":
        r.update(pic=ident(o["pic"]), w=num(o["w"], 1, MAX_SIDE), h=num(o["h"], 1, MAX_SIDE))
        return r
    c = o["c"]
    if type(c) is not int or not 0 <= c <= 0xFFFFFF:
        raise ValueError
    r["c"] = c
    if k == "text":
        r.update(t=clean(o["t"], MAX_TEXT, lines=True), f=clean(o.get("f", "Tahoma 10"), 80))
        return r
    r["w"] = num(o.get("w", 2), 1, 32)
    if k in ("pen", "hi"):
        p = o["p"]
        if not isinstance(p, list) or not 2 <= len(p) <= 2 * MAX_POINTS or len(p) % 2:
            raise ValueError
        r["p"] = [num(v) for v in p]
    else:
        r.update(dx=num(o["dx"]), dy=num(o["dy"]))
    return r


def ink(o):
    return len(o.get("p") or o.get("t") or "") + 10


def area(raw):
    w, h = png_size(raw)
    return w * h


class Doc:
    def __init__(self, me):
        self.me, self.clock, self.ink = me, 0, 0
        self.pages, self.objs, self.dead, self.pics = {}, {}, set(), {}  # page -> [z, version]; object -> (page, object); picture -> PNG
        self.parts = {}
        self.clear()

    def clear(self, page=None):
        self.pages, self.objs, self.pics, self.parts = {page or new_id(): [0.0, [0, "0"]]}, {}, {}, {}
        self.dead, self.ink = set(), 0

    def later(self, v):
        """notes a version of somebody else. False: no honest computer is that far ahead"""
        if v[0] > self.clock + JUMP:
            return False
        self.clock = max(self.clock, v[0])
        return True

    def shown(self, more=None, pics=None):
        """is what the pages show of pictures small enough? more: an object that is to come, pics: pictures that are to come"""
        pics, size = dict(self.pics, **(pics or {})), {}
        rows = [o["pic"] for i, (_p, o) in self.objs.items() if o["k"] == "pic" and not (more and i == more["id"])] + ([more["pic"]] if more else [])
        for k in set(rows):
            size[k] = area(pics[k]) if k in pics else 0
        return len(rows) <= MAX_SHOWS and sum(size[k] for k in rows) <= MAX_SHOWN

    def tick(self):
        self.clock += 1
        return [self.clock, self.me]

    def order(self):
        return sorted(self.pages, key=lambda p: (self.pages[p][0], p))

    def on(self, page):
        return sorted((o for p, o in self.objs.values() if p == page), key=lambda o: (o["z"], o["id"]))

    def top(self, page):
        return max((o["z"] for p, o in self.objs.values() if p == page), default=0) + 1

    def bottom(self, page):
        return min((o["z"] for p, o in self.objs.values() if p == page), default=1) / 2

    def empty(self):
        return not self.objs and len(self.pages) == 1

    # -- both return whether anything changed
    def put(self, page, o):
        i = o["id"]
        have = self.objs.get(i)
        if not self.later(o["v"]):
            return False
        if i in self.dead or page in self.dead or page not in self.pages or have and o["v"] <= have[1]["v"] or not have and len(self.objs) >= MAX_OBJECTS:
            return False
        n = ink(o) - (ink(have[1]) if have else 0)
        if self.ink + n > MAX_INK or o["k"] == "pic" and not self.shown(o):
            return False
        self.ink += n
        self.objs[i] = (page, o)
        return True

    def drop(self, ids):
        got = [i for i in ids if i in self.objs]
        for i in ids:
            if len(self.dead) < 200000:
                self.dead.add(i)
            o = self.objs.pop(i, None)
            self.ink -= ink(o[1]) if o else 0
        used = {o["pic"] for _p, o in self.objs.values() if o["k"] == "pic"}
        for k in [k for k in self.pics if k not in used and k not in self.keep]:
            del self.pics[k]
        return bool(got)

    keep = frozenset()                                                  # pictures that can still be brought back

    def put_page(self, page, z, v):
        have = self.pages.get(page)
        if not self.later(v) or page in self.dead or not have and len(self.pages) >= MAX_PAGES or have and v <= have[1]:
            return False
        self.pages[page] = [z, v]
        return True

    def drop_page(self, page):
        if page not in self.pages or len(self.pages) < 2:
            return False
        del self.pages[page]
        self.dead.add(page)
        self.drop([i for i, (p, _o) in list(self.objs.items()) if p == page])
        return True

    def room_after(self, page):
        """the number of a page to be put behind this one"""
        a = self.order()
        n = a.index(page)
        z = self.pages[page][0]
        return (z + self.pages[a[n + 1]][0]) / 2 if n + 1 < len(a) else z + 1

    def add_part(self, i, n, of, b):
        """a picture comes in pieces; True when it is whole"""
        if type(n) is not int or type(of) is not int or not 0 <= n < of <= MAX_PIC // PART + 1 or i in self.pics or not 0 < len(b) <= PART:
            return False
        got = self.parts.setdefault(i, [])
        if n != len(got) or len(self.parts) > 20:
            self.parts.pop(i, None)
            return False
        got.append(b)
        if n + 1 < of:
            return False
        raw = b"".join(self.parts.pop(i))
        return self.add_pic(i, raw)

    def add_pic(self, i, raw):
        if len(raw) > MAX_PIC or sum(map(len, self.pics.values())) + len(raw) > MAX_PICS or sum(map(area, self.pics.values())) + area(raw) > MAX_AREA or not self.shown(pics={i: raw}):
            return False
        self.pics[i] = raw
        return True

    # -- the file: Microsoft's NMW is not documented, ours is JSON
    def save(self):
        pages = [{"objects": self.on(p)} for p in self.order()]
        used = {o["pic"] for _p, o in self.objs.values() if o["k"] == "pic"}
        return json.dumps({"whiteboard": 1, "pages": pages, "pictures": {k: base64.b64encode(v).decode() for k, v in self.pics.items() if k in used}}, ensure_ascii=False).encode()

    def load(self, raw):
        """-> pages as lists of objects, pictures. Everything with new identifications. ValueError: not such a file"""
        try:
            d = json.loads(raw)
            if d["whiteboard"] != 1 or not isinstance(d["pages"], list) or not 1 <= len(d["pages"]) <= MAX_PAGES:
                raise ValueError
            names, pics, out, n = {}, {}, [], 0
            for k, v in d.get("pictures", {}).items():
                names[k] = new_id()
                pics[names[k]] = base64.b64decode(v, validate=True)
                png_size(pics[names[k]])
                if len(pics[names[k]]) > MAX_PIC:
                    raise ValueError
            if sum(map(area, pics.values())) > MAX_AREA:
                raise ValueError
            shown = lines = shows = 0
            for p in d["pages"]:
                row = []
                for o in p["objects"]:
                    o = check(o)
                    n += 1
                    o["id"] = new_id()
                    if o["k"] == "pic":
                        o["pic"] = names[o["pic"]]
                        shows, shown = shows + 1, shown + area(pics[o["pic"]])
                    lines += ink(o)
                    row.append(o)
                out.append(row)
            if n > MAX_OBJECTS or sum(map(len, pics.values())) > MAX_PICS or shows > MAX_SHOWS or shown > MAX_SHOWN or lines > MAX_INK:
                raise ValueError
            return out, pics
        except (KeyError, TypeError, AttributeError, UnicodeDecodeError, RecursionError) as e:
            raise ValueError(str(e))
