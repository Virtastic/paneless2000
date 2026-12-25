"""'<Connection> Status' property sheet: netshell.dll dialog 1801, the page of a LAN connection.

What the original does with its template was read from netshell.dll itself: OK is hidden and Cancel says "Close"; the error counts (and the
longer of the two lines between Sent and Received) are hidden unless the registry asks for them; "Bytes:" becomes "Packets:" when the
driver counts packets only; the window closes when the connection is gone. A wireless connection gets one line more, its signal strength,
in the space the template leaves at the bottom (Windows 2000 had no such window for it).

This file is loaded by Explorer and the notification area, too: the dialog kit comes in only when a Status window opens.
"""
import os
import sys
import time

from gi.repository import Gtk, GLib

from . import common

CPL2_LIB = os.environ.get('MENT2K_CPL2_LIB', '/usr/lib/ment2k/cpl2')
KIT_CSS = b"""
.ment2k-dlgpage .ment2k-button, .ment2k-cpl2-sized { min-width: 0; min-height: 0; padding: 0 2px; }
.ment2k-cpl2-sized { padding-bottom: 2px; }
.ment2k-sheet > stack { padding: 0; }
"""
# netshell.dll strings: the status words (23010 ff.) and the ones of the folder for what has none there
WORDS = {'connected': 23012, 'connecting': 23011, 'disconnected': 23010, 'unplugged': 1047, 'disabled': 1048}
STATUS, DURATION, SPEED, SENT, RECEIVED = 1007, 1008, 1009, 1003, 1005
CAPTION, PICTURE, PROPERTIES, DISABLE = 1023, 1010, 1026, 1025
ERRORS = (1027, 1012, 1013, 1028)


def open_properties(a, parent=None):
    """Win2K 'Properties' of a connection (tray/: ment2k-cpl2 connection). Its TCP/IP Properties open the
    NetworkManager connection editor, which also stands in when the sheet is not installed."""
    if os.path.exists('/usr/lib/ment2k/cpl2/connprops.py') and not common.MOCK:
        common.spawn(['ment2k-cpl2', 'connection', a.key, a.name, a.product, a.kind, a.uuid or ''])
    elif a.uuid and not a.uuid.startswith('mock'):
        common.spawn(['nm-connection-editor', '--edit=%s' % a.uuid])
    elif common.MOCK:
        common.message(parent, 'nm-connection-editor --edit=<uuid> would open here (mock mode).')
    else:
        common.spawn(['nm-connection-editor', '--create', '--type=%s' %
                      ('802-11-wireless' if a.kind == 'wifi' else '802-3-ethernet')])


def toggle_enabled(be, a, parent=None, done=None):
    if common.readonly_refused(parent):
        return

    def fin(ok, msg):
        if not ok and msg:
            common.message(parent, 'The connection could not be %s.\n\n%s' %
                           ('enabled' if a.state == 'disabled' else 'disabled', msg),
                           Gtk.MessageType.ERROR, a.name)
        done and done(ok)
    if a.state == 'disabled':
        be.enable(a, fin)
    else:
        be.disable(a, fin)


def find(be, key):
    for a in be.adapters():
        if a.key == key:
            return a
    return None


def grey_line(_c):
    """SS_GRAYFRAME one unit thick: a bar in the shadow colour"""
    import cplbase
    da = Gtk.DrawingArea()
    da.connect('draw', lambda w, cr: cplbase.fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), cplbase.SHADOW) or True)
    return da


_kit = []


def kit():
    """The dialog kit of the Control Panel windows, with its styles, and the window's class made from it"""
    if not _kit:
        if CPL2_LIB not in sys.path:
            sys.path.append(CPL2_LIB)
        import cplbase
        from gi.repository import Gdk
        for css in (cplbase.cpl.CSS, KIT_CSS):
            prov = Gtk.CssProvider()
            prov.load_from_data(css)
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        _kit.append(make_class())
    return _kit[0]


def StatusWindow(be, key, app=None):
    return kit()(be, key, app)


def make_class():
    from cplbase import cpl
    from w2kdlg import DlgPage, GroupBox, S, add_page, fit_sheet, mx, my

    class Status(cpl.Sheet):
        def __init__(self, be, key, app):
            self.be, self.key = be, key
            self.a = a = find(be, key)
            super().__init__(self.caption(a), 'ment2k-conn-lan', main=False)
            if app:
                self.set_application(app)
            self.prev, self.was = None, a.state if a else ''
            p = self.p = DlgPage('netshell', '1801', custom={i: grey_line for i in (1029, 1030, 1031)}, skip=ERRORS)
            add_page(self, p)
            for i in (STATUS, DURATION, SPEED, SENT, RECEIVED, 1035, 1036):         # WS_EX_RIGHT
                p.w[i].set_xalign(1.0)
            p.text(CAPTION, S('netshell', 23051, 'Packets:'))
            self.bars = None
            if a is not None and a.kind == 'wifi':
                self.signal_line()
            p.click(PROPERTIES, self.on_props)
            p.click(DISABLE, self.on_disable)
            fit_sheet(self)
            for b in (self.ok, self.apply):
                b.set_no_show_all(True)
            self.cancel.set_label(S('netshell', 23020, '&Close').replace('&', '_'))
            self.cancel.set_can_default(True)
            self.timer = GLib.timeout_add(500, self.tick)
            self.connect('destroy', self.gone)
            self.refresh()
            be.subscribe(self.changed)
            self.picture('idle')
            self.show_all()

        @staticmethod
        def caption(a):
            return S('netshell', 23041, '%1 Status').replace('%1', a.name) if a else S('netshell', 23040, 'Connection Status')

        def signal_line(self):
            """One line more in "Connection"; what is below goes down by the height of a line (12 units), the page keeps its size"""
            p, line = self.p, my(12)
            for w in p.get_children():
                x, y, width, height = w._w2k_rect
                if isinstance(w, GroupBox) and y == my(7):
                    height += line
                elif y >= my(63):
                    y += line
                w._w2k_rect = (x, y, width, height)
                p.move(w, x, y)
                w.set_size_request(width, height)
            cap = common.label('Signal Strength:')
            cap.set_yalign(0.0)
            self.bars = common.Bars(0, 43, 14)
            for w, r in ((cap, (mx(17), my(55), mx(60), my(8))), (self.bars, (mx(193) - 43, my(55), 43, 14))):
                w._w2k_rect = r
                w.set_size_request(r[2], r[3])
                p.put(w, r[0], r[1])

        def gone(self, *_):
            if self.timer:
                GLib.source_remove(self.timer)
                self.timer = 0

        def leave(self):
            if self.timer:
                self.destroy()
            return False

        def changed(self):
            if self.timer:
                self.refresh()

        def refresh(self):
            self.a = a = find(self.be, self.key)
            if a is None or a.state == 'disabled' and self.was != 'disabled':      # the adapter was pulled out, or somebody switched it off
                GLib.idle_add(self.leave)
                return
            self.was = a.state
            self.set_title(self.caption(a))
            up = a.state == 'connected'
            word = 'unplugged' if a.state == 'disconnected' and a.kind != 'wifi' else a.state
            self.p.text(STATUS, S('netshell', WORDS[word], a.status_text))
            self.p.text(SPEED, common.fmt_speed_kbit(a.speed_kbit) if up and a.speed_kbit else self.p.ctrl[SPEED].text)
            if self.bars is not None:
                self.bars.set_level(common.strength_to_bars(a.strength) if up else 0)
                self.bars.set_tooltip_text('%d%%' % a.strength if up and a.strength is not None else None)
            self.p.w[DISABLE].set_label('_Enable' if a.state == 'disabled' else '_Disable')
            self.numbers()

        def numbers(self):
            a = self.a
            tx, rx = self.be.packets(a)
            self.p.text(SENT, common.fmt_int(tx))
            self.p.text(RECEIVED, common.fmt_int(rx))
            up = a.state == 'connected'
            self.p.text(DURATION, common.fmt_duration(time.time() - a.since if up and a.since else 0))
            return tx, rx

        def tick(self):
            a = self.a
            if a is None:
                return True
            tx, rx = self.numbers()
            state = 'idle'
            if self.prev and a.state == 'connected':
                st, sr = tx > self.prev[0], rx > self.prev[1]
                state = 'txrx' if st and sr else 'tx' if st else 'rx' if sr else 'idle'
            elif a.state != 'connected':
                state = {'disconnected': 'unplugged', 'unplugged': 'unplugged', 'disabled': 'disabled'}.get(a.state, 'connecting')
            self.prev = (tx, rx)
            self.picture(state)
            return True

        def picture(self, state):
            img = self.p.w[PICTURE]
            img.set_from_icon_name('ment2k-conn-lan-%s' % state, Gtk.IconSize.DIALOG)
            img.set_pixel_size(32)

        def on_props(self):
            open_properties(self.a, self)

        def on_disable(self):
            off = self.a.state == 'disabled'
            toggle_enabled(self.be, self.a, self, lambda ok: ok and not off and self.leave())

    return Status
