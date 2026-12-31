"""Regional Options (intl.cpl): General, Numbers, Currency, Time, Date, Input Locales.
Functional: General (per-user formats locale via AccountsService SetFormatsLocale + environment.d;
system language via localectl/polkit) and Input Locales (the list with Windows 2000's names in inputs.py; its keyboards in xfconf
keyboard-layout: XkbLayout, XkbVariant; the input methods and the key sequences work in the tray: langicon.py, ime.py). Numbers, Currency, Time and Date: what our own programs write (paneless_region), at once as in Windows, the
taskbar clock, Windows programs and Office (formats.py)."""
import os
import re
import subprocess
import sys
import time

import formats
import paneless_region as region
from cplbase import Gtk, Sheet, DRY, fill, act, xset, xfq, run, read, message, log, pick_tab
from gi.repository import PangoCairo
import w2kdlg
from checklist import CheckList
from w2kdlg import DlgPage, add_page, fit_sheet, S
sys.path.append('/usr/local/lib/paneless/tray')
import inputs  # noqa: E402
import trayconf  # noqa: E402
from langicon import code_of, name_of  # noqa: E402

KB = 'keyboard-layout'
LANG_GROUPS = ['Western Europe and United States', 'Central Europe', 'Baltic', 'Greek', 'Cyrillic', 'Turkic', 'Japanese',
               'Korean', 'Traditional Chinese', 'Simplified Chinese', 'Thai', 'Hebrew', 'Arabic', 'Vietnamese', 'Indic',
               'Georgian', 'Armenian']


def locale_names():
    """{'en_US.UTF-8': 'English (United States)', ...} from glibc's locale sources."""
    out = {}
    for line in read('/usr/share/i18n/SUPPORTED').splitlines():
        p = line.split()
        if len(p) != 2 or p[1] != 'UTF-8' or '@' in p[0]:
            continue
        base = p[0].split('.')[0]
        lang = terr = ''
        for l in read('/usr/share/i18n/locales/' + base).splitlines()[:80]:
            m = re.match(r'\s*(language|territory)\s+"([^"]*)"', l)
            if m:
                if m.group(1) == 'language':
                    lang = m.group(2)
                else:
                    terr = m.group(2)
        if lang:
            lang = re.sub(r'^(American|British|Australian|Canadian) ', '', lang)
            terr = {'USA': 'United States', 'United States of America': 'United States'}.get(terr, terr)
            out[p[0]] = '%s (%s)' % (lang, terr) if terr else lang
    return out


def current_formats():
    m = re.search(r'^LC_TIME=(\S+)$', read(os.path.expanduser('~/.config/environment.d/90-paneless-formats.conf')), re.M)
    if m:                                           # chosen here; programs have it from the next log on
        return m.group(1)
    v = os.environ.get('LC_NUMERIC') or os.environ.get('LC_TIME') or os.environ.get('LANG') or 'en_US.UTF-8'
    return v.replace('.utf8', '.UTF-8')


def xkb_layouts():
    """[(layout, description)] and {layout: [(variant, desc)]} from evdev.lst."""
    lay, var, sect = [], {}, None
    for line in read('/usr/share/X11/xkb/rules/evdev.lst').splitlines():
        if line.startswith('!'):
            sect = line[1:].strip(); continue
        m = re.match(r'\s+(\S+)\s+(.*)', line)
        if not m:
            continue
        if sect == 'layout':
            lay.append((m.group(1), m.group(2).strip()))
        elif sect == 'variant':
            v, rest = m.group(1), m.group(2)
            mm = re.match(r'(\S+):\s*(.*)', rest)
            if mm:
                var.setdefault(mm.group(1), []).append((v, mm.group(2).strip()))
    return lay, var


class LangBox(Gtk.CellRenderer):
    """The white 16 x 16 box with the language's letters."""
    __gtype_name__ = 'PanelessLangBox'
    code = ''

    def do_get_preferred_width(self, w):
        return 22, 22

    def do_get_preferred_height(self, w):
        return 20, 20

    def do_render(self, cr, widget, bg, cell, flags):
        lay = widget.create_pango_layout(self.code)
        x, y = bg.x + 6, bg.y + (bg.height - 16) // 2
        fill(cr, x, y, 16, 16, (255, 255, 255))
        w, h = lay.get_pixel_size()
        cr.set_source_rgb(0, 0, 0)
        cr.move_to(x + (16 - w) // 2, y + (16 - h) // 2)
        PangoCairo.show_layout(cr, lay)


class RowText(Gtk.CellRendererText):
    """A row's text and, at the right edge, its second one. Two columns would push that one out of the list when another row's text is long."""
    __gtype_name__ = 'PanelessRowText'
    right = ''

    def do_get_preferred_width(self, w):
        return 40, 40

    def do_render(self, cr, widget, bg, cell, flags):
        lay = widget.create_pango_layout(self.right)
        w, h = lay.get_pixel_size()
        ctx = widget.get_style_context()
        Gtk.render_layout(ctx, cr, bg.x + bg.width - w - 1, bg.y + (bg.height - h) // 2, lay)
        if w:
            cr.rectangle(bg.x, bg.y, bg.width - w - 6, bg.height); cr.clip()
        Gtk.CellRendererText.do_render(self, cr, widget, bg, cell, flags)


def install_locale(name):
    """A locale programs cannot load would put them back to plain English, so it is built first (asks for the password)."""
    install_locale.closed = False

    def there():
        try:
            return subprocess.run(['locale', 'charmap'], capture_output=True, text=True, timeout=5,
                                  env=dict(os.environ, LC_ALL=name)).stdout.strip() == 'UTF-8'
        except (OSError, subprocess.SubprocessError):
            return False
    if there():
        return True
    if not re.match(r'[a-z]{2,3}(_[A-Z]{2})?\.UTF-8\Z', name):
        return False
    code = act(['/usr/sbin/locale-gen', name], root=True, timeout=300)[0]
    install_locale.closed = code in (126, 127)
    return code == 0 and (DRY or there())


SYSLOC = os.path.expanduser('~/.config/paneless/system-locale')


def system_locale():
    now = read(SYSLOC).strip() or os.environ.get('LC_ALL') or os.environ.get('LC_CTYPE') or os.environ.get('LANG') or 'en_US.UTF-8'
    return now if re.match(r'[a-z]{2,3}_[A-Z]{2}\.UTF-8\Z', now) else 'en_US.UTF-8'


def taskbar_clock():
    """The taskbar clock and its tip take the new formats at once, as in Windows."""
    r = region.get()
    for line in run(['xfconf-query', '-c', 'xfce4-panel', '-lv'], 5).splitlines():
        m = re.match(r'(/plugins/plugin-\d+)\s+clock$', line)
        if m:
            xset('xfce4-panel', m.group(1) + '/digital-time-format', 'string', region.strftime_of(region.no_seconds(r['time'])))
            xset('xfce4-panel', m.group(1) + '/tooltip-format', 'string', region.strftime_of(r['ldate']))


POSITIVE = ('$1', '1$', '$ 1', '1 $')                                       # LOCALE_ICURRENCY, LOCALE_INEGCURR, LOCALE_INEGNUMBER
NEGATIVE = ('($1)', '-$1', '$-1', '$1-', '(1$)', '-1$', '1-$', '1$-', '-1 $', '-$ 1', '1 $-', '$ 1-', '$ -1', '1- $', '($ 1)', '(1 $)')
MINUS = ('(1)', '-1', '- 1', '1-', '1 -')
GROUPS = ('0', '3;0', '3;2;0')


class RegionalOptions(Sheet):
    def __init__(self, tab=None):
        super().__init__('Regional Options', 'preferences-desktop-locale', apply_cb=self.save)
        self.names = locale_names()
        self.fmt0 = current_formats()
        self.layouts, self.variants = xkb_layouts()
        self.laydesc = dict(self.layouts)
        self.build_general()
        self.build_numbers()
        self.build_currency()
        self.build_time()
        self.build_date()
        self.build_input()
        fit_sheet(self)
        self.show_all()
        for cid in (1031, 1032, 1033, 1034):      # Win2K hides these on single-language (non-MUI) installs
            self.gen.hide(cid)
        pick_tab(self, tab)

    # ------------------------------------------------------------------ General
    def build_general(self):
        p = self.gen = DlgPage('intl', '102')
        add_page(self, p)
        items = sorted(self.names.items(), key=lambda kv: kv[1].lower())
        cur = self.fmt0 if self.fmt0 in self.names else 'en_US.UTF-8'
        p.combo(1030, items, cur)
        # all scripts are there from the start (UTF-8 and the fonts): every group is ticked and stays so
        CheckList([(True, g, None) for g in sorted(LANG_GROUPS)], flat=True, view=p.w[1035], top=2)
        self.sysloc = self.sysloc0 = system_locale()
        p.click(1036, self.system_default)
        p.click(1037, self.code_pages)
        p.w[1030].connect('changed', lambda *_: (self.new_locale(), self.changed()))

    def system_default(self):
        """The code page of programs without Unicode: here that is Windows programs (paneless-wine gives it to Wine)"""
        d = w2kdlg.dialog(self, 'intl', '108')
        d.page.combo(1052, sorted(self.names.items(), key=lambda kv: kv[1].lower()), self.sysloc)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            new = d.page.w[1052].get_active_id() or self.sysloc
            if new != self.sysloc:
                self.sysloc = new; self.changed()
        d.destroy()

    def code_pages(self):
        """Only shown: the tables come with the system and no program could do without them"""
        d = w2kdlg.dialog(self, 'intl', '109')
        rows = []
        for line in read('/usr/share/paneless/cpl2/codepages.tsv').splitlines():
            n, _t, text = line.partition('\t')
            if os.path.exists('/usr/share/wine/nls/c_%s.nls' % n.zfill(3)):
                rows.append((True, text, None))
        CheckList(rows, flat=True, view=d.page.w[1060], top=2)
        d.show_all(); d.run(); d.destroy()

    def fmt(self):
        return self.gen.w[1030].get_active_id() or self.fmt0

    # ------------------------------------------------------------------ Numbers / Currency / Time / Date
    def build_numbers(self):
        self.num = DlgPage('intl', '103'); add_page(self, self.num)

    def build_currency(self):
        self.cur = DlgPage('intl', '104'); add_page(self, self.cur)

    def build_time(self):
        self.tim = DlgPage('intl', '105'); add_page(self, self.tim)

    def build_date(self):
        self.dat = DlgPage('intl', '106'); add_page(self, self.dat)
        n, m, t, d = self.num, self.cur, self.tim, self.dat
        for page in (n, m, t, d):
            for cid, w in page.w.items():
                if isinstance(w, Gtk.Entry) and cid != 1103:
                    w.set_editable(False); w.set_can_focus(False)
                    w.get_style_context().add_class('paneless-cpl2-readonly')
        for cid in (1009, 1010, 1011, 1012, 1082, 1083, 1084, 1085):
            n.hide(cid)
        t.hide(1009)
        for cid in (1100, 1101, 1105, 1108, 1011, 1012, 1009, 1010):
            d.hide(cid)
        d.sensitive(1102, False)                                        # the first year follows the last
        # key: (page, control, the field's name in the messages)
        self.fields = {'dec': (n, 1070, 13), 'tho': (n, 1073, 16), 'time': (t, 1090, 25), 'tsep': (t, 1079, 17), 'am': (t, 1091, 18),
                       'pm': (t, 1092, 19), 'sdate': (d, 1106, 26), 'dsep': (d, 1079, 20), 'ldate': (d, 1107, 27),
                       'neg': (n, 1076, 15), 'list': (n, 1079, 14), 'cur': (m, 1071, 21), 'mdec': (m, 1070, 22), 'mtho': (m, 1073, 23)}
        self.lists = {'digits': (n, 1072), 'negnum': (n, 1078), 'lzero': (n, 1080), 'measure': (n, 1081), 'grp': (n, 1074),
                      'icur': (m, 1077), 'ineg': (m, 1078), 'cdig': (m, 1072), 'mgrp': (m, 1074)}
        self.filling = True
        for key, (page, cid, _n) in self.fields.items():
            page.w[cid].connect('changed', lambda w, k=key: self.edited(k))
        for key, (page, cid) in self.lists.items():
            page.w[cid].connect('changed', lambda w, k=key: self.edited(k))
        d.updown(1104, 1103, 99, 9999)
        css = Gtk.CssProvider(); css.load_from_data(b'entry { padding-left: 1px; }')      # measured: the years stand 1 px further left than other texts
        for cid in (1102, 1103):
            d.w[cid].get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        d.w[1103].connect('changed', lambda *_: self.edited('year2'))
        self.show_formats(dict(region.get()) if self.fmt() == self.fmt0 else region.chosen(self.fmt()))

    def new_locale(self):
        self.show_formats(region.chosen(self.fmt()))

    def show_formats(self, r):
        """Fill the four pages with the formats R."""
        self.r = r
        r['cur'] = region.money(r)
        self.filling, self.gone = True, {}
        n, m, t, d = self.num, self.cur, self.tim, self.dat
        for key, more in (('dec', '.,'), ('tho', ',.'), ('time', r['times']), ('tsep', ':'), ('am', [r['am']]), ('pm', [r['pm']]),
                          ('sdate', r['sdates']), ('dsep', '/-.'), ('ldate', r['ldates']),
                          ('neg', '-'), ('list', ',;'), ('cur', [r['cur']]), ('mdec', '.,'), ('mtho', ',.')):
            page, cid, _n = self.fields[key]
            page.combo(cid, list(dict.fromkeys([r[key], *more]) if len(key) < 5 and key != 'time' else dict.fromkeys([*more, r[key]])), r[key])
            page.w[cid].get_child().set_text(r[key])
        for page, key in ((n, 'digits'), (m, 'cdig')):
            page.combo(1072, [(c, c) for c in '0123456789'], r[key])
        n.combo(1080, [('0', S('intl', 7)), ('1', S('intl', 8))], r['lzero'])
        n.combo(1081, [('0', S('intl', 9)), ('1', S('intl', 10))], r['measure'])
        self.examples()
        d.text(1103, r['year2'])
        self.filling = False
        self.samples()

    def examples(self):
        """The lists that show their choices with the symbols in use"""
        r, n, m = self.r, self.num, self.cur
        one, coin = '1%s1' % r['dec'], '1%s1' % r['mdec']
        n.combo(1074, [(g, region.group('123456789', dict(r, grp=g))) for g in dict.fromkeys([*GROUPS, r['grp']])], r['grp'])
        m.combo(1074, [(g, region.group('123456789', dict(r, grp=g, tho=r['mtho']))) for g in dict.fromkeys([*GROUPS, r['mgrp']])], r['mgrp'])
        n.combo(1078, [(str(i), x.replace('-', r['neg']).replace('1', one)) for i, x in enumerate(MINUS)], r['negnum'])
        m.combo(1077, [(str(i), self.money_in(x, coin)) for i, x in enumerate(POSITIVE)], r['icur'])
        m.combo(1078, [(str(i), self.money_in(x, coin)) for i, x in enumerate(NEGATIVE)], r['ineg'])

    def money_in(self, how, what):
        marks = {'1': what, '$': self.r['cur'], '-': self.r['neg']}
        return ''.join(marks.get(c, c) for c in how)

    def edited(self, key):
        """A field changed: the samples follow; a separator also changes the format that holds it, and the other way round."""
        if self.filling:
            return
        self.filling = True
        r, old = self.r, dict(self.r)
        if key in self.lists:
            page, cid = self.lists[key]
            r[key] = page.w[cid].get_active_id() or r[key]
        elif key == 'year2':
            r['year2'] = self.dat.w[1103].get_text().strip()
        else:
            page, cid, _n = self.fields[key]
            r[key] = page.w[cid].get_child().get_text()
        for sep, pic in (('tsep', 'time'), ('dsep', 'sdate')):
            page, cid, _n = self.fields[pic if key == sep else sep]
            if key == sep:
                if not r[sep]:                              # emptied to type another one: the format waits for that
                    self.gone[sep] = old[sep] or self.gone.get(sep, '')
                    continue
                was = old[sep] or self.gone.get(sep, '')
                r[pic] = r[pic].replace(was, r[sep]) if was else r[pic]
                page.w[cid].get_child().set_text(r[pic])
            elif key == pic:
                hit = re.search(r"[hHdMy]+([^\w' ]+)[a-zA-Z]", r[pic])
                if hit:
                    r[sep] = hit.group(1)
                    page.w[cid].get_child().set_text(r[sep])
        if key in ('dec', 'tho', 'neg', 'cur', 'mdec', 'mtho'):
            self.examples()
        self.filling = False
        self.samples()
        self.changed()

    def samples(self):
        r, n = self.r, self.num
        whole = region.group('123456789', r) + (r['dec'] + '0' * int(r['digits']) if r['digits'] != '0' else '')
        n.text(1004, whole); n.text(1005, MINUS[int(r['negnum'])].replace('-', r['neg']).replace('1', whole))
        amount = region.group('123456789', dict(r, grp=r['mgrp'], tho=r['mtho'])) + (r['mdec'] + '0' * int(r['cdig']) if r['cdig'] != '0' else '')
        self.cur.text(1004, self.money_in(POSITIVE[int(r['icur'])], amount)); self.cur.text(1005, self.money_in(NEGATIVE[int(r['ineg'])], amount))
        self.tim.text(1004, region.picture(r['time'], None, r))
        self.dat.text(1004, region.picture(r['sdate'], None, r)); self.dat.text(1005, region.picture(r['ldate'], None, r))
        if r['year2'].isdigit():
            self.dat.text(1102, str(int(r['year2']) - 99))

    def wrong(self):
        """The first field with something Windows does not take: (page, control, message)"""
        r = self.r
        own = dict(region.chosen(self.fmt()))                   # what the locale itself brings is right, also a long symbol in another script
        own['cur'] = region.money(own)
        for key in ('dec', 'tho', 'neg', 'list', 'cur', 'mdec', 'mtho', 'tsep', 'am', 'pm', 'dsep'):
            page, cid, name = self.fields[key]
            v = r[key]
            if v == own.get(key):
                continue
            if re.search(r'\d', v) or (not v and key in ('dec', 'neg', 'list', 'cur', 'mdec', 'tsep', 'dsep')) or len(v) > (8 if key in ('am', 'pm') else 5 if key in ('neg', 'cur') else 3) \
                    or (key in ('tsep', 'dsep') and re.search(r"[a-zA-Z']", v)):
                return page, cid, S('intl', 12) % S('intl', name) if name != 14 else S('intl', 11)      # the original has no name for the list separator
        for key, letters, need, err in (('time', 'Hhmst', 'hH', 5), ('sdate', 'dMy', 'd', 6), ('ldate', 'dMy', 'dMy', 6)):
            page, cid, name = self.fields[key]
            if r[key] == own.get(key):
                continue
            bare = re.sub(r"'(?:[^']|'')*'", ' ', r[key])
            if re.search('[^\\W\\d_%s]' % letters, bare):
                return page, cid, S('intl', err)
            if not re.search('[%s]' % need, bare) or "'" in bare or len(r[key]) > 79:
                return page, cid, S('intl', 24) % S('intl', name)
        if not re.fullmatch(r'\d{2,4}', r['year2']) or int(r['year2']) < 99:
            return self.dat, 1103, S('intl', 28)
        return None

    # ------------------------------------------------------------------ Input Locales
    def build_input(self):
        p = self.inp = DlgPage('intl', '107')
        add_page(self, p)
        lay = [x.strip() for x in (xfq(KB, '/Default/XkbLayout', '') or 'us').split(',') if x.strip()]
        var = [x.strip() for x in xfq(KB, '/Default/XkbVariant', '').split(',')]
        self.xkb0 = [(l, var[i] if i < len(var) else '') for i, l in enumerate(lay)]
        self.inputs, self.kept = inputs.load(self.xkb0)     # [(locale, layout)], the default one first
        self.inputs0 = list(self.inputs)
        for cid, h in ((1203, 20), (1231, 20)):             # text left, layout / key sequence right-aligned
            col = p.w[cid].get_column(0)
            text = RowText(height=h)
            col.clear()
            if cid == 1203:
                box = LangBox()
                col.pack_start(box, False)
                col.set_cell_data_func(box, lambda c, r, m, it, d: setattr(r, 'code', code_of(m[it][2])))
            text.set_property('xpad', 0 if cid == 1203 else 1)
            col.pack_start(text, True)
            col.set_cell_data_func(text, self.right_text)
            p.move_ctrl(cid, h=(p.outer[cid]._w2k_rect[3] - 4) // 20 * 20 + 4)      # a list box shows whole rows
        p.w[1203].get_selection().connect('changed', lambda *_: self.input_buttons())
        p.click(1204, self.add_input)
        p.click(1206, self.remove_input)
        p.click(1213, self.set_default)
        p.click(1205, self.input_props)
        p.hide(1230)
        opts = xfq(KB, '/Default/XkbOptions/Group', '')
        self.caps0 = 'shift:breaks_caps' in opts                    # "To turn off Caps Lock": the Caps Lock key, or Shift
        p.check(1211 if self.caps0 else 1210, True)
        p.w[1211].connect('toggled', self.changed)
        self.grp0 = 'grp:alt_shift_toggle' in opts          # from before inputs.py: the X server's own
        self.keys = inputs.load_keys()
        if not self.kept:
            self.keys['switch'] = 'alt' if self.grp0 else 'none'
        self.keys0 = dict(self.keys)
        p.click(1235, self.hotkey)
        p.check(1218, trayconf.get('language'))              # tray/langicon.py
        p.w[1218].connect('toggled', self.changed)
        self.fill_inputs()

    def right_text(self, col, cell, model, it, data):
        v = model[it][2]
        cell.set_property('text', model[it][1])
        cell.right = v[0] if len(v) == 3 else self.layout(v)

    def input_buttons(self):
        """Nothing to remove, and nothing to make the default, when there is one locale / it is the default."""
        self.inp.sensitive(1206, len(self.inputs) > 1)
        self.inp.sensitive(1218, len(self.inputs) > 1)
        self.inp.sensitive(1213, self.sel_input() != self.inputs[0])

    def layout(self, e):
        """The keyboard layout's or IME's name, as Win2K writes it; a keyboard it did not have goes by the system's name"""
        if e[1] in inputs.layouts():
            return inputs.layouts()[e[1]][0]
        l, v = inputs.keyboard(e)
        return next((d for vv, d in self.variants.get(l, []) if vv == v), '') or self.laydesc.get(l, l)

    def fill_inputs(self, sel=0):
        st = self.inp.w[1203].get_model()
        st.clear()
        for i, e in enumerate(self.inputs):
            st.append(['', name_of(e) + (S('intl', 97, '    (Default)') if i == 0 and len(self.inputs) > 1 else ''), e])
        self.inp.w[1203].get_selection().select_path(Gtk.TreePath.new_from_indices([sel]))
        self.input_buttons()
        self.render_hotkey()

    def key_name(self, k):
        """ctrl+space: Ctrl+Space; for the input locales, where Shift goes without saying, alt+1: Left Alt+Shift+1"""
        if k in ('', 'none', None):
            return S('intl', 2200, '(None)')
        if k in ('alt', 'ctrl'):
            return S('intl', 92 if k == 'alt' else 91) + S('intl', 93).rstrip('+')
        *mods, key = k.split('+')
        if key.isdigit() or key in ('grave', 'asciitilde'):
            return S('intl', 92 if mods[0] == 'alt' else 91) + S('intl', 93) + {'grave': S('intl', 2267), 'asciitilde': '~'}.get(key, key)
        return ''.join({'ctrl': 'Ctrl+', 'alt': 'Alt+', 'shift': 'Shift+'}[m] for m in mods) + self.KEY_NAMES.get(key, key.upper())

    KEY_NAMES = {'space': 'Space', 'period': '.', 'comma': ',', 'semicolon': ';', 'slash': '/', 'minus': '-', 'equal': '='}

    def render_hotkey(self, sel=0):
        """Row: text; (its keys written out, what kind, which one)"""
        st = self.inp.w[1231].get_model()
        st.clear()
        st.append(['', S('intl', 89), (self.key_name(self.keys['switch']), 'switch', 'switch')])
        for e in self.inputs:
            k = '%s:%s' % e
            st.append(['', S('intl', 90) % ('%s - %s' % (name_of(e), self.layout(e))), (self.key_name(self.keys.get(k)), 'locale', k)])
        for fam in ('cht', 'chs'):                              # the Chinese IMEs have key sequences of their own
            if any(inputs.family(e) == fam for e in self.inputs):
                for k, (sid, _v) in inputs.IME_KEYS.items():
                    if k.startswith(fam):
                        st.append(['', S('intl', sid), (self.key_name(self.keys[k]), 'ime', k)])
        self.inp.w[1231].get_selection().select_path(Gtk.TreePath.new_from_indices([min(sel, len(st) - 1)]))

    def sel_input(self):
        m, it = self.inp.w[1203].get_selection().get_selected()
        return m[it][2] if it else self.inputs[0]

    @staticmethod
    def layouts_for(loc):
        """The layouts to choose from for a locale: every keyboard, and the input methods of its own language"""
        own = inputs.locales()[loc][3] if loc in inputs.locales() else []
        return [(k, n) for k, (n, w) in inputs.layouts().items() if not w.startswith('@') or k in own or k[4:] == loc[4:]]

    def takes(self, new):
        """Can the list be NEW? Four different keyboards are the most, and an input method must be installed."""
        if any(inputs.engine(e) for e in new) and not os.path.exists('/usr/bin/fcitx5') or inputs.plan(new) is None:
            message(self, S('intl', 88), title='Regional Options')
            return False
        return True

    def add_input(self):
        d = w2kdlg.dialog(self, 'intl', '110')
        loc = inputs.locales()
        d.page.combo(1219, sorted(((k, r[2]) for k, r in loc.items()), key=lambda x: x[1].lower()), self.inputs[0][0] or '00000409')

        def upd(*_):
            k = d.page.w[1219].get_active_id() or '00000409'
            d.page.combo(1220, self.layouts_for(k), loc[k][3][0])
        d.page.w[1219].connect('changed', upd); upd()
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            e = (d.page.w[1219].get_active_id() or '00000409', d.page.w[1220].get_active_id() or '00000409')
            if e not in self.inputs and self.takes(self.inputs + [e]):
                if len(self.inputs) == 1:
                    self.keys['switch'] = 'alt'                 # as in Windows: Left Alt+Shift is there with the second locale
                self.inputs.append(e); self.fill_inputs(len(self.inputs) - 1); self.changed()
        d.destroy()

    def input_props(self):
        e = self.sel_input()
        d = w2kdlg.dialog(self, 'intl', '111')
        d.page.text(1222, name_of(e))
        rows = self.layouts_for(e[0])
        if e[1] not in inputs.layouts():
            rows.insert(0, (e[1], self.layout(e)))
        d.page.combo(1223, rows, e[1])
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            new = (e[0], d.page.w[1223].get_active_id() or e[1])
            i = self.inputs.index(e)
            if new[1] != e[1] and not new[0]:                   # a keyboard from before gets its Windows language with its Windows layout
                new = ('0000' + new[1][4:] if '0000' + new[1][4:] in inputs.locales() else '00000409', new[1])
            lst = self.inputs[:i] + [new] + self.inputs[i + 1:]
            if new != e and new not in self.inputs and self.takes(lst):
                self.inputs[:] = lst
                self.fill_inputs(i); self.changed()
        d.destroy()

    def remove_input(self):
        it = self.sel_input()
        if len(self.inputs) > 1 and it in self.inputs:
            self.inputs.remove(it); self.keys.pop('%s:%s' % it, None); self.fill_inputs(); self.changed()

    def set_default(self):
        it = self.sel_input()
        if it in self.inputs:
            self.inputs.remove(it); self.inputs.insert(0, it); self.fill_inputs(); self.changed()

    def hotkey(self):
        m, it = self.inp.w[1231].get_selection().get_selected()
        if not it:
            return
        row, (_t, kind, key) = m.get_path(it).get_indices()[0], m[it][2]
        old = self.keys.get(key) or 'none'
        d = w2kdlg.dialog(self, 'intl', {'switch': '112', 'locale': '114', 'ime': '115'}[kind])
        p = d.page
        p.text(1240, m[it][1])
        p.check(1241, old != 'none')
        mods = [] if old == 'none' else old.split('+') if kind == 'switch' else old.split('+')[:-1]
        ids = {'ctrl': 1237, 'alt': 1238}
        if kind == 'ime':                                       # Shift is one of the choices here
            shift = Gtk.CheckButton.new_with_mnemonic('_SHIFT')
            x, y, _w, _h = p.outer[1239]._w2k_rect
            p.hide(1239)
            shift.set_active('shift' in mods)
            p.put(shift, x - 4, y - 2)
            for n in ids:
                p.check(ids[n], n in mods)
        else:
            p.check(ids['ctrl' if 'ctrl' in mods else 'alt'], True)
            lab = p.w[1238].get_child()                         # "Left ALT" is a pixel or two wider than its place: one line all the same
            if isinstance(lab, Gtk.Label):
                lab.set_line_wrap(False)
        if kind != 'switch':
            rows = [('none', S('intl', 2255))]
            if kind == 'locale':
                rows += [(str(n), str(n)) for n in range(10)] + [('asciitilde', S('intl', 2266)), ('grave', S('intl', 2267))]
            else:
                rows += [('space', S('intl', 2201))] + [('F%d' % n, 'F%d' % n) for n in range(1, 13)]
                rows += [(k, v) for k, v in self.KEY_NAMES.items() if k != 'space'] + [(c, c.upper()) for c in 'abcdefghijklmnopqrstuvwxyz']
            p.combo(1236, rows, old.split('+')[-1] if old != 'none' else 'none')

        def grey(*_):
            on = p.check(1241)
            for cid in (1237, 1238, 1239, 1244, 1236):
                p.sensitive(cid, on)
            if kind == 'ime':
                shift.set_sensitive(on)
        p.w[1241].connect('toggled', grey); grey()
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            mods = [n for n in ids if p.check(ids[n])]
            if not p.check(1241):
                new = 'none'
            elif kind == 'switch':
                new = mods[0]
            else:
                k = p.w[1236].get_active_id()
                if kind == 'ime' and shift.get_active():
                    mods.append('shift')
                new = 'none' if k in (None, 'none') else '+'.join(mods + [k])
                if new != 'none' and not mods:                  # a bare letter would never be typed again
                    message(d, S('intl', 95) % self.key_name(new), title=p.title)
                    continue
                if new != 'none' and any(v == new and o != key and o.split('.')[0][:3] in ('cht', 'chs') and o.split('.')[0] == key.split('.')[0] or
                                         v == new and ':' in o and o != key for o, v in self.keys.items()):
                    message(d, S('intl', 94) % self.key_name(new), title=p.title)
                    continue
            if new != old:
                self.keys[key] = new
                self.render_hotkey(row); self.changed()
            break
        d.destroy()

    # ------------------------------------------------------------------ apply
    def on_apply(self):
        if self.save():
            self.apply.set_sensitive(False)

    def on_ok(self):                                        # a wrong entry keeps the window open
        if not self.apply.get_sensitive() or self.save():
            self.destroy()

    def save(self):
        bad = self.wrong()
        if bad:
            self.notebook.set_current_page(self.notebook.page_num(bad[0]))
            message(self, bad[2], title='Regional Options')
            bad[0].w[bad[1]].grab_focus()
            return False
        if self.sysloc != self.sysloc0:
            if not install_locale(self.sysloc):                 # the password question was closed: everything stays as it is in the window
                if not install_locale.closed:
                    message(self, S('intl', 71), title='Regional Options')
                return False
            if DRY:
                log('would keep the system locale', self.sysloc)
            else:
                os.makedirs(os.path.dirname(SYSLOC), exist_ok=True)
                with open(SYSLOC + '.new', 'w') as fh:
                    fh.write(self.sysloc + '\n')
                os.replace(SYSLOC + '.new', SYSLOC)
            self.sysloc0 = self.sysloc
            message(self, 'The new system locale takes effect when all Windows programs that are running now have been closed.', title='Regional Options')
        f = self.fmt()
        if f != self.fmt0 and not install_locale(f):
            message(self, 'The settings for %s could not be installed, so the regional settings were not changed.' % self.names.get(f, f),
                    title='Regional Options')
            self.gen.w[1030].set_active_id(self.fmt0)
        elif f != self.fmt0:
            uid = os.getuid()
            act(['busctl', 'call', 'org.freedesktop.Accounts', '/org/freedesktop/Accounts/User%d' % uid,
                 'org.freedesktop.Accounts.User', 'SetFormatsLocale', 's', f])
            path = os.path.expanduser('~/.config/environment.d/90-paneless-formats.conf')
            body = ''.join('%s=%s\n' % (k, f) for k in ('LC_NUMERIC', 'LC_TIME', 'LC_MONETARY', 'LC_PAPER', 'LC_MEASUREMENT'))
            if DRY:
                log('would write', path, body.replace('\n', ' '))
            else:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, 'w') as fh:
                    fh.write(body)
            self.fmt0 = f
            self.save_formats()
            message(self, 'The new regional settings take effect the next time you log on.', title='Regional Options')
        else:
            self.save_formats()
        self.save_input()
        return True

    def save_formats(self):
        if DRY:
            log('would keep the formats', self.r)
            return
        before = dict(region.get())
        region.save(self.r)
        if region.get() != before:
            taskbar_clock()
            formats.wine()
            if subprocess.run(['pgrep', '-u', str(os.getuid()), '-x', 'soffice.bin'], stdout=subprocess.DEVNULL).returncode:      # else at its next document
                formats.office()

    def save_input(self):                                   # also Keyboard Properties' page
        caps = self.inp.check(1211)
        moved = self.inputs != self.inputs0 or self.keys != self.keys0
        if moved:
            groups = inputs.plan(self.inputs)[0]
            if DRY:
                log('would keep the input locales', self.inputs, self.keys)
            else:
                inputs.save(self.inputs)
                inputs.save_keys(self.keys)
            if groups != self.xkb0:
                xset(KB, '/Default/XkbDisable', 'bool', False)
                xset(KB, '/Default/XkbVariant', 'string', ','.join(v for l, v in groups))
                xset(KB, '/Default/XkbLayout', 'string', ','.join(l for l, v in groups))
            if any(map(inputs.engine, self.inputs)) != any(map(inputs.engine, self.inputs0)):       # programs take it at once
                xset('xsettings', '/Gtk/IMModule', 'string', 'fcitx' if any(map(inputs.engine, self.inputs)) else '')
            self.inputs0, self.keys0, self.xkb0, self.kept = list(self.inputs), dict(self.keys), groups, True
        grp = self.grp0 and not self.kept                       # from now on the tray sees to the key sequence, for each window by itself
        if grp != self.grp0 or caps != self.caps0:
            xset(KB, '/Default/XkbDisable', 'bool', False)
            xset(KB, '/Default/XkbOptions/Group', 'string', ','.join(o for o, on in (('grp:alt_shift_toggle', grp), ('shift:breaks_caps', caps)) if on))
            if self.caps0 and not caps:                             # the settings service only takes back options that start with grp:
                time.sleep(.5)                                      # after it has done its part
                act(['setxkbmap', '-option', ''] + (['-option', 'grp:alt_shift_toggle'] if grp else []))
            self.grp0, self.caps0 = grp, caps
        if self.inp.check(1218) != trayconf.get('language'):
            if DRY:
                log('would set tray.conf language =', self.inp.check(1218))
            else:
                trayconf.put('language', self.inp.check(1218))
