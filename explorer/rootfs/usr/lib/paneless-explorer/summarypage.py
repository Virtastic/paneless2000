# PANELESS Explorer - the pages Version (shell32.dll 1043) and Summary (docprop2.dll 201) of a file's Properties. What they show is read and
# stored by summary.py.
import os
import re
import threading
from gi.repository import GLib, Gtk, Pango
from cplbase import cpl  # noqa: F401 (finds cpl2's modules)
from cplbase import sunken
from w2kdlg import DlgPage, S
import shellns as ns
import summary

BOX = {'title': 302, 'subject': 303, 'author': 305, 'category': 304, 'keywords': 308, 'comments': 309}
SIMPLE = (204, 302, 205, 303, 207, 305, 210, 206, 304, 208, 308, 209, 309)
ONE_READONLY, SOME_READONLY, MORE, LESS = 203, 202, 306, 307
DESCRIPTION, ORIGIN = 2001, 2002
# docprop2's strings, in the order of its tree.  A word instead of a number: a field that can be changed
ABOUT = ((4001, 'title'), (4002, 'subject'), (5001, 'category'), (4004, 'keywords'), (4006, None), (4013, None), (4014, None), (4015, None), (5004, None),
         (5005, None), (5006, None), (5007, None), (4005, 'comments'))
FROM = ((7002, 'source'), (4003, 'author'), (4007, None), (4008, None), (4017, None), (5014, None), (5013, None), (4011, None), (4012, None), (4010, None),
        (4009, None))
D = lambda n: S('docprop2', n)


def word(n):
    """'Last Saved By' of 'LastAuthor|Last Saved By|Name of ...'"""
    return D(n).split('|')[1]


def moment(v):
    """a date of a document as Windows writes it"""
    import datetime
    try:
        if isinstance(v, int):
            t = datetime.datetime.fromtimestamp(v / 10**7 - 11644473600)
        else:
            t = datetime.datetime.fromisoformat(re.sub(r'(\.\d{6})\d+', r'\1', v).replace('Z', '+00:00')).astimezone()
    except (ValueError, OSError, OverflowError):
        return None
    return ns.fmt_date(t.timestamp()) if t.year >= 1970 else None


def shown(n, v):
    if n in (4010, 4011, 4012):
        return moment(v)
    if n == 4009:
        s = v // 10**7 if isinstance(v, int) else 0
        return '%d:%02d:%02d' % (s // 3600, s // 60 % 60, s % 60) if s else None
    return str(v)


class SummaryPage(DlgPage):
    def __init__(self, items, changed):
        super().__init__('docprop2', '201')
        self.paths, self.changed, self.advanced_on, self.busy = [i.path for i in items], changed, False, True
        self.path = self.paths[0]
        ro = [p for p in self.paths if not os.access(p, os.W_OK)]
        self.locked = bool(ro)
        self.old, self.more = {}, {}
        got = [summary.read(p) for p in self.paths]
        for k in summary.FIELDS:
            vals = {g[0].get(k, '') for g in got}
            self.old[k] = vals.pop() if len(vals) == 1 else None      # None: they differ
        self.more = got[0][1] if len(got) == 1 else {}
        self.now = dict(self.old)
        for k, n in BOX.items():
            w = self.w[n]
            self.put_text(w, self.value(k))
            (w.get_buffer() if k == 'comments' else w).connect('changed', self.typed, k)
            if self.locked:
                w.set_editable(False)
                w.get_style_context().add_class('w2k-readonly')
        self.w[309].set_accepts_tab(False)
        if not (ro and len(self.paths) == 1):
            self.hide(ONE_READONLY)
        if not (ro and len(self.paths) > 1):
            self.hide(SOME_READONLY)
        self.hide(LESS)
        self.make_tree()
        for n in (MORE, LESS):
            self.click(n, self.turn)
        self.move_ctrl(LESS, y=self.outer[MORE]._w2k_rect[1])
        self.busy = False
        self.connect('map', lambda *_: self.advanced_on and self.fill())
        if remembered():
            self.turn(keep=False)

    @staticmethod
    def put_text(w, t):
        (w.get_buffer() if isinstance(w, Gtk.TextView) else w).set_text(t)

    def value(self, k):
        return D(311) if self.now[k] is None else self.now[k]

    def typed(self, w, k):
        if self.busy:
            return
        t = w.get_text(w.get_start_iter(), w.get_end_iter(), False) if isinstance(w, Gtk.TextBuffer) else w.get_text()
        self.now[k] = None if self.old[k] is None and t == D(311) else t
        self.changed()

    # ---- Advanced: the tree
    def make_tree(self):
        self.store = Gtk.TreeStore(str, str, str, bool, int)               # name, value, field, a group?, string number
        tv = self.tree = Gtk.TreeView(model=self.store, enable_search=False)
        a, b = Gtk.CellRendererText(), Gtk.CellRendererText()
        for n, cell, col, wide in ((1001, a, 0, 128), (1002, b, 1, 160)):
            c = Gtk.TreeViewColumn(D(n), cell, text=col)
            c.set_resizable(True)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(wide)
            tv.append_column(c)
        b.set_property('ellipsize', Pango.EllipsizeMode.END)
        tv.get_column(1).set_cell_data_func(b, self.cell)
        b.connect('edited', self.edited)
        tv.connect('row-activated', lambda t, p, c: t.set_cursor(p, t.get_column(1), True) if self.store[p][2] and not self.locked else None)
        tv.connect('button-release-event', self.one_click)
        tv.set_has_tooltip(True)
        tv.connect('query-tooltip', self.tip)
        self.box = sunken(tv)
        self.box.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        x, y, w, _h = self.outer[302]._w2k_rect
        left = self.outer[210]._w2k_rect[0]
        self.box.set_size_request(x + w - left, self.outer[MORE]._w2k_rect[1] - y - 8)
        self.box.set_no_show_all(True)
        tv.show()
        self.put(self.box, left, y)
        self.filled = False

    def cell(self, _col, cell, m, it, _d):
        cell.set_property('editable', bool(m[it][2]) and not self.locked)
        cell.set_property('text', (m[it][1] or '').replace('\n', ' '))

    def fill(self):
        if self.filled:
            self.refresh()
            return
        self.filled = True
        st = self.store
        names = {n: D(n).split('|')[0] for n, _k in ABOUT + FROM}
        for group, rows in ((DESCRIPTION, ABOUT), (ORIGIN, FROM)):
            top = st.append(None, [word(group), '', '', True, group])
            for n, k in rows:
                v = self.value(k) if k else self.more.get(names[n])
                if k is None:
                    v = shown(n, v) if v else None
                    if not v:
                        continue
                st.append(top, [word(n), v, k or '', False, n])
        self.tree.expand_all()
        if len(self.paths) == 1:
            threading.Thread(target=self.look, daemon=True).start()

    def look(self):
        """a picture, sound or video tells what it is"""
        ext = os.path.splitext(self.path)[1].lower()
        groups = []
        try:
            if ext in ('.gif', '.bmp', '.dib', '.jpg', '.jpeg', '.jpe', '.jfif', '.tif', '.tiff', '.png', '.pcd', '.pcx', '.tga', '.webp', '.ico'):
                groups.append((2003, [(word(n), D(v) if isinstance(v, int) else v, n) for n, v in summary.picture(self.path) if v]))
            elif ext in ('.wav', '.mp3', '.wma', '.ogg', '.oga', '.flac', '.m4a', '.aac', '.au', '.aif', '.aiff', '.avi', '.mpg', '.mpeg', '.mp4', '.wmv', '.asf',
                         '.mov', '.mkv', '.webm', '.m4v', '.opus'):
                m = summary.media(self.path)
                groups += self.sound(m) + self.film(m)
        except Exception:                                              # not what its name says: no group
            pass
        if groups:
            GLib.idle_add(self.add_groups, groups)

    @staticmethod
    def sound(m):
        a = m.get('audio')
        if not a:
            return []
        num = lambda k, d=a: float(d.get(k) or 0)
        out = [(D(700), a.get('codec_long_name') or a.get('codec_name'), 701)]
        t = num('duration') or num('duration', m['format'])
        if t:
            out.append((D(702), D(704) % (int(t), t % 1 * 1000), 703))
        r = (num('bit_rate') or (0 if m.get('video') else num('bit_rate', m['format']))) / 1000
        if r:
            out.append((D(705), D(707) % (int(r), r % 1 * 100), 706))
        r = num('sample_rate') / 1000
        if r:
            out.append((D(708), D(710) % (int(r), r % 1 * 100), 709))
        if num('bits_per_sample'):
            out.append((D(711), D(713) % num('bits_per_sample'), 712))
        c = int(num('channels'))
        if c:
            out.append((D(714), '%d %s' % (c, D(510 + c)) if c < 3 else str(c), 715))
        return [(501, out)]

    @staticmethod
    def film(m):
        v = m.get('video')
        if not v:
            return []
        out = [(D(603), D(605) % int(v.get('width') or 0), 604), (D(606), D(608) % int(v.get('height') or 0), 607)]
        t = float(v.get('duration') or m['format'].get('duration') or 0)
        if t:
            out.append((D(609), D(611) % (int(t), t % 1 * 100), 610))
        if int(v.get('nb_frames') or 0):
            out.append((D(612), v['nb_frames'], 613))
        a, _, b = (v.get('avg_frame_rate') or '0/0').partition('/')
        if int(a or 0) and int(b or 0):
            f = int(a) / int(b)
            out.append((D(615), D(617) % (int(f), f % 1 * 100), 616))
        r = float(v.get('bit_rate') or 0) / 1000
        if r:
            out.append((D(618), D(620) % (int(r), r % 1 * 100), 619))
        out.append((D(624), v.get('codec_long_name') or v.get('codec_name'), 625))
        return [(503, out)]

    def add_groups(self, groups):
        for g, rows in groups:
            top = self.store.append(None, [word(g) if g == 2003 else D(g), '', '', True, g])
            for name, v, n in rows:
                self.store.append(top, [name, v, '', False, n])
        self.tree.expand_all()
        return False

    def refresh(self):
        for top in self.store:
            for r in top.iterchildren():
                if r[2]:
                    r[1] = self.value(r[2])

    def edited(self, _cell, path, text):
        r = self.store[path]
        k = r[2]
        if k == 'comments' and text == self.value(k).replace('\n', ' '):
            return
        if not k or text == self.value(k):
            return
        r[1] = text
        self.now[k] = text
        if k in BOX:
            self.busy = True
            self.put_text(self.w[BOX[k]], text)
            self.busy = False
        self.changed()

    def one_click(self, tv, ev):
        """a click on a value opens it, as in Windows"""
        hit = tv.get_path_at_pos(int(ev.x), int(ev.y)) if ev.window == tv.get_bin_window() and ev.button == 1 else None
        if hit and hit[1] == tv.get_column(1) and self.store[hit[0]][2] and not self.locked:
            tv.set_cursor(hit[0], hit[1], True)
        return False

    def tip(self, tv, x, y, key, t):
        ok, _x, _y, m, path, it = tv.get_tooltip_context(x, y, key)
        if not ok:
            return False
        n = m[it][4]
        s = D(n).split('|')
        t.set_text(s[-1] if len(s) > 2 or not 600 < n < 720 else D(n))
        tv.set_tooltip_row(t, path)
        return True

    def turn(self, *_a, keep=True):
        self.advanced_on = not self.advanced_on
        for n in SIMPLE + (MORE,):
            self.outer[n].set_no_show_all(self.advanced_on)
            self.outer[n].set_visible(not self.advanced_on)
        less = self.outer[LESS]
        less.set_no_show_all(not self.advanced_on)
        self.box.set_visible(self.advanced_on)
        if self.advanced_on:
            less.show()
            self.fill()
            if keep:
                self.tree.grab_focus()
        else:
            less.hide()
            self.busy = True
            for k, n in BOX.items():
                self.put_text(self.w[n], self.value(k))
            self.busy = False
            if keep:
                self.w[302].grab_focus()
        if keep:
            remember(self.advanced_on)

    def apply(self):
        new = {k: v for k, v in self.now.items() if v is not None and v != self.old[k]}
        if not new:
            return True
        paths, bad = self.paths if len(self.paths) > 1 else [self.path], None
        for p in paths:
            try:
                summary.write(p, new)
            except OSError as e:
                bad = bad or e
        if bad:
            import errno
            from fileops import OK, msgbox
            n = 1008 if bad.errno in (errno.EACCES, errno.EPERM, errno.EROFS) else 1010 if bad.errno == errno.EBUSY else None
            if n:
                text = D(n + (len(paths) > 1))
            else:                                                      # e.g. a full disk: its own reason, not "in use by another application"
                text = D(1010).split('\n')[0] + '\n\n' + (bad.strerror or str(bad))
            msgbox(self.get_toplevel(), D(1007), text, 'dialog-error', (OK,))
            return False
        self.old.update(new)
        return True


def _file():
    return os.path.join(GLib.get_user_config_dir(), 'paneless', 'summary-advanced')


def remembered():
    """docprop2 keeps in PropSummary\\Advanced which of its two faces was used last"""
    return os.path.exists(_file())


def remember(on):
    try:
        if on:
            os.makedirs(os.path.dirname(_file()), exist_ok=True)
            open(_file(), 'w').close()
        elif remembered():
            os.unlink(_file())
    except OSError:
        pass


# ---------------------------------------------------------------------------------------------- Version
ITEMS = (('Comments', 'Comments'), ('Company Name', 'CompanyName'), ('Internal Name', 'InternalName'), ('Language', None),     # shell32 8752-8763
         ('Legal Trademarks', 'LegalTrademarks'), ('Original Filename', 'OriginalFilename'), ('Private Build Description', 'PrivateBuild'),
         ('Product Name', 'ProductName'), ('Product Version', 'ProductVersion'), ('Special Build Description', 'SpecialBuild'))


class VersionPage(DlgPage):
    def __init__(self, info):
        super().__init__('shell32', '1043')
        t = info['texts']
        self.text(13139, info['fixed'] or t.get('FileVersion', ''))
        self.text(13140, t.get('FileDescription', ''))
        self.text(13141, t.get('LegalCopyright', ''))
        for n in (13139, 13140, 13141):
            self.w[n].set_position(0)
        rows = []
        for n, k in ITEMS:
            v = t.get(k, '') if k else lcid(info['language'])
            if v:
                rows.append((n, v))
        known = {k for _n, k in ITEMS} | {'FileVersion', 'FileDescription', 'LegalCopyright'}
        rows += [(k, v) for k, v in t.items() if k not in known and v]
        lst = self.w[13137]
        for name, v in rows:
            lst.get_model().append(['', name, v])
        lst.get_selection().set_mode(Gtk.SelectionMode.BROWSE)
        lst.get_selection().connect('changed', self.pick)
        if rows:
            lst.get_selection().select_path(0)
            self.pick(lst.get_selection())

    def pick(self, sel):
        m, it = sel.get_selected()
        if it:
            self.w[13138].get_buffer().set_text(m[it][2])

    def apply(self):
        return True


def lcid(n):
    """'English (United States)' of 1033"""
    import locale
    name = locale.windows_locale.get(n)
    if n == 0:
        return 'Language Neutral'
    if not name:
        return ''
    lang, _, land = name.partition('_')
    return {'en': 'English', 'de': 'German', 'fr': 'French', 'es': 'Spanish', 'it': 'Italian', 'ja': 'Japanese', 'nl': 'Dutch', 'sv': 'Swedish',
            'pt': 'Portuguese', 'ru': 'Russian', 'ko': 'Korean', 'zh': 'Chinese', 'pl': 'Polish', 'da': 'Danish', 'fi': 'Finnish', 'nb': 'Norwegian',
            'cs': 'Czech', 'hu': 'Hungarian', 'tr': 'Turkish', 'el': 'Greek'}.get(lang, name) + (
                ' (%s)' % {'US': 'United States', 'GB': 'United Kingdom'}.get(land, land) if land else '')


# ---------------------------------------------------------------------------------------------- which files have them
def pages(items, changed):
    """([before the others], [after them])"""
    files = [i for i in items if i.path and i.kind == 'file' and not i.link and not i.is_dir and os.path.isfile(i.path)]
    if len(files) != len(items) or len(files) > 100:
        return [], []
    first, last = [], []
    if len(items) == 1 and os.path.splitext(items[0].path)[1].lower() in ('.exe', '.dll', '.ocx', '.cpl', '.scr', '.drv', '.sys', '.com', '.acm', '.ax', '.tlb', '.fon', '.mui'):
        try:
            v = summary.version(items[0].path)
            if v:
                first.append(VersionPage(v))
        except Exception:                                              # damaged: no page, as in Windows
            pass
    try:
        if all(os.access(i.path, os.R_OK) and not i.path.lower().endswith(('.lnk', '.url')) and summary.possible(i.path) for i in items):
            last.append(SummaryPage(items, changed))
    except Exception as e:
        import sys
        sys.stderr.write('Summary: %s: %s\n' % (type(e).__name__, e))
    return first, last
