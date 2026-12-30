"""The windows of the Briefcase (syncui.dll): Welcome, Update with its arrows and their right-click menu, Add, the progress box, the Update Status and
Update Info pages, and what Explorer calls. The work is done by briefcase.py in a thread of its own."""
import os
import re
import threading
import time
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
import cairo
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo
import pages
pages.load()
import cplbase
import w2kdlg
from w2kdlg import DlgPage, S
import briefcase as B
import shellns as ns
from fileops import msgbox, OK, YES, NO, YESALL, CANCEL

M = 'syncui'
SIDE = {B.SAME: 11274, B.MOD: 11273, B.NEW: 11275, B.GONE: 11282, B.NONE: 11281, B.AWAY: 11276}
WORD = {B.RIGHT: 11265, B.LEFT: 11265, B.SKIP: 11266, B.BOTH: 11267, B.DEL_R: 11279, B.DEL_L: 11279, B.KEEP: 11280, B.OK: 11269, B.NOTHERE: 11266}
GLYPH = {B.RIGHT: 0, B.LEFT: 1, B.SKIP: 2, B.BOTH: 3, B.OK: 6, B.DEL_R: 7, B.DEL_L: 7, B.KEEP: 2, B.NOTHERE: 2}
STATUS = {'orphan': 11271, 'sub': 11272, 'ok': 11269, 'update': 11270, 'away': 11276}
ROW, NAME_W, MID = 50, 96, 64


def s(n, *values):
    t = S(M, n)                                                                 # in one go: a file may be called "%41.txt"
    return re.sub(r'%(?:(\d)(?:!d!)?|s)', lambda m: str(values[int(m[1] or 1) - 1]) if values and int(m[1] or 1) <= len(values) else m[0], t)


def label(path):
    """the name as the folder windows show it: the ending only when Folder Options say so (syncui asks for SHGFI_DISPLAYNAME)"""
    import exts
    import model
    import openlist
    name = os.path.basename(path)
    if not model.HIDE_EXT or '.' not in name.strip('.') or os.path.isdir(path):
        return name
    ct = ns.file_type(Gio.content_type_guess(name, None)[0], name)
    base, ext = name.rsplit('.', 1)
    return name if not base or len(ext) > 8 or exts.shown(ct, name) or openlist.always_ext(ct) else base


def say(win, number, *values, title=10257, icon='dialog-warning'):
    more = {4353: 4354, 4357: 4358, 4361: 4362}
    n = {4352: 4353, 4356: 4357, 4360: 4361}.get(number, number)
    msgbox(win, s(title) if isinstance(title, int) else title, s(n, *values) + (s(more[n]) if n in more else ''), icon)


def word(p, action=None):
    a = action or p.action
    if a == B.RIGHT and p.in_b in (B.NONE, B.GONE) or a == B.LEFT and p.in_a in (B.NONE, B.GONE):
        return s(11264)                                                       # Create
    return s(WORD[a])


_strip = {}


def glyph(cr, n, x, y):
    """one 26 x 26 picture of the strip #108; its light blue is the background"""
    if 'pb' not in _strip:
        sf = cplbase.scale_factor()
        pb = cplbase.pixbuf(M + '-108', 'img', sf)
        _strip.update(pb=pb, sf=sf, s=Gdk.cairo_surface_create_from_pixbuf(pb.add_alpha(True, 0, 255, 255), sf, None) if pb else None)
    if _strip['s'] is None:
        return
    cr.save()
    cr.rectangle(x, y, 26, 26)
    cr.clip()
    cr.set_source_surface(_strip['s'], x - 26 * n, y)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()


def gicon_of(path, isdir):
    if isdir:
        return Gio.ThemedIcon.new('folder')
    try:
        import exts
        ct = ns.file_type(Gio.content_type_guess(path, None)[0], os.path.basename(path))
        return exts.icon(ct, os.path.basename(path)) or Gio.content_type_get_icon(ct)
    except Exception:
        return Gio.content_type_get_icon(Gio.content_type_guess(path, None)[0])


def icon_surface(widget, gicon, size=32):
    info = Gtk.IconTheme.get_default().lookup_by_gicon_for_scale(gicon, size, widget.get_scale_factor(), Gtk.IconLookupFlags.FORCE_SIZE)
    try:
        return info.load_surface(widget.get_window()) if info else None
    except GLib.Error:
        return None


class RecAct(Gtk.ScrolledWindow):
    """the 'recaction' control: for every file both sides, and between them the arrow that says what an update does.
    Right click or Shift+F10 changes that."""

    def __init__(self, one=False, changed=lambda: None):
        super().__init__()
        self.one, self.changed, self.pairs, self.sel = one, changed, [], 0
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC if not one else Gtk.PolicyType.NEVER)
        self.set_shadow_type(Gtk.ShadowType.IN)
        self.set_overlay_scrolling(False)
        self.da = da = Gtk.DrawingArea()
        da.set_can_focus(True)
        da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.FOCUS_CHANGE_MASK)
        da.connect('draw', self._draw)
        da.connect('button-press-event', self._press)
        da.connect('key-press-event', self._key)
        da.connect('popup-menu', lambda *_: self._menu(None) or True)
        for sig in ('focus-in-event', 'focus-out-event'):
            da.connect(sig, lambda *_: da.queue_draw())
        self.add(da)
        self.icons = {}

    def fill(self, pairs):
        self.pairs, self.sel = list(pairs), 0
        self.da.set_size_request(-1, 1 if self.one else max(1, len(self.pairs) * ROW))
        self.da.queue_draw()

    def _text(self, cr, x, y, w, lines, white):
        cr.set_source_rgb(*((1, 1, 1) if white else (0, 0, 0)))
        for i, t in enumerate(lines):
            lay = self.da.create_pango_layout(t)
            lay.set_width(w * Pango.SCALE)
            lay.set_ellipsize(Pango.EllipsizeMode.END)
            bits = t.split('\\')
            while i == 0 and lay.is_ellipsized() and len(bits) > 2:               # C:\...\folder, as PathCompactPath
                bits.pop(1)
                lay.set_text('\\'.join(bits[:1] + ['...'] + bits[1:]), -1)
            cr.move_to(x, y + 13 * i)
            PangoCairo.show_layout(cr, lay)

    def _side(self, p, inside):
        state = p.in_a if inside else p.in_b
        if inside:
            sub = os.path.dirname(p.rel)
            where = s(10514, '\\' + sub.replace('/', '\\') if sub else '')
        else:
            where = s(10513, p.where)
        st = p.sa if inside else p.sb
        return [where, s(SIDE[state]), ns.fmt_date(st.st_mtime) if st is not None else '']

    def _icon(self, p, state):
        k = (p.isdir, os.path.splitext(p.rel)[1].lower())
        if k not in self.icons:
            self.icons[k] = icon_surface(self.da, gicon_of(p.rel, p.isdir))
        return self.icons[k]

    def _draw(self, da, cr):
        W, clip = da.get_allocated_width(), cr.clip_extents()
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        left = 6 if self.one else NAME_W
        half = (W - left - MID) // 2
        for i in range(max(0, int(clip[1]) // ROW), min(len(self.pairs), int(clip[3]) // ROW + 1)):
            p, y = self.pairs[i], i * ROW
            on = not self.one and i == self.sel and da.has_focus()
            top = y + (ROW - 40) // 2
            if on:
                cr.set_source_rgb(0x0a / 255, 0x24 / 255, 0x6a / 255)
                cr.rectangle(0, y, W, ROW)
                cr.fill()
            if not self.one:
                sf = self._icon(p, None)
                if sf is not None:
                    cr.set_source_surface(sf, 4, y + 9)
                    cr.paint()
                self._text(cr, 40, y + 18, NAME_W - 42, [ns.display_name(Gio.File.new_for_path(p.a).get_uri()) if p.isdir else label(p.a if os.path.lexists(p.a) else p.b)], on)
            for x, inside in ((left, True), (left + half + MID, False)):
                state = p.in_a if inside else p.in_b
                sf = self._icon(p, state)
                if sf is not None and self.one and state not in (B.NONE, B.GONE, B.AWAY):
                    cr.set_source_surface(sf, x, y + 1)
                    cr.paint()
                self._text(cr, x, y + 34 if self.one else top, half - 2, self._side(p, inside), on)           # the page is taller: the icon stands above
            mid = left + half
            down = 12 if self.one else 0
            lay = da.create_pango_layout(word(p))
            lay.set_width(MID * Pango.SCALE)
            lay.set_alignment(Pango.Alignment.CENTER)
            lay.set_line_spacing(1)
            cr.set_source_rgb(*((1, 1, 1) if on else (0, 0, 0)))
            tall = lay.get_pixel_size()[1]
            two = tall >= 20                                         # "Skip (both changed)" takes two lines: both stay inside the row
            cr.move_to(mid, y + down + (23 if two else 32))
            PangoCairo.show_layout(cr, lay)
            glyph(cr, GLYPH[p.action], mid + (MID - 26) // 2, y + (3 if two else 6) + down)
        return True

    def _press(self, da, ev):
        da.grab_focus()
        i = int(ev.y) // ROW
        if 0 <= i < len(self.pairs):
            self.sel = i
            da.queue_draw()
            if ev.button == 3:
                self._menu(ev)
        return True

    def _key(self, da, ev):
        page = max(1, int(self.get_vadjustment().get_page_size()) // ROW)
        to = {Gdk.KEY_Up: self.sel - 1, Gdk.KEY_Down: self.sel + 1, Gdk.KEY_Home: 0, Gdk.KEY_End: len(self.pairs) - 1,
              Gdk.KEY_Page_Up: self.sel - page, Gdk.KEY_Page_Down: self.sel + page}.get(ev.keyval)
        if to is None or not self.pairs or self.one:
            return False
        self.sel = max(0, min(len(self.pairs) - 1, to))
        self.get_vadjustment().clamp_page(self.sel * ROW, (self.sel + 1) * ROW)
        da.queue_draw()
        return True

    def _menu(self, ev):
        if not self.pairs:
            return
        p = self.pairs[self.sel]
        m = Gtk.Menu()
        for a in (B.RIGHT, B.LEFT, B.DEL_R, B.DEL_L, B.KEEP, B.SKIP):
            if a not in p.choices:
                continue
            mi = Gtk.MenuItem()
            row = Gtk.Box(spacing=4)
            pic = Gtk.DrawingArea()
            pic.set_size_request(26, 26)
            pic.connect('draw', lambda _w, cr, a=a: glyph(cr, GLYPH[a], 0, 0) or True)
            row.pack_start(pic, False, False, 0)
            row.pack_start(Gtk.Label(label=word(p, a), xalign=0), True, True, 0)
            mi.add(row)
            mi.connect('activate', lambda _m, a=a: self._set(p, a))
            m.append(mi)
        if not m.get_children():
            return
        m.show_all()
        m.attach_to_widget(self.da, None)
        if ev is not None:
            m.popup_at_pointer(ev)
        else:
            r = Gdk.Rectangle()
            r.x, r.y, r.width, r.height = self.da.get_allocated_width() // 2, self.sel * ROW, 1, ROW // 2
            m.popup_at_rect(self.da.get_window(), r, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def _set(self, p, a):
        p.action = a
        self.da.queue_draw()
        self.changed()


def with_places(brief, pairs):
    """the folder of every original, as the control shows it"""
    names = {}
    for p in pairs:
        if p.root not in names:
            names[p.root] = B.name_of(brief.roots[p.root]['loc']) if p.root in brief.roots else ''
        rest = os.path.dirname(p.rel[len(p.root) + 1:]) if p.rel != p.root else None
        p.where = names[p.root] if rest is None else '\\'.join([names[p.root], os.path.basename(p.root)] + [x for x in rest.split('/') if x])
    return pairs


# ------------------------------------------------------------------------------------------------ progress
class Progress:
    """'Checking Briefcase...' and 'Updating Briefcase...' (dialog 1902). It comes only when the work takes a while."""

    def __init__(self, win, title, clip='copy'):
        self.stop, self.d, self.over = threading.Event(), None, False
        self.win, self.title, self.clip = win, title, clip
        self.lines, self.total, self.done = ['', '', ''], 0, 0
        GLib.timeout_add(500, self._open)

    def _open(self):
        if self.over:
            return False
        import w2kclip
        holder = {}

        def anim(_c):
            c = holder['c'] = w2kclip.Clip(self.clip)
            return c
        d = self.d = w2kdlg.dialog(self.win, M, '1902', s(self.title), custom={1417: anim, 1414: lambda _c: _bar(holder)})
        p = d.page
        self.bar = holder['bar']
        self.p = p
        p.click(2, self.stop.set)
        d.connect('delete-event', lambda *_: self.stop.set() or True)
        d.connect('response', lambda *_: self.stop.set())
        d.set_modal(True)
        self._tick()
        d.show_all()
        GLib.timeout_add(100, self._tick)
        return False

    def _tick(self):
        if self.over:
            return False
        for n, t in zip((1030, 1410, 1027), self.lines):
            if self.p.w[n].get_text() != t:
                self.p.w[n].set_ellipsize(Pango.EllipsizeMode.MIDDLE)
                self.p.text(n, t)
        self.bar.set_fraction(self.done / self.total if self.total else 0)
        return True

    def close(self):
        self.over = True
        if self.d is not None:
            self.d.destroy()
            self.d = None


def _bar(holder):
    from fileops import ChunkBar
    holder['bar'] = ChunkBar()
    return holder['bar']


def work(win, title, fn, then, clip='copy'):
    """fn(progress) in a thread, then(result or exception) back here"""
    pr = Progress(win, title, clip)

    def run():
        try:
            r = fn(pr)
        except BaseException as e:
            r = e

        def end():
            pr.close()
            then(r)
            return False
        GLib.idle_add(end)
    threading.Thread(target=run, daemon=True).start()


# ------------------------------------------------------------------------------------------------ update
busy = set()


def update(win, folder, rels=None):
    """Update All (rels None) or Update Selection"""
    brief = B.Briefcase(folder)
    name = ns.display_name(Gio.File.new_for_path(folder).get_uri())
    if brief.broken:
        return broken(win, brief)
    if folder in busy:
        return
    if rels is None and not brief.roots:
        empty = not [n for n in os.listdir(folder) if n not in B.OURS]
        return say(win, 8256 if empty else 8257, icon='dialog-information')
    if rels:
        linked = [r for r in rels if brief.root_of(r)]
        if not linked:
            if len(rels) == 1:
                return say(win, 8261 if os.path.isdir(os.path.join(folder, rels[0])) else 8260, label(os.path.join(folder, rels[0])), icon='dialog-information')
            return say(win, 8272, len(rels), icon='dialog-information')
        rels = linked
    busy.add(folder)

    def look(pr):
        pr.lines = [s(8222), '', '']

        def tick(path):
            pr.lines = [s(8222), os.path.basename(path), '']
        ps = brief.pairs(rels, tick=tick, cancel=pr.stop.is_set)
        return with_places(brief, ps)

    def show(ps):
        if isinstance(ps, BaseException):
            busy.discard(folder)
            return failed(win, ps)
        todo = [p for p in ps if p.action not in (B.OK, B.NOTHERE)]
        away = [p for p in ps if p.action == B.NOTHERE]
        if not todo:
            busy.discard(folder)
            try:
                brief.save()                                                   # the new times of files that turned out to be the same
            except B.BriefError:
                pass
            one = rels and len(rels) == 1 and label(os.path.join(folder, rels[0]))
            isdir = one and os.path.isdir(os.path.join(folder, rels[0]))
            if one:
                n = (8265 if isdir else 8264) if away else 8263 if isdir else 8262
                say(win, n, one, icon='dialog-information')
            elif rels:
                say(win, 8275 if away else 8273, len(away) or len(rels), icon='dialog-information')
            else:
                say(win, 8259 if away else 8258, icon='dialog-information')
            return
        holder = {}

        def control(_c):
            holder['r'] = RecAct()
            return holder['r']
        d = w2kdlg.dialog(win, M, '1200', s(10268, name), custom={1029: control})
        r = holder['r']
        r.fill(todo)
        d.show_all()
        r.da.grab_focus()
        ok = d.run() == Gtk.ResponseType.OK
        d.destroy()
        if not ok:
            busy.discard(folder)
            return
        run(todo, away)

    def run(todo, away):
        def do(pr):
            pr.total = sum((p.sa if p.action == B.RIGHT else p.sb).st_size + 1 for p in todo if p.action in (B.RIGHT, B.LEFT)) or 1

            def begin(p):
                a, b = os.path.dirname(p.a), os.path.dirname(p.b)
                a, b = ns.to_win(a), ns.to_win(b)
                if p.action in (B.DEL_L, B.DEL_R):
                    pr.lines = [p.name, s(11138, b if p.action == B.DEL_R else a), '']
                else:
                    pr.lines = [p.name, s(11136, *((a, b) if p.action == B.RIGHT else (b, a))), '']
                pr.done += 1

            def tick(n):
                pr.done += n
            return brief.update(todo, tick, pr.stop.is_set, begin)

        def end(bad):
            busy.discard(folder)
            ns.touched()
            changed(folder)
            if isinstance(bad, BaseException):
                return failed(win, bad)
            for n in sorted(bad):
                say(win, n, bad[n][0], icon='dialog-error')
            if away and rels is None:
                say(win, 8259, icon='dialog-information')
        work(win, 10269, do, end)
    work(win, 10270, look, show)


def failed(win, e, title=10257):
    if isinstance(e, B.sc.Stop):
        return
    if isinstance(e, B.BriefError):
        return say(win, e.number, *(e.values or ('',)), title=title, icon='dialog-error')
    if isinstance(e, OSError):
        return say(win, 4103 if e.errno in (28, 122) else 4109, title=title, icon='dialog-error')
    import sys
    sys.stderr.write('Briefcase: %s: %s\n' % (type(e).__name__, e))
    msgbox(win, s(title), 'The Briefcase cannot be updated.', 'dialog-error')


def broken(win, brief):
    say(win, brief.broken, title=10259, icon='dialog-error')
    if brief.broken == 4356:
        try:
            brief.renew()
        except (OSError, B.BriefError):
            pass


watchers = []


def changed(folder):
    """every window that shows this Briefcase looks again"""
    for f in list(watchers):
        f(folder)


# ------------------------------------------------------------------------------------------------ add
def ask_replace(win, name, old, new, many):
    """'The Briefcase already contains a file called ...'"""
    isdir = os.path.isdir(old)
    d = w2kdlg.dialog(win, M, '1916' if isdir else '1900')
    p = d.page
    st = os.lstat(old)
    p.text(1033, s(11080 if isdir else 11078 if not st.st_mode & 0o200 else 11077, name))
    if not isdir:
        for path, words, pic in ((old, 1031, 1913), (new, 1032, 1914)):
            q = os.stat(path)
            p.text(words, '%s\nmodified: %s' % (ns.fmt_bytes(q.st_size), ns.fmt_date_long(q.st_mtime)))
            im = p.w[pic]
            im.set_from_gicon(gicon_of(path, False), Gtk.IconSize.DND)
            im.set_pixel_size(32)
            im.set_halign(Gtk.Align.START)
            im.set_valign(Gtk.Align.START)
    left = [YES, YESALL, NO, CANCEL] if many else [YES, NO]
    for n, b in zip((1034, 1026, 1025, 1024) if many else (1025, 1024), left):
        p.text(n, {YES: '_Yes', NO: '_No', YESALL: 'Yes to _All', CANCEL: 'Cancel'}[b])
        p.click(n, lambda b=b: d.response(b))
    if not many:
        p.hide(1034)
        p.hide(1026)
    d.show_all()
    p.w[1034 if many else 1025].grab_focus()
    r = d.run()
    d.destroy()
    return r if r in left else CANCEL if many else NO


class Types(DlgPage):
    """Which files of a folder: 'Add ... to the Briefcase' (1100) and the page Update Info (1101)"""

    def __init__(self, number, folder, pats=None, rec=True):
        super().__init__(M, number, custom={1113: self._list})
        self.w[1114].set_label(self.ctrl[1114].text.replace('%s', os.path.basename(folder)).replace('_', '__').replace('&', '_', 1))
        kinds, until = {}, time.monotonic() + .5
        for _top, dirs, names in os.walk(folder):
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            for n in names:
                ext = os.path.splitext(n)[1]
                if ext and len(ext) < 9 and not n.startswith('.'):
                    kinds.setdefault(ext.lower(), n)
            if time.monotonic() > until:
                break
        for x in pats or ():
            kinds.setdefault(x[1:].lower(), 'x' + x[1:])
        for ext, name in sorted(kinds.items()):
            tn = ns.type_name(ns.file_type(Gio.content_type_guess(name, None)[0], name), name, False)
            self.model.append(['(*%s) %s' % (ext, tn), '*' + ext])
        self.check(1111, not pats)
        self.check(1112, bool(pats))
        self.check(1114, rec)
        sel = self.view.get_selection()
        for row in self.model:
            if pats and row[1] in [x.lower() for x in pats]:
                sel.select_iter(row.iter)
        self.sensitive(1113, bool(pats))
        self.w[1112].connect('toggled', lambda b: self.sensitive(1113, b.get_active()))

    def _list(self, _c):
        self.model = Gtk.ListStore(str, str)
        self.view = v = Gtk.TreeView(model=self.model)
        v.set_headers_visible(False)
        v.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0))
        v.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        sw = Gtk.ScrolledWindow()
        sw.set_shadow_type(Gtk.ShadowType.IN)
        sw.set_overlay_scrolling(False)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(v)
        return sw

    def value(self):
        """(patterns or None, with subfolders), or False: no type chosen"""
        if self.check(1111):
            return None, self.check(1114)
        m, rows = self.view.get_selection().get_selected_rows()
        return ([m[r][1] for r in rows], self.check(1114)) if rows else False


def ask_types(win, folder):
    page = {}
    d = Gtk.Dialog(title="Add '%s' to the Briefcase" % os.path.basename(folder), transient_for=win, modal=True)
    d.set_resizable(False)
    d.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    p = page['p'] = Types('1100', folder)
    d.get_content_area().add(p)
    d.get_action_area().set_no_show_all(True)
    d.get_action_area().hide()
    p.on(1, 'clicked', lambda *_: say(d, 8208, title=10256) if p.value() is False else d.response(Gtk.ResponseType.OK))
    p.on(2, 'clicked', lambda *_: d.response(Gtk.ResponseType.CANCEL))
    p.w[1].set_can_default(True)
    p.w[1].grab_default()
    d.show_all()
    r = p.value() if d.run() == Gtk.ResponseType.OK else False
    d.destroy()
    return r


def add(win, uris, dest, types=False):
    """Files were dropped, pasted or sent into the Briefcase (or a folder in it): make sync copies. Returns True when it took care of them."""
    folder = B.home_of(dest)
    if not folder:
        return False
    paths = []
    for u in uris:
        p = Gio.File.new_for_uri(u).get_path()
        if not p or not os.path.exists(p):
            say(win, 4112, title=10256, icon='dialog-error')
            return True
        paths.append(p)
    inside = [p for p in paths if B.home_of(p) == folder]
    if inside:
        return False                                                           # moved about in the Briefcase itself
    brief = B.Briefcase(folder)
    if brief.broken:
        broken(win, brief)
        return True
    rel = brief.rel(dest)
    jobs, yes_all = [], False
    for p in paths:
        try:
            brief.check_add(p, rel)
        except B.BriefError as e:
            say(win, e.number, *(e.values or ('',)), title=10256, icon='dialog-error')
            continue
        how = (None, True)
        if types and os.path.isdir(p):
            how = ask_types(win, p)
            if how is False:
                continue
        there = os.path.join(dest, os.path.basename(p))
        if os.path.lexists(there) and not yes_all:
            r = ask_replace(win, os.path.basename(p), there, p, len(paths) > 1)
            if r == CANCEL:
                return True
            if r == NO:
                continue
            yes_all = r == YESALL
        jobs.append((p, how))
    if not jobs:
        return True

    def do(pr):
        bad, none = {}, []
        for p, (pats, rec) in jobs:
            pr.total += _size(p)
        for p, (pats, rec) in jobs:
            if pr.stop.is_set():
                break
            r = brief.add(p, rel, pats, rec)

            def begin(q):
                pr.lines = [q.name, s(11136, ns.to_win(os.path.dirname(q.b)), ns.to_win(os.path.dirname(q.a))), '']

            def tick(n):
                pr.done += n
            for n, names in brief.fill(r, tick=tick, begin=begin, cancel=pr.stop.is_set).items():
                bad.setdefault({4103: 4116, 4109: 4118, 4111: 4117}.get(n, n), []).extend(names)
            if pats and not any(i['r'] == r and 'sha' in i for i in brief.items.values()):
                none.append(p)
            if pr.stop.is_set() and r not in brief.items and brief.roots[r]['kind'] == 'file':
                brief.split(r)
                brief.save()
        return bad, none

    def end(r):
        ns.touched()
        changed(folder)
        if isinstance(r, BaseException):
            return failed(win, r, 10256)
        for n in sorted(r[0]):
            say(win, n, r[0][n][0], title=10256, icon='dialog-error')
        if r[1]:
            say(win, 8221, title=10256, icon='dialog-information')
    work(win, 10269, do, end)
    return True


def _size(p):
    if not os.path.isdir(p):
        return os.path.getsize(p) + 1
    n = 0
    for d, _dirs, files in os.walk(p):
        for f in files:
            try:
                n += os.lstat(os.path.join(d, f)).st_size
            except OSError:
                pass
    return n + 1


# ------------------------------------------------------------------------------------------------ split
def split(win, folder, rels):
    brief = B.Briefcase(folder)
    if brief.broken:
        return broken(win, brief)
    roots = [r for r in rels if r in brief.roots]
    if not roots:
        r = rels[0]
        isdir = os.path.isdir(os.path.join(folder, r))
        if brief.root_of(r):
            return say(win, 4352, title=10267, icon='dialog-information')
        return say(win, 8216 if isdir else 8215, label(os.path.join(folder, r)), title=10267, icon='dialog-information')
    if len(roots) == 1:
        isdir = brief.roots[roots[0]]['kind'] == 'dir'
        text, title, pic = s(8213 if isdir else 8212, label(os.path.join(folder, roots[0]))), 10265, '-122-32' if isdir else '-121-32'
    else:
        text, title, pic = s(8214, len(roots)), 10266, '-123-32'
    d = w2kdlg.dialog(win, M, '119', s(title))
    p = d.page
    p.icon(1028, M + pic)
    p.text(1027, text)
    p.hide(1026)
    for n, b, t in ((1025, YES, '_Yes'), (1024, NO, '_No')):
        p.text(n, t)
        p.click(n, lambda b=b: d.response(b))
    d.show_all()
    p.w[1025].grab_focus()
    r = d.run()
    d.destroy()
    if r != YES:
        return
    for r in roots:
        brief.split(r)
    try:
        brief.save()
    except B.BriefError as e:
        failed(win, e, 10261)
    changed(folder)


# ------------------------------------------------------------------------------------------------ welcome
def welcome(win, folder):
    """Dialog 117, the first time a Briefcase is opened. syncui shows it as a wizard of one page (PSH_WIZARD_LITE) with
    PSWIZB_FINISH and takes Cancel away: "< Back" is there, greyed, and the place of Cancel stays empty."""
    brief = B.Briefcase(folder)
    if brief.broken:
        return broken(win, brief)
    if brief.seen:
        return
    brief.seen = True
    try:
        brief.save()
    except B.BriefError:
        pass
    d = Gtk.Dialog(title='Welcome to the Windows Briefcase', transient_for=win)
    d.set_resizable(False)
    d.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    d.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
    area = d.get_content_area()
    area.set_border_width(0)
    page = DlgPage(M, '117')
    im = cplbase.image(M + '-118', 'img')
    im.set_halign(Gtk.Align.START)
    im.set_valign(Gtk.Align.START)
    im._w2k_rect = (0, 0, 132, 252)
    page.put(im, 0, 0)
    line, bar = w2kdlg.Etched('horz'), Gtk.Box()
    for side in ('top', 'bottom', 'start', 'end'):                               # as in the other wizards: 7 units around the page
        getattr(page, 'set_margin_' + side)(11)
    for w in (line, bar):
        w.set_margin_start(11)
        w.set_margin_end(11)
    bar.set_margin_top(9)
    bar.set_margin_bottom(11)
    for w in (page, line, bar):
        area.pack_start(w, False, False, 0)
    back, finish = Gtk.Button.new_with_mnemonic('< _Back'), Gtk.Button.new_with_mnemonic('Finish')
    for b, gap in ((finish, 85), (back, 0)):
        b.get_style_context().add_class('paneless-button')
        b.get_style_context().add_class('paneless-cpl2-sized')
        b.set_size_request(75, 24)
        b.set_margin_end(gap)
        bar.pack_end(b, False, False, 0)
    back.set_sensitive(False)
    finish.set_can_default(True)
    finish.connect('clicked', lambda *_: d.destroy())
    d.connect('response', lambda *_: d.destroy())
    d.show_all()
    d.get_action_area().hide()
    finish.grab_default()
    finish.grab_focus()


# ------------------------------------------------------------------------------------------------ Properties
class StatusPage(DlgPage):
    """Properties > Update Status (dialog 1800)"""

    def __init__(self, path, isdir, gicon, close):
        self.folder, self.path, self.isdir, self.close = B.home_of(path), path, isdir, close
        super().__init__(M, '1800', custom={1029: self._control})
        self.title = s(10260)
        im = self.w[1310]
        im.set_from_gicon(gicon, Gtk.IconSize.DND)
        im.set_pixel_size(32)
        im.set_halign(Gtk.Align.START)
        im.set_valign(Gtk.Align.START)
        self.text(1030, label(path))
        self.click(1324, self._update)
        self.click(1329, self._split)
        self.click(1328, self._find)
        self.look()

    def _control(self, _c):
        self.rec = RecAct(one=True, changed=self._chosen)
        return self.rec

    def look(self):
        self.brief = brief = B.Briefcase(self.folder)
        self.rel = rel = brief.rel(self.path)
        root = brief.root_of(rel)
        self.pairs = []
        state = 'orphan' if brief.broken else brief.status(rel)[0]
        if state == 'orphan' or self.isdir and rel != root:
            self.text(1339, s(11008 if root and state != 'orphan' else 11009 if self.isdir else 11010))
            for n in (1324, 1329, 1328):
                self.sensitive(n, False)
            self.rec.set_no_show_all(True)
            self.rec.hide()
            return
        self.sensitive(1329, rel == root)
        try:
            self.pairs = with_places(brief, [p for p in brief.pairs([rel]) if p.rel == rel or self.isdir])
        except (OSError, B.BriefError):
            state = 'away'
        away = [p for p in self.pairs if p.action == B.NOTHERE]
        todo = [p for p in self.pairs if p.action not in (B.OK, B.NOTHERE)]
        if away or state == 'away':
            text, can, find = 11013, False, False
        elif self.isdir:
            text, can, find = 11012 if todo else 11011, bool(todo), True
        elif not todo:
            text, can, find = 11011, False, True
        else:
            text, can, find = 11015 if todo[0].action == B.BOTH else 11014, True, True
        self.text(1339, s(text))
        self.sensitive(1324, can)
        self.sensitive(1328, find)
        if self.isdir:                                                         # a folder has no two dates to compare
            self.rec.set_no_show_all(True)
            self.rec.hide()
        else:
            self.rec.fill(self.pairs[:1])

    def _chosen(self):
        self.sensitive(1324, True)

    def _update(self):
        win = self.get_toplevel()
        if self.isdir:
            update(win, self.folder, [self.rel])
            return
        self.sensitive(1324, False)

        def end(bad):
            changed(self.folder)
            if isinstance(bad, BaseException):
                failed(win, bad)
            else:
                for n in sorted(bad):
                    say(win, n, bad[n][0], icon='dialog-error')
            if self.get_mapped():
                self.look()
        work(win, 10269, lambda pr: self.brief.update(self.pairs, cancel=pr.stop.is_set), end)

    def _split(self):
        split(self.get_toplevel(), self.folder, [self.rel])
        self.look()

    def _find(self):
        p = None
        root = self.brief.root_of(self.rel)
        if root:
            top, _why = B.Places().find(self.brief.roots[root]['loc'])
            p = top and (top if root == self.rel else os.path.join(top, self.rel[len(root) + 1:]))
        if not p or not os.path.exists(p):
            return say(self.get_toplevel(), 8211, title=10260, icon='dialog-error')
        Gio.Subprocess.new(['paneless-explorer', '--select', p], 0)

    def apply(self):
        return True


class InfoPage(Types):
    """Properties > Update Info of a folder that is a sync copy (dialog 1101)"""

    def __init__(self, path, brief, rel, changed_cb):
        x = brief.roots[rel]
        super().__init__('1101', path, x.get('pat'), x.get('rec', True))
        self.title, self.brief, self.rel = s(10258), brief, rel
        self.orig = self.value()
        self.watch(changed_cb, (1111, 1112, 1114))
        self.view.get_selection().connect('changed', lambda *_: changed_cb())

    def apply(self):
        v = self.value()
        if v is False:
            say(self.get_toplevel(), 8208, title=10258)
            return False
        if v != self.orig:
            b = B.Briefcase(self.brief.folder)
            if self.rel in b.roots:
                x = b.roots[self.rel]
                x.pop('pat', None)
                if v[0]:
                    x['pat'] = v[0]
                x['rec'] = v[1]
                for r in [r for r, i in b.items.items() if i['r'] == self.rel and r != self.rel and not b._wants(self.rel, r[len(self.rel) + 1:], bool(i.get('d')))]:
                    del b.items[r]                                             # left out from now on: both files stay
                try:
                    b.save()
                except B.BriefError as e:
                    failed(self.get_toplevel(), e, 10261)
                    return False
                changed(b.folder)
            self.orig = v
        return True


def sheet_pages(it, changed_cb):
    """the pages that Properties gets for something in a Briefcase"""
    p = it.path
    if not p or it.link or it.kind not in ('file', 'folder', 'launcher', 'dir'):
        return []
    folder = B.home_of(os.path.dirname(p))
    if not folder:
        return []
    out = [StatusPage(p, it.is_dir, it.gicon or gicon_of(p, it.is_dir), None)]
    b = out[0].brief
    if it.is_dir and out[0].rel in b.roots:
        out.append(InfoPage(p, b, out[0].rel, changed_cb))
    return out


# ------------------------------------------------------------------------------------------------ Explorer's own window
class Column:
    """fills the columns Status and Sync Copy In; the comparing is done beside"""

    def __init__(self, folder_path, done):
        self.home, self.path, self.done, self.run = B.home_of(folder_path), folder_path, done, 0

    def look(self, items):
        self.run += 1
        turn, paths = self.run, [it.path for it in items if it.path]

        def go():
            out = {}
            try:
                b, cache = B.Briefcase(self.home), {}
                for p in paths:
                    st, where = b.status(b.rel(p), cache) if not b.broken else ('orphan', '')
                    out[p] = (s(STATUS[st]), where)
            except (OSError, B.BriefError):
                pass

            def show():
                if turn == self.run:
                    self.done(out)
                return False
            GLib.idle_add(show)
        threading.Thread(target=go, daemon=True).start()
