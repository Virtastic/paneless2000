"""Regional Options (intl.cpl): General, Numbers, Currency, Time, Date, Input Locales.
Functional: General (per-user formats locale via AccountsService SetFormatsLocale + environment.d;
system language via localectl/polkit) and Input Locales (xfconf keyboard-layout: XkbLayout,
XkbVariant, group-switch hot key). Numbers/Currency/Time/Date show the locale's real values."""
import datetime
import locale
import os
import re
import subprocess
import sys
import time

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


def taskbar_clock(locale):
    """The taskbar clock takes the new locale's 12 or 24 hours, at once as in Windows."""
    try:
        t = subprocess.run(['locale', 't_fmt'], capture_output=True, text=True, timeout=5, env=dict(os.environ, LC_ALL=locale)).stdout
    except (OSError, subprocess.SubprocessError):
        return
    fmt = '%-I:%M %p' if re.search(r'%-?[Ilrp]', t) else '%H:%M'
    for line in run(['xfconf-query', '-c', 'xfce4-panel', '-lv'], 5).splitlines():
        m = re.match(r'(/plugins/plugin-\d+)\s+clock$', line)
        if m:
            xset('xfce4-panel', m.group(1) + '/digital-time-format', 'string', fmt)


def long_date(fmt):
    """The long date with day and month in this language's own order, taken from its short date."""
    fmt = fmt.replace('%-', '%').replace('%e', '%d')
    day, month = fmt.find('%d'), max(fmt.find('%m'), fmt.find('%b'))
    return '%A, %B %d, %Y' if day < 0 or month < 0 or month < day else '%A %d %B %Y'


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
        p.w[1030].connect('changed', lambda *_: (self.refresh_samples(), self.changed()))

    def fmt(self):
        return self.gen.w[1030].get_active_id() or self.fmt0

    def conv(self):
        """localeconv() + strftime samples for the selected locale (C fallback)."""
        old = locale.setlocale(locale.LC_ALL)
        try:
            locale.setlocale(locale.LC_ALL, self.fmt())
            c = locale.localeconv()
            d = datetime.datetime.now()
            info = {'c': c, 'num': locale.format_string('%.2f', 123456789, grouping=True),
                    'neg': locale.format_string('%.2f', -123456789, grouping=True),
                    'cur': locale.currency(123456789, grouping=True), 'curneg': locale.currency(-123456789, grouping=True),
                    'time': d.strftime(locale.nl_langinfo(locale.T_FMT).replace('%r', '%I:%M:%S %p').replace('%I', '%-I')), 'tfmt': locale.nl_langinfo(locale.T_FMT),
                    'am': locale.nl_langinfo(locale.AM_STR), 'pm': locale.nl_langinfo(locale.PM_STR),
                    'dfmt': locale.nl_langinfo(locale.D_FMT), 'date': d.strftime(locale.nl_langinfo(locale.D_FMT)),
                    'long': d.strftime(long_date(locale.nl_langinfo(locale.D_FMT)))}
        except (locale.Error, ValueError):
            info = None
        finally:
            try:
                locale.setlocale(locale.LC_ALL, old)
            except locale.Error:
                pass
        return info

    # ------------------------------------------------------------------ Numbers / Currency / Time / Date (display)
    def build_numbers(self):
        self.num = DlgPage('intl', '103'); add_page(self, self.num)

    def build_currency(self):
        self.cur = DlgPage('intl', '104'); add_page(self, self.cur)

    def build_time(self):
        self.tim = DlgPage('intl', '105'); add_page(self, self.tim)

    def build_date(self):
        self.dat = DlgPage('intl', '106'); add_page(self, self.dat)
        self.refresh_samples()

    def refresh_samples(self):
        i = self.conv()
        if not i:
            return
        c = i['c']
        n = self.num
        for cid, v in ((1004, i['num']), (1005, i['neg']), (1009, i['num']), (1010, i['neg'])):
            n.text(cid, v)
        for cid, v in ((1070, c['decimal_point'] or '.'), (1072, '2'), (1073, c['thousands_sep'] or ' '),
                       (1074, '123,456,789' if c['grouping'] else '123456789'), (1076, '-'),
                       (1078, '-1.1'), (1080, '0.7'), (1079, ';' if c['decimal_point'] == ',' else ','),
                       (1081, 'U.S.' if 'US' in self.fmt() else 'Metric'), (1083, '0123456789'), (1085, 'Never')):
            n.combo(cid, [v], v)
        m = self.cur
        m.text(1004, i['cur']); m.text(1005, i['curneg'])
        for cid, v in ((1071, c['currency_symbol']), (1077, '%s1.1' % c['currency_symbol']), (1078, '-%s1.1' % c['currency_symbol']),
                       (1070, c['mon_decimal_point'] or '.'), (1072, str(c['frac_digits'] if c['frac_digits'] < 127 else 2)),
                       (1073, c['mon_thousands_sep'] or ' '), (1074, '123,456,789')):
            m.combo(cid, [v], v)
        t = self.tim
        win_t = i['tfmt'].replace('%H', 'HH').replace('%I', 'h').replace('%l', 'h').replace('%M', 'mm').replace('%S', 'ss').replace('%p', 'tt').replace('%r', 'h:mm:ss tt').replace('%T', 'HH:mm:ss')
        t.text(1004, i['time']); t.text(1009, '')
        for cid, v in ((1090, win_t), (1079, ':'), (1091, i['am']), (1092, i['pm'])):
            t.combo(cid, [v], v)
        d = self.dat
        win_d = i['dfmt'].replace('%m', 'MM').replace('%d', 'dd').replace('%Y', 'yyyy').replace('%y', 'yy')
        d.text(1102, '1930'); d.text(1103, '2029')
        d.combo(1101, ['Gregorian Calendar'], 'Gregorian Calendar')
        d.text(1004, i['date']); d.text(1005, i['long'])
        for cid, v in ((1106, win_d), (1079, '/' if '/' in i['date'] else '.'), (1107, 'dddd, MMMM dd, yyyy')):
            d.combo(cid, [v], v)
        for page in (n, m, t, d):
            for cid, w in page.w.items():
                if isinstance(w, Gtk.Entry):
                    w.set_editable(False); w.set_can_focus(False)
                    w.get_style_context().add_class('ment2k-cpl2-readonly')
        for cid in (1101, 1102, 1103):
            d.sensitive(cid, False)
        for cid in (1009, 1010, 1011, 1012, 1082, 1083, 1084, 1085):
            n.hide(cid)
        t.hide(1009)
        d.hide(1105); d.hide(1108); d.hide(1011); d.hide(1012); d.hide(1009); d.hide(1010)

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
    def save(self):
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
            taskbar_clock(f)
            message(self, 'The new regional settings take effect the next time you log on.', title='Regional Options')
        self.save_input()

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
