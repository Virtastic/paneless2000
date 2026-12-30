"""PANELESS: the original Windows 2000 "What's This?" popup texts, for paneless_helpbtn.

Data: /usr/share/paneless/whatsthis/*.json (override: $PANELESS_WHATSTHIS_DIR), built by whatsthis/tools from
the Win2K CD: each applet's HELPINFO table (control ID -> help context ID) resolved against the WinHelp
popup topics of the .hlp file it calls (display.hlp, access.hlp, mouse.hlp, windows.hlp, ...).

lookup(widget, pos=None) -> text, [text, bitmap...] (text with U+FFFC where WinHelp shows an inline bitmap), NO_HELP (Win2K maps the control to "no help": no popup text) or None (unknown).
  1. cpl2 template pages (w2kdlg.DlgPage: .module, .dlg_id, .w/.outer by control ID): exact Win2K control ID.
  2. Other windows (Taskbar, Folder Options, Run, Drive/File Properties, Mouse, ...): windows.json maps the
     window title (+ tab) to the original Win2K dialog(s); the control is matched by its caption, or for
     fields/lists by the caption of the label in front of it, exactly as in the Win2K template.
  3. OK / Cancel / Apply under a property sheet's tabs: comctl32's frame buttons.
  0. (pos = click point in widget coords) items of the registry-driven check lists: Folder Options >
     Advanced settings and Taskbar > Start Menu Settings. Win2K's regtreeop reads each item's "HelpID"
     (shell.hlp#51130, windows.hlp#51134, ...) from HKLM\\...\\Explorer; regitems.json holds those texts,
     built by whatsthis2/tools from the REGINST INFs in shell32.dll and mydocs.dll.
"""
import json
import os
import re

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk

NO_HELP = object()
_DIR = os.environ.get('PANELESS_WHATSTHIS_DIR', '/usr/share/paneless/whatsthis')
_cache = {}


def _load(name):
    if name not in _cache:
        try:
            with open(os.path.join(_DIR, name + '.json'), encoding='utf-8') as f:
                _cache[name] = json.load(f)
        except (OSError, ValueError):
            _cache[name] = None
    return _cache[name]


def norm(s):
    s = (s or '').replace('&&', '\0').replace('&', '').replace('\0', '&')
    s = re.sub(r'_(?=\w)', '', s).replace('__', '_')
    s = re.sub(r'\s+', ' ', s).strip().rstrip(':').strip()
    s = re.sub(r'(\.\.\.|…)$', '', s).strip()
    return s.lower()


def _extra():
    return _load('regitems') or {}


def _dialog(spec):
    mod, did = spec.split(':')
    d = _load(mod)
    dlg = d and d['dialogs'].get(did)
    if dlg is not None and not dlg.get('_x'):     # merge regitems.json control fix-ups once
        dlg['_x'] = True
        x = _extra()
        if spec in x.get('assoc', {}):
            dlg['assoc'] = dict(dlg.get('assoc', {}), **x['assoc'][spec])
        if spec in x.get('first_entry', {}):
            dlg['first_entry'] = x['first_entry'][spec]
    return dlg


def _spec_entry(spec):
    """'module:dialog:control' -> text / NO_HELP / None"""
    mod, did, cid = spec.split(':')
    dlg = _dialog('%s:%s' % (mod, did))
    return _entry(dlg, cid) if dlg else None


def _entry(dlg, cid):
    c = dlg['c'].get(str(cid))
    if c is None:
        return None
    return c if c else NO_HELP           # "" = Win2K maps this control to no help


# -- 1. template pages ----------------------------------------------------------------------------
def _by_template(widget):
    chain = []
    w = widget
    while w is not None:
        page = w
        if getattr(page, 'dlg_id', None) is not None and hasattr(page, 'ctrl') and hasattr(page, 'w'):
            for cid in page.w:
                if page.w[cid] in chain or page.outer.get(cid) in chain:
                    dlg = _dialog('%s:%s' % (page.module, page.dlg_id))
                    if dlg is None:
                        return None
                    return _entry(dlg, cid)
            return None
        chain.append(w)
        if isinstance(w, Gtk.Window):
            break
        w = w.get_parent()
    return None


# -- 2. caption matching ----------------------------------------------------------------------------
def _tab_of(widget):
    w = widget
    while w is not None and w.get_parent() is not None:
        p = w.get_parent()
        if isinstance(p, Gtk.Notebook):
            t = p.get_tab_label_text(w)
            if t is None:
                lab = p.get_tab_label(w)
                labs = []
                _walk(lab, lambda x: labs.append(x) if isinstance(x, Gtk.Label) else None)
                t = labs[0].get_text() if labs else None
            return t
        w = p
    return None


def _tabs(top):
    out = []

    def f(x):
        if isinstance(x, Gtk.Notebook):
            for i in range(x.get_n_pages()):
                out.append(x.get_tab_label_text(x.get_nth_page(i)))
    _walk(top, f)
    return out


def _walk(w, fn):
    if w is None:
        return
    fn(w)
    if isinstance(w, Gtk.Container):
        kids = []
        w.forall(kids.append)
        for k in kids:
            _walk(k, fn)


def _caption(w):
    if isinstance(w, Gtk.Label):
        return w.get_text()
    if isinstance(w, Gtk.Button):
        if w.get_label():
            return w.get_label()
        labs = []
        _walk(w, lambda x: labs.append(x) if isinstance(x, Gtk.Label) else None)
        return labs[0].get_text() if labs else None
    if isinstance(w, Gtk.Frame) and w.get_label():
        return w.get_label()
    return None


def _assoc_label(w, top):
    """The label that names a field: its mnemonic label, else the nearest label before it."""
    found = []
    targets = set()
    x = w
    for _ in range(4):
        if x is None:
            break
        targets.add(x)
        if isinstance(x, Gtk.ComboBox) and x.get_child() is not None:
            targets.add(x.get_child())
        x = x.get_parent()
    _walk(top, lambda l: found.append(l) if isinstance(l, Gtk.Label) and l.get_mnemonic_widget() in targets else None)
    if found:
        return found[0].get_text()
    x = w
    for _ in range(3):
        p = x.get_parent()
        if p is None or not isinstance(p, Gtk.Container):
            break
        kids = []
        p.forall(kids.append)
        if x in kids:
            for k in reversed(kids[:kids.index(x)]):
                if isinstance(k, Gtk.Label) and k.get_text().strip():
                    return k.get_text()
                if isinstance(k, (Gtk.Entry, Gtk.ComboBox, Gtk.TreeView, Gtk.Range, Gtk.SpinButton, Gtk.Button)):
                    break
        x = p
    return None


def _specs_for(top, widget):
    idx = _load('windows') or []
    title = top.get_title() or ''
    tab = _tab_of(widget)
    for ent in idx:
        if ent.get('class') and ent['class'] not in [c.__name__ for c in type(top).__mro__]:
            continue
        if ent.get('needs_tab') and ent['needs_tab'] not in _tabs(top):
            continue
        if re.search(ent['title'], title):
            tabs = ent['tabs']
            if tab is not None and tab in tabs:
                return tabs[tab]
            return tabs.get('*', [])
    return []


def _by_caption(widget):
    top = widget.get_toplevel()
    if not isinstance(top, Gtk.Window):
        return None
    specs = _specs_for(top, widget)
    if not specs:
        return None
    dlgs = [d for d in (_dialog(s) for s in specs) if d]
    w = widget
    while w is not None and w is not top:
        cap = _caption(w)
        if cap and norm(cap):
            for d in dlgs:
                cid = d['own'].get(norm(cap))
                if cid is not None:
                    return _entry(d, cid)
            if not isinstance(w, Gtk.Label):
                return None
        if isinstance(w, (Gtk.Entry, Gtk.ComboBox, Gtk.TreeView, Gtk.Range, Gtk.SpinButton, Gtk.TextView,
                          Gtk.IconView)):
            lab = _assoc_label(w, top)
            if lab:
                for d in dlgs:
                    cid = d['assoc'].get(norm(lab))
                    if cid is not None:
                        return _entry(d, cid)
            # the unlabeled edit at the top of a General tab (drive label, file name): Win2K's "&Label:" /
            # "File name:" statics are hidden, so the edit is the first one on its page
            if type(w) is Gtk.Entry and _is_first_entry(w, top):
                for d in dlgs:
                    if d.get('first_entry'):
                        return _spec_entry(d['first_entry'])
            return None
        if isinstance(w, Gtk.Label) and w.get_parent() is not None and not isinstance(w.get_parent(), Gtk.Button):
            return None
        w = w.get_parent()
    return None


def _is_first_entry(w, top):
    page = w
    while page.get_parent() is not None and not isinstance(page.get_parent(), Gtk.Notebook):
        page = page.get_parent()
    if page is top or page.get_parent() is None:
        page = top
    ents = []
    _walk(page, lambda x: ents.append(x) if type(x) is Gtk.Entry and x.get_visible() else None)
    return bool(ents) and ents[0] is w


# -- 0. registry-driven check-list items -------------------------------------------------------------
def _by_item(widget, pos):
    if pos is None or not isinstance(widget, Gtk.TreeView):
        return None
    top = widget.get_toplevel()
    if not isinstance(top, Gtk.Window):
        return None
    title, tab = top.get_title() or '', _tab_of(widget)
    lists = [e for e in _extra().get('items', []) if re.search(e['title'], title) and e.get('tab') in (None, tab)]
    if not lists:
        return None
    bx, by = widget.convert_widget_to_bin_window_coords(int(pos[0]), int(pos[1]))
    hit = widget.get_path_at_pos(bx, by)
    if not hit:          # Win2K (fldset/regtreeop WM_HELP): TreeView_HitTest finds no item -> no popup
        return NO_HELP
    model = widget.get_model()
    it = model.get_iter(hit[0])
    for col in range(model.get_n_columns()):
        if model.get_column_type(col).name != 'gchararray':
            continue
        key = norm(model.get_value(it, col))
        for e in lists:
            t = e['items'].get(key)
            if t is not None:
                return t if t else NO_HELP
    return None


def image(name):
    """Inline WinHelp bitmap (the "?" button etc.) as a GdkPixbuf, or None."""
    if name not in _cache:
        try:
            from gi.repository import GdkPixbuf
            _cache[name] = GdkPixbuf.Pixbuf.new_from_file(os.path.join(_DIR, 'img', os.path.basename(name)))
        except Exception:
            _cache[name] = None
    return _cache[name]


def _by_frame(widget):
    """OK / Cancel / Apply of a property sheet (the buttons below the tabs)."""
    top = widget.get_toplevel()
    w, btn = widget, None
    while w is not None and w is not top:
        if isinstance(w, Gtk.Notebook):
            return None
        if isinstance(w, Gtk.Button) and btn is None:
            btn = w
        w = w.get_parent()
    if btn is None:
        return None
    nbs = []
    _walk(top, lambda x: nbs.append(x) if isinstance(x, Gtk.Notebook) else None)
    if not nbs:
        return None
    d = _dialog('propsheet:frame')
    cid = d and d['own'].get(norm(_caption(btn)))
    return _entry(d, cid) if cid is not None else None


def topic(name):
    """Text of a common-dialog topic of windows.hlp by its name (comdlg.json, tools/comdlg.py), or None."""
    return (_load('comdlg') or {}).get(name)


def lookup(widget, pos=None):
    """pos: the click point in widget coordinates (for list/tree items), optional."""
    try:
        r = _by_item(widget, pos)
        if r is None:
            r = _by_template(widget)
        if r is None:
            r = _by_caption(widget)
        if r is None:
            r = _by_frame(widget)
        return r
    except Exception:            # never break What's This? over the data
        return None
