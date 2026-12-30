"""Property pages of Fax Service Management (faxadmin.dll 1101 and 1200, routeext.dll 103).

  paneless-cpl2 faxadmin service          the Fax Service: General, Security
  paneless-cpl2 faxadmin device ID        a fax device: General, Received Faxes

Everybody may look; a change goes to the administrator's helper, which asks for the password."""
import subprocess

import cupsinfo
import faxcore
import tapi
from aclui import AclPage, Entry
from cplbase import Gtk, cpl, message
from faxwiz import TimeField
from telhelp import ask
from w2kdlg import DlgPage, S, add_page, fit_sheet

TITLE = S('faxadmin', 501)
RIGHTS = ((306, 1), (305, 2), (307, 4), (309, 8), (311, 16), (308, 32), (310, 64))


def T(n):
    return S('faxadmin', n).replace('\\r\\n', '\n').replace('\\n', '\n')


def in_faxes(folder):
    return 'C:\\home\\All Users\\Documents\\My Faxes\\' + folder.replace('/', '\\')


def browse(win, title, now):
    """a folder inside My Faxes, the only place where the service writes; -> its name below it or None"""
    d = Gtk.FileChooserDialog(title=title, transient_for=win, action=Gtk.FileChooserAction.SELECT_FOLDER)
    d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'OK', Gtk.ResponseType.OK)
    d.set_current_folder(faxcore.FAXES)
    r, path = d.run(), d.get_filename()
    d.destroy()
    if r != Gtk.ResponseType.OK or not path:
        return None
    if path.startswith(faxcore.FAXES + '/'):
        return path[len(faxcore.FAXES) + 1:]
    message(win, T(510), Gtk.MessageType.ERROR, TITLE)
    return None


def number(p, cid, lo, hi):
    """what stands in the box, or None"""
    t = p.text(cid).strip()
    return int(t) if t.isdigit() and lo <= int(t) <= hi else None


class Sheet(cpl.Sheet):
    def finish(self, *pages):
        for p in pages:
            p.watch(lambda *_: (self.greys(), self.apply.set_sensitive(True)))
        fit_sheet(self)
        self.show_all()
        self.greys()
        self.apply.set_sensitive(False)

    def wrong(self, text, page, cid):
        message(self, text, Gtk.MessageType.WARNING, TITLE)
        self.notebook.set_current_page(self.notebook.page_num(page))
        page.w[cid].grab_focus()
        return False


class ServiceProperties(Sheet):
    def __init__(self):
        super().__init__('%s%s Properties' % (T(101), T(108)), 'paneless-faxserv', apply_cb=self.store)
        d = self.d = faxcore.settings()
        p = self.p = add_page(self, DlgPage('faxadmin', '1200', custom={1222: TimeField, 1223: TimeField}))
        for cid, k in ((1202, 'retries'), (1203, 'delay'), (1204, 'days')):
            p.text(cid, str(d[k]))
            p.w[cid].set_max_length(3 if cid != 1202 else 2)
        for cid, k in ((1209, 'banner'), (1210, 'tsid_device'), (1212, 'local_covers'), (1211, 'archive')):
            p.check(cid, d[k])
        self.folder = d['sent']
        p.w[1205].set_editable(False)
        for cid, k in ((1222, 'cheap_start'), (1223, 'cheap_stop')):
            h, m = d[k].split(':')
            p.w[cid].set(int(h) * 60 + int(m))
            p.w[cid].changed = lambda: self.apply.set_sensitive(True)
        for cid in (1225, 1226):                                  # a MAPI profile: none here, the service sends no mail
            p.sensitive(cid, False)
        p.click(1208, self.choose)
        self.entries = [Entry('group:sudo', 127, fixed=True)] + [Entry(e['who'], e.get('allow', 0), e.get('deny', 0)) for e in d['rights'] if isinstance(e, dict) and e.get('who')]
        a = self.a = AclPage([(T(n), b) for n, b in RIGHTS], self.entries, 13, lambda: self.apply.set_sensitive(True), keep=lambda e: e.fixed, limit=lambda e: 96)
        add_page(self, a, T(300))
        self.finish(p)

    def greys(self):
        on = self.p.check(1211)
        self.p.text(1205, in_faxes(self.folder) if on else '')
        self.p.sensitive(1205, on)
        self.p.sensitive(1208, on)

    def choose(self):
        f = browse(self, T(1220), self.folder)
        if f:
            self.folder = f
            self.greys()
            self.apply.set_sensitive(True)

    def store(self, *_):
        p, new = self.p, {}
        for cid, k, hi in ((1202, 'retries', 99), (1203, 'delay', 999), (1204, 'days', 999)):
            new[k] = number(p, cid, 0, hi)
            if new[k] is None:
                return self.wrong('Please enter a number between 0 and %d.' % hi, p, cid)
        for cid, k in ((1209, 'banner'), (1210, 'tsid_device'), (1212, 'local_covers'), (1211, 'archive')):
            new[k] = p.check(cid)
        for cid, k in ((1222, 'cheap_start'), (1223, 'cheap_stop')):
            m = p.w[cid].get()
            new[k] = '%02d:%02d' % (m // 60, m % 60)
        new['sent'] = self.folder
        new['rights'] = [dict({'who': e.who, 'allow': e.allow & 31}, **({'deny': e.deny} if e.deny else {})) for e in self.a.entries if not e.fixed]
        new = {k: v for k, v in new.items() if v != self.d[k]}
        if not ask([{'do': 'fax', 'set': new}] if new else [], self, TITLE):
            return False
        self.d.update(new)
        self.apply.set_sensitive(False)
        return True


class DeviceProperties(Sheet):
    def __init__(self, i):
        m = next((m for m in tapi.modems() if m['id'] == i), None)
        super().__init__('%s Properties' % (m['name'] if m else i), 'paneless-fax', apply_cb=self.store)
        self.i = i
        d = self.d = dict(faxcore.DEVICE, **faxcore.settings()['devices'].get(i, {}))
        p = self.p = add_page(self, DlgPage('faxadmin', '1101'))
        p.check(1120, d['send'])
        p.check(1121, d['receive'])
        p.text(1105, d['tsid'])
        p.text(1106, d['csid'])
        p.w[1105].set_max_length(20)
        p.w[1106].set_max_length(20)
        p.updown(1112, 1113, 1, 99)
        p.text(1113, str(d['rings']))
        r = self.r = add_page(self, DlgPage('routeext', '103'), S('routeext', 108))
        faxes = set(faxcore.printers())
        names = [q for q in cupsinfo.cups_printers() if q not in faxes]
        r.combo(202, [(q, q.replace('_', ' ')) for q in names], d['printer'] if d['printer'] in names else names[0] if names else None)
        r.check(201, d['print'] and bool(names))
        r.sensitive(201, bool(names))
        r.check(203, d['store'])
        self.folder = d['folder']
        r.move_ctrl(203, w=67)
        r.w[210].set_editable(False)
        r.click(211, self.choose)
        for cid in (205, 207, 206, 208):                          # an Inbox of MAPI, a mail profile: nothing behind it here
            r.sensitive(cid, False)
        self.finish(p, r)

    def greys(self):
        p, r = self.p, self.r
        for cid in (1116, 1105):
            p.sensitive(cid, p.check(1120))
        for cid in (1118, 1106, 1119, 1113, 1112):
            p.sensitive(cid, p.check(1121))
        r.sensitive(202, r.check(201))
        on = r.check(203)
        r.text(210, in_faxes(self.folder) if on else '')
        r.sensitive(210, on)
        r.sensitive(211, on)

    def choose(self):
        f = browse(self, S('routeext', 107).replace('\\n', ''), self.folder)
        if f:
            self.folder = f
            self.greys()
            self.apply.set_sensitive(True)

    def store(self, *_):
        p, r = self.p, self.r
        new = {'send': p.check(1120), 'receive': p.check(1121), 'tsid': p.text(1105).strip(), 'csid': p.text(1106).strip(), 'rings': number(p, 1113, 1, 99),
               'print': r.check(201), 'printer': r.w[202].get_active_id() or '', 'store': r.check(203), 'folder': self.folder}
        for k, cid in (('tsid', 1105), ('csid', 1106)):
            if not new[k]:
                return self.wrong(T(177), p, cid)
            if not all(' ' <= c <= '~' for c in new[k]):
                return self.wrong(T(176), p, cid)
        if new['rings'] is None:
            return self.wrong(T(180), p, 1113)
        if not (new['print'] or new['store']):
            return self.wrong(S('routeext', 110), r, 203)
        if not new['print']:
            new['printer'] = self.d['printer']
        new = {k: v for k, v in new.items() if v != self.d[k]}
        if 'receive' in new and faxcore.load()['monitor']['manual'] and new['receive']:
            message(self, T(179), Gtk.MessageType.INFO, TITLE)
        if not ask([{'do': 'device', 'id': self.i, 'set': new}] if new else [], self, TITLE):
            return False
        self.d.update(new)
        self.apply.set_sensitive(False)
        return True


def show(what='service', i=''):
    return DeviceProperties(i) if what == 'device' and i else ServiceProperties()
