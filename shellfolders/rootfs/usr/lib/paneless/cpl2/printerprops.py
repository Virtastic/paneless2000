"""<Printer> Properties (General, Sharing, Ports, Advanced, Device Settings) and Printing Preferences / Printing Defaults over CUPS.
Layout: refs/digi-addprinter-9-properties.jpg, epson-prop-sharing.gif, epson-prop-ports.gif, epson-printer-ports.gif,
reskit-tcpip-port-config.gif. What CUPS cannot do is grey. Preferences are the user's own (lpoptions), the rest is the printer's
(lpadmin: CUPS asks for authorisation when it wants it)."""
import re
import os
import threading

from cplbase import Gtk, Gdk, GLib, Pango, Sheet, icon, message, sunken, pick_tab, log
import cairo
import cupsinfo
import cupsipp
import printadmin as pa
import printhours
from hdwwiz import text
from w2kdlg import Etched, GroupBox, UpDown, fit_sheet, add_page
from wizard97 import FixedPage, PPage, PDialog, px, radio, sized
from addprinter import DriverLists, new_port, chosen, simple_list, share_server, typeahead, LOCAL_TYPES

PW, PH = 378, 354

SIZES = {'Env10': 'Envelope #10', 'EnvDL': 'Envelope DL', 'EnvC5': 'Envelope C5', 'EnvC6': 'Envelope C6', 'EnvB5': 'Envelope B5',
         'EnvMonarch': 'Envelope Monarch', 'Env9': 'Envelope #9', 'LetterSmall': 'Letter Small', 'A4Small': 'A4 Small',
         'DoublePostcard': 'Double Postcard', 'JISB5': 'B5 (JIS)', 'ISOB5': 'B5 (ISO)', 'FanFoldGerman': 'German Std Fanfold'}
WORDS = {'NoTumble': '', 'None': 'None', 'DuplexNoTumble': 'Flip on Long Edge', 'DuplexTumble': 'Flip on Short Edge', 'Gray': 'Black & White',
         'KGray': 'Black & White', 'RGB': 'Color', 'CMYK': 'Color', 'CMY': 'Color', 'Auto': 'Automatically Select', 'True': 'Installed', 'False': 'Not Installed'}
INSTALLABLE = re.compile(r'^(HP)?Option\d|Installed|Installable|^Duplexer|OptionDuplex|Finisher|^InstMem|^(VM|RAM)Option', re.I)


def nice(value, key=''):
    """the words Win2K's driver would show for a PPD choice"""
    if key == 'PageSize':
        base = value.split('.')[0]
        return SIZES.get(base, re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', base)) + (' (borderless)' if value.lower().endswith('.fullbleed') else '')
    if key == 'Resolution' or re.match(r'^\d+(x\d+)?dpi$', value):
        m = re.match(r'^(\d+)(?:x(\d+))?dpi$', value)
        return '%s x %s dpi' % (m.group(1), m.group(2) or m.group(1)) if m else value
    if value in ('True', 'False') and not INSTALLABLE.search(key):
        return 'On' if value == 'True' else 'Off'
    return WORDS.get(value) or re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', value.replace('_', ' ')) or value


def wait(win, fn):
    """run fn() in a thread with the window blocked; the main loop goes on, so the password box can be used"""
    loop, box = GLib.MainLoop(), []

    def run():
        try:
            r = fn()
        except Exception as e:
            log('failed:', repr(e))
            r = 'The operation could not be completed.'
        box.append(r)
        GLib.idle_add(loop.quit)
    block = win.connect('delete-event', lambda *_: True)
    child = win.get_child()
    gw = win.get_window()
    child.set_sensitive(False)
    gw and gw.set_cursor(Gdk.Cursor.new_from_name(win.get_display(), 'wait'))
    threading.Thread(target=run, daemon=True).start()
    loop.run()
    child.set_sensitive(True)
    win.disconnect(block)
    gw and gw.set_cursor(None)
    return box[0]


def combo(items, active=None):
    """items [(value, text)]"""
    c = Gtk.ComboBoxText()
    for v, t in items:
        c.append(v, t)
    if active is not None:
        c.set_active_id(active)
    r = c.get_cells()
    if r:
        r[0].set_property('ellipsize', Pango.EllipsizeMode.END)
    return c


class QSheet(Sheet):
    """a sheet that stays open when a change was refused"""

    def __init__(self, title, icon_name, parent=None):
        super().__init__(title, icon_name, apply_cb=lambda: None, parent=parent)
        self.loading = True

    def new_page(self, title):
        p = FixedPage(PW, PH); p.set_size_request(PW, PH)
        p.get_style_context().add_class('paneless-dlgpage')
        add_page(self, p, title)
        return p

    def changed(self, *_):
        if not self.loading:
            self.apply.set_sensitive(True)

    def save(self):
        return ''

    def on_apply(self):
        err = self.save()
        if err is None:                                         # the password question was closed: everything stays as it was typed
            return False
        if err:
            message(self, 'Printer settings could not be saved. %s' % err, Gtk.MessageType.ERROR)
            return False
        self.apply.set_sensitive(False)
        return True

    def on_ok(self):
        if self.apply.get_sensitive() and not self.on_apply():
            return
        self.destroy()

    def open(self, tab=None):
        fit_sheet(self, PW)
        self.show_all()
        pick_tab(self, tab)
        self.loading = False


def off(w):
    w.set_sensitive(False)
    return w


def missing(queue):
    message(None, "The printer '%s' cannot be found.\n\nIt may have been deleted, or the print spooler service is not running."
            % queue.replace('_', ' '), Gtk.MessageType.ERROR, title='Printers')


# ------------------------------------------------------------------------------------------ options as a tree
class OptionTree:
    """'Name: value' rows below headings; a click on a row lists the choices, as in Win2K's driver trees"""

    def __init__(self, changed):
        self.values, self.changed = {}, changed
        self.st = Gtk.TreeStore(str, object, str)               # markup, Option, icon
        tv = self.tv = Gtk.TreeView(model=self.st, headers_visible=False, enable_tree_lines=True)
        c = Gtk.TreeViewColumn()
        i = Gtk.CellRendererPixbuf(); c.pack_start(i, False); c.add_attribute(i, 'icon-name', 2)
        r = Gtk.CellRendererText(); r.set_property('ypad', 0); c.pack_start(r, True); c.add_attribute(r, 'markup', 0)
        tv.append_column(c)
        tv.connect('button-release-event', self._click)
        tv.connect('row-activated', lambda t, path, c: self._menu(path, None))

    def head(self, title, parent=None, icon_name=None):
        return self.st.append(parent, (GLib.markup_escape_text(title), None, icon_name))

    def _markup(self, o, v):
        return '%s: <u>%s</u>' % (GLib.markup_escape_text(o.text), GLib.markup_escape_text(nice(v, o.key)))

    def add(self, parent, o):
        self.st.append(parent, (self._markup(o, self.values.get(o.key, o.value)), o, None))

    def _click(self, tv, ev):
        hit = tv.get_path_at_pos(int(ev.x), int(ev.y)) if ev.button == 1 else None
        if hit:
            self._menu(hit[0], ev)
        return False

    def _menu(self, path, ev):
        o = self.st[path][1]
        if o is None:
            return
        m = Gtk.Menu()
        cur = self.values.get(o.key, o.value)
        for v in o.choices:
            mi = Gtk.CheckMenuItem(label=nice(v, o.key), draw_as_radio=True, active=v == cur)
            mi.connect('activate', lambda w, v=v: self._set(path, o, v))
            m.append(mi)
        m.show_all()
        m.attach_to_widget(self.tv)
        r = self.tv.get_cell_area(path, self.tv.get_column(0))
        r.x, r.y = self.tv.convert_bin_window_to_widget_coords(r.x, r.y)
        m.popup_at_rect(self.tv.get_window(), r, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, ev)

    def _set(self, path, o, v):
        if v != self.values.get(o.key, o.value):
            self.values[o.key] = v
            self.st[path][0] = self._markup(o, v)
            self.changed()


# ------------------------------------------------------------------------------------------ Printing Preferences
class Preferences(QSheet):
    """system=False: the user's own settings; True: the printer's defaults (Advanced tab, Printing Defaults)"""

    def __init__(self, queue, system=False, parent=None):
        self.q, self.system = queue, system
        name = queue.replace('_', ' ')
        super().__init__('%s Printing %s' % (name, 'Defaults' if system else 'Preferences'), 'paneless-printer', parent)
        self.opt = pa.options(queue, system)
        at = pa.attributes(queue, system)
        get = lambda k, d: at.get(k) or at.get(k + '-default') or d
        self.new = {}
        o = self.opt

        p = self.new_page('Layout')
        p.at(GroupBox('Orientation'), 11, 11, 180, 88)
        self.port = p.at(radio('_Portrait'), 22, 29); self.land = p.at(radio('_Landscape', self.port), 22, 50)
        self.rot = p.at(radio('_Rotated Landscape', self.port), 22, 71)
        {'4': self.land, '5': self.rot}.get(get('orientation-requested', '3'), self.port).set_active(True)
        for r, v in ((self.port, '3'), (self.land, '4'), (self.rot, '5')):
            r.connect('toggled', lambda w, v=v: w.get_active() and self.put_('orientation-requested', v))
        self.dkey = next((k for k in ('Duplex', 'EFDuplex', 'KD03Duplex', 'sides') if k in o), None)
        p.at(GroupBox('Print on Both Sides (Duplex)'), 11, 107, 180, 88)
        modes = (('_None', ('None', 'one-sided', 'False')), ('_Flip on Long Edge', ('DuplexNoTumble', 'two-sided-long-edge')),
                 ('Fl_ip on Short Edge', ('DuplexTumble', 'two-sided-short-edge')))
        first = None
        for k, (label, vals) in enumerate(modes):
            r = radio(label, first); first = first or r
            p.at(r, 22, 125 + 21 * k)
            v = next((c for c in o[self.dkey].choices if c in vals), None) if self.dkey else None
            if v is None:
                off(r)
            else:
                r.set_active(o[self.dkey].value == v)
                r.connect('toggled', lambda w, v=v: w.get_active() and self.put_(self.dkey, v))
        p.at(GroupBox('Page Order'), 11, 203, 180, 67)
        f = p.at(radio('Fron_t to Back'), 22, 221); b = p.at(radio('_Back to Front', f), 22, 242)
        b.set_active(get('outputorder', 'normal') == 'reverse')
        b.connect('toggled', lambda w: self.put_('outputorder', 'reverse' if w.get_active() else 'normal'))
        l = Gtk.Label.new_with_mnemonic('Pages Per _Sheet:'); p.at(l, 11, 285)
        self.nup = combo([(n, n) for n in ('1', '2', '4', '6', '9', '16')], get('number-up', '1'))
        p.at(self.nup, 113, 281, 78, 21); l.set_mnemonic_widget(self.nup)
        self.nup.connect('changed', lambda w: self.put_('number-up', w.get_active_id()))
        self.view = Gtk.DrawingArea(); self.view.connect('draw', self.preview); p.at(self.view, 205, 16, 162, 286)
        p.at(sized('Ad_vanced...', self.advanced, 90), 277, 321)

        p = self.new_page('Paper/Quality')
        p.at(GroupBox('Tray Selection'), 11, 11, 356, 79)
        self.pick(p, 'Paper _Source:', ('InputSlot',), 32)
        self.pick(p, '_Media:', ('MediaType',), 60)
        p.at(GroupBox('Quality Settings'), 11, 98, 356, 52)
        self.pick(p, '_Quality:', ('Resolution', 'cupsPrintQuality', 'OutputMode', 'PrintQuality', 'Quality'), 119)
        p.at(GroupBox('Color'), 11, 158, 356, 48)
        self.ckey = next((k for k in ('ColorModel', 'ColorMode', 'print-color-mode') if k in o), None)
        grey = re.compile(r'gr[ae]y|mono|black', re.I)
        bw = next((c for c in o[self.ckey].choices if grey.search(c)), None) if self.ckey else None
        co = next((c for c in o[self.ckey].choices if not grey.search(c)), None) if self.ckey else None
        a = p.at(radio('_Black & White'), 22, 177); c = p.at(radio('_Color', a), 150, 177)
        c.set_active(bool(self.ckey) and o[self.ckey].value != bw and co is not None)
        a.connect('toggled', lambda w: self.put_(self.ckey, bw if w.get_active() else co))
        if not (bw and co):
            off(a); off(c)
        p.at(sized('Ad_vanced...', self.advanced, 90), 277, 321)
        self.open()

    def pick(self, p, label, keys, y):
        l = Gtk.Label.new_with_mnemonic(label); p.at(l, 22, y + 4)
        k = next((k for k in keys if k in self.opt), None)
        c = combo([(v, nice(v, k)) for v in self.opt[k].choices], self.opt[k].value) if k else off(combo([]))
        p.at(c, 131, y, 225, 21); l.set_mnemonic_widget(c)
        if k:
            c.connect('changed', lambda w: self.put_(k, w.get_active_id()))

    def put_(self, k, v):
        if v is not None and not self.loading:
            self.new[k] = v
            self.view.queue_draw()
            self.changed()

    def preview(self, w, cr):
        """a small page with text lines, turned and divided like the settings"""
        W, H = w.get_allocated_width(), w.get_allocated_height()
        land = not self.port.get_active()
        n = int(self.nup.get_active_id() or 1)
        cols, rows = {1: (1, 1), 2: (2, 1), 4: (2, 2), 6: (3, 2), 9: (3, 3), 16: (4, 4)}[n]
        if land:
            pw, ph = 140, 108
            if n in (2, 6):
                cols, rows = rows, cols
        else:
            pw, ph = 108, 140
            if n in (2, 6):                              # CUPS turns the sheet for 2 and 6 pages
                pw, ph = 140, 108
        x, y = (W - pw) // 2, 24
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        cr.set_source_rgb(0.5, 0.5, 0.5); cr.rectangle(x + 4, y + 4, pw, ph); cr.fill()
        cr.set_source_rgb(1, 1, 1); cr.rectangle(x, y, pw, ph); cr.fill()
        cr.set_source_rgb(0, 0, 0); cr.set_line_width(1); cr.rectangle(x + .5, y + .5, pw - 1, ph - 1); cr.stroke()
        cw, ch = pw / cols, ph / rows
        for r in range(rows):
            for c in range(cols):
                if n > 1:
                    cr.rectangle(int(x + c * cw) + 3.5, int(y + r * ch) + 3.5, int(cw) - 7, int(ch) - 7); cr.stroke()
                m = 12 if n == 1 else 7
                k = 0
                while m + k * 5 < ch - m:
                    cr.rectangle(int(x + c * cw) + m, int(y + r * ch) + m + k * 5, max(2, int(cw) - 2 * m - (9 if k % 6 == 5 else 0)), 1)
                    k += 1
                cr.fill()
        return False

    def advanced(self):
        d = PDialog(self, '%s Advanced Options' % self.q.replace('_', ' '), 402, 376)
        t = OptionTree(lambda: None)
        t.values = {k: v for k, v in self.new.items() if k in self.opt}
        root = t.head('%s Advanced Document Settings' % self.q.replace('_', ' '), None, 'paneless-printer')
        paper = t.head('Paper/Output', root); rest = t.head('Printer Features', root)
        for k, o in self.opt.items():
            if not INSTALLABLE.search(k) and len(o.choices) > 1:
                t.add(paper if k in ('PageSize', 'InputSlot', 'MediaType', 'OutputBin') else rest, o)
        d.at(sunken(t.tv), 11, 11, 380, 318); t.tv.expand_all()
        d.buttons(235, 341, 316, 341)
        if d.ask():
            for k, v in t.values.items():
                if v != self.new.get(k, self.opt[k].value):
                    self.put_(k, v)
            d.destroy()

    def save(self):
        new = dict(self.new)
        err = wait(self, lambda: pa.set_options(self.q, new, self.system))
        if not err:
            for k, v in new.items():
                if k in self.opt:
                    self.opt[k].value = v
            self.new = {}
        return err


# ------------------------------------------------------------------------------------------ Properties
class PortTypes(PDialog):
    """Printer Ports (refs/epson-printer-ports.gif)"""

    def __init__(self, parent):
        super().__init__(parent, 'Printer Ports', 345, 176, lambda: '' if chosen(self.tv) else 'Select a port type.')
        l = Gtk.Label.new_with_mnemonic('_Available port types:'); self.at(l, 11, 11)
        self.tv, st = simple_list(); l.set_mnemonic_widget(self.tv)
        for t in LOCAL_TYPES:
            st.append([t, t])
        self.at(sunken(self.tv), 11, 29, 324, 95)
        self.at(sized('New Port Type...', None, 113), 11, 136)
        self.buttons(179, 136, 260, 136, 'New _Port...')
        self.tv.set_cursor(Gtk.TreePath(0))


class TcpConfig(PDialog):
    """Configure Standard TCP/IP Port Monitor (refs/reskit-tcpip-port-config.gif); SNMP status is CUPS's own business"""

    def __init__(self, parent, port):
        from urllib.parse import urlsplit, unquote
        super().__init__(parent, 'Configure Standard TCP/IP Port Monitor', 405, 300, self.verify)
        u = urlsplit(port.uri)
        raw = port.uri.startswith('socket:')
        nb = Gtk.Notebook(); nb.get_style_context().add_class('paneless-sheet')
        p = PPage(); p.set_size_request(385, 228); nb.append_page(p, Gtk.Label(label='Port Settings')); self.at(nb, 6, 6, 393, 254)
        p.at(text('Port Name:'), 15, 17); e = p.at(Gtk.Entry(text=port.name, editable=False), 180, 13, 200, 21); off(e)
        l = Gtk.Label.new_with_mnemonic('Printer Name or IP _Address:'); p.at(l, 15, 46)
        self.h = p.at(Gtk.Entry(text=u.hostname or '', activates_default=True), 180, 42, 200, 21); l.set_mnemonic_widget(self.h)
        p.at(GroupBox('Protocol'), 15, 70, 366, 42)
        self.raw = p.at(radio('_Raw'), 83, 86); self.lpr = p.at(radio('_LPR', self.raw), 272, 86)
        p.at(GroupBox('Raw Settings'), 15, 119, 366, 44)
        l = Gtk.Label.new_with_mnemonic('Port _Number:'); p.at(l, 26, 139)
        self.n = p.at(Gtk.Entry(text=str(u.port or 9100) if raw else '9100', activates_default=True), 141, 135, 227, 21); l.set_mnemonic_widget(self.n)
        p.at(GroupBox('LPR Settings'), 15, 171, 366, 44)
        l = Gtk.Label.new_with_mnemonic('_Queue Name:'); p.at(l, 26, 191)
        self.q = p.at(Gtk.Entry(text='' if raw else unquote(u.path).strip('/'), activates_default=True), 141, 187, 227, 21); l.set_mnemonic_widget(self.q)

        def sens(*_):
            self.n.set_sensitive(self.raw.get_active()); self.q.set_sensitive(self.lpr.get_active())
        self.lpr.connect('toggled', sens); (self.raw if raw else self.lpr).set_active(True); sens()
        self.buttons(243, 268, 324, 268)
        self.uri = ''

    def verify(self):
        h, n, q = self.h.get_text().strip(), self.n.get_text().strip(), self.q.get_text().strip()
        if not pa.valid_host(h):
            return 'The device name or address is not valid.'
        if self.raw.get_active():
            if not (n.isdigit() and 0 < int(n) < 65536):
                return 'The port number must be between 1 and 65535.'
            self.uri = pa.tcp_uri(h, int(n))
        else:
            if not q:
                return 'Type the queue name.'
            self.uri = pa.lpr_uri(h, q)
        return ''


class NewDriver(PDialog):
    """New Driver...: the list of manufacturers and models"""

    def __init__(self, parent, db, current):
        super().__init__(parent, 'Add Printer Driver Wizard', 498, 262, lambda: '' if self.d.ppd or self.d.model else 'Select a printer.')
        self.at(icon('paneless-printer', 32), 13, 14)
        self.at(text('Select the manufacturer and model of the printer driver to install. If the driver you want is not in the list, '
                     'you can click Have Disk to select the driver you want.'), 56, 14, 425)
        self.d = DriverLists(self.f, 11, 62, self, lambda: None)
        want = next((n for rows in db.values() for t, n in rows if t == current), '')
        self.d.fill(db, want)
        self.buttons(327, 226, 412, 226)


class PrinterProperties(QSheet):
    acl_new = False

    def __init__(self, queue, tab=None):
        self.q, self.name = queue, queue.replace('_', ' ')
        self.attr = pa.attributes(queue, True)
        super().__init__('%s Properties' % self.name, 'paneless-printer')
        self.opt = pa.options(queue, True)
        self.model = self.attr.get('printer-make-and-model', '')
        self.uri = self.attr.get('device-uri', '')
        self.todo_model = None
        for f in (self.general, self.sharing, self.ports, self.advanced, self.security, self.device):
            f()
        self.alive = True
        self.connect('destroy', lambda *_: setattr(self, 'alive', False))
        self.open(tab)
        self.load_ports()

    def top(self, p, y=22):
        p.at(icon('paneless-printer', 32), 14, 15)
        p.at(text(self.name), 63, y)
        e = Etched('horz'); p.at(e, 14, 55, 354, 2)

    # ---- General
    def general(self):
        p = self.new_page('General')
        p.at(icon('paneless-printer', 32), 14, 15)
        e = p.at(Gtk.Entry(text=self.name, editable=False), 72, 22, 296, 21)       # a CUPS queue cannot be renamed
        e.get_style_context().add_class('paneless-cpl2-readonly')
        p.at(Etched('horz'), 14, 55, 354, 2)
        l = Gtk.Label.new_with_mnemonic('_Location:'); p.at(l, 14, 71)
        self.loc = p.at(Gtk.Entry(text=self.attr.get('printer-location', ''), activates_default=True), 72, 67, 296, 21); l.set_mnemonic_widget(self.loc)
        l = Gtk.Label.new_with_mnemonic('_Comment:'); p.at(l, 14, 99)
        self.com = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD, accepts_tab=False); l.set_mnemonic_widget(self.com)
        info = self.attr.get('printer-info', '')
        self.com.get_buffer().set_text('' if info.replace('_', ' ') == self.name else info)
        s = p.at(sunken(self.com), 72, 96, 296, 31); s.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.EXTERNAL)
        self.loc.connect('changed', self.changed); self.com.get_buffer().connect('changed', self.changed)
        p.at(text('Model:'), 14, 139); self.lmodel = p.at(text(self.model), 72, 139, 296)
        p.at(GroupBox('Features'), 14, 164, 356, 140)
        try:
            typ = int(self.attr.get('printer-type', '0'))
        except ValueError:
            typ = 0
        yes = lambda bit: 'Yes' if typ & bit else 'No'
        res = [tuple(int(x) for x in re.findall(r'\d+', c)) for c in self.opt['Resolution'].choices] if 'Resolution' in self.opt else []
        res = max((r for r in res if r), default=None)
        for y, t in ((187, 'Color: ' + yes(0x8)), (209, 'Double-sided: ' + yes(0x10)), (234, 'Staple: ' + yes(0x20)), (258, 'Speed: Unknown'),
                     (281, 'Maximum resolution: ' + ('%d dpi' % max(res) if res else 'Unknown'))):
            p.at(text(t), 23, y)
        p.at(text('Paper available:'), 183, 187)
        tv = Gtk.TextView(editable=False, cursor_visible=False, can_focus=False); tv.get_style_context().add_class('w2k-grey')
        tv.get_buffer().set_text('\n'.join(nice(c, 'PageSize') for c in self.opt['PageSize'].choices) if 'PageSize' in self.opt else '')
        s = p.at(sunken(tv, False), 183, 204, 176, 88); s.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        p.at(sized('Pr_inting Preferences...', lambda: self.prefs(False), 117), 131, 321)
        p.at(sized('Print _Test Page', self.test, 117), 254, 321)

    def prefs(self, system):
        if not system and self.attr.get('device-uri', '').startswith('panelessfax:'):
            import faxcpl
            faxcpl.FaxOptions(self.q, self)
        else:
            Preferences(self.q, system, self)

    def test(self):
        err = wait(self, lambda: pa.test_page(self.q, self.name, self.model, pa.port_name(self.uri)[0]))
        if err:
            message(self, 'Test page failed to print.\n\n%s' % err, Gtk.MessageType.ERROR, title=self.name)
        else:
            message(self, 'A test page is now being sent to the printer. Depending on the speed of your printer, it may take a minute or two '
                          'before the page is printed.', title=self.name)

    # ---- Sharing
    def sharing(self):
        p = self.new_page('Sharing'); self.top(p)
        shared = self.attr.get('printer-is-shared') == 'true' and bool(pa.sharing_on())       # CUPS marks every new queue as shared
        self.nosh = p.at(radio('N_ot shared'), 14, 68); self.shar = p.at(radio('_Shared as:', self.nosh), 14, 91)
        e = p.at(Gtk.Entry(text=self.q, editable=False), 110, 90, 256, 21)          # other computers see the queue name
        e.get_style_context().add_class('paneless-cpl2-readonly')
        self.shar.set_active(shared); self.was_shared = shared
        self.shar.connect('toggled', self.changed)
        p.at(GroupBox('Drivers for different versions of Windows'), 14, 173, 354, 95)
        p.at(text('If this printer is shared with users running different versions of Windows, you may need to install additional drivers '
                  'for it.'), 30, 190, 325)
        p.at(sized('A_dditional Drivers...', None, 105), 251, 234)

    # ---- Ports
    def ports(self):
        p = self.new_page('Ports'); self.top(p)
        l = Gtk.Label(xalign=0, yalign=0); l.set_text_with_mnemonic('_Print to the following port(s). Documents will print to the first free '
                                                                    'checked port.'); p.at(l, 14, 72, 354)
        self.pst = Gtk.ListStore(bool, str, str, str, object)
        tv = self.ptv = Gtk.TreeView(model=self.pst); l.set_mnemonic_widget(tv)
        tv.get_style_context().add_class('w2k-list'); typeahead(tv)
        c = Gtk.TreeViewColumn('Port'); c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); c.set_fixed_width(92); c.set_resizable(True)
        t = Gtk.CellRendererToggle(); t.set_property('ypad', 0); t.connect('toggled', self._port); c.pack_start(t, False); c.add_attribute(t, 'active', 0)
        r = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END); r.set_property('ypad', 0); c.pack_start(r, True); c.add_attribute(r, 'text', 1)
        tv.append_column(c)
        for k, (h, w) in enumerate((('Description', 114), ('Printer', 128))):
            r = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END); r.set_property('ypad', 0)
            c = Gtk.TreeViewColumn(h, r, text=k + 2); c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); c.set_fixed_width(w); c.set_resizable(True)
            tv.append_column(c)
        s = p.at(sunken(tv), 14, 107, 356, 142); s.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        p.at(sized('Add Por_t...', self.add_port, 116), 14, 260)
        self.bdel = p.at(sized('_Delete Port', self.del_port, 116), 134, 260)
        self.bconf = p.at(sized('_Configure Port...', self.conf_port, 116), 258, 260)
        off(p.at(Gtk.CheckButton.new_with_mnemonic('_Enable bidirectional support'), 14, 297))
        off(p.at(Gtk.CheckButton.new_with_mnemonic('E_nable printer pooling'), 14, 316))
        tv.get_selection().connect('changed', self._port_buttons)
        self.new_ports = []

    def load_ports(self):
        """never opens the password box: without it only the ports that printers use are listed"""
        def run():
            users = pa.port_users()
            GLib.idle_add(fill, pa.all_ports([], users), users)
            found = pa.devices(4, ask=False)[0]
            if found:
                GLib.idle_add(fill, pa.all_ports([f for f in found if f.cls != 'network'], users), users)

        def fill(ports, users):
            if not self.alive:
                return False
            cur = self.current()
            self.fill_ports(ports + [p for p in self.new_ports if p.uri not in {x.uri for x in ports}], users, cur)
            return False
        threading.Thread(target=run, daemon=True).start()

    def current(self):
        return next((r[4].uri for r in self.pst if r[0]), self.uri)

    def fill_ports(self, ports, users, cur):
        self.users = users
        if cur and cur not in {p.uri for p in ports}:
            ports = ports + [pa.Port(cur, *pa.port_name(cur))]
        self.pst.clear()
        for p in ports:
            self.pst.append([p.uri == cur, p.name, p.desc or p.info, ', '.join(q.replace('_', ' ') for q in users.get(p.uri, [])), p])
        for r in self.pst:
            if r[0]:
                self.ptv.set_cursor(r.path)
        self._port_buttons()

    def _port_buttons(self, *_):
        m, it = self.ptv.get_selection().get_selected()
        p = m[it][4] if it else None
        self.bdel.set_sensitive(p is not None and p in self.new_ports and not m[it][0])
        self.bconf.set_sensitive(p is not None and m[it][0] and p.uri.split(':')[0] in ('socket', 'lpd'))

    def _port(self, r, path):
        for row in self.pst:                                    # one port: CUPS has no pooling
            row[0] = row.path.to_string() == path
        self._port_buttons(); self.changed()

    def use_port(self, uri):
        p = pa.Port(uri, *pa.port_name(uri))
        self.new_ports.append(p)
        self.fill_ports([r[4] for r in self.pst if r[4].uri != uri] + [p], getattr(self, 'users', {}), uri)
        self.changed()

    def add_port(self):
        d = PortTypes(self)
        if d.ask():
            kind = chosen(d.tv)[0]
            d.destroy()
            new_port(self, kind, self.use_port)

    def del_port(self):
        m, it = self.ptv.get_selection().get_selected()
        self.new_ports.remove(m[it][4]); m.remove(it)

    def conf_port(self):
        m, it = self.ptv.get_selection().get_selected()
        d = TcpConfig(self, m[it][4])
        if d.ask():
            uri, old = d.uri, m[it][4].uri
            d.destroy()
            if uri != old:
                m.remove(it)
                self.use_port(uri)

    # ---- Advanced
    def advanced(self):
        p = self.new_page('Advanced')
        from taskui import TimeField
        r = self.hours = printhours.parse(self.attr.get('paneless-hours') or self.attr.get('paneless-hours-default'))
        a = p.at(radio('A_lways available'), 14, 13); b = self.timed = p.at(radio('Availa_ble from', a), 14, 34)
        self.start, self.end = (TimeField(90, printhours.hhmm(m)) for m in r or (0, 0))
        p.at(self.start, 124, 32); to = p.at(text('To'), 233, 36); p.at(self.end, 262, 32)
        b.set_active(r is not None)

        def hours(*_):
            for w in (self.start, to, self.end):
                w.set_sensitive(b.get_active())
        b.connect('toggled', hours); b.connect('toggled', self.changed); hours()
        self.start.cb = self.end.cb = self.changed
        if not os.path.exists('/usr/local/libexec/paneless-printhours'):
            for w in (a, b, self.start, to, self.end):
                off(w)
        l = Gtk.Label.new_with_mnemonic('Pr_iority:'); p.at(l, 14, 67)
        self.prio = p.at(Gtk.Entry(max_length=2), 124, 63, 44, 21); l.set_mnemonic_widget(self.prio)
        v = self.attr.get('job-priority') or self.attr.get('job-priority-default') or '50'
        self.prio.set_text(str(max(1, min(99, int(v)))) if v.isdigit() else '50'); self.old_prio = self.prio.get_text()

        def step(d):
            t = self.prio.get_text()
            self.prio.set_text(str(max(1, min(99, (int(t) if t.isdigit() else 1) + d))))
        p.at(UpDown(step), 168, 63, 16, 21)
        self.prio.connect('changed', self.changed)
        l = Gtk.Label.new_with_mnemonic('Dri_ver:'); p.at(l, 14, 97)
        self.drv = combo([('cur', self.model or 'Raw Queue')], 'cur'); p.at(self.drv, 72, 93, 184, 21); l.set_mnemonic_widget(self.drv)
        p.at(sized('Ne_w Driver...', self.new_driver, 105), 263, 92)
        p.at(Etched('horz'), 14, 126, 354, 2)
        s = p.at(radio('_Spool print documents so program finishes printing faster'), 14, 135)
        n = p.at(radio('Start printing after last page is spooled'), 32, 156); i = p.at(radio('Start printing i_mmediately', n), 32, 177)
        d = p.at(radio('Print _directly to the printer', s), 14, 198)
        i.set_active(True)
        for w in (s, n, i, d):
            off(w)
        for k, t in enumerate(('_Hold mismatched documents', 'P_rint spooled documents first', '_Keep printed documents',
                               '_Enable advanced printing features')):
            off(p.at(Gtk.CheckButton.new_with_mnemonic(t), 14, 226 + 21 * k))
        p.at(sized('Printing De_faults...', lambda: self.prefs(True), 113), 14, 321)
        p.at(sized('Pri_nt Processor...', None, 113), 134, 321)
        self.bsep = p.at(sized('Separat_or Page...', self.separator, 113), 255, 321)
        self.sheets = self.attr.get('job-sheets') or self.attr.get('job-sheets-default') or 'none,none'
        self.old_sheets = self.sheets
        if not pa.banners():
            off(self.bsep)

    def new_driver(self):
        db, err = wait(self, pa.drivers)
        if not db:
            message(self, 'The list of printer drivers cannot be read.\n\n%s' % err, Gtk.MessageType.ERROR)
            return
        d = NewDriver(self, db, self.model)
        if d.ask():
            self.todo_model = ('-P', d.d.ppd) if d.d.ppd else ('-m', d.d.model)
            name = d.d.text
            d.destroy()
            self.drv.remove_all(); self.drv.append('cur', name); self.drv.set_active_id('cur')
            self.changed()

    def separator(self):
        d = PDialog(self, 'Separator Page', 344, 112)
        d.at(text('Separator pages are used at the beginning of each document to make it easy to find a document among others at the printer.'), 11, 11, 322)
        l = Gtk.Label.new_with_mnemonic('_Separator Page:'); d.at(l, 11, 53)
        first = self.sheets.split(',')[0]
        c = combo([('none', '(None)')] + [(b, b.replace('-', ' ').capitalize()) for b in pa.banners()], first)
        if c.get_active() < 0:
            c.set_active(0)
        d.at(c, 107, 49, 226, 21); l.set_mnemonic_widget(c)
        d.buttons(177, 80, 258, 80)
        if d.ask():
            v = c.get_active_id()
            d.destroy()
            if v != first:
                self.sheets = v + ',' + (self.sheets.split(',') + ['none'])[1]
                self.changed()

    # ---- Security
    def security(self):
        import printsec
        self.acl = None
        try:
            self.rights = printsec.State(self.q)
        except (cupsipp.IppError, cupsipp.Unreachable):
            return
        self.acl = printsec.SecurityPage(self.rights, self.acl_changed)
        add_page(self, self.acl, 'Security')

    def acl_changed(self):
        self.acl_new = True
        self.changed()

    def save_security(self):
        """-> error text, '' = done, None = nothing was changed and nothing is to be said"""
        import printsec
        new = self.acl.wanted()
        if new is None:
            printsec.refuse(self)
            return None
        err = wait(self, lambda: printsec.save(self.q, self.rights, new))
        if err == '':
            self.rights, self.acl_new = printsec.State(self.q), False
        return err

    # ---- Device Settings
    def device(self):
        p = self.new_page('Device Settings')
        self.tree = OptionTree(self.changed)
        root = self.tree.head('%s Device Settings' % self.name, None, 'paneless-printer')
        opts = [o for k, o in self.opt.items() if INSTALLABLE.search(k)]
        if opts:
            h = self.tree.head('Installable Options', root)
            for o in opts:
                self.tree.add(h, o)
        else:
            self.tree.head('This printer has no installable options.', root)
        p.at(sunken(self.tree.tv), 11, 11, 356, 330); self.tree.tv.expand_all()

    # ---- Apply
    def save(self):
        q, args, b = self.q, [], self.com.get_buffer()
        loc, com = self.loc.get_text().strip(), ' '.join(b.get_text(*b.get_bounds(), False).split())
        info = self.attr.get('printer-info', '')
        if loc != self.attr.get('printer-location', ''):
            args += ['-L', loc]
        if com != ('' if info.replace('_', ' ') == self.name else info):
            args += ['-D', com or self.name]
        share = self.shar.get_active()
        if share != self.was_shared:
            args += ['-o', 'printer-is-shared=' + ('true' if share else 'false')]
        uri = self.current()
        if uri != self.uri:
            args += ['-v', uri]
            if uri.startswith('smb:'):
                args += ['-o', 'auth-info-required=username,password']
        pr = self.prio.get_text()
        if pr != self.old_prio:
            if not (pr.isdigit() and 1 <= int(pr) <= 99):
                return 'The priority must be a number between 1 and 99.'
            args += ['-o', 'job-priority-default=' + pr]
        if self.sheets != self.old_sheets:
            args += ['-o', 'job-sheets-default=' + self.sheets]
        for k, v in self.tree.values.items():
            if v != self.opt[k].value:
                args += ['-o', '%s=%s' % (k, v)]
        if self.todo_model:
            args += list(self.todo_model)
        hours = (printhours.minute(self.start.get()), printhours.minute(self.end.get())) if self.timed.get_active() else None
        hours = hours if hours and hours[0] != hours[1] else None
        if hours != self.hours:
            args += ['-o', 'paneless-hours-default=' + (printhours.text(hours) if hours else '')]
        if self.acl_new:                                        # first: when its password question is closed nothing at all was changed
            err = self.save_security()
            if err != '':
                return err
        if not args:
            return ''
        err = wait(self, lambda: pa.set_printer(q, args))
        if err:
            return err
        if hours != self.hours:
            self.hours = hours
            err = wait(self, lambda: pa.set_hours(q))
            if err:
                return err
        new_share = share and not self.was_shared
        self.attr.update({'printer-location': loc, 'printer-info': com or self.name})
        self.was_shared, self.uri, self.old_prio, self.old_sheets, self.todo_model = share, uri, pr, self.sheets, None
        for k, v in self.tree.values.items():
            self.opt[k].value = v
        self.lmodel.set_text(self.drv.get_active_text() or '')
        if new_share:
            share_server(self, q)
            self.was_shared = bool(pa.sharing_on())
            if not self.was_shared:                             # the answer was No: nobody sees the printer
                self.nosh.set_active(True)
        return ''


def properties(queue, tab=None):
    if queue not in cupsinfo.cups_printers():
        missing(queue)
        return None
    return PrinterProperties(queue, tab)


def preferences(queue):
    if queue not in cupsinfo.cups_printers():
        missing(queue)
        return None
    if pa.attributes(queue).get('device-uri', '').startswith('panelessfax:'):
        import faxcpl
        return faxcpl.FaxOptions(queue)
    return Preferences(queue)
