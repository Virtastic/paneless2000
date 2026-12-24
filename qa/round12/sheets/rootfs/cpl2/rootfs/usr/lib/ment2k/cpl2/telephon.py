"""Phone and Modem Options on its original pages: tapiui.dll 101 (Dialing Rules) and 113 (Advanced), modemui.dll 20011 (Modems).
Nothing here dials by location, so that page has no made-up entry and its buttons are greyed; the modems are the ones the system's
own modem service knows."""
import re

from cplbase import Gtk, cpl, run, pick_tab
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


class PhoneModem(cpl.Sheet):
    def __init__(self, tab=None):
        super().__init__('Phone and Modem Options', 'phone')
        p = add_page(self, DlgPage('tapiui', '101'))
        columns(p.w[1033], (('Location', 230), ('Area Code', 100)))
        m = add_page(self, DlgPage('modemui', '20011'))
        found = []
        for line in run(['mmcli', '-L'], 5).splitlines():
            mm = re.search(r'/Modem/(\d+)\s+\[[^\]]*\]\s*(.*)', line)
            if mm:
                found.append((mm.group(2).strip(), 'Modem %s' % mm.group(1)))
        columns(m.w[113], (('Modem', 230), ('Attached To', 100)), found)
        a = add_page(self, DlgPage('tapiui', '113'))
        # what really handles modems here: ModemManager, with the modem families it knows
        if run(['systemctl', 'is-active', 'ModemManager'], 5).strip() == 'active':
            ver = (run(['mmcli', '--version'], 5).split('\n')[0].split() or [''])[-1]
            a.w[1033].get_model().append([None, ('ModemManager Service Provider ' + ver).strip(), None])
        for page, buttons in ((p, (1030, 1031, 1032)), (m, (110, 112, 109)), (a, (1005, 1024, 1031))):
            for b in buttons:
                page.sensitive(b, False)
        fit_sheet(self)
        self.show_all()
        pick_tab(self, tab)
