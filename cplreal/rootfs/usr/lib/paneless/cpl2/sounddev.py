"""Sounds and Multimedia > Hardware > Properties: the "Properties" page of a sound device (mmsys.cpl 1009) and behind its button "Audio
for ..." (4868): use the device for sound or not, Settings = the speaker setup of this very device (audioadv.py: its own connections,
a monitor or television by HDMI, a headset). The sound service switches the device and remembers it at the next logon."""
import re

from cplbase import GLib, Gtk, Sheet, act, cpl, message, read, surface
import audioadv
from w2kdlg import DlgPage, S, add_page, fit_sheet, mnemonic


def card(number):
    """(name in the sound service, active profile, [(profile, priority, reachable)]) of ALSA's card number"""
    for c in cpl.pactl_json('cards'):
        if str((c.get('properties') or {}).get('alsa.card')) != str(number):
            continue
        profs = c.get('profiles') or {}
        if isinstance(profs, dict):
            profs = [dict(v, name=k) for k, v in profs.items()]
        now = c.get('active_profile')
        now = now.get('name') if isinstance(now, dict) else now
        return c['name'], now, sorted(((p['name'], p.get('priority', 0), p.get('available', True) not in (False, 'no')) for p in profs
                                       if p['name'] not in audioadv.HIDDEN), key=lambda p: (not p[2], -p[1]))
    return None


class Audio(Sheet):
    """"Audio for ..." """

    def __init__(self, parent, name, number, done):
        self.name, self.number, self.done = S('mmsys', 5678, 'Audio for %s') % name, number, done
        super().__init__(self.name + ' Properties', 'paneless-sounds', apply_cb=self.save, parent=parent)
        p = self.p = add_page(self, DlgPage('mmsys', '4868'))
        s = surface('mmsys-4379-32', 'ico')
        if s is not None:
            p.w[8206].set_from_surface(s)
            p.move_ctrl(8206, w=32, h=32)
        p.text(8207, self.name)
        for cid, t in ((8204, S('mmsys', 5682, '&Use audio features on this device')),
                       (8205, S('mmsys', 5691, 'Do &not use audio features on this device'))):
            p.w[cid].set_use_underline(True)
            p.w[cid].set_label(mnemonic(t))
        p.click(8209, self.settings)
        self.fill()
        p.w[8204].connect('toggled', lambda *_: (self.buttons(), self.changed()))
        fit_sheet(self)
        self.show_all()

    def fill(self):
        c = card(self.number)
        self.on = bool(c) and c[1] not in (None, 'off')
        self.p.check(8204 if self.on else 8205, True)
        self.p.text(8208, S('mmsys', 5667 if self.on else 5663))
        self.buttons()

    def buttons(self):
        self.p.sensitive(8209, self.on and self.p.check(8204) and self.mine() is not None)

    def mine(self):
        c = card(self.number)
        return next((x for x in audioadv.cards() if c and x[0] == c[0]), None)

    def settings(self):
        c = self.mine()
        if c:
            audioadv.Advanced(self, c, self.done)

    def save(self):
        want, c = self.p.check(8204), card(self.number)
        if c and want != self.on:
            to = c[2][0][0] if want and c[2] else 'off'
            if act(['pactl', 'set-card-profile', c[0], to], timeout=10)[0]:
                message(self, S('mmsys', 5763, 'The sound device did not take this setup.'), title=self.get_title())
            GLib.usleep(300000)                              # the service answers before the device has changed
            self.done()
        self.fill()


class Properties(Sheet):
    def __init__(self, parent, name, number, done):
        super().__init__(name + ' Properties', 'paneless-sounds', apply_cb=lambda: None, parent=parent)
        p = add_page(self, DlgPage('mmsys', '1009'))
        tv = p.w[8211]
        for c in tv.get_columns():
            tv.remove_column(c)
        st = Gtk.TreeStore(str, str, bool)
        tv.set_model(st)
        tv.set_headers_visible(False)
        col, pr, tr = Gtk.TreeViewColumn(''), Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        col.pack_start(pr, False); col.add_attribute(pr, 'icon-name', 0)
        col.pack_start(tr, True); col.add_attribute(tr, 'text', 1)
        tv.append_column(col)
        top = st.append(None, ['audio-card', S('mmsys', 5730, 'Audio Devices'), False])
        it = st.append(top, ['audio-card', S('mmsys', 5678, 'Audio for %s') % name, True])
        tv.expand_all()
        sel = tv.get_selection()
        sel.connect('changed', lambda s: p.sensitive(307, bool(s.get_selected()[1]) and s.get_selected()[0][s.get_selected()[1]][2]))
        sel.select_iter(it)
        go = lambda *_: Audio(self, name, number, done)
        p.click(307, go)
        tv.connect('row-activated', lambda _t, path, _c: st[path][2] and go())
        fit_sheet(self)
        self.show_all()


def open_for(parent, name, done):
    """The properties of the device with this name in /proc/asound/cards; False if the sound service does not have it."""
    for line in read('/proc/asound/cards').splitlines():
        m = re.match(r'\s*(\d+)\s+\[[^\]]*\]:\s*.*?\s+-\s+(.*)', line)
        if m and m.group(2) == name and card(m.group(1)):
            Properties(parent, name, m.group(1), done)
            return True
    return False
