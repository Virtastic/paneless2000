"""'<Connection> Status' property sheet (Win2K "Local Area Connection Status")."""
import os
import time

from gi.repository import Gtk, GLib

from . import common
from .common import label, button, group, icon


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


class DetailsDialog(Gtk.Dialog):
    def __init__(self, parent, info):
        super().__init__(title='Network Connection Details', transient_for=parent, modal=True)
        common.setup_css()
        self.set_resizable(False)
        box = self.get_content_area()
        box.set_border_width(10)
        box.set_spacing(6)
        box.pack_start(label('Network Connection Details:'), False, False, 0)
        tv, store = common.list_view([('Property', 120), ('Value', 150)])
        rows = [('Physical Address', info.get('Physical Address', ''))]
        for k in ('IP Address', 'Subnet Mask', 'Default Gateway', 'DHCP Server', 'Lease Obtained',
                  'Lease Expires'):
            rows.append((k, info.get(k, '')))
        dns = info.get('DNS Servers') or ['']
        rows.append(('DNS Servers', dns[0]))
        for extra in dns[1:]:
            rows.append(('', extra))
        rows.append(('WINS Server', info.get('WINS Server', '')))
        for k, v in rows:
            store.append([k, v, None])
        sw = common.sunken(tv)
        sw.set_size_request(290, 190)
        box.pack_start(sw, True, True, 0)
        row = Gtk.Box()
        row.pack_end(button('Close', self.destroy), False, False, 0)
        box.pack_start(row, False, False, 4)
        self.show_all()


class StatusWindow(common.Sheet):
    def __init__(self, be, key, app=None):
        self.be, self.key = be, key
        a = find(be, key)
        super().__init__('%s Status' % (a.name if a else 'Connection'), 'ment2k-conn-lan',
                         width=360, app=app)
        try:
            import ment2k_helpbtn            # Win2K: "? X" caption (helpbtn/)
            ment2k_helpbtn.enable(self)
        except ImportError:
            pass
        self.prev = None
        self.anim_left = 0
        gen = self.page('General')

        # -------- Connection group
        rows = [('Status:', ''), ('Duration:', ''), ('Speed:', '')]
        self.bars = common.Bars(0, 46, 14)
        g, self.w = common.grid_rows(rows, row_spacing=7)
        for k in ('Status:', 'Duration:', 'Speed:'):
            self.w[k].set_xalign(1.0)
        self.sig_cap = label('Signal Strength:')
        self.bars.set_halign(Gtk.Align.END)
        g.attach(self.sig_cap, 0, 3, 1, 1)
        g.attach(self.bars, 1, 3, 1, 1)
        gen.pack_start(group('Connection', g), False, False, 0)

        # -------- Activity group (Sent -[two computers]- Received / Packets)
        act = Gtk.Grid(column_spacing=6, row_spacing=4)
        act.set_column_homogeneous(False)
        self.sent_lbl = label('Sent', xalign=1.0)
        self.recv_lbl = label('Received', xalign=0.0)
        self.act_icon = icon('ment2k-conn-lan-idle', 32)
        line1, line2 = Gtk.Separator(), Gtk.Separator()
        for ln in (line1, line2):
            ln.set_valign(Gtk.Align.CENTER)
            ln.set_size_request(18, -1)
        self.tx_lbl = label('0', xalign=1.0)
        self.rx_lbl = label('0', xalign=0.0)
        vsep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        vsep.set_halign(Gtk.Align.CENTER)
        cap = label('Packets:')
        self.tx_lbl.set_hexpand(True)
        self.rx_lbl.set_hexpand(True)
        act.attach(self.sent_lbl, 1, 0, 1, 1)
        hb = Gtk.Box(spacing=4)
        hb.pack_start(line1, False, False, 0)
        hb.pack_start(self.act_icon, False, False, 0)
        hb.pack_start(line2, False, False, 0)
        act.attach(hb, 2, 0, 1, 1)
        act.attach(self.recv_lbl, 3, 0, 1, 1)
        act.attach(cap, 0, 1, 1, 1)
        act.attach(self.tx_lbl, 1, 1, 1, 1)
        act.attach(vsep, 2, 1, 1, 1)
        act.attach(self.rx_lbl, 3, 1, 1, 1)
        gen.pack_start(group('Activity', act), False, False, 0)

        brow = Gtk.Box(spacing=6)
        self.props_btn = button('_Properties', self.on_props)
        self.dis_btn = button('_Disable', self.on_disable)
        brow.pack_start(self.props_btn, False, False, 0)
        brow.pack_start(self.dis_btn, False, False, 0)
        gen.pack_start(brow, False, False, 2)

        self.buttons['Close'].set_can_default(True)
        self.refresh()
        self.timer = GLib.timeout_add(500, self.tick)
        self.connect('destroy', lambda *_: GLib.source_remove(self.timer))
        be.subscribe(lambda: self.get_visible() and self.refresh())
        self.show_all()
        self.sig_cap.set_visible(self.a is not None and self.a.kind == 'wifi')
        self.bars.set_visible(self.sig_cap.get_visible())

    def refresh(self):
        self.a = a = find(self.be, self.key)
        if not a:
            self.destroy()
            return
        self.set_title('%s Status' % a.name)
        self.w['Status:'].set_text(a.status_text)
        conn = a.state == 'connected'
        self.w['Duration:'].set_text(common.fmt_duration(time.time() - a.since) if conn and a.since
                                     else '')
        self.w['Speed:'].set_text(common.fmt_speed_kbit(a.speed_kbit) if conn else '')
        self.bars.set_level(common.strength_to_bars(a.strength) if conn else 0)
        self.bars.set_tooltip_text('%d%%' % a.strength if conn and a.strength is not None else None)
        self.dis_btn.set_label('_Enable' if a.state == 'disabled' else '_Disable')
        return False

    def tick(self):
        a = self.a
        if not a:
            return False
        tx, rx = self.be.packets(a)
        self.tx_lbl.set_text(common.fmt_int(tx))
        self.rx_lbl.set_text(common.fmt_int(rx))
        if a.state == 'connected' and a.since:
            self.w['Duration:'].set_text(common.fmt_duration(time.time() - a.since))
        state = 'idle'
        if self.prev and a.state == 'connected':
            st, sr = tx > self.prev[0], rx > self.prev[1]
            state = 'txrx' if st and sr else 'tx' if st else 'rx' if sr else 'idle'
        elif a.state != 'connected':
            state = 'unplugged' if a.state in ('unplugged', 'disconnected') else \
                'disabled' if a.state == 'disabled' else 'connecting'
        self.prev = (tx, rx)
        self.act_icon.set_from_icon_name('ment2k-conn-lan-%s' % state, Gtk.IconSize.DIALOG)
        self.act_icon.set_pixel_size(32)
        return True

    def on_props(self):
        open_properties(self.a, self)

    def on_disable(self):
        was_disabled = self.a.state == 'disabled'
        toggle_enabled(self.be, self.a, self,
                       lambda ok: ok and not was_disabled and self.destroy())

    def on_details(self):
        DetailsDialog(self, self.be.ip_details(self.a) if self.a.state == 'connected'
                      else {'Physical Address': self.a.hw.replace(':', '-')})
