"""WMI Control (wmimgmt.msc; wbemcntl.dll).  Scripts of Windows programs ask Wine's own Windows Management Instrumentation, which answers from the running system
and keeps nothing: there is no repository to save, no log and no list of who may ask.  General shows what it answers with; the rest is grey."""
import os

import mmc
import snap_sysinfo
import tpl
import w2kdlg

TITLE = 'WMI Control'
HELP = TITLE + '\n\nConfigures and controls the Windows Management Instrumentation (WMI) service.'


def S(n):
    return w2kdlg.strings('wbemcntl')[n]


def facts():
    """what System Information says of this computer: one source for both"""
    have = {str(r[0]).rstrip(':'): str(r[1]) for r in snap_sysinfo.summary() if len(r) > 1}
    rows = [(148, have.get('OS Name', '')), (149, have.get('Version', '')), (150, have.get('Processor', ''))]
    wbem = os.path.expanduser('~/.wine/drive_c/windows/system32/wbem')
    if os.path.isdir(wbem):
        rows.append((266, 'C:\\WINNT\\system32\\wbem'))
    return S(152) + S(131) + '\n\n' + '\n'.join(S(i) + v for i, v in rows if v)


def properties(win):
    from cplbase import cpl
    s = cpl.Sheet(TITLE + ' Properties', 'paneless-wmi', parent=win, apply_cb=lambda: True)
    g = tpl.DlgPage('wbemcntl', 201)
    g.icon(1017, 'wmi-32')
    g.text(1033, S(131))
    box = g.w[1016]                                                           # a field of several lines
    box = box if hasattr(box, 'get_buffer') else box.get_child()
    box.get_buffer().set_text(facts())
    g.sensitive(1014, False)
    log = tpl.DlgPage('wbemcntl', 202)
    log.check(1002, True)
    back = tpl.DlgPage('wbemcntl', 252)
    back.text(1045, S(129))
    sec = tpl.DlgPage('wbemcntl', 250)
    adv = tpl.DlgPage('wbemcntl', 203)
    adv.text(1045, S(129))
    adv.text(1051, 'root\\cimv2')
    for p, grey in ((log, (1002, 1003, 1004, 1005, 1006, 1007)), (back, (1039, 1000, 1013, 54, 51, 50)), (sec, (251, 252, 253, 258)), (adv, (1051, 1052, 1015))):
        for c in grey:
            if c in p.w:
                p.sensitive(c, False)
    adv.hide(1056)
    for p in (g, log, back, sec, adv):
        w2kdlg.add_page(s, p)
    w2kdlg.fit_sheet(s)
    s.show_all()
    s.present()


class View(mmc.ChildrenView):
    def has_properties(self):
        return True

    def can_properties(self):
        return True

    def properties(self):
        properties(self.win)

    scope_properties = properties


def make_node():
    return mmc.Node(TITLE, 'wmi', children=[], view=View, help_text=HELP, desc=S(64))
