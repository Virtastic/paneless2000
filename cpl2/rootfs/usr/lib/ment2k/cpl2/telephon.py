"""Phone and Modem Options on its original pages: tapiui.dll 101 (Dialing Rules) and 113 (Advanced), modemui.dll 20011 (Modems).
Nothing here dials by location, so that page has no made-up entry and its buttons are greyed; the modems are the ones the system's
own modem service knows, and their Properties are Device Manager's."""
import glob
import os
import re

import hwinfo
from cplbase import Gtk, cpl, read, run, pick_tab
from mouse import BareCell
from w2kdlg import DlgPage, add_page, fit_sheet


def columns(tv, heads, rows=()):
    for col in tv.get_columns():
        tv.remove_column(col)
    st = Gtk.ListStore(*[str] * len(heads))
    for r in rows:
        st.append(r)
    tv.set_model(st)
    for i, (head, width) in enumerate(heads):
        col = Gtk.TreeViewColumn(head, Gtk.CellRendererText(), text=i)
        col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        col.set_fixed_width(width)
        col.set_resizable(True)
        tv.append_column(col)
    rest = Gtk.TreeViewColumn('')                             # GTK would make the last column wider
    rest.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
    rest.set_fixed_width(1)
    rest.set_expand(True)
    rest.pack_start(BareCell(), True)
    tv.append_column(rest)


def com_name(tty):
    """COM1... as HyperTerminal and Device Manager count: the built-in ports by their number, then the USB adapters from COM3 on"""
    def number(p):
        return int(re.sub(r'\D', '', os.path.basename(p)) or 0)
    built = [os.path.basename(p) for p in glob.glob('/sys/class/tty/ttyS*') if read(p + '/type', '0').strip() not in ('', '0')]
    names, n = {t: number(t) + 1 for t in built}, 3
    for t in sorted(glob.glob('/dev/ttyUSB*')) + sorted(glob.glob('/dev/ttyACM*')):
        while n in names.values():
            n += 1
        names[os.path.basename(t)] = n
    return 'COM%d' % names[tty] if tty in names else ''


def modems():
    """[(name, port, device)] from the modem service; device = its place in Device Manager's list"""
    out = []
    for n in re.findall(r'/Modem/(\d+)', run(['mmcli', '-L'], 5)):
        v = dict(re.findall(r'^([\w.-]+)\s*: (.*)$', run(['mmcli', '-m', n, '-K'], 5), re.M))
        name = ' '.join(x for x in (v.get('modem.generic.manufacturer', ''), v.get('modem.generic.model', '')) if x not in ('', '--'))
        port = v.get('modem.generic.primary-port', '')
        out.append((name or 'Standard Modem', com_name(port) or ('USB' if '/usb' in v.get('modem.generic.device', '') else 'PCI'),
                    os.path.realpath('/sys/class/tty/%s' % port) if port.startswith('ttyS') else v.get('modem.generic.device', '')))
    return out


class PhoneModem(cpl.Sheet):
    def __init__(self, tab=None):
        super().__init__('Phone and Modem Options', 'phone')
        p = add_page(self, DlgPage('tapiui', '101'))
        columns(p.w[1033], (('Location', 230), ('Area Code', 100)))
        m = add_page(self, DlgPage('modemui', '20011'))
        found = modems()
        columns(m.w[113], (('Modem', 230), ('Attached To', 100)), [r[:2] for r in found])
        tv = m.w[113]
        tv.get_selection().connect('changed', lambda s: m.sensitive(109, s.get_selected()[1] is not None))
        m.click(109, lambda: self.properties(found[tv.get_selection().get_selected_rows()[1][0].get_indices()[0]][2]))
        tv.connect('row-activated', lambda _t, path, _c: self.properties(found[path.get_indices()[0]][2]))
        a = add_page(self, DlgPage('tapiui', '113'))
        # what really handles modems here: ModemManager, with the modem families it knows
        if run(['systemctl', 'is-active', 'ModemManager'], 5).strip() == 'active':
            ver = (run(['mmcli', '--version'], 5).split('\n')[0].split() or [''])[-1]
            a.w[1033].get_model().append([None, ('ModemManager Service Provider ' + ver).strip(), None])
        for page, buttons in ((p, (1030, 1031, 1032)), (m, (110, 112, 109)), (a, (1005, 1024, 1031))):
            for b in buttons:
                page.sensitive(b, False)
        if found:
            tv.get_selection().select_path(0)
        fit_sheet(self)
        self.show_all()
        pick_tab(self, tab)

    @staticmethod
    def properties(place):
        """Device Manager's own Properties of the modem or of the port it hangs on, with its true state"""
        mine = [d for d in hwinfo.scan() if d.syspath and ((d.syspath + '/').startswith(place + '/') or (place + '/').startswith(d.syspath + '/'))]
        hwinfo.properties(max(mine, key=lambda d: (d.syspath == place, d.cls in ('Modems', 'Network adapters'), len(d.syspath)), default=None))
