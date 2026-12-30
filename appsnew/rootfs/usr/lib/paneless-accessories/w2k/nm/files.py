"""File Transfer (nmft.dll).

A file is offered first; nothing is sent and nothing is written before the other side has clicked Accept. A received file gets a free name (never one that
exists), is written under a temporary name, compared with the sender's checksum, is not executable, and is opened by a click of its receiver only."""
import asyncio
import datetime
import hashlib
import os
import secrets
import shutil
import subprocess
import time

from . import store
from .tool import People, Tool
from .ui import Fixed, Gdk, GLib, Gtk, S, Status, Strip, choose, menu_help, message, small, tool_window, w2kdlg
from ..common import MenuBuilder, about, help_topics

F = {"m": "nmft"}
CHUNK = 60000
MAX_OPEN = 12                                                           # questions about files at the same time
LARGEST = 1 << 42
MAX_EACH = 6                                                            # and of one person: also those he has taken back, until they are closed here
# What "Open" opens: files that only show or play something. ending -> what the contents must be. Everything else is shown in its folder
ASF, OGG, MP4 = "video/x-ms-asf application/vnd.ms-asf video/x-ms-wmv audio/x-ms-wma", "audio/ogg application/ogg audio/x-vorbis+ogg audio/x-opus+ogg audio/opus audio/x-flac+ogg", "video/mp4 audio/mp4 video/quicktime video/x-m4v audio/x-m4a"
SAFE = {"txt": "text/plain", "log": "text/plain text/x-log", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "bmp": "image/bmp image/x-bmp image/x-ms-bmp", "tif": "image/tiff",
        "tiff": "image/tiff", "webp": "image/webp", "pdf": "application/pdf", "wav": "audio/x-wav audio/wav audio/vnd.wave", "mp3": "audio/mpeg audio/mp3 audio/x-mp3", "flac": "audio/flac audio/x-flac",
        "mid": "audio/midi audio/x-midi", "ogg": OGG, "oga": OGG, "opus": OGG, "m4a": MP4, "mp4": MP4, "m4v": MP4, "mov": MP4, "avi": "video/x-msvideo video/vnd.avi video/avi", "mpg": "video/mpeg", "mpeg": "video/mpeg",
        "mkv": "video/x-matroska application/x-matroska", "webm": "video/webm audio/webm video/x-matroska application/x-matroska", "wmv": ASF, "wma": ASF}
PROGRAM = (b"MZ", b"\x7fELF", b"#!", b"[Desktop Entry]", b"PK\3\4", b"\xd0\xcf\x11\xe0", b"!<arch>")       # also MSI and MSP; no file of the list above begins like that


def viewer(path):
    """the program that shows this file, or None: it is not one of the harmless kinds, or its contents are not what its name says"""
    from gi.repository import Gio
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as f:
            head = f.read(65536)
    except OSError:
        return None
    want = SAFE.get(os.path.splitext(path)[1][1:].lower(), "").split()
    if not want or not head or head.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(PROGRAM):
        return None
    if want[0] == ASF.split()[0] and not head.startswith(b"\x30\x26\xb2\x75"):       # "[Reference]" is a list of addresses that calls itself the same
        return None
    kinds = [Gio.content_type_guess(n, head)[0] for n in (os.path.basename(path), None)]
    if kinds[0] not in want or kinds[1] not in want or "text/plain" in want and b"\0" in head:
        return None
    app = Gio.AppInfo.get_default_for_type(kinds[1], False) or Gio.AppInfo.get_default_for_type(kinds[0], False)
    return None if not app or "wine" in (app.get_commandline() or "").lower() else app


def size_text(n):
    return "%s KB" % format(max(1, -(-n // 1024)) if n else 0, ",")


def reserve(folder, name):
    """a new empty file with that name, or "Copy of ..." / "Copy (2) - ..." -> its path. Never one that exists, never through a link."""
    for i in range(1, 1000):
        n = name if i == 1 else S(2031, name, **F) if i == 2 else S(2032, i - 1, name, **F)
        while len(n.encode()) > 250:
            n = n[:-1]
        p = os.path.join(folder, n)
        try:
            os.close(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o666))
            return p
        except FileExistsError:
            continue
    raise OSError("no free name")


class Incoming:
    """one offered file and its window (310)"""

    def __init__(self, tool, key, who, name, sender, size):
        self.tool, self.key, self.who, self.sender, self.name, self.size = tool, key, who, sender, name, size
        self.state, self.have, self.seq, self.fd, self.tmp, self.path, self.t0 = "ask", 0, 0, None, None, None, 0
        self.sum = hashlib.sha256()
        self.folder = tool.app.set.received()
        p = self.page = w2kdlg().DlgPage("nmft", 310)
        w = self.win = Gtk.Window(title=S(2103, name, **F))
        w.set_icon_name("paneless-nm-files")
        w.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        w.set_resizable(False)
        w.set_position(Gtk.WindowPosition.CENTER)
        w.set_focus_on_map(False)                                       # a key meant for another window never accepts a file
        w.add(p)
        w.connect("realize", lambda x: x.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE | Gdk.WMFunction.MINIMIZE))
        for i, t in ((313, size_text(size)), (314, name), (315, self.folder_text()), (316, sender), (317, S(2104, 0, size, **F))):
            p.text(i, t)
            if i in (314, 315, 316):
                p.w[i].set_ellipsize(3 if i != 315 else 1)
                p.w[i].set_tooltip_text(t)
        r = p.outer[311]._w2k_rect
        p.remove(p.outer[311])
        self.anim = Gtk.DrawingArea()
        self.anim._w2k_rect = r
        self.anim.connect("draw", self.draw)
        p.put(self.anim, *r[:2])
        p.click(320, self.accept)
        p.click(321, self.open)
        p.click(322, self.delete)
        w.connect("delete-event", lambda *_: self.close() or True)
        w.connect("key-press-event", lambda _w, ev: ev.keyval == Gdk.KEY_Escape and (self.close() or True))
        w.show_all()
        p.w[322].grab_focus()

    taken = False                                                       # the user has clicked Accept

    def folder_text(self):
        from paneless_words import places
        return places(self.folder)

    def draw(self, w, cr):
        """a sheet flies from the computer to the folder, as far as the file has come"""
        W = w.get_allocated_width()
        for name, x in (("paneless-netmeeting", 8), ("folder", W - 40)):
            s = Gtk.IconTheme.get_default().load_surface(name, 32, w.get_scale_factor(), None, Gtk.IconLookupFlags.FORCE_SIZE)
            cr.set_source_surface(s, x, 8)
            cr.paint()
        if self.state == "run" and self.size:
            s = Gtk.IconTheme.get_default().load_surface("paneless-nm-files", 32, w.get_scale_factor(), None, Gtk.IconLookupFlags.FORCE_SIZE)
            cr.set_source_surface(s, 44 + int((W - 120) * self.have / self.size), 8)
            cr.paint()
        return True

    def answer(self, k):
        self.tool.say(self.who, self.key[1], k)

    def accept(self):
        if self.state in ("done", "end", "run"):
            return self.close()
        if self.state != "ask":
            return
        while True:
            try:
                os.makedirs(self.folder, exist_ok=True)
                if not os.access(self.folder, os.W_OK):
                    raise OSError
                if shutil.disk_usage(self.folder).free < self.size + (64 << 20):
                    q = 2111
                else:
                    break
            except OSError:
                q = 2110
            if message(self.win, S(301), S(q, self.folder_text(), **F), "warning", ("_Yes", "_No")) != "_Yes":
                return
            d = choose(self.win, "Browse For Folder", folder=True)
            if not d:
                return
            self.folder = d
            self.page.text(315, self.folder_text())
        try:
            self.tmp = os.path.join(self.folder, ".~nm%s.tmp" % secrets.token_hex(6))
            self.fd = os.open(self.tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except OSError:
            self.tmp = None
            return message(self.win, S(301), S(2071, self.folder_text(), **F), "error")
        self.state, self.t0, self.taken = "run", time.monotonic(), True
        self.page.w[320].set_label("Close")
        self.answer("yes")

    def data(self, n, blob):
        if self.state != "run":
            return
        if n != self.seq or not blob or self.have + len(blob) > self.size:
            self.answer("no")
            return self.failed(S(2061, self.name, **F))
        try:
            view = memoryview(blob)
            while view:
                view = view[os.write(self.fd, view):]
        except OSError:
            self.answer("no")
            return self.failed(S(2066, self.size, self.name, **F))
        self.sum.update(blob)
        self.seq += 1
        self.have += len(blob)
        self.show()

    def show(self):
        now = time.monotonic()
        if now - getattr(self, "_t", 0) < 0.1 and self.have < self.size:
            return
        self._t = now
        self.page.text(317, S(2104, self.have, self.size, **F))
        self.page.w[312].set_fraction(self.have / self.size if self.size else 1)
        self.anim.queue_draw()
        if self.have and now - self.t0 > 2 and self.have < self.size:
            left = int((self.size - self.have) * (now - self.t0) / self.have)
            self.page.text(313, S(2107, left // 60 + 1, **F) if left > 90 else S(2106, left, **F))

    def end(self, digest):
        """everything has come: check it, give it its name"""
        if self.state != "run":
            return
        try:
            if self.have != self.size or digest != self.sum.hexdigest():
                raise ValueError
            os.fsync(self.fd)
            os.close(self.fd)
            self.fd = None
            self.path = reserve(self.folder, self.name)
            mode = os.stat(self.path).st_mode & 0o666
            os.chmod(self.tmp, mode)
            os.replace(self.tmp, self.path)                             # over the empty file that reserve() has just made
            self.tmp = None
        except ValueError:
            self.answer("no")
            return self.failed(S(2061, self.name, **F))
        except OSError:
            self.answer("no")
            if self.path:
                try:
                    if not os.path.getsize(self.path):
                        os.remove(self.path)
                except OSError:
                    pass
                self.path = None
            return self.failed(S(2067, self.name, **F))
        self.answer("got")
        self.state = "done"
        self.show()
        self.page.text(313, S(2108, **F))
        self.page.text(314, os.path.basename(self.path))
        self.page.w[320].set_label("Close")
        self.page.sensitive(321, True)
        self.page.w[320].grab_focus()                                   # Enter closes the window, it never deletes
        self.anim.queue_draw()

    def drop(self):
        """nothing stays behind of a file that did not come whole"""
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        if self.tmp:
            try:
                os.remove(self.tmp)
            except OSError:
                pass
            self.tmp = None

    def failed(self, text):
        if self.state in ("done", "end"):
            return
        self.drop()
        self.state = "end"
        self.page.text(313, S(2101, **F) if text is None else text)
        self.page.w[313].set_tooltip_text(text or "")
        self.page.w[320].set_label("Close")
        self.page.sensitive(320, True)
        self.page.sensitive(322, False)
        self.anim.queue_draw()
        if not self.win.get_visible():
            self.gone()

    def open(self):
        if self.state != "done":
            return
        from gi.repository import Gio
        app = viewer(self.path)
        try:
            if app and app.launch([Gio.File.new_for_path(self.path)], None):
                return
        except GLib.Error as e:
            print("open:", e.message)
        self.tool.folder(self.folder)                                   # a program or something unknown: started by nobody but the user himself

    def delete(self):
        """not wanted; stopped; or into the Recycle Bin when it is here already"""
        if self.state in ("ask", "run"):
            self.answer("no")
            self.drop()
        elif self.state == "done" and self.path:
            subprocess.run(["gio", "trash", "--", self.path], stderr=subprocess.DEVNULL)
        self.gone()

    def close(self):
        if self.state == "ask":
            return self.delete()
        if self.state == "run":
            return self.win.hide()                                      # it goes on
        self.gone()

    def gone(self):
        self.drop()
        self.state = "end"
        self.tool.incoming.pop(self.key, None)
        if self.win:
            self.win.destroy()
            self.win = None


class Outgoing:
    """a file of the list, on its way to some of the people"""

    def __init__(self, tool, path):
        st = os.stat(path)
        self.tool, self.path, self.name, self.size, self.mtime, self.id = tool, path, os.path.basename(path), st.st_size, st.st_mtime, secrets.token_hex(4)
        self.status, self.to, self.stop, self.sent = "", {}, False, {}  # to: person -> wait, run, got, no, bad

    def text(self):
        v = list(self.to.values())
        if not v:
            return self.status
        if any(x in ("wait", "run") for x in v):
            return S(2011, **F)
        return S(2012, **F) if self.stop else S(2010, **F) if all(x == "got" for x in v) else S(2013, **F)


class Files(Tool):
    def __init__(self, app):
        super().__init__(app)
        self.rows, self.incoming, self.jobs, self.wait, self.closed = [], {}, 0, {}, False

    @property
    def sending(self):
        return self.jobs > 0

    def busy(self):
        return self.sending or any(x.state == "run" for x in self.incoming.values())

    def say(self, who, i, k, **more):
        self.app.phone.say(dict({"t": "file", "k": k, "id": i}, **more), to=who)

    def build(self):
        w = self.win = tool_window("", "paneless-nm-files")
        w.set_default_size(431, 182)
        w.set_size_request(300, 150)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        w.add(box)
        mb = self.mb = MenuBuilder(w)
        box.pack_start(mb.build([
            ("_File", [("_Add Files...", None, self.add), ("_Remove Files", None, self.remove), "-", ("_Send All", None, self.send_all), ("Send A File", None, self.send_one), ("S_top Sending", None, self.stop), "-",
                       ("_Open Received Folder...", None, lambda: self.folder(self.app.set.received())), ("_Change Folder", None, self.change), "-", ("E_xit", None, self.close_window)]),
            ("_Help", [("_Help Topics", None, lambda: help_topics(w, "nmft")), "-", ("_About File Transfer", None, lambda: about(w, "File Transfer", "paneless-nm-files"))])]), False, False, 0)
        bar = Fixed()
        bar.set_size_request(-1, 48)
        self.b = {k: Strip("nmft-%d" % (180 + i), 44, 34, S(n, **F).replace("...", ""), cb) for i, (k, n, cb) in enumerate((("add", 2050, self.add), ("remove", 2051, self.remove), ("send", 2052, self.send_all),
                                                                                                                ("stop", 2054, self.stop), ("folder", 2055, lambda: self.folder(self.app.set.received()))))}
        for k, x in (("add", 4), ("remove", 52), ("send", 112), ("stop", 160), ("folder", 218)):
            bar.at(self.b[k], x, 7, 44, 34)
        self.to = People(S(2109, **F), pictures=False)
        self.to.set_tooltip_text(S(2058, **F))
        bar.at(self.to, 279, 12, 146, 22)
        box.pack_start(bar, False, False, 0)
        self.store = Gtk.ListStore(object, str, str, str, str)
        tv = self.tv = Gtk.TreeView(model=self.store)
        tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        tv.get_selection().connect("changed", lambda *_: self.look())
        tv.set_enable_search(False)
        for i, (n, wide) in enumerate(((2000, 150), (2001, 80), (2002, 70), (2003, 120))):
            c = Gtk.TreeViewColumn(S(n, **F))
            if not i:
                p = Gtk.CellRendererPixbuf()
                c.pack_start(p, False)
                c.set_cell_data_func(p, lambda _c, r, m, it, *_d: r.set_property("surface", m[it][0]))
            t = Gtk.CellRendererText()
            if i == 1:
                t.set_property("xalign", 1)
            t.set_property("ellipsize", 3)
            c.pack_start(t, True)
            c.add_attribute(t, "text", i + 1)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(wide)
            c.set_resizable(True)
            tv.append_column(c)
        tv.connect("key-press-event", lambda _t, ev: ev.keyval == Gdk.KEY_Delete and (self.remove() or True))
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.add(tv)
        box.pack_start(sw, True, True, 0)
        self.status = Status(panes=(178,), grip=True)
        box.pack_start(self.status, False, False, 0)
        menu_help(mb, self.status, {"File": 2048, "Help": 2049, "Add Files...": 1001, "Remove Files": 1002, "Send All": 1003, "Send A File": 1004, "Stop Sending": 1005, "Open Received Folder...": 1006,
                                    "Change Folder": 1007, "Exit": 1000, "Help Topics": 1200, "About File Transfer": 1201}, "nmft")
        w.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 0)], Gdk.DragAction.COPY)
        w.connect("drag-data-received", lambda _w, _c, _x, _y, d, _i, _t: self.put([p for p in (GLib.filename_from_uri(u)[0] for u in d.get_uris() if u.startswith("file:")) if p]))
        box.show_all()
        self.fill()

    # ---------------------------------------------------------------- the list
    def fill(self):
        if not self.win:
            return
        sel = {self.rows[p.get_indices()[0]] for p in self.tv.get_selection().get_selected_rows()[1] if p.get_indices()[0] < len(self.rows)}
        self.store.clear()
        s = small("nmchat-207", 2)
        from gi.repository import Gio
        for r in self.rows:
            info = Gtk.IconTheme.get_default().lookup_by_gicon_for_scale(Gio.content_type_get_icon(Gio.content_type_guess(r.name, None)[0]), 16, self.win.get_scale_factor(), Gtk.IconLookupFlags.FORCE_SIZE)
            it = self.store.append([info.load_surface(None) if info else s, r.name, size_text(r.size), r.text(), datetime.datetime.fromtimestamp(r.mtime).strftime("%-m/%-d/%Y %-I:%M %p")])
            if r in sel:
                self.tv.get_selection().select_iter(it)
        self.look()

    def look(self):
        if not self.win:
            return
        call = bool(self.app.phone.conf.people)
        sel = bool(self.tv.get_selection().count_selected_rows())
        new = [r for r in self.rows if not r.to]
        run = self.sending
        for k, on in (("remove", sel), ("send", call and bool(new) and not run), ("stop", run)):
            self.b[k].set_sensitive(on)
        for l, on in (("Remove Files", sel), ("Send All", call and bool(new) and not run), ("Send A File", call and sel and not run), ("Stop Sending", run)):
            self.mb.items[l].set_sensitive(on)
        now = next((r for r in self.rows if any(x in ("wait", "run") for x in r.to.values())), None)
        self.status.say(S(2042, now.name, **F) if now else S(2041, **F))
        self.status.say("%d%%" % (100 * max(now.sent.values()) // now.size) if now and now.size and now.sent else "", 0)
        self.status.set_pics([("st-607" if call else "st-608", 0)])

    def add(self):
        got = choose(self.win, S(2020, **F), types=[("All Files  (*.*)", "*.*"), ("Documents  (*.doc;*.txt)", "*.doc;*.txt")], many=True)
        self.put(got)

    def put(self, paths):
        for p in paths:
            try:
                if not os.path.isfile(p) or not os.access(p, os.R_OK):
                    raise OSError
                self.rows.append(Outgoing(self, os.path.realpath(p)))
            except OSError:
                message(self.win, S(301), S(2064, os.path.basename(p), **F), "warning")
        self.fill()

    def picked(self):
        return [self.rows[p.get_indices()[0]] for p in self.tv.get_selection().get_selected_rows()[1]]

    def remove(self):
        out = self.picked()
        for r in out:
            self.cancel(r)
        self.rows = [r for r in self.rows if r not in out]
        self.fill()

    def folder(self, p):
        try:
            os.makedirs(p, exist_ok=True)
        except OSError:
            return message(self.win, S(301), S(2071, p, **F), "warning")
        subprocess.Popen(["xdg-open", p], start_new_session=True)

    def change(self):
        cur = self.app.set.received()
        while True:
            d = choose(self.win, S(2045, cur, **F), folder=True, start=cur)
            if not d:
                return
            if os.access(d, os.W_OK):
                break
            message(self.win, S(301), S(2071, d, **F), "warning")
        self.app.set["folder"] = d
        self.app.set.save()

    # ---------------------------------------------------------------- sending
    def send_all(self):
        self.send([r for r in self.rows if not r.to])

    def send_one(self):
        rows = self.picked()[:1]
        for r in rows:
            if r.to:                                                    # once more: a new line, as the list keeps what was sent
                rows = [Outgoing(self, r.path)]
                self.rows.append(rows[0])
        self.send(rows)

    def send(self, rows):
        ph = self.app.phone
        if not ph.conf.people:
            return message(self.win, S(301), S(2070, **F), "warning")
        to = self.to.get_active_id_()
        people = [to] if to else list(ph.conf.people)
        for r in rows:
            r.to, r.stop, r.sent = {i: "wait" for i in people}, False, {}
        for i in people:                                                # one after the other for each person
            self.jobs += 1
            f = ph.net.go(self.deliver(i, list(rows)))
            f.add_done_callback(lambda _f: ph.post(self.job_over))
        self.fill()

    def job_over(self):
        self.jobs -= 1
        self.fill()

    def mark(self, r, i, state):
        if i in r.to:
            r.to[i] = state
            self.fill()
            if not any(x in ("wait", "run") for x in r.to.values()) and not r.stop and not self.closed:
                bad = [x for x in r.to.values() if x != "got"]
                if bad:
                    GLib.idle_add(lambda: message(self.win if self.shown() else self.app.win, S(301), S(2063 if "no" in bad else 2061, r.name, **F), "warning") and False)

    def progress(self, r, i, n):
        r.sent[i] = n
        self.look()

    async def deliver(self, i, rows):
        """runs in the network thread"""
        ph = self.app.phone
        post, conf = ph.post, ph.conf
        for r in rows:
            key, state = (i, r.id), "bad"
            q = self.wait[key] = asyncio.Queue()
            try:
                if r.stop or i not in conf.people:
                    continue
                await conf.say_wait({"t": "file", "k": "offer", "id": r.id, "name": r.name, "size": r.size}, to=i)
                state = "no"
                if await asyncio.wait_for(q.get(), 1800) != "yes":
                    continue
                state = "bad"
                post(self.mark, r, i, "run")
                h, sent, n, t = hashlib.sha256(), 0, 0, 0
                with open(r.path, "rb") as f:
                    while sent < r.size:
                        b = f.read(min(CHUNK, r.size - sent))
                        if not b:
                            raise OSError("shorter than before")
                        if r.stop or not q.empty() or i not in conf.people:
                            break
                        h.update(b)
                        await conf.say_wait({"t": "file", "k": "data", "id": r.id, "n": n}, b, to=i)
                        n, sent = n + 1, sent + len(b)
                        if time.monotonic() - t > .25:
                            t = time.monotonic()
                            post(self.progress, r, i, sent)
                        await asyncio.sleep(0)
                if sent == r.size and not r.stop:
                    await conf.say_wait({"t": "file", "k": "end", "id": r.id, "sum": h.hexdigest()}, to=i)
                    state = {"got": "got", "no": "no"}.get(await asyncio.wait_for(q.get(), 120), "bad")
                elif not q.empty() and q.get_nowait() == "no":
                    state = "no"
            except (OSError, asyncio.TimeoutError):
                conf.say({"t": "file", "k": "stop", "id": r.id}, to=i)
            finally:
                self.wait.pop(key, None)
                post(self.mark, r, i, state)

    def cancel(self, r):
        if any(x in ("wait", "run") for x in r.to.values()):
            r.stop = True
            for i, x in r.to.items():
                if x in ("wait", "run"):
                    self.say(i, r.id, "stop")
                    self.tell(i, r.id, "stop")

    def tell(self, i, k, what):
        """to the task that waits for this person's answer"""
        def put():
            q = self.wait.get((i, k))
            if q:
                q.put_nowait(what)
        self.app.phone.net.do(put)

    def stop(self):
        for r in self.rows:
            self.cancel(r)
        self.fill()

    # ---------------------------------------------------------------- receiving
    def on_message(self, who, name, h, blob):
        k, i = h.get("k"), h.get("id")
        if not isinstance(i, str) or len(i) > 16 or h.get("to") != self.app.phone.conf.id:
            return
        if k in ("yes", "no", "got"):
            return self.tell(who, i, k)
        key = (who, i)
        x = self.incoming.get(key)
        if k == "offer" and not x:
            size = h.get("size")
            if type(size) is not int or not 0 <= size <= LARGEST:
                return
            there = [y.who for y in self.incoming.values() if y.state in ("ask", "run") or y.state == "end" and not y.taken]
            if len(there) >= MAX_OPEN or there.count(who) >= MAX_EACH:
                return self.say(who, i, "no")
            self.incoming[key] = Incoming(self, key, who, store.file_name(h.get("name", "")), name, size)
        elif not x:
            return
        elif k == "data" and type(h.get("n")) is int:
            x.data(h["n"], blob)
        elif k == "end":
            x.end(str(h.get("sum", "")))
        elif k == "stop":
            x.failed(S(2112, **F))
            if x.state == "end" and x.win and x.seq == 0:
                x.page.sensitive(320, True)

    def meeting_changed(self):
        ph = self.app.phone
        people = ph.conf.people if ph.in_call() else {}
        for key, x in list(self.incoming.items()):
            if key[0] not in people:
                x.failed(S(2102, **F))
        if self.win:
            self.win.set_title(S(1999 if people else 1998, **F))
            if not self.to.fill(dict(people)):
                self.to.set_active(0)
            self.look()

    def gone(self, i):
        for r in self.rows:
            if r.to.get(i) in ("wait", "run"):
                self.tell(i, r.id, "gone")

    def close_window(self):
        if self.sending and self.shown() and message(self.win, S(301), S(2074, **F), "warning", ("_Yes", "_No")) != "_Yes":
            return False
        self.stop()
        super().close_window()
        return None

    def finish(self):
        self.closed = True
        self.stop()
        for x in list(self.incoming.values()):
            if x.state in ("ask", "run"):
                x.answer("no")
            x.gone()
        return super().finish()
