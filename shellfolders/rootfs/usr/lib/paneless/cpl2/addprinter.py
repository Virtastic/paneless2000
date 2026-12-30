"""Add Printer Wizard over CUPS (printadmin.py): welcome, local or network printer, port, manufacturer and model, name, sharing,
location, test page, finish. Layout: refs/digi-addprinter-*.jpg, epson-addprinter-*.gif. Nothing changes before Finish."""
import os

import gi
gi.require_version('PangoCairo', '1.0')
from gi.repository import PangoCairo
from cplbase import Gtk, Gdk, GLib, Pango, icon, message, sunken, dry_spawn, log
import cupsinfo
import printadmin as pa
from hdwwiz import text
from wizard97 import Wizard, PDialog, art_printer, art_port, px, radio, sized

LOCAL_TYPES = ('Local Port', 'LPR Port', 'Standard TCP/IP Port')


# ------------------------------------------------------------------------------------------ ports
class PortName(PDialog):
    """Local Port: 'Port Name' (refs/epson-port-name.gif)"""

    def __init__(self, parent):
        super().__init__(parent, 'Port Name', 344, 80, self.verify)
        self.at(text('Enter a port name:'), 22, 17)
        self.e = self.at(Gtk.Entry(activates_default=True), 20, 40, 210, 21)
        self.buttons(259, 11, 259, 41)
        self.uri = ''

    def verify(self):
        self.uri, err = pa.typed_uri(self.e.get_text())
        return err


class LprPort(PDialog):
    """refs/digi-addprinter-4-lpr.jpg"""

    def __init__(self, parent):
        super().__init__(parent, 'Add LPR compatible printer', 524, 116, self.verify)
        l = Gtk.Label.new_with_mnemonic('_Name or address of server providing lpd:'); self.at(l, 7, 17)
        self.h = self.at(Gtk.Entry(activates_default=True), 239, 12, 191, 21); l.set_mnemonic_widget(self.h)
        l = Gtk.Label.new_with_mnemonic('Name of _printer or print queue on that server:'); self.at(l, 7, 51)
        self.q = self.at(Gtk.Entry(activates_default=True), 239, 46, 191, 21); l.set_mnemonic_widget(self.q)
        self.buttons(442, 10, 442, 38)
        self.uri = ''

    def verify(self):
        h, q = self.h.get_text().strip(), self.q.get_text().strip()
        if not pa.valid_host(h):
            return 'Type the name or address of the server.'
        if not q:
            return 'Type the name of the printer or print queue on that server.'
        self.uri = pa.lpr_uri(h, q)
        return ''


class TcpPortWizard(Wizard):
    """refs/reskit-tcpip-port-wizard.gif, epson-addprinter-2.gif and -3.gif. The result is in .uri"""
    title = 'Add Standard TCP/IP Printer Port Wizard'
    art, close_button = staticmethod(art_port), True

    def __init__(self, parent, done):
        self.uri, self.done = '', done
        super().__init__(parent)

    def pages(self):
        p = self.exterior('welcome', 'Welcome to the Add Standard TCP/IP Printer Port Wizard')
        p.at(text('You use this wizard to add a port for a network printer.'), 174, 70, 300)
        p.at(text('Before continuing be sure that:\n1.  The device is turned on.\n2.  The network is connected and configured.'), 174, 96, 300)
        p.at(text('To continue, click Next.'), 174, 289)
        p = self.interior('add', 'Add Port', 'For which device do you want to add a port?')
        p.at(text('Enter the Printer Name or IP address, and a port name for the desired device.'), 43, 72, 420)
        for k, (label, w) in enumerate((('Printer Name or IP _Address:', 'host'), ('_Port Name:', 'port'))):
            l = Gtk.Label.new_with_mnemonic(label); p.at(l, 43, 121 + 29 * k)
            e = p.at(Gtk.Entry(activates_default=True), 195, 116 + 29 * k, 224, 21); l.set_mnemonic_widget(e)
            setattr(self, w, e)
        self.auto = ''

        def follow(*_):                                  # the port name follows the address until it is changed by hand
            if self.port.get_text() == self.auto:
                self.auto = 'IP_' + self.host.get_text().strip() if self.host.get_text().strip() else ''
                self.port.set_text(self.auto)
            self.update()
        self.host.connect('changed', follow); self.port.set_sensitive(False)     # CUPS has no port names
        p = self.interior('device', 'Additional Port Information Required', 'Which protocol does the device use?')
        p.at(text('Most network printers and print servers use Raw on port 9100. Choose LPR if the documentation of the device '
                  'names a queue.'), 43, 72, 420)
        self.raw = p.at(radio('_Raw'), 60, 116); self.lpr = p.at(radio('_LPR', self.raw), 60, 166)
        l = Gtk.Label.new_with_mnemonic('Port _Number:'); p.at(l, 78, 140)
        self.num = p.at(Gtk.Entry(text='9100', activates_default=True), 195, 136, 90, 21); l.set_mnemonic_widget(self.num)
        l = Gtk.Label.new_with_mnemonic('_Queue Name:'); p.at(l, 78, 190)
        self.queue = p.at(Gtk.Entry(activates_default=True), 195, 186, 224, 21); l.set_mnemonic_widget(self.queue)
        for w in (self.raw, self.lpr):
            w.connect('toggled', self.update)
        self.queue.connect('changed', self.update); self.num.connect('changed', self.update)
        p = self.exterior('finish', 'Completing the Add Standard TCP/IP Printer Port Wizard')
        p.at(text('You have selected a port with the following characteristics.'), 174, 70, 300)
        p.at(text('Protocol:\nDevice:\nPort Name:'), 174, 104)
        self.sum = p.at(text(''), 250, 104, 230)
        p.at(text('To complete this wizard, click Finish.'), 174, 289)

    def _num(self):
        t = self.num.get_text().strip()
        return int(t) if t.isdigit() and 0 < int(t) < 65536 else 0

    def ready(self, n):
        if n == 'device':
            self.num.set_sensitive(self.raw.get_active()); self.queue.set_sensitive(self.lpr.get_active())
            return self._num() if self.raw.get_active() else self.queue.get_text().strip()
        return n != 'add' or self.host.get_text().strip()

    def entered(self, n):
        return {'add': self.host, 'device': self.raw if self.raw.get_active() else self.lpr}.get(n)

    def next_page(self, n):
        if n == 'welcome':
            return 'add'
        if n == 'add':
            if not pa.valid_host(self.host.get_text().strip()):
                message(self, 'The device name or address is not valid.', Gtk.MessageType.WARNING)
                return None
            return 'device'
        if n == 'device':
            h = self.host.get_text().strip()
            self.uri = pa.tcp_uri(h, self._num()) if self.raw.get_active() else pa.lpr_uri(h, self.queue.get_text().strip())
            self.sum.set_text('%s\n%s\n%s' % ('RAW, Port %d' % self._num() if self.raw.get_active() else 'LPR, ' + self.queue.get_text().strip(),
                                              h, pa.port_name(self.uri)[0]))
            return 'finish'
        uri, done = self.uri, self.done
        self.destroy()
        done(uri)
        return None


def new_port(parent, kind, done):
    """done(address) when the user finished the dialog for this kind of port"""
    if kind == 'Standard TCP/IP Port':
        TcpPortWizard(parent, done)
        return
    d = LprPort(parent) if kind == 'LPR Port' else PortName(parent)
    if d.ask():
        uri = d.uri
        d.destroy()
        done(uri)


# ------------------------------------------------------------------------------------------ manufacturer and model
def typeahead(tv):
    """Win2K's list boxes: letters go to the next matching line, there is no search box"""
    tv.set_enable_search(False)
    st = {'t': 0, 's': ''}

    def key(w, ev):
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):          # the default button, not the row
            return tv.get_toplevel().activate_default()
        if tv.get_model().get_column_type(0) != str:
            return False
        ch = chr(Gdk.keyval_to_unicode(ev.keyval) or 0)
        if not ch.isprintable() or ch == '\0' or ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK) or (ch == ' ' and not st['s']):
            return False
        same = ev.time - st['t'] < 1000
        st['s'] = (st['s'] if same else '') + ch.casefold()
        st['t'] = ev.time
        m = tv.get_model()
        n, cur = len(m), tv.get_cursor()[0]
        k = cur[0] if cur else -1
        s = st['s']
        if len(set(s)) == 1:                       # the same letter again: the next one with it
            s, k = s[0], k + 1
        for i in range(n):
            r = (max(k, 0) + i) % n
            if m[r][0].casefold().startswith(s):
                tv.set_cursor(Gtk.TreePath(r))
                break
        return True
    tv.connect('key-press-event', key)


class LabelCell(Gtk.CellRendererText):
    """a row of a Windows list: only the name itself is lit (blue with the focus, else grey), 2 px lie above the first row"""
    __gtype_name__ = 'PanelessLabelCell'

    def do_render(self, cr, tv, bg, cell, flags):
        lay = tv.create_pango_layout(self.get_property('text') or '')
        lay.set_width((cell.width - 6) * Pango.SCALE); lay.set_ellipsize(Pango.EllipsizeMode.END)
        w, h = lay.get_pixel_size()
        x, y = cell.x + 3, bg.y + bg.height - 14
        col = (0, 0, 0)
        if flags & Gtk.CellRendererState.SELECTED:
            lit = tv.has_focus()
            col = (1, 1, 1) if lit else col
            cr.set_source_rgb(*((10 / 255, 36 / 255, 106 / 255) if lit else (212 / 255, 208 / 255, 200 / 255)))
            cr.rectangle(x - 2, y, w + 6, 14); cr.fill()
            if lit and tv.get_toplevel().get_focus_visible():    # every second pixel of the edge in the opposite colour
                cr.set_source_rgb(245 / 255, 219 / 255, 149 / 255)
                for i in range(w + 6):
                    for j in (0, 13) if 0 < i < w + 5 else range(14):
                        if (i + j) % 2 == 0:
                            cr.rectangle(x - 2 + i, y + j, 1, 1)
                cr.fill()
        if not tv.is_sensitive():
            col = (128 / 255,) * 3
        cr.set_source_rgb(*col); cr.move_to(x, y); PangoCairo.show_layout(cr, lay)


def simple_list(cb=None, title=None):
    """one text column; row = [text, data]"""
    st = Gtk.ListStore(str, object)
    tv = Gtk.TreeView(model=st, headers_visible=title is not None)
    tv.get_style_context().add_class('w2k-list'); tv.get_style_context().add_class('w2k-labels')
    r = LabelCell(ellipsize=Pango.EllipsizeMode.END); r.set_property('ypad', 0)
    col = Gtk.TreeViewColumn(title or '', r, text=0)
    first = 16 if title is None else 14
    col.set_cell_data_func(r, lambda c, cell, m, it, *_: cell.set_property('height', 14 if m.iter_previous(it.copy()) else first))
    tv.append_column(col)
    typeahead(tv)
    tv.connect('row-activated', lambda *_: tv.get_toplevel().activate_default())
    if cb:
        tv.get_selection().connect('changed', lambda *_: cb())
    return tv, st


def chosen(tv):
    m, it = tv.get_selection().get_selected()
    return m[it] if it else None


class DriverLists:
    """the Manufacturers and Printers lists, on any Gtk.Fixed; .model is the CUPS model id, .ppd a file from Have Disk"""

    def __init__(self, fixed, x, y, owner, changed):
        self.owner, self.changed, self.db, self.ppd = owner, changed, {}, ''
        l1 = Gtk.Label.new_with_mnemonic('_Manufacturers:'); px(fixed, l1, x, y)
        l2 = Gtk.Label.new_with_mnemonic('_Printers:'); px(fixed, l2, x + 176, y)
        self.tm, self.sm = simple_list(self._make); self.tp, self.sp = simple_list(self._pick)
        l1.set_mnemonic_widget(self.tm); l2.set_mnemonic_widget(self.tp)
        for tv, dx, w in ((self.tm, 0, 170), (self.tp, 176, 300)):
            s = px(fixed, sunken(tv), x + dx, y + 16, w, 98); s.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        px(fixed, sized('_Windows Update', lambda: dry_spawn(['paneless-windowsupdate']), 99), x + 272, y + 120)
        px(fixed, sized('_Have Disk...', self.disk, 99), x + 378, y + 120)

    def fill(self, db, want=''):
        self.db = db
        self.sm.clear()
        for m in sorted(db, key=str.casefold):
            self.sm.append([m, m])
        self.select(want) or (len(self.sm) and self.tm.set_cursor(Gtk.TreePath(0)))

    def select(self, model):
        model = pa.SAME.get(model, model)
        for m, rows in self.db.items():
            for k, (t, name) in enumerate(rows):
                if name == model:
                    i = [r[1] for r in self.sm].index(m)
                    self.tm.set_cursor(Gtk.TreePath(i)); self.tp.set_cursor(Gtk.TreePath(k))
                    GLib.idle_add(lambda: (self.tm.scroll_to_cell(Gtk.TreePath(i), None, True, 0.4, 0),
                                           self.tp.scroll_to_cell(Gtk.TreePath(k), None, True, 0.4, 0)) and False)
                    return True
        return False

    def _make(self):
        r = chosen(self.tm)
        self.sp.clear()
        for t, name in self.db.get(r[1], []) if r else []:
            self.sp.append([t, name])
        if len(self.sp):
            self.tp.set_cursor(Gtk.TreePath(0))

    def _pick(self):
        self.ppd = ''
        self.changed()

    @property
    def model(self):
        r = chosen(self.tp)
        return r[1] if r else ''

    @property
    def text(self):
        if self.ppd:
            return self.ppd_text
        r = chosen(self.tp)
        return r[0] if r else ''

    def disk(self):
        """a printer description file, as it comes on the disk of a printer maker"""
        d = Gtk.FileChooserDialog(title='Locate File', transient_for=self.owner, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        f = Gtk.FileFilter(); f.set_name('Printer Description (*.ppd, *.ppd.gz)')
        for p in ('*.ppd', '*.PPD', '*.ppd.gz', '*.PPD.gz'):
            f.add_pattern(p)
        d.add_filter(f)
        path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if not path:
            return
        name = ppd_name(path)
        if not name:
            message(self.owner, 'The specified location does not contain information about your hardware.', Gtk.MessageType.WARNING)
            return
        self.ppd, self.ppd_text = path, name
        self.changed()


def ppd_name(path):
    """the printer's name in a PPD file, '' when it is not one"""
    import gzip
    import re
    try:
        with (gzip.open if path.lower().endswith('.gz') else open)(path, 'rb') as f:
            head = f.read(65536).decode('latin-1')
    except (OSError, EOFError):
        return ''
    if not head.lstrip().startswith('*PPD-Adobe'):
        return ''
    m = re.search(r'^\*(?:NickName|ModelName):\s*"([^"]+)"', head, re.M)
    return m.group(1).strip() if m else os.path.basename(path)


# ------------------------------------------------------------------------------------------ the wizard
class AddPrinterWizard(Wizard):
    title = 'Add Printer Wizard'
    art = staticmethod(art_printer)
    icon_name = 'paneless-printer-add'

    def __init__(self, start='', *_):
        self.uri, self.found, self.net, self.db, self.ident, self.mm = '', None, None, None, '', ''
        self.driverless = False
        super().__init__()
        if start == 'browse':                                # Find Printer in the Print dialog: straight to the search
            self.next_page('welcome')
            self.network.set_active(True)
            self.goto('where'); self.goto('locate')
            self._locate()

    def pages(self):
        p = self.exterior('welcome', 'Welcome to the Add Printer Wizard')
        p.at(text('This wizard helps you install a printer or make printer connections.'), 173, 65, 290)
        p.at(text('To continue, click Next.'), 173, 102)

        p = self.interior('where', 'Local or Network Printer', 'Is the printer attached to your computer?')
        p.at(text('If the printer is directly attached to your computer, click Local printer.  If it is attached to another computer, or '
                  'directly to the network, click Network printer.'), 43, 71, 413)
        self.local = p.choice(radio('_Local printer'), 43, 108)
        self.auto = p.choice(Gtk.CheckButton.new_with_mnemonic('_Automatically detect and install my Plug and Play printer'), 62, 129)
        self.auto.set_active(True)
        self.network = p.choice(radio('N_etwork printer', self.local), 43, 150)
        self.local.connect('toggled', lambda *_: self.auto.set_sensitive(self.local.get_active()))

        p = self.interior('detect', 'New Printer Detection', 'The wizard automatically detects and installs new Plug and Play printers.')
        self.dtext = p.at(text(''), 43, 71, 413)

        p = self.interior('port', 'Select the Printer Port', 'Computers communicate with printers through ports.')
        p.at(text('Select the port you want your printer to use.  If the port is not listed, you can create a new port.'), 43, 71, 413)
        self.use = p.choice(radio('_Use the following port:'), 43, 108)
        self.ports = Gtk.ListStore(str, str, str, object)
        tv = self.tports = Gtk.TreeView(model=self.ports)
        tv.get_style_context().add_class('w2k-list'); typeahead(tv)
        for k, (t, w) in enumerate((('Port', 64), ('Description', 124), ('Printer', 130))):
            r = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END); r.set_property('ypad', 0); r.set_property('xpad', 5 if k else 3)
            c = Gtk.TreeViewColumn(t, r, text=k); c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); c.set_fixed_width(w); c.set_resizable(True)
            tv.append_column(c)
        tv.get_selection().connect('changed', self.update)
        s = p.at(sunken(tv), 61, 128, 377, 102); s.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        p.at(text('Note: Most computers use the LPT1: port to communicate with a local printer.'), 61, 235)
        self.create = p.choice(radio('_Create a new port:', self.use), 43, 256)
        p.at(text('Type:'), 61, 274)
        self.kind = Gtk.ComboBoxText()
        for t in LOCAL_TYPES:
            self.kind.append_text(t)
        self.kind.set_active(2); p.at(self.kind, 161, 271, 276, 21)
        for r in (self.use, self.create):
            r.connect('toggled', self.update)

        p = self.interior('locate', 'Locate Your Printer', 'How do you want to locate your printer?')
        p.at(text("If you don't know the name of the printer, you can browse for one on the network."), 43, 71, 413)
        p.at(text('What do you want to do?'), 43, 108)
        self.byname = p.choice(radio('_Type the printer name, or click Next to browse for a printer'), 43, 154)
        p.at(text('Name:'), 62, 180)
        self.name1 = p.at(Gtk.Entry(activates_default=True), 100, 175, 194, 23)
        self.byurl = p.choice(radio('_Connect to a printer on the Internet or on your intranet', self.byname), 43, 204)
        p.at(text('URL:'), 62, 233)
        self.url = p.at(Gtk.Entry(activates_default=True), 100, 228, 194, 23)
        for w in (self.byname, self.byurl):
            w.connect('toggled', self.update)
        self.url.connect('changed', self.update)

        p = self.interior('browse', 'Browse For Printer', 'Locate your network printer')
        p.at(text('Printer:'), 43, 75)
        self.pname = p.at(Gtk.Entry(editable=False), 104, 71, 350, 21)
        p.at(text('Shared printers:'), 43, 99)
        self.tnet, self.snet = simple_list(self._net_pick)
        p.at(sunken(self.tnet), 43, 115, 411, 110)
        self.ninfo = p.at(text('Comment:\nStatus:\nDocuments waiting to be printed:'), 43, 236, 411)
        self.ninfo.set_ellipsize(Pango.EllipsizeMode.END)

        p = self.interior('driver', 'Add Printer Wizard', 'The manufacturer and model determine which printer to use.')
        p.at(icon('paneless-printer', 32), 11, 69)
        p.at(text('Select the manufacturer and model of your printer. If your printer came with an installation disk, click Have Disk. '
                  'If your printer is not listed, consult your printer documentation for a compatible printer.'), 56, 69, 425)
        self.drv = DriverLists(p, 11, 141, self, self.update)
        self.chosen_ppd = p.at(text(''), 11, 266, 260)

        p = self.interior('name', 'Name Your Printer', 'You must assign a name for this printer.')
        p.at(text('Supply a name for this printer. Some programs do not support server and printer name combinations of more than '
                  '31 characters.'), 43, 71, 413)
        l = Gtk.Label.new_with_mnemonic('_Printer name:'); p.at(l, 58, 108)
        self.pn = p.at(Gtk.Entry(activates_default=True, max_length=120), 58, 124, 261, 23); l.set_mnemonic_widget(self.pn)
        self.pn.connect('changed', self.update)
        self.dq = p.at(text('Do you want your Windows-based programs to use this printer as the default printer?'), 43, 163, 413)
        self.dyes = p.choice(radio('_Yes'), 58, 188); self.dno = p.choice(radio('N_o', self.dyes), 58, 212)

        p = self.interior('share', 'Printer Sharing', 'You can share this printer with other network users.')
        p.at(text('Indicate whether you want this printer to be available to other users. If you share this printer, you must provide a '
                  'share name.'), 43, 71, 413)
        self.sno = p.choice(radio('D_o not share this printer'), 43, 109); self.syes = p.choice(radio('_Share as:', self.sno), 43, 131)
        self.sname = p.at(Gtk.Entry(editable=False), 122, 128, 311, 23)
        self.syes.connect('toggled', lambda *_: self.sname.set_sensitive(self.syes.get_active()))
        self.sname.set_sensitive(False)

        p = self.interior('location', 'Location and Comment', 'You have the option of supplying a location and description for this printer.')
        p.at(text('You can describe the location and capabilities of this printer. This information may be helpful to users.'), 43, 71, 413)
        l = Gtk.Label.new_with_mnemonic('_Location:'); p.at(l, 43, 111)
        self.loc = p.at(Gtk.Entry(activates_default=True), 97, 108, 275, 23); l.set_mnemonic_widget(self.loc)
        l = Gtk.Label.new_with_mnemonic('_Comment:'); p.at(l, 43, 139)
        self.com = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD, accepts_tab=False); l.set_mnemonic_widget(self.com)
        p.at(sunken(self.com), 97, 137, 359, 33)

        p = self.interior('test', 'Print Test Page', 'To confirm that the printer is installed properly, you can print a test page.')
        p.at(text('Do you want to print a test page?'), 43, 71)
        self.tyes = p.choice(radio('_Yes'), 58, 95); self.tno = p.choice(radio('N_o', self.tyes), 58, 119)

        p = self.exterior('finish', 'Completing the Add Printer Wizard')
        p.at(text('You have successfully completed the Add Printer wizard.'), 173, 58, 300)
        p.at(text('You specified the following printer settings:'), 173, 90, 300)
        p.at(text('Name:\nShare name:\nPort:\nModel:\nDefault:\nTest page:'), 173, 112)
        self.sum = p.at(text(''), 250, 112, 236); self.sum.set_line_wrap(False); self.sum.set_ellipsize(Pango.EllipsizeMode.END)
        p.at(text('To close this wizard, click Finish.'), 173, 289)

    # ---------------------------------------------------------------- state of the buttons
    def ready(self, n):
        if n == 'port':
            self.kind.set_sensitive(self.create.get_active()); self.tports.set_sensitive(self.use.get_active())
            return self.create.get_active() or chosen(self.tports) is not None
        if n == 'locate':
            self.name1.set_sensitive(self.byname.get_active()); self.url.set_sensitive(self.byurl.get_active())
            return self.byname.get_active() or self.url.get_text().strip()
        if n == 'browse':
            return chosen(self.tnet) is not None
        if n == 'driver':
            self.chosen_ppd.set_text('Printer: ' + self.drv.text if self.drv.ppd else '')
            return self.drv.ppd or self.drv.model
        if n == 'name':
            return pa.queue_name(self.pn.get_text())
        return True

    def entered(self, n):
        pick = lambda a, b: a if a.get_active() else b
        if n == 'name':
            if not self.pn.get_text() or self.pn.get_text() == getattr(self, 'suggested', None):
                self.suggested = pa.unique_name(self.drv.text.split(',')[0].strip() or self.mm or 'Printer', self.taken)
                self.pn.set_text(self.suggested)
            first = not self.taken                         # the first printer always becomes the default one
            for w in (self.dq, self.dyes, self.dno):
                w.set_visible(not first)
            return self.pn
        if n == 'share':
            self.sname.set_text(pa.queue_name(self.pn.get_text()))
        if n == 'finish':
            self.summary()
        return {'where': pick(self.local, self.network), 'port': pick(self.use, self.create), 'browse': self.tnet,
                'locate': self.name1 if self.byname.get_active() else self.url, 'driver': self.drv.tm,
                'share': pick(self.sno, self.syes), 'location': self.loc, 'test': pick(self.tyes, self.tno)}.get(n)

    # ---------------------------------------------------------------- pages
    def next_page(self, n):
        if n == 'welcome':
            self.taken = cupsinfo.cups_printers()
            self.dyes.set_active(True)
            return 'where'
        if n == 'where':
            if self.network.get_active():
                return 'locate'
            if self.auto.get_active():
                self.dtext.set_text('Windows is searching for new Plug and Play printers to install.\n\nSearching...')
                self.goto('detect'); self.history.pop(); self.history.append('where')
                self.work(lambda: pa.devices(8), self._detected)
                return None
            self.work(lambda: (pa.devices(5), pa.port_users()), lambda r: self._ports(*r))
            return None
        if n == 'detect':
            self.work(pa.port_users, lambda u: self._ports((self.found or [], ''), u))
            return None
        if n == 'port':
            if self.create.get_active():
                new_port(self, self.kind.get_active_text(), lambda uri: self.device(uri))
                return None
            port = chosen(self.tports)[3]
            self.device(port.uri, port.ident, port.model)
            return None
        if n == 'locate':
            return self._locate()
        if n == 'browse':
            port = chosen(self.tnet)[1]
            self.device(port.uri, port.ident, port.model or port.info)
            return None
        if n == 'driver':
            return 'name'
        if n == 'name':
            if pa.queue_name(self.pn.get_text()).casefold() in {t.casefold() for t in self.taken}:
                message(self, 'The printer name is already in use. Specify a different name.', Gtk.MessageType.WARNING)
                return None
            return 'share'
        if n == 'share':
            return 'location' if self.syes.get_active() else 'test'
        if n == 'location':
            return 'test'
        if n == 'test':
            return 'finish'
        self.install()
        return None

    def _detected(self, r):
        ports, err = r
        self.found = ports
        users = pa.port_users()
        new = [p for p in ports if p.cls == 'direct' and p.uri not in users and p.model]
        if new:
            p = new[0]
            self.device(p.uri, p.ident, p.model, remember=False)
            return
        self.dtext.set_text((('Windows could not search for printers.\n%s\n\n' % err) if err else
                             'The wizard was unable to detect any Plug and Play printers.\n\n') +
                            'To install the printer manually, click Next.')
        self.update(); self.next.grab_focus()

    def _ports(self, res, users):
        found, err = res
        self.found = found
        self.ports.clear()
        for p in pa.all_ports([f for f in found if f.cls != 'network'], users):
            self.ports.append([p.name, p.desc or p.info, ', '.join(q.replace('_', ' ') for q in users.get(p.uri, [])), p])
        if len(self.ports):
            self.use.set_active(True); self.tports.set_cursor(Gtk.TreePath(0))
        else:
            self.create.set_active(True)
        self.use.set_sensitive(len(self.ports) > 0)
        self.goto('port')

    def _locate(self):
        s = (self.name1 if self.byname.get_active() else self.url).get_text().strip()
        if s:
            uri, err = pa.typed_uri(s)
            if err:
                message(self, err, Gtk.MessageType.WARNING)
                return None
            self.device(uri)
            return None

        def show(r):
            ports, err = r
            self.snet.clear()
            for p in sorted((p for p in ports if p.cls == 'network'), key=lambda p: (p.info or p.name).casefold()):
                self.snet.append([p.info or p.name, p])
            if not len(self.snet):
                message(self, 'Windows could not search for printers.\n\n' + err if err else
                        'No printers were found on the network. Type the name or the URL of the printer.', Gtk.MessageType.INFO)
                return
            self.goto('browse')
            self.tnet.set_cursor(Gtk.TreePath(0))
        self.work(lambda: pa.devices(10), show)
        return None

    def _net_pick(self):
        r = chosen(self.tnet)
        self.pname.set_text(pa.port_name(r[1].uri, r[1].info)[0] if r else '')
        # CUPS knows neither the state nor the documents of a printer that is not installed
        self.ninfo.set_text('Comment: %s\nStatus:\nDocuments waiting to be printed:' % (r[1].model if r else ''))
        self.update()

    def device(self, uri, ident='', model='', remember=True):
        """the port is known: find a driver"""
        self.uri, self.ident, self.mm = uri, ident, '' if model.lower() == 'unknown' else model
        ipp = uri.split(':')[0] in ('ipp', 'ipps') or (uri.startswith('dnssd:') and '._ipp' in uri)

        def find():
            db, err = (self.db, '') if self.db else pa.drivers()
            return db, err, pa.best_driver(ident, model) if db else ''

        def show(r):
            db, err, best = r
            if not db:
                message(self, 'The list of printer drivers cannot be read.\n\n%s' % (err or 'The print spooler service is not running.'),
                        Gtk.MessageType.ERROR)
                if self.page == 'detect':
                    self.go_back()
                return
            self.db = db
            self.drv.fill(db, best or ('everywhere' if ipp else ''))
            self.goto('driver', remember)
        self.work(find, show)

    # ---------------------------------------------------------------- finish
    def _values(self):
        b = self.com.get_buffer()
        return dict(name=self.pn.get_text().strip(), uri=self.uri, model=self.drv.model, ppd=self.drv.ppd,
                    location=self.loc.get_text().strip() if self.syes.get_active() else '',
                    comment=' '.join(b.get_text(*b.get_bounds(), False).split()) if self.syes.get_active() else '',
                    shared=self.syes.get_active())

    def summary(self):
        v = self._values()
        self.sum.set_text('\n'.join((v['name'], self.sname.get_text() if v['shared'] else '<Not Shared>', pa.port_name(self.uri)[0],
                                     self.drv.text, 'Yes' if self.default else 'No', 'Yes' if self.tyes.get_active() else 'No')))

    @property
    def default(self):
        return not self.taken or self.dyes.get_active()

    def install(self):
        v, default, test, text_ = self._values(), self.default, self.tyes.get_active(), self.drv.text
        q = pa.queue_name(v['name'])
        self.cancel.set_sensitive(False)

        def run():
            err = pa.add_printer(**v)
            if err:
                return 'add', err
            if default:
                err = pa.change(cupsinfo.cmd_set_default(q))
                if err:
                    return 'default', err
            if test:
                err = pa.test_page(q, v['name'], text_, pa.port_name(v['uri'])[0])
                if err:
                    return 'test', err
            return '', ''

        def done(r):
            self.cancel.set_sensitive(True)
            what, err = r
            if what == 'add':
                message(self, 'Printer driver was not installed. %s' % err, Gtk.MessageType.ERROR)
                return
            if what:
                message(self, '%s\n\n%s' % ({'default': 'The printer was added, but it could not be made the default printer.',
                                             'test': 'The printer was added, but the test page failed to print.'}[what], err),
                        Gtk.MessageType.WARNING)
            elif test:
                message(self, 'A test page is now being sent to the printer. Depending on the speed of your printer, it may take a '
                              'minute or two before the page is printed.', title=v['name'])
            if v['shared']:
                share_server(self, pa.queue_name(v['name']))
            self.destroy()
        self.work(run, done)


def share_server(parent, queue):
    """A shared printer is only visible to others when this computer shares printers at all. Ask first: it opens the print
    service to the local network."""
    if pa.sharing_on() is True:
        return
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                          text='Printer sharing is not turned on for this computer. Other computers on your network cannot use the shared '
                               'printer until it is.\n\nDo you want to turn on printer sharing now?')
    d.set_title('Printer Sharing')
    yes = d.run() == Gtk.ResponseType.YES
    d.destroy()
    if yes:
        err = pa.turn_sharing_on((queue,))
        if err:
            message(parent, 'Printer sharing could not be turned on.\n\n' + err, Gtk.MessageType.ERROR)
