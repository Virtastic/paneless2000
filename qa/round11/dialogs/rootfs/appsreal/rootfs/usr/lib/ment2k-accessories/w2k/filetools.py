"""Files for the MENT2K accessories: text encodings, safe saving, the Win2K Open/Save dialogs with extra fields, dropped files,
window positions. Imports nothing heavy, so Notepad can use it at start."""
import errno
import os
import stat
import sys
import tempfile

from gi.repository import Gdk, Gio, GLib, GObject, Gtk

HELPER = "/usr/local/lib/ment2k/filedlg/ment2k-filedlg"
# "ANSI" is the system's own character set. Here that is UTF-8, so nothing typed is ever lost; a file that is not valid
# UTF-8 is read as Windows-1252 and goes back the same way.
ENCODINGS = (("ansi", "ANSI"), ("utf-16-le", "Unicode"), ("utf-16-be", "Unicode big endian"), ("utf-8-sig", "UTF-8"))



def _shellns():
    """Explorer's own names for places, or None on a system without it"""
    if "/usr/lib/ment2k-explorer" not in sys.path:
        sys.path.append("/usr/lib/ment2k-explorer")
    try:
        import shellns
        return shellns
    except Exception:
        return None


def shown_path(path):
    """/home/user/a.txt as Explorer shows it: C:\\Documents and Settings\\user\\a.txt"""
    path = os.path.abspath(path)
    try:
        return _shellns().to_win(path) or path
    except Exception:
        return "C:" + path.replace("/", "\\")


def real_path(text):
    """a typed or shown path -> the real one; a path with / passes through"""
    text = text.strip()
    if not text or text.startswith("/"):
        return text
    try:
        return _shellns().from_win(text) or text
    except Exception:
        return text[2:].replace("\\", "/") if text[:2].upper() == "C:" else text


# ---------------------------------------------------------------- text
def decode_text(raw):
    """bytes -> (text, encoding key, line ending). The line ending is "\\r\\n", "\\n", "\\r", or None when the file mixes them;
    then the text keeps them as they are, else every line ends with "\\n"."""
    enc = None
    for bom, key, codec in ((b"\xff\xfe", "utf-16-le", "utf-16-le"), (b"\xfe\xff", "utf-16-be", "utf-16-be"),
                            (b"\xef\xbb\xbf", "utf-8-sig", "utf-8")):
        if raw.startswith(bom):
            enc, text = key, raw[len(bom):].decode(codec, "surrogatepass" if codec == "utf-8" else "replace")
            break
    if enc is None and len(raw) > 3 and len(raw) % 2 == 0:       # Unicode without its mark, as IsTextUnicode finds it
        part = raw[:4096]
        if part[1::2].count(0) > len(part) * 0.35 and not part[::2].count(0):
            enc, text = "utf-16-le", raw.decode("utf-16-le", "replace")
    if enc is None:
        try:
            enc, text = "ansi", raw.decode("utf-8")
        except UnicodeDecodeError:
            enc, text = "cp1252", "".join(chr(b) if b in (0x81, 0x8d, 0x8f, 0x90, 0x9d) else bytes((b,)).decode("cp1252")
                                          for b in raw) if any(b in raw for b in b"\x81\x8d\x8f\x90\x9d") else raw.decode("cp1252")
    crlf = text.count("\r\n")
    lf, cr = text.count("\n") - crlf, text.count("\r") - crlf
    kinds = [e for e, n in (("\r\n", crlf), ("\n", lf), ("\r", cr)) if n]
    eol = kinds[0] if len(kinds) == 1 else None if kinds else "\r\n"
    if eol and eol != "\n":
        text = text.replace(eol, "\n")
    return text, enc, eol


def encode_text(text, enc, eol):
    """The opposite of decode_text."""
    if eol and eol != "\n":
        text = text.replace("\n", eol)
    if enc == "cp1252":
        try:
            return text.encode("latin-1") if all(ord(c) < 128 for c in text) else b"".join(
                bytes((ord(c),)) if ord(c) in (0x81, 0x8d, 0x8f, 0x90, 0x9d) else c.encode("cp1252") for c in text)
        except UnicodeEncodeError:
            enc = "ansi"                        # a character Windows-1252 does not have: keep it, in the system's own set
    return {"utf-16-le": b"\xff\xfe", "utf-16-be": b"\xfe\xff", "utf-8-sig": b"\xef\xbb\xbf"}.get(enc, b"") + \
        text.encode({"ansi": "utf-8", "utf-8-sig": "utf-8"}.get(enc, enc), "surrogatepass")


# ---------------------------------------------------------------- saving
def read_only(path):
    return os.path.exists(path) and not os.access(path, os.W_OK)


def write_file(path, data):
    """Write data (bytes, or a function that is given the open file) to path. A file marked read-only is refused; a full disk or
    any other error leaves the old file as it was; permissions, links and the owner stay."""
    path = os.path.realpath(path)
    if read_only(path):
        raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), path)
    put = data if callable(data) else lambda f: f.write(data)
    st = os.stat(path) if os.path.exists(path) else None
    if st is not None and not stat.S_ISREG(st.st_mode):
        with open(path, "wb") as f:             # a device or a pipe
            put(f)
        return
    folder = os.path.dirname(path)
    if (st is None or (st.st_uid == os.getuid() and st.st_nlink == 1)) and os.access(folder, os.W_OK):
        fd, tmp = tempfile.mkstemp(prefix=".~", dir=folder)
        try:
            with os.fdopen(fd, "wb") as f:
                put(f)
                f.flush()
                os.fsync(f.fileno())
            if st is not None:
                os.chmod(tmp, stat.S_IMODE(st.st_mode))
                try:
                    if os.stat(tmp).st_gid != st.st_gid:
                        os.chown(tmp, -1, st.st_gid)
                    for a in os.listxattr(path):
                        os.setxattr(tmp, a, os.getxattr(path, a))
                except OSError:
                    pass
            else:
                um = os.umask(0)
                os.umask(um)
                os.chmod(tmp, 0o666 & ~um)
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return
    with open(path, "rb") as f:                 # someone else's file, or one with several names: write into it
        old = f.read()
    try:
        with open(path, "r+b") as f:
            f.truncate()
            put(f)
    except BaseException:
        with open(path, "r+b") as f:
            f.truncate()
            f.write(old)
        raise


# ---------------------------------------------------------------- Open and Save As
class Answer:
    def __init__(self, path, index, choices):
        self.path, self.index, self.choices = path, index, choices


def file_dialog(parent, save, filters, title=None, folder=None, name=None, current=0, choices=(), confirm=True):
    """The Win2K common dialog. filters: [(name, [patterns])]; choices: [(id, label, default, [(key, text)])] are fields below
    "Save as type" (no list = a check box). Returns an Answer or None. Without the MENT2K helper GTK's own dialog is shown."""
    title = title or ("Save As" if save else "Open")
    if not folder or not os.path.isdir(folder):
        folder = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or GLib.get_home_dir()
    if os.access(HELPER, os.X_OK) and not os.environ.get("MENT2K_REAL_FILECHOOSER"):
        argv = [HELPER, "--mode", "save" if save else "open", "--title", title, "--folder", folder, "--current-filter", str(current)]
        win = parent.get_window() if parent else None
        if win is not None and hasattr(win, "get_xid"):
            argv += ["--parent", "x11:%x" % win.get_xid()]
        if name and (save or "*" in name):                     # Open can start with a pattern ("*.txt"), as Notepad's does
            argv += ["--name", name]
        if not confirm:
            argv.append("--no-overwrite-confirm")
        for n, pats in filters:
            argv += ["--filter-variant", GLib.Variant("(sa(us))", (n, [(0, p) for p in pats])).print_(False)]
        for cid, label, default, items in choices:
            argv += ["--choice", "\t".join([cid, label, default] + ["%s=%s" % i for i in items])]
        out = run_modal(argv)
        if out is None or out[:1] != ["OK"]:
            return None
        ans = Answer(None, current, {c[0]: c[2] for c in choices})
        for line in out[1:]:
            if line.startswith("URI ") and ans.path is None:
                ans.path = Gio.File.new_for_uri(line[4:]).get_path()
            elif line.startswith("FILTER "):
                ans.index = int(line[7:])
            elif line.startswith("CHOICE "):
                k, _, v = line[7:].partition("\t")
                ans.choices[k] = v
        return ans if ans.path else None
    d = Gtk.FileChooserDialog(title=title, transient_for=parent,
                              action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN)
    d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "_Save" if save else "_Open", Gtk.ResponseType.ACCEPT)
    fl = []
    for n, pats in filters:
        f = Gtk.FileFilter()
        f.set_name(n)
        for p in pats:
            f.add_pattern(p)
            f.add_pattern(p.upper())
        d.add_filter(f)
        fl.append(f)
    d.set_filter(fl[current])
    d.set_current_folder(folder)
    if save:
        d.set_do_overwrite_confirmation(confirm)
        if name:
            d.set_current_name(name)
    for cid, label, default, items in choices:
        d.add_choice(cid, label, [k for k, _ in items] or None, [t for _, t in items] or None)
        d.set_choice(cid, default)
    r, ans = d.run(), None
    if r == Gtk.ResponseType.ACCEPT and d.get_filename():
        ans = Answer(d.get_filename(), fl.index(d.get_filter()), {c[0]: d.get_choice(c[0]) for c in choices})
    d.destroy()
    return ans


def run_modal(argv):
    """Run a dialog program; this program's own windows take no input meanwhile. Returns its output lines, or None."""
    guard = Gtk.Invisible()
    guard.show()
    guard.grab_add()
    loop, res = GLib.MainLoop(), []
    try:
        p = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_PIPE)
    except GLib.Error:
        guard.grab_remove()
        return None

    def done(proc, r):
        try:
            res.append(proc.communicate_utf8_finish(r)[1])
        except GLib.Error:
            pass
        loop.quit()
    p.communicate_utf8_async(None, None, done)
    loop.run()
    guard.grab_remove()
    guard.destroy()
    return res[0].split("\n") if res and res[0] else None


# ---------------------------------------------------------------- dropped files
def accept_files(widget, opened):
    """A file dropped on the window is opened, like WM_DROPFILES; dropped text still goes to a text view."""
    def got(w, ctx, x, y, sel, info, t):
        uris = sel.get_uris()
        if not uris:
            return
        GObject.signal_stop_emission_by_name(w, "drag-data-received")
        Gtk.drag_finish(ctx, True, False, t)
        path = Gio.File.new_for_uri(uris[0]).get_path()
        if path:
            GLib.idle_add(lambda: opened(path) and False)
    if isinstance(widget, Gtk.TextView):
        tl = widget.drag_dest_get_target_list() or Gtk.TargetList.new([])
        tl.add_uri_targets(0)
        widget.drag_dest_set_target_list(tl)

        def drop(w, ctx, x, y, t):                               # GtkTextView would ask for text first
            uri = next((a for a in ctx.list_targets() if a.name() == "text/uri-list"), None)
            if uri is None:
                return False
            w.drag_get_data(ctx, uri, t)
            GObject.signal_stop_emission_by_name(w, "drag-drop")
            return True
        widget.connect("drag-drop", drop)
    else:
        widget.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY | Gdk.DragAction.MOVE | Gdk.DragAction.LINK)
        widget.drag_dest_add_uri_targets()
    widget.connect("drag-data-received", got)


# ---------------------------------------------------------------- window place
def remember_place(win, sec):
    """Write size, position and "maximized" into a settings section (not while minimized)."""
    mx = bool(win.is_maximized())
    sec["maximized"] = "1" if mx else "0"
    if not mx:
        (w, h), (x, y) = win.get_size(), win.get_position()
        sec["width"], sec["height"], sec["x"], sec["y"] = str(w), str(h), str(x), str(y)


def restore_place(win, sec, w, h):
    """Size and position of the last run, if that place is still on a screen."""
    def num(k, d):
        try:
            return int(sec.get(k, d))
        except (TypeError, ValueError):
            return d
    win.set_default_size(max(60, num("width", w)), max(40, num("height", h)))
    x, y = num("x", None), num("y", None)
    if x is not None and y is not None:
        disp = Gdk.Display.get_default()
        for i in range(disp.get_n_monitors()):
            g = disp.get_monitor(i).get_workarea()
            if g.x - 8 <= x < g.x + g.width - 60 and g.y - 8 <= y < g.y + g.height - 30:
                win.move(x, y)
                break
    if sec.get("maximized") == "1":
        win.maximize()


__all__ = ["decode_text", "encode_text", "ENCODINGS", "write_file", "read_only", "file_dialog", "accept_files", "remember_place",
           "restore_place"]
