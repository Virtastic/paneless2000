"""Magnifier (magnify.exe) for PANELESS.

A docked window across the top of the screen shows the area around the pointer (or the keyboard focus /
text cursor, through AT-SPI when available) enlarged 1x-9x, plus the "Magnifier Settings" window, the first-run
notice and the About box, all three from magnify.exe's own templates.  X11 only (the PANELESS session is XFCE on X11).  Settings: ~/.config/paneless/magnify.ini.
The screen is read with gdk_pixbuf_get_from_window() on the root window, every 50 ms while shown.
"""
import configparser
import os
import shutil
import signal
import subprocess
import sys

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gio, GLib, Gtk, Gdk  # noqa: E402

import st_common as st  # noqa: E402
import paneless_a11y as a11y  # noqa: E402
sys.path.append('/usr/lib/paneless-accessories')
from w2k.res import dialog, fix_page, w2kdlg  # noqa: E402

TITLE = 'Magnifier'
CONF = os.path.join(GLib.get_user_config_dir(), 'paneless', 'magnify.ini')
SCHEMER = '/usr/local/lib/paneless/schemes/apply'
HC_ON = os.path.join(GLib.get_user_config_dir(), 'paneless', 'before-high-contrast.json')      # is there while High Contrast is on
DEFAULTS = {'level': '2', 'follow_mouse': '1', 'follow_focus': '1', 'follow_text': '1', 'invert': '0',
            'high_contrast': '0', 'start_minimized': '0', 'show': '1', 'nomsg': '0', 'height': '0'}


def load():
    c = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        c.read(CONF)
    except (OSError, UnicodeError, configparser.Error):
        c = configparser.ConfigParser(interpolation=None)               # a damaged file: start with the defaults
    if not c.has_section('magnify'):
        c.add_section('magnify')
    for k, v in DEFAULTS.items():
        if not c.has_option('magnify', k):
            c.set('magnify', k, v)
    return c


def save(c):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF, 'w') as f:
        c.write(f)


class Dock(Gtk.Window):
    """The magnification window, docked at the top edge (reserves its height with a strut)."""

    def __init__(self, app):
        super().__init__(title=TITLE)
        self.app = app
        self.set_icon_list(st.window_icons('magnify'))
        self.set_decorated(False)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_keep_above(True)
        self.stick()
        self.set_skip_taskbar_hint(True)
        self.set_accept_focus(False)
        scr = Gdk.Screen.get_default()
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        self.geo = mon.get_geometry()
        h = int(app.cfg.get('magnify', 'height')) or max(80, self.geo.height // 8)
        self.dock_h = h
        self.move(self.geo.x, self.geo.y)
        self.set_size_request(self.geo.width, h)
        self.area = Gtk.DrawingArea()
        a11y.control(self.area, 'image', 'Magnified screen')
        self.area.connect('draw', self._draw)
        self.add(self.area)
        self.root = scr.get_root_window()
        self.focus_pt = None
        self.connect('realize', self._strut)
        self.timer = None
        self.connect('map', lambda *_: self._start())
        self.connect('unmap', lambda *_: self._stop())
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect('button-press-event', self._press)
        self.connect('motion-notify-event', self._motion)
        self.connect('button-release-event', self._release)
        self.sizing = False

    # the lower edge is dragged to make the window higher or lower, up to half the screen; the right button has a menu
    def _press(self, _w, ev):
        if ev.button == 3:
            m = Gtk.Menu()
            for text, cb in (('_Options', self.app.options), ('_Hide', self.app.hide), ('E_xit', self.app.quit)):
                it = Gtk.MenuItem.new_with_mnemonic(text)
                it.connect('activate', lambda _i, cb=cb: cb())
                m.append(it)
            m.attach_to_widget(self, None)
            m.show_all()
            m.popup_at_pointer(ev)
        elif ev.button == 1 and ev.y >= self.dock_h - 6:
            self.sizing = True
        return True

    def _motion(self, _w, ev):
        if self.sizing:
            self.dock_h = max(40, min(self.geo.height // 2, int(ev.y_root - self.geo.y)))
            self.set_size_request(self.geo.width, self.dock_h)
            self.resize(self.geo.width, self.dock_h)
        edge = self.sizing or ev.y >= self.dock_h - 6
        self.get_window().set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'ns-resize') if edge else None)
        return True

    def _release(self, *_):
        if self.sizing:
            self.sizing = False
            self.app.cfg.set('magnify', 'height', str(self.dock_h))
            save(self.app.cfg)
            self._strut()
        return True

    def _strut(self, *_):
        gw = self.get_window()
        try:
            xid = gw.get_xid()
        except AttributeError:
            return
        sc = self.get_scale_factor()
        top = (self.geo.y + self.dock_h) * sc
        if shutil.which('xprop'):
            subprocess.run(['xprop', '-id', str(xid), '-f', '_NET_WM_STRUT_PARTIAL', '32c', '-set',
                            '_NET_WM_STRUT_PARTIAL', '0, 0, %d, 0, 0, 0, 0, 0, %d, %d, 0, 0'
                            % (top, self.geo.x * sc, (self.geo.x + self.geo.width) * sc - 1)],
                           capture_output=True)
            subprocess.run(['xprop', '-id', str(xid), '-f', '_NET_WM_STRUT', '32c', '-set',
                            '_NET_WM_STRUT', '0, 0, %d, 0' % top], capture_output=True)

    def _start(self):
        if self.timer is None:
            self.timer = GLib.timeout_add(50, self._tick)

    def _stop(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None

    def _tick(self):
        self.area.queue_draw()
        return True

    def center(self):
        c = self.app.cfg
        seat = Gdk.Display.get_default().get_default_seat()
        _, px, py = self._pointer(seat)
        if c.get('magnify', 'follow_mouse') == '1' and getattr(self, '_last_ptr', None) != (px, py):
            self._last_ptr = (px, py)
            self._last = (px, py)
        elif self.focus_pt and (c.get('magnify', 'follow_focus') == '1' or c.get('magnify', 'follow_text') == '1'):
            self._last = self.focus_pt
            self.focus_pt = None
        return getattr(self, '_last', (px, py))

    @staticmethod
    def _pointer(seat):
        scr, x, y = seat.get_pointer().get_position()
        return None, x, y

    def _draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        lvl = max(1, min(9, int(self.app.cfg.get('magnify', 'level'))))
        cx, cy = self.center()
        sw, sh = max(1, W // lvl), max(1, (H - 2) // lvl)
        sx = min(max(self.geo.x, cx - sw // 2), self.geo.x + self.geo.width - sw)
        top_lim = self.geo.y + self.dock_h                 # never magnify the dock itself
        sy = min(max(top_lim, cy - sh // 2), self.geo.y + self.geo.height - sh)
        pb = Gdk.pixbuf_get_from_window(self.root, sx, sy, sw, sh)
        cr.set_source_rgb(0, 0, 0)
        cr.paint()
        if pb is not None:
            import cairo
            sc = pb.get_width() / float(sw)                # root pixbuf is in device pixels
            cr.save()
            cr.scale(lvl / sc, lvl / sc)
            Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint()
            cr.restore()
            if self.app.cfg.get('magnify', 'invert') == '1':
                cr.set_operator(cairo.OPERATOR_DIFFERENCE)
                cr.set_source_rgb(1, 1, 1)
                cr.paint()
                cr.set_operator(cairo.OPERATOR_OVER)
        # Win2K docked toolbar edge: raised frame
        cr.set_line_width(1)
        cr.set_source_rgb(0xd4 / 255., 0xd0 / 255., 0xc8 / 255.)
        cr.rectangle(0, H - 2, W, 2)
        cr.fill()
        cr.set_source_rgb(0.5, 0.5, 0.5)
        cr.move_to(0, H - 0.5)
        cr.line_to(W, H - 0.5)
        cr.stroke()
        return False


class Settings(Gtk.Window):
    """magnify.exe dialog 102."""
    CHECKS = {1002: 'follow_mouse', 1003: 'follow_focus', 1013: 'follow_text', 1005: 'invert',
              1007: 'start_minimized', 1008: 'show'}

    def __init__(self, app):
        super().__init__(title='Magnifier Settings')
        self.app = app
        c = app.cfg
        self.set_icon_list(st.window_icons('magnify'))
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        p = self.page = w2kdlg().DlgPage('magnify', 102)
        fix_page(p)
        p.hide(1004)
        p.text(1000, c.get('magnify', 'level'))
        p.w[1000].set_editable(False)
        p.updown(1001, 1000, 1, 9, lambda *_: self.set('level', p.text(1000)))
        for cid, key in self.CHECKS.items():
            p.check(cid, c.get('magnify', key) == '1')
            p.w[cid].connect('toggled', lambda w, key=key: self.set(key, '1' if w.get_active() else '0'))
        self.contrast()                         # the same switch as Display in Accessibility Options and Left Alt+Left Shift+Print Screen
        p.w[1006].connect('toggled', self.set_contrast)
        p.sensitive(1006, os.path.exists(SCHEMER))
        self.connect('notify::is-active', lambda *_: self.contrast())
        p.click(3, self.help)
        p.click(1009, app.quit)
        self.add(p)
        self.connect('delete-event', lambda *_: (app.quit(), True)[1])
        try:
            import paneless_sysmenu
            paneless_sysmenu.add(self, [('_About Magnifier...', app.about)], minimize=True)
        except ImportError:
            pass

        def realized(w):
            g = w.get_window()
            g.set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.MINIMIZE | Gdk.WMFunction.CLOSE)
        self.connect('realize', realized)

    def contrast(self):
        """The box shows what is on now, whoever switched it."""
        self.busy = True
        self.page.check(1006, os.path.exists(HC_ON))
        self.busy = False

    def set_contrast(self, box):
        if self.busy:
            return
        on = box.get_active()
        self.set('high_contrast', '1' if on else '0')
        box.set_sensitive(False)                # until the scheme is in place

        def done(_p, _s):
            box.set_sensitive(True)
            self.contrast()
        try:
            p = Gio.Subprocess.new([SCHEMER, '--high-contrast', 'on' if on else 'off'], Gio.SubprocessFlags.STDOUT_SILENCE)
            p.wait_async(None, done)
        except GLib.Error:
            done(None, None)

    def set(self, key, val):
        self.app.cfg.set('magnify', key, val)
        save(self.app.cfg)
        if key == 'show':
            self.app.dock.set_visible(val == '1')
            if val == '1':
                self.app.dock.show_all()

    def help(self):
        try:
            subprocess.Popen(['paneless-help', 'accesstools.htm'], start_new_session=True)
        except OSError:
            st.msgbox(self, 'Help for this program is not installed.', TITLE, 'info')


class App:
    def __init__(self):
        self.cfg = load()
        self.dock = Dock(self)
        self.settings = Settings(self)
        self._atspi()

    def options(self):
        self.settings.deiconify()
        self.settings.present()

    def hide(self):
        self.settings.page.check(1008, False)              # "Show Magnifier" off

    def about(self):
        d = dialog(self.settings, 'magnify', 100)
        self.fill(d.page, 1010)
        d.show_all()
        d.run()
        d.destroy()

    @staticmethod
    def fill(page, link):
        """The program's icon, and the underlined address, of dialogs 100 and 107."""
        box = page.outer.get(link)
        for c in page.ctrls:
            if c.cls == 'STATIC' and c.style & 31 == 3:
                img = st.icon('magnify', 32)
                page.put(img, *c.px()[:2])
                img.show()
        if box is not None:
            page.hide(link)
            c = page.ctrl[link]
            lab = Gtk.Label()
            lab.set_markup('<a href="http://www.microsoft.com/enable/">http://www.microsoft.com/enable/</a>')
            lab.connect('activate-link', lambda _l, uri: subprocess.Popen(['xdg-open', uri], start_new_session=True) and True)
            page.put(lab, *c.px()[:2])
            lab.show()

    def _atspi(self):
        """Follow keyboard focus / text caret through AT-SPI (optional)."""
        try:
            gi.require_version('Atspi', '2.0')
            from gi.repository import Atspi
        except (ValueError, ImportError):
            return
        try:
            def on_event(ev):
                c = self.cfg
                kind = ev.type
                if kind.startswith('object:text-caret-moved') and c.get('magnify', 'follow_text') != '1':
                    return
                if kind.startswith('object:state-changed:focused') and (
                        not ev.detail1 or c.get('magnify', 'follow_focus') != '1'):
                    return
                try:
                    if kind.startswith('object:text-caret-moved'):
                        r = ev.source.get_text_iface().get_character_extents(ev.detail1, Atspi.CoordType.SCREEN)
                    else:
                        r = ev.source.get_component_iface().get_extents(Atspi.CoordType.SCREEN)
                except Exception:
                    return
                sc = self.dock.get_scale_factor() or 1
                self.dock.focus_pt = (int((r.x + r.width / 2) / sc), int((r.y + r.height / 2) / sc))
            self._listener = Atspi.EventListener.new(on_event)
            self._listener.register('object:state-changed:focused')
            self._listener.register('object:text-caret-moved')
        except Exception:
            pass

    def notice(self):
        if self.cfg.get('magnify', 'nomsg') == '1':
            return
        d = dialog(self.settings, 'magnify', 107)
        self.fill(d.page, 1086)
        d.show_all()
        d.run()
        if d.page.check(1008):
            self.cfg.set('magnify', 'nomsg', '1')
            save(self.cfg)
        d.destroy()

    def run(self):
        if self.cfg.get('magnify', 'show') == '1':
            self.dock.show_all()
        self.settings.show_all()
        if self.cfg.get('magnify', 'start_minimized') == '1':
            self.settings.iconify()
        GLib.idle_add(lambda: (self.notice(), False)[1])

    def quit(self):
        Gtk.main_quit()


def main(*args):
    st.init_app('paneless-magnify', TITLE)
    if os.environ.get('WAYLAND_DISPLAY') and not os.environ.get('DISPLAY'):
        st.msgbox(None, 'Magnifier needs an X11 session.', TITLE, 'error')
        return
    try:                                                    # as magnify.exe: a second start ends here
        r = Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
            'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'RequestName',
            GLib.Variant('(su)', ('org.paneless.Magnifier', 4)), None, 0, 2000, None).unpack()[0]
        if r != 1:
            return
    except GLib.Error:
        pass
    app = App()
    st.APP = app
    # Utility Manager and Log Off end the program with SIGTERM
    GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGTERM, lambda: (app.quit(), False)[1])
    app.run()
    st.autotest_hook()
    Gtk.main()


if __name__ == '__main__':
    main(*sys.argv[1:])
