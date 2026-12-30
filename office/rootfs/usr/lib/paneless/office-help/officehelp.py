#!/usr/bin/python3
"""Microsoft Word Help, Microsoft Excel Help, Microsoft PowerPoint Help: the Help window of Office 2000.

  officehelp.py word|excel|powerpoint [TOPIC.htm]      Help of that program
  officehelp.py --from NewHelp0.html                   what LibreOffice wants to show (F1, Help menu, a Help button): bin/xdg-open calls this

The window is Windows Help's own (/usr/local/bin/paneless-help) with Office's tabs: Contents, Answer Wizard, Index.  The topics are in
/usr/share/paneless/office-help/<program> (written by office/tools/make-help.py).  For a window that is still LibreOffice's the article of LibreOffice's help about it
is shown, with a line that says so (packages libreoffice-help-en-us and libreoffice-help-common, MPL 2.0)."""
import html
import html.parser
import importlib.machinery
import importlib.util
import os
import re
import subprocess
import sys
import urllib.parse

sys.dont_write_bytecode = True
_l = importlib.machinery.SourceFileLoader("paneless_help", os.environ.get("PANELESS_HELP_PROGRAM", "/usr/local/bin/paneless-help"))
h = importlib.util.module_from_spec(importlib.util.spec_from_loader("paneless_help", _l))
_l.exec_module(h)
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

WebKit2 = h.WebKit2
WINDOWS = h.SHARE                                       # pictures and the look of the topics are Windows Help's
OURS = os.environ.get("PANELESS_OFFICE_HELP", "/usr/share/paneless/office-help")
LO = "/usr/share/libreoffice/help/"
NAME = {"word": "Microsoft Word", "excel": "Microsoft Excel", "powerpoint": "Microsoft PowerPoint"}
MODULE = {"swriter": "word", "scalc": "excel", "schart": "excel", "simpress": "powerpoint", "sdraw": "powerpoint"}
# F1 in a document, and the Help menu: no article of LibreOffice's, but the first page of ours
FIRST = re.compile(r"\.uno:HelpIndex|index|start|.*(_HID_EDIT_WIN|_WIN_GRIDWIN|HID_SDDRAWVIEWSHELL|HID_SDSLIDEVIEWSHELL|HID_SDOUTLINEVIEWSHELL|HID_SDNOTESVIEWSHELL|VIEWSHELL|_WIN_DOCUMENT)$")
SKIP = set("a an and are be can do does how i in is it me my of on or the this to use want what when where which with you your would like please make get about from for into".split())

_icon = h.icon


def icon(name, hot=False, sub="tb"):
    keep, h.SHARE = h.SHARE, WINDOWS
    try:
        return _icon(name, hot, sub)
    finally:
        h.SHARE = keep


h.icon = icon


def words(text):
    """a question, cut down to what can be found: "How do I print slides?" -> print slide"""
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w not in SKIP and len(w) > 1:
            out.append(re.sub(r"(ies|ing|ed|es|s)$", "", w) if len(w) > 4 else w)
    return out


class Page(html.parser.HTMLParser):
    """an article as a tree: [tag, attributes, children]"""
    VOID = {"br", "img", "hr", "meta", "link", "input", "col", "source", "wbr", "base"}

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.root = ["", {}, []]
        self.open = [self.root]
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        e = [tag, dict(attrs), []]
        self.open[-1][2].append(e)
        if tag not in self.VOID:
            self.open.append(e)

    def handle_startendtag(self, tag, attrs):
        self.open[-1][2].append([tag, dict(attrs), []])

    def handle_endtag(self, tag):
        if tag in [e[0] for e in self.open]:
            while self.open.pop()[0] != tag:
                pass

    def handle_data(self, d):
        self.open[-1][2].append(d)

    def find(self, name, e=None):
        for c in (e or self.root)[2]:
            if isinstance(c, list):
                got = c if c[1].get("id") == name else self.find(name, c)
                if got:
                    return got
        return None


MODULES = {"swriter": "WRITER", "scalc": "CALC", "schart": "CHART", "simpress": "IMPRESS", "sdraw": "DRAW", "smath": "MATH"}


def write(e, mine):
    """the tree as text again: of parts that differ by program and system the right one (LibreOffice's page has a script for that), and without what is wrong here:
    where a command is in LibreOffice's menus ("howtoget"), its buttons, films, scripts"""
    if isinstance(e, str):
        return html.escape(e, quote=False)
    tag, a, kids = e
    c = (a.get("class") or "").split()
    if tag in ("script", "noscript", "video", "iframe", "object", "button", "meta", "aside", "footer") or {"howtoget", "noteicon"} & set(c):
        return ""
    if tag == "img" and re.match(r"media/(icon-themes|navigation)", a.get("src") or ""):
        return ""
    if c and c[0].startswith("switch"):
        parts = [k for k in kids if isinstance(k, list)]
        kids = [k for k in parts if (k[1].get("class") or "") in mine] or [k for k in parts if (k[1].get("id") or "").startswith("default")]
    to = a.get("href") or ""
    if tag == "a" and to and not re.match(r"\w+:", to):          # WebKit does not follow a file link of a page that was given to it as text
        a = dict(a, href="article:" + to.partition("?")[0].removeprefix("en-US/") + to[to.find("#"):] * ("?" in to and "#" in to))
    keep = "".join(' %s="%s"' % (k, html.escape(v or "")) for k, v in a.items() if k in ("id", "class", "href", "src", "alt", "colspan", "rowspan", "start"))
    if tag in Page.VOID:
        return "<%s%s>" % (tag, keep)
    return "<%s%s>%s</%s>" % (tag, keep, "".join(write(k, mine) for k in kids), tag) if tag else "".join(write(k, mine) for k in kids)


def article(path, app):
    """an article of LibreOffice's help, without the frame it has in a browser"""
    with open(os.path.join(LO, "en-US", path), encoding="utf-8") as f:
        t = f.read()
    m = re.search(r"<title>(.*?)</title>", t, re.S)
    title = html.unescape(m.group(1)).strip() if m else ""
    top = Page(t).find("DisplayArea")
    if top is None:
        raise ValueError(path)
    t = write(top, {MODULES.get(path.split("/")[1], {"word": "WRITER", "excel": "CALC", "powerpoint": "IMPRESS"}[app]), "UNIX"})
    word = NAME[app].partition(" ")[2]
    note = ('<p class="source">This topic is from the help of LibreOffice, which does the work in this window. Its menus can have other names than those of %s. '
            "Copyright LibreOffice contributors; Mozilla Public License 2.0.</p>") % word
    css = GLib.filename_to_uri(os.path.join(WINDOWS, "topics", "w2khelp.css"))
    return title, """<!DOCTYPE html><html><head><meta charset="utf-8"><base href="%s"><link rel="stylesheet" href="%s"><style>
h1 a, h2 a, h3 a { color: inherit !important; text-decoration: none; } h3, h4 { font-size: 8pt; margin: 10px 0 4px 0; } td, th { font-size: 8pt; vertical-align: top; text-align: left; padding: 1px 8px 2px 0; }
.emph, .menuitem, .widget, .keycode { font-weight: bold; } .notetext { margin-left: 16px; } .input, .literal, code, pre { font-family: "Courier New", monospace; }
.source { border-top: 1px solid #808080; margin-top: 16px; padding-top: 6px; font-size: 7pt; } img { max-width: 100%%; }
</style></head><body>%s%s</body></html>""" % (GLib.filename_to_uri(LO), css, t, note)


def place(target):
    """LibreOffice's name for a place in its windows -> the file of the article about it, or None"""
    try:
        with open(LO + "hid2file.js", encoding="utf-8") as f:
            t = f.read()
    except OSError:
        return None
    for k in (target, target.rpartition("/")[0] + "/@@nowidget@@"):
        m = re.search(r"^'%s':'text/([^'#]*)(#[^']*)?'" % re.escape(k), t, re.M)
        if m and re.search(r"main0\d+\.html$|05/(new_help|err_html)\.html$", m.group(1)) is None and os.path.isfile(LO + "en-US/text/" + m.group(1)):
            return "lo:text/" + m.group(1) + (m.group(2) or "")
    return None


def open_program():
    """the Office window that lies on top: an equation, a window without a document"""
    def ask(*a):
        try:
            return subprocess.run(("xprop",) + a, capture_output=True, text=True, timeout=5).stdout
        except (OSError, subprocess.TimeoutExpired):
            return ""
    for w in re.findall(r"0x[0-9a-f]+", ask("-root", "_NET_CLIENT_LIST_STACKING"))[::-1]:
        t = ask("-id", w, "_NET_WM_NAME", "WM_CLASS")
        if "soffice" in t.lower():
            for app, n in NAME.items():
                if n in t:
                    return app
    return {"word": "word", "excel": "excel", "powerpoint": "powerpoint"}.get(os.environ.get("PANELESS_OFFICE_APP"), "word")


def wanted(url):
    """(program, topic) from the page LibreOffice wrote; the page is taken away again (its folder lies in My Documents)"""
    path = GLib.filename_from_uri(url)[0] if url.startswith("file:") else url
    try:
        with open(path, encoding="utf-8") as f:
            t = f.read()
    except OSError:
        return open_program(), "start.htm"
    folder = os.path.dirname(path)
    if re.fullmatch(r"lu\w+\.tmp", os.path.basename(folder)) and folder.startswith(os.path.expanduser("~/")) and all(re.fullmatch(r"NewHelp\d+\.html", x) for x in os.listdir(folder)):
        try:
            for x in os.listdir(folder):
                os.unlink(os.path.join(folder, x))
            os.rmdir(folder)
        except OSError:
            pass
    m = re.search(r"[?&]Target=([^&'\"]*)", t)
    module, _, target = urllib.parse.unquote(m.group(1) if m else "").partition("/")
    app = MODULE.get(module) or open_program()
    if module == "smath":
        return app, "equation.htm" if app == "word" else place(target) or "start.htm"
    return app, "start.htm" if not target or FIRST.fullmatch(target) else place(target) or "start.htm"


class OfficeHelp(h.HelpWindow):
    def __init__(self, app, start):
        self.app, self.f_cur, self.mark = app, Gtk.Entry(), ""
        super().__init__(start)
        if self.web:
            self.web.connect("load-changed", self.loaded)
        self.set_title(NAME[app] + " Help")
        self.set_default_size(612, 463)
        self.paned.set_position(248)

    def loaded(self, _view, event):
        """down to the paragraph about the field that Help was asked for"""
        if event == WebKit2.LoadEvent.FINISHED and self.mark:
            self.scroll(self.mark)
            self.mark = ""

    def scroll(self, mark):
        self.web.evaluate_javascript("var e=document.getElementById('%s'); e && e.scrollIntoView()" % re.sub(r"\W", "", mark), -1, None, None, None, None)

    # small buttons without words, as in Office
    def tool(self, name, label, cb):
        b = super().tool(name, label, cb)
        b.lab.set_no_show_all(True)
        b.lab.hide()
        b.set_size_request(29, 27)
        b.set_tooltip_text(label.replace("_", ""))
        return b

    def build_toolbar(self):
        bar = Gtk.Box(spacing=0)
        bar.get_style_context().add_class("paneless-hh-toolbar")
        self.b_hide = self.tool("show", "Hide", self.on_hide)
        self.b_back = self.tool("back", "Back", lambda *_: self.go(-1))
        self.b_fwd = self.tool("forward", "Forward", lambda *_: self.go(1))
        self.b_print = self.tool("print", "Print...", lambda *_: self.print_topic())
        self.b_opt = self.tool("options", "Options", self.on_options)
        for b in (self.b_hide, self.b_back, self.b_fwd, self.b_print, self.b_opt):
            bar.pack_start(b, False, False, 0)
        return bar

    def on_hide(self, *a):
        super().on_hide(*a)
        self.b_hide.set_tooltip_text(self.b_hide.lab.get_text())

    def build_nav(self):
        box = super().build_nav()                               # Contents, Index, Search, Favorites of Windows Help
        nb = self.notebook
        index, search = nb.get_nth_page(1), nb.get_nth_page(2)
        for p in (nb.get_nth_page(3), search, index):
            nb.detach_tab(p) if hasattr(nb, "detach_tab") else nb.remove(p)
        self.f_cur = Gtk.Entry()
        for page, text in ((self.build_wizard(), "_Answer Wizard"), (self.build_keywords(), "_Index")):
            lab = h.mnemonic(text)
            lab.set_halign(Gtk.Align.START)
            nb.append_page(page, lab)
        return box

    @staticmethod
    def label(text, target):
        lab = Gtk.Label.new_with_mnemonic(text)
        lab.set_xalign(0)
        lab.set_mnemonic_widget(target)
        return lab

    def topic_list(self):
        store = Gtk.ListStore(str, str)
        tv = Gtk.TreeView(model=store)
        tv.set_headers_visible(False)
        tv.set_enable_search(False)
        tv.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererText(), text=0))
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.add(tv)
        return store, tv, sw

    def pick(self, sel):
        m, it = sel.get_selected()
        if it:
            self.open_topic(m[it][1])

    def build_wizard(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, border_width=8)
        self.ask = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False, left_margin=2, right_margin=2)
        self.ask.get_buffer().set_text("Type your question here and then click Search.")
        self.ask.connect("focus-in-event", lambda w, _e: GLib.idle_add(lambda: w.emit("select-all", True) and False) and False)
        self.ask.connect("key-press-event", lambda _w, e: e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and (self.search() or True))
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(self.ask)
        sw.set_size_request(-1, 52)
        go = Gtk.Button.new_with_mnemonic("_Search")
        go.set_halign(Gtk.Align.END)
        go.set_size_request(75, 23)
        go.connect("clicked", self.search)
        self.found, tv, lst = self.topic_list()
        tv.get_selection().connect("changed", self.pick)
        for w, e in ((self.label("_What would you like to do?", self.ask), False), (sw, False), (go, False),
                     (self.label("Select _topic to display:", tv), False), (lst, True)):
            box.pack_start(w, e, e, 0)
        self.found_view = tv
        return box

    def search(self, *_):
        b = self.ask.get_buffer()
        ws = words(b.get_text(b.get_start_iter(), b.get_end_iter(), False))
        hits = []
        for fn, t in self.topics.items():
            title, keys, body = t["title"].lower(), " ".join(t["keywords"]).lower(), t["text"].lower()
            n = sum(12 * (w in title) + 5 * (w in keys) + min(3, body.count(w)) for w in ws)
            m = sum(w in title or w in keys or w in body for w in ws)
            if m and m * 2 >= len(ws) and fn != "start.htm":
                hits.append((-m, -n, t["title"], fn))
        self.found.clear()
        for _m, _n, title, fn in sorted(hits)[:20]:
            self.found.append([title, fn])
        if hits:
            self.found_view.get_selection().select_path(0)
        else:
            self.found.append(["No topics were found. Try other words.", ""])

    def build_keywords(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, border_width=8)
        self.keys = Gtk.Entry()
        row = Gtk.Box(spacing=6)
        go, off = Gtk.Button.new_with_mnemonic("_Search"), Gtk.Button.new_with_mnemonic("C_lear")
        for b in (off, go):
            b.set_size_request(75, 23)
            row.pack_end(b, False, False, 0)
        words_, tv, lst = self.topic_list()
        self.words_of = {}
        for fn, t in self.topics.items():
            for k in t["keywords"]:
                self.words_of.setdefault(k, []).append(fn)
        for k in sorted(self.words_of, key=str.lower):
            words_.append([k, k])
        self.chosen, tv2, lst2 = self.topic_list()
        self.count = self.label("", tv2)
        self.tell_count(0)

        def jump(e):
            last = e.get_text().rpartition(";")[2].strip().lower()
            for r in words_:
                if last and r[0].lower().startswith(last):
                    tv.scroll_to_cell(r.path, None, True, 0, 0)
                    tv.get_selection().select_path(r.path)
                    return

        def take(_t, path, _c):
            old = [x.strip() for x in self.keys.get_text().split(";")[:-1] if x.strip()]
            self.keys.set_text("; ".join(old + [words_[path][0]]) + "; ")
            self.keys.set_position(-1)
            self.by_keys()

        def clear(*_):
            self.keys.set_text("")
            self.chosen.clear()
            self.tell_count(0)
            tv.get_selection().unselect_all()
        self.keys.connect("changed", jump)
        self.keys.connect("activate", self.by_keys)
        go.connect("clicked", self.by_keys)
        off.connect("clicked", clear)
        tv.connect("row-activated", take)
        tv2.get_selection().connect("changed", self.pick)
        for w, e in ((self.label("1. Type _keywords", self.keys), False), (self.keys, False), (row, False), (self.label("2. _Or choose keywords", tv), False), (lst, True),
                     (self.count, False), (lst2, True)):
            box.pack_start(w, e, e, 0)
        return box

    def tell_count(self, n):
        self.count.set_text_with_mnemonic("3. Choose a topi_c (%d found)" % n)

    def by_keys(self, *_):
        ks = [k.strip().lower() for k in self.keys.get_text().split(";") if k.strip()]
        out = [(t["title"], fn) for fn, t in self.topics.items() if ks and all(any(k in x.lower() for x in t["keywords"]) for k in ks)]
        self.chosen.clear()
        for x in sorted(out):
            self.chosen.append(list(x))
        self.tell_count(len(out))

    # topics of ours and articles of LibreOffice's
    def open_topic(self, fn, from_tree=False, record=True):
        if not fn.startswith("lo:"):
            if fn:
                super().open_topic(fn, from_tree, record)
            return
        name, _, mark = fn[3:].partition("#")
        try:
            title, page = article(name, self.app)
        except (OSError, ValueError):
            return
        if record:
            self.topics.setdefault(fn, {"title": title, "text": "", "keywords": []})
            self._push(fn)
        else:
            self.current = fn
            self.update_nav()
        if self.web:
            self.mark = mark
            self.web.load_html(page, GLib.filename_to_uri(LO) + "en-US/" + name)
        else:
            self.text.show_html(LO, page)
        self.tree.get_selection().unselect_all()

    def on_policy(self, view, decision, kind):
        if kind == WebKit2.PolicyDecisionType.NAVIGATION_ACTION:
            uri = decision.get_navigation_action().get_request().get_uri()
            if uri.startswith("article:"):
                decision.ignore()
                p, _, mark = urllib.parse.unquote(uri[8:]).partition("#")
                if p:
                    self.open_topic("lo:" + p + ("#" + mark if mark else ""))
                elif mark:
                    self.scroll(mark)
                return True
            if uri.startswith(GLib.filename_to_uri(LO)):
                return False
        return super().on_policy(view, decision, kind)


class Program(Gtk.Application):
    """one window for each program, as Office has it"""
    def __init__(self, app):
        super().__init__(application_id="org.paneless.OfficeHelp." + app, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.app, self.win = app, None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        p = Gtk.CssProvider()
        p.load_from_data(h.CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def with_office(self):
        """the window goes when Office goes"""
        for p in filter(str.isdigit, os.listdir("/proc")):
            try:
                with open("/proc/%s/comm" % p) as f:
                    if f.read().strip() == "soffice.bin" and os.stat("/proc/" + p).st_uid == os.getuid():
                        self.office = os.pidfd_open(int(p))
                        GLib.unix_fd_add_full(GLib.PRIORITY_DEFAULT, self.office, GLib.IOCondition.IN, lambda *_: self.quit() and False)
                        return
            except OSError:
                pass

    def do_command_line(self, line):
        start = line.get_arguments()[-1]
        if self.win is None:
            self.win = OfficeHelp(self.app, start)
            self.win.set_application(self)
            self.win.connect("destroy", lambda *_: self.quit())
            self.with_office()
            self.win.show_all()
            self.win.tree.grab_focus() if self.win.tree.get_selection().get_selected()[1] else (self.win.web or self.win.text).grab_focus()
        elif start != self.win.current:
            self.win.open_topic(start)
        try:
            import gi
            gi.require_version("GdkX11", "3.0")
            from gi.repository import GdkX11
            self.win.present_with_time(GdkX11.x11_get_server_time(self.win.get_window()))
        except (ImportError, ValueError, TypeError):
            self.win.present()
        return 0


def main(argv):
    if len(argv) > 2 and argv[1] == "--from":
        app, start = wanted(argv[2])
    elif len(argv) > 1 and argv[1] in NAME:
        app, start = argv[1], argv[2] if len(argv) > 2 else "start.htm"
    else:
        print(__doc__)
        return 2
    h.SHARE = os.path.join(OURS, app)
    h.TOPICS = os.path.join(h.SHARE, "topics")
    if not start.startswith("lo:") and not os.path.isfile(os.path.join(h.TOPICS, start)):
        start = "start.htm"
    GLib.set_prgname("hh")
    return Program(app).run([argv[0], start])


if __name__ == "__main__":
    sys.exit(main(sys.argv))
