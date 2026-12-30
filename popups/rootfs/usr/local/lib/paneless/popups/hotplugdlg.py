"""The hotplug.dll windows of Windows 2000: Unplug or Eject Hardware (dialog 300), Stop a Hardware device (320) and
Unsafe Removal of Device (330), laid out at the original dialog-unit positions. Loaded by traywatch when one is opened."""
import os

import popdlg
from popdlg import Dialog, Gdk, Gtk, Pango
from traywatch import OFF, OFFER, TIP, UNSAFE, UNSAFE2, spawn

ICON = 'org.xfce.volman'


def fill(view, drives, nested=True):
    st = view.get_model()
    st.clear()
    for d in drives:
        it = st.append(None, [ICON, d['kind'], d])
        if nested:
            st.append(it, ['drive-harddisk', d['name'] + ' USB Device' * (d['kind'].startswith('USB') and 'USB' not in d['name']), d])
            for _p, label, letter in d['volumes']:
                st.append(it, ['drive-removable-media', 'Generic volume - (%s:)' % letter if letter else label, d])
        else:
            for _p, label, letter in d['volumes']:
                st.append(None, ['drive-removable-media', 'Generic volume - (%s:)' % letter if letter else label, d])


class Hotplug(Dialog):
    def __init__(self, watch):
        super().__init__(TIP, 278, 245, icon=ICON)
        self.watch = watch
        self.icon(ICON, 7, 10)
        self.text(36, 12, 234, 24, 'Select the device you want to unplug or eject, and then click Stop. When Windows notifies you '
                                   'that it is safe to do so unplug the device from your computer.')
        self.view = self.table(7, 52, 264, 102, tree=True)
        self.text(7, 42, 248, 8, '_Hardware devices:', self.view)
        self.status = self.text(7, 156, 264, 16, '')
        self.props = self.button(158, 178, 55, 14, '_Properties', None, action=lambda: spawn(['devmgmt']))
        self.stopb = self.button(216, 178, 55, 14, '_Stop', None, action=self.stop)
        self.line(7, 200, 264)
        self.deep = self.check(7, 208, 110, 12, '_Display device components')
        self.deep.connect('toggled', lambda *_: self.reload())
        c = self.check(7, 223, 164, 12, 'Show Unplug/Eject _icon on the taskbar', not os.path.exists(OFF))
        c.connect('toggled', lambda w: watch.set_icon_wanted(w.get_active()))
        self.button(216, 224, 55, 14, '_Close', 'close', default=True)
        self.view.get_selection().connect('changed', self.selected)
        self.view.connect('row-activated', lambda *_: self.stop())
        self.reload()
        self.popup()

    def current(self):
        m, it = self.view.get_selection().get_selected()
        return m[it][2] if it else None

    def reload(self):
        fill(self.view, self.watch.drives.list(), self.deep.get_active())
        self.view.expand_all()
        if len(self.view.get_model()):
            self.view.get_selection().select_path(0)
        self.selected()

    def selected(self, *_):
        d = self.current()
        self.status.set_text('%s at %s' % (d['kind'], d['name']) if d else '')
        self.stopb.set_sensitive(bool(d))
        self.props.set_sensitive(bool(d))

    def stop(self):
        d = self.current()
        if d:
            confirm(d, lambda w: self.watch.stop(d, self) if w == 'ok' else None, self)


def confirm(drv, answer, parent):
    d = Dialog('Stop a Hardware device', 256, 148, answer)
    d.set_transient_for(parent)
    d.set_modal(True)
    d.text(7, 8, 241, 14, 'Confirm devices to be stopped, Choose OK to continue.')
    d.text(7, 22, 240, 18, 'Windows will attempt to stop the following devices. After the devices are stopped they may be removed '
                           'safely.')
    fill(d.table(8, 45, 240, 78), [drv], False)
    d.button(144, 127, 50, 14, 'OK', 'ok', default=True)
    d.button(198, 127, 50, 14, 'Cancel', 'close')
    d.popup()


class Taskbar(Gtk.DrawingArea):
    """Picture of the icon in the notification area (control 403)."""

    def do_draw(self, cr):
        from gi.repository import PangoCairo
        w, h = self.get_allocated_width(), self.get_allocated_height()
        y = (h - 28) // 2

        def box(x0, y0, bw, bh, col):
            cr.set_source_rgb(*(int(col[i:i + 2], 16) / 255 for i in (0, 2, 4)))
            cr.rectangle(x0, y0, bw, bh)
            cr.fill()
        box(0, y, w, 28, 'd4d0c8')
        box(0, y + 1, w, 1, 'ffffff')
        x, tw = w - 96, 94
        box(x, y + 4, tw, 22, '808080')
        box(x + 1, y + 5, tw - 1, 21, 'ffffff')
        box(x + 1, y + 5, tw - 2, 20, 'd4d0c8')
        pb = Gtk.IconTheme.get_default().load_icon_for_scale(ICON, 16, self.get_scale_factor(), Gtk.IconLookupFlags.FORCE_SIZE)
        s = self.get_scale_factor()
        cr.save()
        cr.translate(x + 6, y + 7)
        cr.scale(1 / s, 1 / s)
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
        cr.restore()
        lay = self.create_pango_layout('2:01 PM')
        lay.set_font_description(Pango.FontDescription.from_string('Tahoma 8'))
        box(0, 0, 0, 0, '000000')
        cr.move_to(x + tw - lay.get_pixel_size()[0] - 7, y + 8)
        PangoCairo.show_layout(cr, lay)
        return True


def unsafe(drv, watch):
    """"Unsafe Removal of Device". The offer to add the taskbar icon only appears while that icon is turned off."""
    offer = os.path.exists(OFF)
    box = []

    def answer(_w):
        if offer and box and box[0].get_active():
            watch.set_icon_wanted(True)
    d = Dialog('Unsafe Removal of Device', 256, 250 if offer else 152, answer, above=True)
    d.icon('warning', 7, 10)
    d.text(37, 12, 211, 24, UNSAFE)
    d.text(7, 43, 241, 16, UNSAFE2)
    fill(d.table(7, 62, 241, 60), [drv], False)
    if offer:
        d.line(7, 131, 241)
        d.text(7, 139, 241, 24, OFFER)
        box.append(d.check(7, 168, 241, 11, 'Show Unplug/Eject _icon on the taskbar.'))
        d.put(Taskbar(), 24, 185, 206, 35)
    d.button(197, 232 if offer else 131, 50, 14, 'OK', 'ok', default=True)
    d.popup()
    return d
