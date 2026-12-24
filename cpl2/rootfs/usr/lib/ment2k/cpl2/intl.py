"""Regional Options (intl.cpl): General, Numbers, Currency, Time, Date, Input Locales.
Functional: General (per-user formats locale via AccountsService SetFormatsLocale + environment.d;
system language via localectl/polkit) and Input Locales (xfconf keyboard-layout: XkbLayout,
XkbVariant, group-switch hot key). Numbers, Time and Date: what our own programs write (ment2k_region), at once as in Windows, and the
taskbar clock. Greyed there and on Currency: values that no program here reads; they show the locale's own."""
import os
import re
import subprocess
import sys
import time

import ment2k_region as region
from cplbase import Gtk, Sheet, DRY, fill, act, xset, xfq, run, read, message, log, pick_tab
from gi.repository import PangoCairo
import w2kdlg
from w2kdlg import DlgPage, add_page, fit_sheet, S
sys.path.append('/usr/local/lib/ment2k/tray')
import trayconf  # noqa: E402
from langicon import COUNTRY, lang_code  # noqa: E402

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
    m = re.search(r'^LC_TIME=(\S+)$', read(os.path.expanduser('~/.config/environment.d/90-ment2k-formats.conf')), re.M)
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
    __gtype_name__ = 'Ment2kLangBox'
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


def install_locale(name):
    """A locale programs cannot load would put them back to plain English, so it is built first (asks for the password)."""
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
    return act(['/usr/sbin/locale-gen', name], root=True, timeout=300)[0] == 0 and (DRY or there())


def taskbar_clock():
    """The taskbar clock and its tip take the new formats at once, as in Windows."""
    r = region.get()
    for line in run(['xfconf-query', '-c', 'xfce4-panel', '-lv'], 5).splitlines():
        m = re.match(r'(/plugins/plugin-\d+)\s+clock$', line)
        if m:
            xset('xfce4-panel', m.group(1) + '/digital-time-format', 'string', region.strftime_of(region.no_seconds(r['time'])))
            xset('xfce4-panel', m.group(1) + '/tooltip-format', 'string', region.strftime_of(r['ldate']))


def currency(loc):
    """The system's own sign for the locale's money: newer than the CD's (the euro)."""
    try:
        return subprocess.run(['locale', 'currency_symbol'], capture_output=True, text=True, timeout=5, env=dict(os.environ, LC_ALL=loc)).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ''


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
        tv = p.w[1035]
        store = Gtk.ListStore(bool, str)
        tv.set_model(store)
        for c in tv.get_columns():
            tv.remove_column(c)
        tr = Gtk.CellRendererToggle(); tr.set_activatable(False)
        col = Gtk.TreeViewColumn(); col.pack_start(tr, False); col.add_attribute(tr, 'active', 0)
        tx = Gtk.CellRendererText(); col.pack_start(tx, True); col.add_attribute(tx, 'text', 1)
        tv.append_column(col); tv.set_headers_visible(False)
        for g in sorted(LANG_GROUPS):                        # all scripts render out of the box (UTF-8 + Noto)
            store.append([True, g])
        p.click(1037, lambda: message(self, 'All language groups are installed on this computer.', title='Advanced Regional Options'))
        p.w[1030].connect('changed', lambda *_: (self.new_locale(), self.changed()))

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
                    w.get_style_context().add_class('ment2k-cpl2-readonly')
        for cid in (1009, 1010, 1011, 1012, 1082, 1083, 1084, 1085):
            n.hide(cid)
        t.hide(1009)
        for cid in (1105, 1108, 1011, 1012, 1009, 1010):
            d.hide(cid)
        for page, cids in ((n, (1072, 1076, 1078, 1080, 1079, 1081)), (m, (1071, 1077, 1078, 1070, 1072, 1073, 1074)), (d, (1101, 1102))):
            for cid in cids:                                            # nothing reads these
                page.sensitive(cid, False)
        # key: (page, control, the field's name in the messages)
        self.fields = {'dec': (n, 1070, 13), 'tho': (n, 1073, 16), 'time': (t, 1090, 25), 'tsep': (t, 1079, 17), 'am': (t, 1091, 18),
                       'pm': (t, 1092, 19), 'sdate': (d, 1106, 26), 'dsep': (d, 1079, 20), 'ldate': (d, 1107, 27)}
        self.filling = True
        for key, (page, cid, _n) in self.fields.items():
            page.w[cid].connect('changed', lambda w, k=key: self.edited(k))
        n.w[1074].connect('changed', lambda *_: self.edited('grp'))
        d.updown(1104, 1103, 99, 9999)
        d.w[1103].connect('changed', lambda *_: self.edited('year2'))
        self.show_formats(dict(region.get()) if self.fmt() == self.fmt0 else region.chosen(self.fmt()))

    def new_locale(self):
        self.show_formats(region.chosen(self.fmt()))

    def show_formats(self, r):
        """Fill the four pages with the formats R."""
        self.r = r
        self.filling, self.gone = True, {}
        n, m, t, d = self.num, self.cur, self.tim, self.dat
        for key, more in (('dec', '.,'), ('tho', ',.'), ('time', r['times']), ('tsep', ':'), ('am', [r['am']]), ('pm', [r['pm']]),
                          ('sdate', r['sdates']), ('dsep', '/-.'), ('ldate', r['ldates'])):
            page, cid, _n = self.fields[key]
            page.combo(cid, list(dict.fromkeys([r[key], *more]) if len(key) < 5 and key != 'time' else dict.fromkeys([*more, r[key]])), r[key])
            page.w[cid].get_child().set_text(r[key])
        self.groupings()
        for cid, v in ((1072, r['digits']), (1076, r['neg']), (1080, S('intl', 8 if r['lzero'] == '1' else 7)), (1079, r['list']),
                       (1078, MINUS[int(r['negnum'])].replace('-', r['neg']).replace('1', '1%s1' % r['dec'])),
                       (1081, S('intl', 10 if r['measure'] == '1' else 9))):
            n.combo(cid, [v], v)
        money = currency(self.fmt()) or r['cur']
        one = '1%s1' % r['mdec']
        amount = region.group('123456789', dict(r, grp=r['mgrp'], tho=r['mtho'])) + (r['mdec'] + '0' * int(r['cdig']) if r['cdig'] != '0' else '')
        pos, neg = POSITIVE[int(r['icur'])], NEGATIVE[int(r['ineg'])]
        money_in = lambda how, what: how.replace('1', what).replace('$', money)
        m.text(1004, money_in(pos, amount)); m.text(1005, money_in(neg, amount))
        for cid, v in ((1071, money), (1077, money_in(pos, one)), (1078, money_in(neg, one)), (1070, r['mdec']), (1072, r['cdig']), (1073, r['mtho']),
                       (1074, region.group('123456789', dict(r, grp=r['mgrp'], tho=r['mtho'])))):
            m.combo(cid, [v], v)
        d.combo(1101, ['Gregorian Calendar'], 'Gregorian Calendar')
        d.text(1103, r['year2'])
        self.filling = False
        self.samples()

    def groupings(self):
        self.num.combo(1074, [(g, region.group('123456789', dict(self.r, grp=g))) for g in dict.fromkeys([*GROUPS, self.r['grp']])], self.r['grp'])

    def edited(self, key):
        """A field changed: the samples follow; a separator also changes the format that holds it, and the other way round."""
        if self.filling:
            return
        self.filling = True
        r, old = self.r, dict(self.r)
        if key == 'grp':
            r['grp'] = self.num.w[1074].get_active_id() or r['grp']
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
        if key == 'tho':
            self.groupings()
        self.filling = False
        self.samples()
        self.changed()

    def samples(self):
        r, n = self.r, self.num
        whole = region.group('123456789', r) + r['dec'] + '0' * int(r['digits'])
        n.text(1004, whole); n.text(1005, MINUS[int(r['negnum'])].replace('-', r['neg']).replace('1', whole))
        self.tim.text(1004, region.picture(r['time'], None, r))
        self.dat.text(1004, region.picture(r['sdate'], None, r)); self.dat.text(1005, region.picture(r['ldate'], None, r))
        if r['year2'].isdigit():
            self.dat.text(1102, str(int(r['year2']) - 99))

    def wrong(self):
        """The first field with something Windows does not take: (page, control, message)"""
        r = self.r
        for key in ('dec', 'tho', 'tsep', 'am', 'pm', 'dsep'):
            page, cid, name = self.fields[key]
            v = r[key]
            if re.search(r'\d', v) or (not v and key in ('dec', 'tsep', 'dsep')) or len(v) > (8 if key in ('am', 'pm') else 3) \
                    or (key in ('tsep', 'dsep') and re.search(r"[a-zA-Z']", v)):
                return page, cid, S('intl', 12) % S('intl', name)
        for key, letters, need, err in (('time', 'Hhmst', 'hH', 5), ('sdate', 'dMy', 'd', 6), ('ldate', 'dMy', 'dMy', 6)):
            page, cid, name = self.fields[key]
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
        self.inputs = [(l, var[i] if i < len(var) else '') for i, l in enumerate(lay)]
        self.inputs0 = list(self.inputs)
        for cid, h in ((1203, 20), (1231, 20)):             # text left, layout / key sequence right-aligned
            col = p.w[cid].get_column(0)
            old, text = col.get_cells()[:2]
            text.set_property('height', h)
            col.clear()
            if cid == 1203:
                box = LangBox()
                col.pack_start(box, False)
                col.set_cell_data_func(box, lambda c, r, m, it, d: setattr(r, 'code', lang_code(m[it][2][0])))
            right = Gtk.CellRendererText(xalign=1.0, height=h)
            text.set_property('xpad', 0 if cid == 1203 else 1)
            right.set_property('xpad', 1)
            col.pack_start(text, True); col.pack_end(right, False)
            col.add_attribute(text, 'text', 1)
            col.set_cell_data_func(right, self.right_text)
            p.move_ctrl(cid, h=(p.outer[cid]._w2k_rect[3] - 4) // 20 * 20 + 4)      # a list box shows whole rows
        p.w[1203].get_selection().connect('changed', lambda *_: self.input_buttons())
        p.click(1204, self.add_input)
        p.click(1206, self.remove_input)
        p.click(1213, self.set_default)
        p.click(1205, lambda: message(self, 'Keyboard layout: %s' % self.desc(*self.sel_input()), title='Input Locale Properties'))
        p.hide(1230)
        opts = xfq(KB, '/Default/XkbOptions/Group', '')
        self.caps0 = 'shift:breaks_caps' in opts                    # "To turn off Caps Lock": the Caps Lock key, or Shift
        p.check(1211 if self.caps0 else 1210, True)
        p.w[1211].connect('toggled', self.changed)
        self.hotkey0 = 'grp:alt_shift_toggle' in opts
        self.hk_on = self.hotkey0
        p.click(1235, self.hotkey)
        p.check(1218, trayconf.get('language'))              # tray/langicon.py
        p.w[1218].connect('toggled', self.changed)
        self.fill_inputs()

    def right_text(self, col, cell, model, it, data):
        v = model[it][2]
        cell.set_property('text', v if isinstance(v, str) else self.layout(*v))

    def input_buttons(self):
        """Nothing to remove, and nothing to make the default, when there is one locale / it is the default."""
        self.inp.sensitive(1206, len(self.inputs) > 1)
        self.inp.sensitive(1218, len(self.inputs) > 1)
        self.inp.sensitive(1213, self.sel_input() != self.inputs[0])

    def desc(self, l, v=''):
        if v:
            for vv, d in self.variants.get(l, []):
                if vv == v:
                    return d
        return COUNTRY.get(l) or self.laydesc.get(l, l)

    def layout(self, l, v=''):
        """The keyboard layout's name, as Win2K writes it."""
        return self.desc(l, v) if v else {'us': 'US', 'gb': 'United Kingdom'}.get(l) or self.laydesc.get(l, l)

    def fill_inputs(self):
        st = self.inp.w[1203].get_model()
        st.clear()
        for i, (l, v) in enumerate(self.inputs):
            st.append(['', self.desc(l), (l, v)])
        sel = self.inp.w[1203].get_selection()
        if len(st):
            sel.select_path(Gtk.TreePath.new_first())
        self.input_buttons()
        self.render_hotkey()

    def render_hotkey(self):
        st = self.inp.w[1231].get_model()
        st.clear()
        st.append(['', 'Switch between input locales', 'Left Alt+Shift' if self.hk_on else '(None)'])
        for l, v in self.inputs:
            st.append(['', 'Switch to %s - %s' % (self.desc(l), self.layout(l, v)), '(None)'])
        self.inp.w[1231].get_selection().select_path(Gtk.TreePath.new_first())

    def sel_input(self):
        m, it = self.inp.w[1203].get_selection().get_selected()
        return m[it][2] if it else self.inputs[0]

    def add_input(self):
        d = w2kdlg.dialog(self, 'intl', '110')
        langs = sorted(((l, self.desc(l)) for l, _ in self.layouts), key=lambda x: x[1].lower())
        d.page.combo(1219, [(l, desc) for l, desc in langs], 'de')
        def upd(*_):
            l = d.page.w[1219].get_active_id() or 'us'
            d.page.combo(1220, [('', self.layout(l))] + self.variants.get(l, []), '')
        d.page.w[1219].connect('changed', upd); upd()
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            item = (d.page.w[1219].get_active_id() or 'us', d.page.w[1220].get_active_id() or '')
            if item not in self.inputs and len(self.inputs) < 4:
                if len(self.inputs) == 1:
                    self.hk_on = True                       # as in Windows: Left Alt+Shift is there with the second locale
                self.inputs.append(item); self.fill_inputs(); self.changed()
        d.destroy()

    def remove_input(self):
        it = self.sel_input()
        if len(self.inputs) > 1 and it in self.inputs:
            self.inputs.remove(it); self.fill_inputs(); self.changed()

    def set_default(self):
        it = self.sel_input()
        if it in self.inputs:
            self.inputs.remove(it); self.inputs.insert(0, it); self.fill_inputs(); self.changed()

    def hotkey(self):
        q = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.YES_NO, title='Change Key Sequence',
                              text='Enable the Left Alt+Shift key sequence to switch between input locales?')
        r = q.run(); q.destroy()
        self.hk_on = r == Gtk.ResponseType.YES
        self.render_hotkey(); self.changed()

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
        f = self.fmt()
        if f != self.fmt0 and not install_locale(f):
            message(self, 'The settings for %s could not be installed, so the regional settings were not changed.' % self.names.get(f, f),
                    title='Regional Options')
            self.gen.w[1030].set_active_id(self.fmt0)
        elif f != self.fmt0:
            uid = os.getuid()
            act(['busctl', 'call', 'org.freedesktop.Accounts', '/org/freedesktop/Accounts/User%d' % uid,
                 'org.freedesktop.Accounts.User', 'SetFormatsLocale', 's', f])
            path = os.path.expanduser('~/.config/environment.d/90-ment2k-formats.conf')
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

    def save_input(self):                                   # also Keyboard Properties' page
        if self.inputs != self.inputs0:
            xset(KB, '/Default/XkbDisable', 'bool', False)
            xset(KB, '/Default/XkbLayout', 'string', ','.join(l for l, v in self.inputs))
            xset(KB, '/Default/XkbVariant', 'string', ','.join(v for l, v in self.inputs))
            self.inputs0 = list(self.inputs)
        caps = self.inp.check(1211)
        if self.hk_on != self.hotkey0 or caps != self.caps0:
            xset(KB, '/Default/XkbDisable', 'bool', False)
            xset(KB, '/Default/XkbOptions/Group', 'string', ','.join(o for o, on in (('grp:alt_shift_toggle', self.hk_on),
                                                                                    ('shift:breaks_caps', caps)) if on))
            if self.caps0 and not caps:                             # the settings service only takes back options that start with grp:
                time.sleep(.5)                                      # after it has done its part
                act(['setxkbmap', '-option', ''] + (['-option', 'grp:alt_shift_toggle'] if self.hk_on else []))
            self.hotkey0, self.caps0 = self.hk_on, caps
        if self.inp.check(1218) != trayconf.get('language'):
            if DRY:
                log('would set tray.conf language =', self.inp.check(1218))
            else:
                trayconf.put('language', self.inp.check(1218))
