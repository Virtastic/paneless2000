"""Add/Remove Hardware Wizard (hdwwiz.cpl): welcome, Choose a Hardware Task, then the device list or the removal
task. Linux installs drivers by itself, so the wizard ends where a user can act: Device Manager for a device
that has a problem, a real eject for one that is to be unplugged. Page geometry: Wizard97 on Windows 2000
(refs/reskit-add-printer-welcome.gif, technet-hdwwiz-*.gif). The artwork is drawn here."""
import threading

from cplbase import Gtk, Gdk, GLib, cpl, dry_spawn, message, sunken, DRY, log, rgb, WINDOW
from gi.repository import Gio
from w2kdlg import mx, my, Etched

W, H = 498, 314                      # page area: watermark 164 x 314
NAVY, DARK, WHITE = (0, 0, 0.5), (0, 0, 0.25), (1, 1, 1)
TITLE = 'Add/Remove Hardware Wizard'


def _card(cr, s, line):
    """an expansion card in a square of size s: board, bracket, chips, connector"""
    cr.save()
    cr.scale(s / 48.0, s / 48.0)
    cr.set_line_width(2)
    cr.set_source_rgb(*line)
    for pts in (((9, 17), (40, 9), (40, 29), (9, 37)),                # board
                ((5, 10), (9, 9), (9, 42), (5, 43)),                  # bracket
                ((15, 20), (23, 18), (23, 26), (15, 28)),             # chips
                ((28, 17), (35, 15), (35, 20), (28, 22))):
        cr.move_to(*pts[0])
        for p in pts[1:]:
            cr.line_to(*p)
        cr.close_path()
        cr.stroke()
    for k in range(6):                                               # edge connector
        x = 17 + 3 * k
        cr.move_to(x, 36.5 - (x - 9) * 0.258); cr.line_to(x, 40 - (x - 9) * 0.258)
    cr.stroke()
    cr.restore()


def _watermark(w, cr):
    cr.set_source_rgb(*DARK); cr.paint()
    cr.save(); cr.rectangle(0, 0, 164, H); cr.clip()
    cr.translate(-40, 84)
    _card(cr, 250, NAVY)
    cr.restore()
    cr.set_source_rgb(*WHITE); cr.rectangle(88, 16, 61, 61); cr.fill()
    cr.set_source_rgb(0, 0, 0); cr.rectangle(91, 19, 55, 55); cr.fill()
    cr.translate(94, 21)
    _card(cr, 50, WHITE)
    return True


def _header_art(w, cr):
    cr.set_source_rgb(*DARK); cr.paint()
    cr.translate(1, 0)
    _card(cr, 47, WHITE)
    return True


def _white(w, cr):
    """the colour of windows: white, black in High Contrast Black (white letters on white otherwise)"""
    rgb(cr, WINDOW); cr.paint()
    return True


def _area(w, h, draw):
    da = Gtk.DrawingArea()
    da.set_size_request(w, h)
    da.connect('draw', draw)
    return da


def text(s, width=None, bold=False, markup=None):
    l = Gtk.Label(xalign=0, yalign=0)
    if markup:
        l.set_markup(markup)
    elif bold:
        l.set_markup('<b>%s</b>' % GLib.markup_escape_text(s))
    else:
        l.set_text(s)
    if width:
        l.set_line_wrap(True)
        l.set_size_request(width, -1)
        l.set_max_width_chars(1)
    return l


class Page(Gtk.Fixed):
    ox = oy = 0

    def at(self, w, x, y, cx=None, cy=None):
        """dialog units, like the original templates"""
        self.put(w, self.ox + mx(x), self.oy + my(y))
        if cx:
            w.set_size_request(mx(cx), my(cy) if cy else -1)
            if isinstance(w, Gtk.Label):
                w.set_line_wrap(True); w.set_max_width_chars(1)
        return w


class Exterior(Page):
    """welcome and completing pages: watermark left, white right"""

    def __init__(self, title):
        super().__init__()
        self.put(_area(W, H, _white), 0, 0)
        self.put(_area(164, H, _watermark), 0, 0)
        self.at(text('', 300, markup='<span font_family="MENT2K Verdana 16,Verdana" weight="bold" size="12288">%s</span>' % title), 116, 8)


class Interior(Page):
    ox, oy = 11, 71

    def __init__(self, title, sub):
        super().__init__()
        self.put(_area(W, 58, _white), 0, 0)
        self.put(text(title, bold=True), 22, 10)
        self.put(text(sub, 380), 44, 25)
        self.put(_area(49, 49, _header_art), W - 54, 5)
        e = Etched('horz'); e.set_size_request(W, 2)
        self.put(e, 0, 58)


def _css():
    p = Gtk.CssProvider()                       # BS_TOP: the button is level with the first line of its text
    p.load_from_data(b'.w2k-top3 radio { margin-bottom: 26px; } .w2k-top2 radio { margin-bottom: 13px; }')
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)


def _radio(title, sub, group=None, lines=3):
    r = Gtk.RadioButton.new_with_mnemonic_from_widget(group, '%s\n%s' % (title, sub))
    r.get_style_context().add_class('w2k-top%d' % lines)
    l = r.get_child()
    l.set_line_wrap(True); l.set_max_width_chars(1); l.set_xalign(0); l.set_yalign(0)
    l.set_valign(Gtk.Align.START)
    return r


class Devices(Gtk.TreeView):
    """report list with one column, small icons"""

    def __init__(self, title, on_select, on_open):
        self.store = Gtk.ListStore(str, str, object)
        super().__init__(model=self.store)
        self.set_search_column(1)
        col = Gtk.TreeViewColumn(title)
        pr = Gtk.CellRendererPixbuf(); col.pack_start(pr, False); col.add_attribute(pr, 'icon-name', 0)
        tr = Gtk.CellRendererText(); col.pack_start(tr, True); col.add_attribute(tr, 'text', 1)
        self.append_column(col)
        self.get_selection().connect('changed', lambda *_: on_select())
        self.connect('row-activated', lambda *_: on_open())

    def current(self):
        m, it = self.get_selection().get_selected()
        return m[it] if it else None


class HardwareWizard(Gtk.Window):
    def __init__(self, *_):
        super().__init__(title=TITLE)
        self.set_icon_name('ment2k-hdwwiz')
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_deletable(False)               # Win2K wizards have no Close button (refs)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect('destroy', Gtk.main_quit)
        self.connect('key-press-event', self._key)
        # caption without Minimize/Close: only the title, as in the references
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE))
        _css()
        self.history = []
        self.finish_action = None
        root = Gtk.Fixed()
        self.add(root)
        self.stack = Gtk.Stack(); self.stack.set_size_request(W, H)
        root.put(self.stack, 0, 0)
        e = Etched('horz'); e.set_size_request(W, 2)
        root.put(e, 0, H)
        self.back = self._button('< _Back', self.go_back)
        self.next = self._button('_Next >', self.go_next)
        self.cancel = self._button('Cancel', self.destroy)
        for b, x in ((self.back, 252), (self.next, 327), (self.cancel, 412)):
            root.put(b, x, H + 13)
        pad = Gtk.Box(); pad.set_size_request(W, 1); root.put(pad, 0, H + 46)
        self.next.set_can_default(True)
        self._pages()
        self.show_all()
        self.set_default(self.next)
        self.show_page('welcome')

    @staticmethod
    def _button(label, cb):
        b = Gtk.Button.new_with_mnemonic(label)
        for c in ('ment2k-button', 'ment2k-cpl2-sized'):
            b.get_style_context().add_class(c)
        b.set_size_request(75, 23)
        b.connect('clicked', lambda *_: cb())
        return b

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        return False

    # ------------------------------------------------------------------ pages
    def _pages(self):
        p = Exterior('Welcome to the Add/Remove Hardware Wizard')
        p.at(text('This wizard helps you add, remove, unplug, and troubleshoot your hardware.'), 116, 40, 182)
        p.at(text('To continue, click Next.'), 116, 178)
        self.stack.add_named(p, 'welcome')

        p = Interior('Choose a Hardware Task', 'Which hardware task do you want to perform?')
        p.at(text('Select the hardware task you want to perform, and then click Next.'), 21, 8, 275)
        self.r_add = _radio('_Add/Troubleshoot a device', 'Choose this option if you are adding a new device to your '
                            'computer or are having problems getting a device working.')
        self.r_rem = _radio('_Uninstall/Unplug a device', 'Choose this option to uninstall a device or to prepare the '
                            'computer to unplug a device.', self.r_add)
        p.at(self.r_add, 21, 25, 275, 28)
        p.at(self.r_rem, 21, 60, 275, 24)
        self.stack.add_named(p, 'task')

        p = Interior('New Hardware Detection', 'The wizard automatically locates new Plug and Play hardware.')
        p.at(text('Windows is searching for new Plug and Play hardware to install.\n\nSearching...'), 21, 8, 275)
        self.stack.add_named(p, 'detect')

        p = Interior('Choose a Hardware Device', 'Which hardware device do you want to troubleshoot?')
        p.at(text('The following hardware is already installed on your computer. If you are having problems with one of '
                  'these devices, select the device, and then click Next.'), 21, 8, 275)
        p.at(text('If you are attempting to add a device and it is not shown below, select Add a new device, and then '
                  'click Next.'), 21, 31, 275)
        self.dev = Devices('Devices', self.update, self.go_next)
        p.at(sunken(self.dev), 21, 54, 275, 84)
        self.stack.add_named(p, 'device')

        p = Interior('Choose a Removal Task', 'You can remove a device permanently or temporarily.')
        p.at(text('Select the removal task you want to perform, and then click Next.'), 21, 8, 276)
        self.r_un = _radio('_Uninstall a device', 'Choose this option to permanently uninstall a device and its driver.', lines=2)
        self.r_ej = _radio('Unplug/_Eject a device', 'Choose this option to temporarily unplug or eject a device.', self.r_un, 2)
        p.at(self.r_un, 30, 23, 266, 18)
        p.at(self.r_ej, 30, 45, 266, 18)
        self.stack.add_named(p, 'removal')

        p = Interior('Installed Devices on Your Computer', 'The following hardware is installed on your computer.')
        p.at(text('Select the device you want to uninstall.'), 21, 8, 275)
        self.udev = Devices('Devices', self.update, self.go_next)
        p.at(sunken(self.udev), 21, 23, 275, 112)
        self.stack.add_named(p, 'installed')

        p = Interior('Select Device to Unplug', 'Which device do you want to unplug or eject?')
        p.at(text('Select the device you want to unplug, and then click Next. When Windows notifies you that it is safe to '
                  'do so, unplug the device from your computer.'), 21, 8, 275)
        self.edev = Devices('Hardware devices', self.update, self.go_next)
        p.at(sunken(self.edev), 21, 31, 275, 104)
        self.stack.add_named(p, 'eject')

        p = Exterior('Completing the Add/Remove Hardware Wizard')
        p.at(text('You have successfully completed the Add/Remove Hardware wizard.'), 116, 40, 190)
        p.at(text('Device status:'), 116, 66)
        tv = self.status = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD)
        tv.set_left_margin(2)
        p.at(sunken(tv), 116, 76, 190, 71)
        self.after = p.at(text(''), 116, 156, 190)
        p.at(text('To close this wizard, click Finish.'), 116, 178)
        self.stack.add_named(p, 'finish')

    # ------------------------------------------------------------------ navigation
    @property
    def page(self):
        return self.stack.get_visible_child_name()

    def show_page(self, name):
        self.stack.set_visible_child_name(name)
        self.update()
        f = {'task': self.r_add if self.r_add.get_active() else self.r_rem, 'device': self.dev, 'installed': self.udev,
             'eject': self.edev, 'removal': self.r_un if self.r_un.get_active() else self.r_ej}.get(name)
        (f or (self.next if self.next.get_sensitive() else self.cancel)).grab_focus()

    def update(self):
        p = self.page
        lst = {'device': self.dev, 'installed': self.udev, 'eject': self.edev}.get(p)
        self.next.set_sensitive(p != 'detect' and (lst is None or lst.current() is not None))
        self.back.set_sensitive(p not in ('welcome', 'detect'))
        self.cancel.set_sensitive(p != 'finish')
        self.next.set_label('Finish' if p == 'finish' else '_Next >')

    def goto(self, name):
        if self.page != 'detect':                   # Back never returns to the search page
            self.history.append(self.page)
        self.show_page(name)

    def go_back(self):
        if self.history:
            self.show_page(self.history.pop())

    def go_next(self):
        p = self.page
        if p == 'welcome':
            self.goto('task')
        elif p == 'task' and self.r_add.get_active():
            self.goto('detect')
            self.scan(self.dev, 'device', True)
        elif p == 'task':
            self.goto('removal')
        elif p == 'device':
            name, info = self.dev.current()[1:]
            if info is None:
                self.finish('Windows did not find any new devices on your computer.\n\nWindows installs Plug and Play devices '
                            'by itself: connect the device, turn it on, and wait a few seconds. Device Manager then lists it.')
            else:
                self.finish(self.problem(info) or 'This device is working properly.', name)
        elif p == 'removal' and self.r_un.get_active():
            self.scan(self.udev, 'installed', False)
        elif p == 'removal':
            self.fill_eject()
            self.goto('eject')
        elif p == 'installed':
            self.finish('Use Device Manager to disable or uninstall this device.', self.udev.current()[1])
        elif p == 'eject':
            self.eject()
        elif p == 'finish':
            if self.finish_action:
                dry_spawn(self.finish_action)
            self.destroy()

    def finish(self, status, name='', action=('ment2k-cpl', 'devmgr')):
        self.finish_action = list(action) if action else None
        self.status.get_buffer().set_text(('%s\n\n' % name if name else '') + status)
        self.after.set_text('Device Manager starts when you close this wizard.' if action else '')
        self.goto('finish')

    # ------------------------------------------------------------------ devices
    @staticmethod
    def problem(info):
        return 'The drivers for this device are not installed. (Code 28)' if info.get('Driver', '-') == '' else ''

    def scan(self, view, page, with_new):
        """lspci and sysfs, in a thread; the search page stays up for a moment, as on Windows"""
        origin = self.page

        def fill(devs):
            if self.page != origin:                 # Back or Cancel meanwhile
                return False
            view.store.clear()
            if with_new:
                view.store.append(['', 'Add a new device', None])
            rows = [(cpl.DEV_ICONS.get(cat, 'dialog-question'), n, dict(info, category=cat))
                    for cat, items in devs.items() if cat != 'Computer' for n, info in items]
            rows.sort(key=lambda r: not self.problem(r[2]))         # devices with a problem come first
            for r in rows:
                view.store.append(list(r))
            self.goto(page)
            return False

        def work():
            try:
                devs = cpl.scan_devices()
            except Exception as e:                  # a broken sysfs entry must not end the wizard
                log('scan_devices', e); devs = {}
            GLib.timeout_add(1200 if with_new else 0, fill, devs)
        threading.Thread(target=work, daemon=True).start()

    def fill_eject(self):
        self.edev.store.clear()
        self.vm = Gio.VolumeMonitor.get()
        for d in self.vm.get_connected_drives():
            if d.is_removable() and (d.can_stop() or d.can_eject()):
                ic = d.get_icon()
                names = ic.get_names() if isinstance(ic, Gio.ThemedIcon) else []
                self.edev.store.append([names[0] if names else 'drive-removable-media', d.get_name(), d])

    def eject(self):
        name, d = self.edev.current()[1:]
        safe = "The '%s' device can now be safely removed from the system." % name
        if DRY:
            log('would eject', name)
            self.finish(safe, action=None)
            return
        stop = d.can_stop()

        def done(drive, res):
            self.set_sensitive(True)
            try:
                (drive.stop_finish if stop else drive.eject_with_operation_finish)(res)
            except GLib.Error as e:
                if not e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.FAILED_HANDLED):
                    message(self, "The device '%s' cannot be stopped right now. Try stopping the device again later.\n\n%s"
                            % (name, e.message), title='Problem Ejecting ' + name)
                return
            self.finish(safe, action=None)
        self.set_sensitive(False)
        op = Gtk.MountOperation.new(self)
        (d.stop if stop else d.eject_with_operation)(Gio.MountUnmountFlags.NONE, op, None, done)
