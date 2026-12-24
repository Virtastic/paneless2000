"""Read an Ubuntu layered live ISO without mounting it: layer metadata, overlay merge, file contents.

The squashfs layers are read in place inside the ISO (unsquashfs -o <byte offset>), so nothing but the
files a check needs is ever written to disk. Whiteouts and opaque directories are honoured.
"""
import os, re, shutil, stat, subprocess, sys

UNSQ = ["nice", "-n", "10", "unsquashfs", "-p", "4", "-mem", "512M"]


class Entry:
    __slots__ = ("layer", "type", "mtime", "mode", "uid", "gid", "size", "target", "major", "opaque")

    def __init__(self, layer, typ, mtime, mode, uid, gid, size=0, target=None):
        self.layer, self.type, self.mtime, self.mode, self.uid, self.gid = layer, typ, mtime, mode, uid, gid
        self.size, self.target, self.opaque = size, target, False


def _unesc(b):
    return re.sub(rb"\\(.)", rb"\1", b, flags=re.S).decode("utf-8", "surrogateescape")


def _glob_escape(p):
    return re.sub(r"([\\\[\]*?])", r"\\\1", p.lstrip("/"))


_LINE = re.compile(rb"^((?:[^ \\]|\\.)+) (.) ?(.*)$", re.S)


class Iso:
    def __init__(self, path):
        self.path = path
        self.files = {}      # iso path -> (byte offset, size)
        out = subprocess.run(["xorriso", "-report_about", "WARNING", "-indev", path, "-find", "/", "-type", "f",
                              "-exec", "report_lba", "--"], capture_output=True, text=True).stdout
        for m in re.finditer(r"^File data lba:\s*(\d+) ,\s*(\d+) ,\s*(\d+) ,\s*(\d+) , '(.*)'$", out, re.M):
            ext, lba, blocks, size, name = int(m[1]), int(m[2]), int(m[3]), int(m[4]), m[5].replace("'\"'\"'", "'")
            if ext == 0:
                self.files[name] = (lba * 2048, size)

    def read(self, name, limit=None):
        off, size = self.files[name]
        with open(self.path, "rb") as f:
            f.seek(off)
            return f.read(size if limit is None else min(size, limit))

    def text(self, name):
        return self.read(name).decode("utf-8", "replace")


class Layer:
    def __init__(self, iso, name):
        self.iso, self.name = iso, name
        self.offset, self.size = iso.files["/casper/%s.squashfs" % name]
        self.entries = {}
        self.dir = None
        self.have = set()

    def load(self):
        p = subprocess.Popen(UNSQ + ["-o", str(self.offset), "-pf", "-", self.iso.path],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        links = []
        E = self.entries
        for line in p.stdout:
            if line.startswith(b"#"):
                if b"START OF DATA" in line:
                    break
                continue
            m = _LINE.match(line.rstrip(b"\n"))
            if not m:
                continue
            name, typ, rest = _unesc(m[1]), m[2].decode(), m[3]
            path = "/" if name == "/" else "/" + name
            if typ == "x":
                if rest.startswith(b"trusted.overlay.opaque=") and path in E:
                    E[path].opaque = True
                continue
            if typ == "L":
                links.append((path, "/" + _unesc(rest)))
                continue
            f = rest.split(b" ", 4)
            try:
                mt, mode, uid, gid = int(f[0]), int(f[1], 8), int(f[2]), int(f[3])
            except (ValueError, IndexError):
                continue
            tail = f[4] if len(f) > 4 else b""
            e = Entry(self.name, typ, mt, mode, uid, gid)
            if typ == "S":
                e.target = tail.decode("utf-8", "surrogateescape")
            elif typ == "R":
                e.size = int(tail.split()[0])
            elif typ == "C":
                e.target = tail.decode()          # "c major minor" for device nodes
            E[path] = e
        p.kill(); p.wait()
        for path, tgt in links:
            if tgt in E:
                E[path] = E[tgt]
        return self

    def is_whiteout(self, e):
        return e.type in "CB" and re.fullmatch(r"(c )?0 0", e.target or "") is not None


class Image:
    """Overlay of several layers. files: path -> Entry (after whiteouts)."""

    def __init__(self, iso, names, workdir):
        self.iso, self.work = iso, workdir
        self.layers = {n: Layer(iso, n).load() for n in names}
        self.order = list(names)
        self.whiteouts = set()
        self.files = self._merge(names)

    def _merge(self, names):
        out = {}
        children = {}
        def drop(path):
            for c in list(children.get(path, ())):
                drop(c)
            children.pop(path, None)
            if path in out:
                del out[path]
                children.get(os.path.dirname(path), set()).discard(path)
        for n in names:
            L = self.layers[n]
            for path, e in L.entries.items():
                if L.is_whiteout(e):
                    self.whiteouts.add(path)
                    drop(path)
                    continue
                old = out.get(path)
                if e.opaque or (old is not None and (old.type == "D") != (e.type == "D")):
                    for c in list(children.get(path, ())):
                        if out[c].layer != n:
                            drop(c)
                out[path] = e
                if path != "/":
                    children.setdefault(os.path.dirname(path), set()).add(path)
        self.children = children
        return out

    # -- path lookup ------------------------------------------------------------------------------------------
    def resolve(self, path, depth=0):
        """Follow symlinks (in every component); returns the final path or None."""
        if depth > 40:
            return None
        parts = [p for p in path.split("/") if p and p != "."]
        cur = ""
        i = 0
        while i < len(parts):
            if parts[i] == "..":
                cur = os.path.dirname(cur) if cur else ""
                cur = "" if cur == "/" else cur
                i += 1
                continue
            nxt = cur + "/" + parts[i]
            e = self.files.get(nxt)
            if e is None:
                return None
            if e.type == "S":
                t = e.target if e.target.startswith("/") else (cur or "") + "/" + e.target
                return self.resolve("/".join([t] + parts[i + 1:]), depth + 1)
            cur = nxt
            i += 1
        return cur or "/"

    def exists(self, path):
        return self.resolve(path) is not None

    def entry(self, path):
        r = self.resolve(path)
        return self.files.get(r) if r else None

    def is_exec(self, path):
        e = self.entry(path)
        return bool(e and e.type == "R" and e.mode & 0o111)

    def listdir(self, path):
        r = self.resolve(path)
        return sorted(os.path.basename(c) for c in self.children.get(r, ())) if r else []

    def walk(self, prefix):
        prefix = prefix.rstrip("/") + "/"
        return [p for p in self.files if p.startswith(prefix)]

    # -- contents ---------------------------------------------------------------------------------------------
    def extract_layer(self, name):
        """Extract one whole layer (used for ours, the only one that is checked completely)."""
        d = os.path.join(self.work, name)
        L = self.layers[name]
        if not os.path.exists(os.path.join(self.work, name + ".done")):
            shutil.rmtree(d, ignore_errors=True)
            # whiteouts are (hard-linked) device nodes: unsquashfs aborts on them without root, so leave them out
            exc = os.path.join(self.work, name + ".exclude")
            with open(exc, "w", encoding="utf-8", errors="surrogateescape") as f:
                f.write("".join(_glob_escape(p) + "\n" for p, e in L.entries.items() if e.type in "CB"))
            r = subprocess.run(UNSQ + ["-o", str(L.offset), "-no-xattrs", "-no-exit-code", "-q", "-n", "-f", "-d", d,
                                       "-exclude-file", exc, self.iso.path], capture_output=True, text=True)
            if "FATAL" in r.stderr:
                raise RuntimeError("unsquashfs: " + r.stderr.strip()[-300:])
            for root, dirs, _ in os.walk(d):          # directories without u+rx would hide files from us
                for x in dirs:
                    p = os.path.join(root, x)
                    if not os.path.islink(p) and not os.access(p, os.R_OK | os.X_OK):
                        os.chmod(p, 0o700)
            open(os.path.join(self.work, name + ".done"), "w").close()
        L.dir = d
        L.have = None        # everything

    def fetch(self, paths):
        """Make the given (resolved, regular) paths readable: extracts them from their layers in one go."""
        need = {}
        for p in paths:
            r = self.resolve(p)
            e = self.files.get(r) if r else None
            if e is None or e.type != "R":
                continue
            L = self.layers[e.layer]
            if L.have is None or r in L.have:
                continue
            need.setdefault(e.layer, set()).add(r)
        for name, ps in need.items():
            L = self.layers[name]
            d = L.dir or os.path.join(self.work, name)
            L.dir = d
            todo = [p for p in ps if not os.path.lexists(d + p)]
            if todo:
                lst = os.path.join(self.work, name + ".list")
                with open(lst, "w", encoding="utf-8", errors="surrogateescape") as f:
                    f.write("".join(_glob_escape(p) + "\n" for p in todo))
                subprocess.run(UNSQ + ["-o", str(L.offset), "-no-xattrs", "-no-exit-code", "-q", "-n", "-f", "-d", d,
                                       "-ef", lst, self.iso.path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            L.have |= ps

    def local(self, path):
        """Host path of a file's contents, or None."""
        r = self.resolve(path)
        e = self.files.get(r) if r else None
        if e is None or e.type != "R":
            return None
        L = self.layers[e.layer]
        if L.have is not None and r not in L.have:
            self.fetch([r])
        p = L.dir + r
        if not os.path.lexists(p):
            return None
        if not os.access(p, os.R_OK):
            os.chmod(p, 0o600)
        return p

    def read(self, path, limit=None):
        p = self.local(path)
        if p is None:
            return None
        with open(p, "rb") as f:
            return f.read() if limit is None else f.read(limit)

    def text(self, path):
        b = self.read(path)
        return None if b is None else b.decode("utf-8", "replace")
