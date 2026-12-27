"""Phone and Modem Options on its original pages: tapiui.dll 101 (Dialing Rules) and 113 (Advanced), modemui.dll 20011 (Modems).
The locations are the user's own (tapi.py) and every program that dials uses the one chosen here.  The Modems page lists the telephone line
modems and, below them, the mobile broadband cards the system's modem service knows; those have Device Manager's Properties."""
import os
import re

import hwinfo
import tapi
from cplbase import Gtk, GLib, cpl, run, pick_tab
from modemprops import MS, ModemProperties, ModemWizard
from tapirules import DialingRules, T, ensure_location, first_location, row_of, table
from telhelp import ask
from w2kdlg import DlgPage, add_page, fit_sheet


def cards():
    """[(name, port, device)] from the modem service; device = its place in Device Manager's list"""
    out = []
    for n in re.findall(r'/Modem/(\d+)', run(['mmcli', '-L'], 5)):
        v = dict(re.findall(r'^([\w.-]+)\s*: (.*)$', run(['mmcli', '-m', n, '-K'], 5), re.M))
        name = ' '.join(x for x in (v.get('modem.generic.manufacturer', ''), v.get('modem.generic.model', '')) if x not in ('', '--'))
        port = v.get('modem.generic.primary-port', '')
        out.append((name or 'Standard Modem', tapi.com_name('/dev/' + port) or ('USB' if '/usb' in v.get('modem.generic.device', '') else 'PCI'),
                    os.path.realpath('/sys/class/tty/%s' % port) if port.startswith('ttyS') else v.get('modem.generic.device', '')))
    return out


class PhoneModem(cpl.Sheet):
    def __init__(self, tab=None, number=None):
        super().__init__('Phone and Modem Options', 'phone', apply_cb=self.store)
        p = add_page(self, DlgPage('tapiui', '101'))
        self.rules = DialingRules(self, p, number)
        m = self.m = add_page(self, DlgPage('modemui', '20011'))
        tv = self.tv = m.w[113]
        table(tv, (('Modem', 230), ('Attached To', 100)))
        tv.get_selection().connect('changed', self.look)
        m.click(110, lambda: ModemWizard(self, self.fill))
        m.click(112, self.drop)
        m.click(109, self.properties)
        tv.connect('row-activated', lambda *_: self.properties())
        a = add_page(self, DlgPage('tapiui', '113'))
        st = a.w[1033].get_model()
        st.append([None, 'Unimodem 5 Service Provider', None])
        # what really handles mobile broadband cards here: ModemManager, with the modem families it knows
        if run(['systemctl', 'is-active', 'ModemManager'], 5).strip() == 'active':
            ver = (run(['mmcli', '--version'], 5).split('\n')[0].split() or [''])[-1]
            st.append([None, ('ModemManager Service Provider ' + ver).strip(), None])
        for b in (1005, 1024, 1031):                              # the providers are part of the system: none can be added, and they have no settings of their own
            a.sensitive(b, False)
        self.fill()
        fit_sheet(self)
        self.show_all()
        self.rules.look()
        self.apply.set_sensitive(False)
        pick_tab(self, tab)
        if not self.rules.data['locations']:
            GLib.idle_add(self.first)

    def first(self):
        if first_location(self):
            self.rules.data = tapi.load()
            self.rules.fill()
            self.apply.set_sensitive(False)
        else:
            self.destroy()                                        # as in Windows: without a location there are no Phone and Modem Options
        return False

    def fill(self):
        c = cards()
        self.found = [('line', m) for m in tapi.modems()] + [('card', x) for x in c]
        st = self.tv.get_model()
        st.clear()
        for kind, x in self.found:
            st.append((None, x['name'], x['com'] if x['dev'] else MS(2007)) if kind == 'line' else (None, x[0], x[1]))
        if self.found:
            self.tv.get_selection().select_path(0)
        self.look()

    def look(self, *_):
        i = row_of(self.tv)
        self.m.sensitive(109, i is not None and i < len(self.found))
        self.m.sensitive(112, i is not None and i < len(self.found) and self.found[i][0] == 'line')

    def drop(self):
        m = self.found[row_of(self.tv)][1]
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, text=MS(3060))
        d.set_title('Phone and Modem Options')
        d.add_button('_No', Gtk.ResponseType.NO)
        d.add_button('_Yes', Gtk.ResponseType.YES)
        d.set_default_response(Gtk.ResponseType.YES)
        r = d.run()
        d.destroy()
        if r == Gtk.ResponseType.YES and ask([{'do': 'modem-remove', 'id': m['id']}], self):
            self.fill()

    def properties(self):
        i = row_of(self.tv)
        if i is None:
            return
        kind, x = self.found[i]
        if kind == 'line':
            ModemProperties(self, x, self.fill)
            return
        # Device Manager's own Properties of the modem or of the port it hangs on, with its true state
        place = x[2]
        mine = [d for d in hwinfo.scan() if d.syspath and ((d.syspath + '/').startswith(place + '/') or (place + '/').startswith(d.syspath + '/'))]
        hwinfo.properties(max(mine, key=lambda d: (d.syspath == place, d.cls in ('Modems', 'Network adapters'), len(d.syspath)), default=None))

    def store(self):
        self.rules.store()
