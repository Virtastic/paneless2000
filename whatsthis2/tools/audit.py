"""audit.py OUT.json SCRIPT [ARGS...] -- run a PANELESS GTK app in-process (inside the test harness), and after
it has opened its window, list every control of every "?" window and what What's This? shows for it:
src = whatsthis (original Win2K text) | nohelp (Win2K NO_HELP: no popup) | sethelp/tooltip | none ("No Help topic")."""
import json
import os
import runpy
import sys

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk  # noqa: E402

OUT = sys.argv[1]
sys.argv = sys.argv[2:]


def controls(top):
    import paneless_whatsthis as wt
    res = []

    def visible(w):
        x = w
        while x is not None:
            if not x.get_visible():
                return False
            x = x.get_parent()
        return True

    def walk(w, inpage):
        if getattr(w, 'dlg_id', None) is not None and hasattr(w, 'ctrl'):
            for cid, c in w.ctrl.items():
                if c.cls.upper() == 'STATIC' or (c.cls.upper() == 'BUTTON' and c.style & 0xf == 7):
                    continue
                x = w.w[cid]
                if visible(w.outer[cid]):
                    res.append((x, '%s:%s:%s' % (w.module, w.dlg_id, cid)))
            inpage = True
        elif not inpage and isinstance(w, (Gtk.Button, Gtk.Entry, Gtk.ComboBox, Gtk.TreeView, Gtk.Range,
                                           Gtk.TextView, Gtk.IconView)):
            p = w.get_parent()
            if not isinstance(p, (Gtk.ComboBox, Gtk.SpinButton, Gtk.Notebook, Gtk.TreeView)) \
                    and not isinstance(w, (Gtk.ModelButton, Gtk.Scrollbar)) \
                    and visible(w):
                res.append((w, ''))
            if isinstance(w, (Gtk.Button, Gtk.ComboBox, Gtk.SpinButton)):
                return
        if isinstance(w, Gtk.Container):
            kids = []
            w.forall(kids.append) if not isinstance(w, Gtk.Notebook) else w.foreach(kids.append)
            for k in kids:
                walk(k, inpage)
    walk(top, False)
    return res


def items(tv, rec):
    """whatsthis2: every row of a tree/list, looked up at its own click point (regtreeop items)."""
    import paneless_whatsthis as wt
    res = []
    m = tv.get_model()
    col = tv.get_column(0)

    def walk(it):
        while it is not None:
            path = m.get_path(it)
            r = tv.get_cell_area(path, col)
            wx, wy = tv.convert_bin_window_to_widget_coords(r.x + r.width // 2, r.y + r.height // 2)
            try:
                t = wt.lookup(tv, (wx, wy))
            except TypeError:            # BASE tree: lookup(widget) only
                t = wt.lookup(tv)
            text = [m.get_value(it, c) for c in range(m.get_n_columns()) if m.get_column_type(c).name == 'gchararray']
            text = max(text, key=lambda x: len(x or '')) if text else ''
            src = 'nohelp' if t is wt.NO_HELP else ('whatsthis' if t else 'none')
            d = dict(rec, control='[item] ' + text, src=src,
                     text='' if t in (None, wt.NO_HELP) else (t if isinstance(t, str) else t[0]))
            if tv.get_window():
                tx, ty = tv.translate_coordinates(tv.get_toplevel(), wx, wy)
                rx, ry = tv.get_toplevel().get_window().get_root_coords(tx, ty)
                d['xy'] = [rx, ry]
            res.append(d)
            walk(m.iter_children(it))
            it = m.iter_next(it)
    walk(m.get_iter_first())
    return res


def dump():
    import paneless_helpbtn as hb
    import paneless_whatsthis as wt
    out = []
    for top in Gtk.Window.list_toplevels():
        if not getattr(top, '_paneless_helpbtn', None) or not top.get_visible():
            continue
        for w, tid in controls(top):
            r = wt.lookup(w)
            if r is wt.NO_HELP:
                src, text = 'nohelp', ''
            elif r:
                src, text = 'whatsthis', r if isinstance(r, str) else r[0]
            else:
                t = hb._help_for(w)
                src, text = ('sethelp/tooltip', t) if t else ('none', '')
            cap = wt._caption(w) or ''
            if not cap and isinstance(w, (Gtk.Entry, Gtk.ComboBox, Gtk.TreeView, Gtk.Range, Gtk.TextView)):
                cap = '[%s] %s' % (type(w).__name__, wt._assoc_label(w, top) or '')
            rec = {'window': top.get_title(), 'tab': wt._tab_of(w), 'control': cap or type(w).__name__,
                   'template': tid, 'src': src, 'text': text}
            if w.get_mapped():                 # root coords of the centre (for the screenshot driver)
                a = w.get_allocation()
                ox, oy = w.get_window().get_root_coords(a.x + a.width // 2, a.y + a.height // 2) \
                    if w.get_has_window() is False else w.get_window().get_root_coords(a.width // 2, a.height // 2)
                rec['xy'] = [ox, oy]
            out.append(rec)
            if isinstance(w, Gtk.TreeView) and w.get_mapped():
                out.extend(items(w, rec))
    with open(OUT + '.tmp', 'w') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    os.replace(OUT + '.tmp', OUT)
    if not os.environ.get('AUDIT_KEEP'):
        os._exit(0)
    return True                                # AUDIT_KEEP: re-dump every second, app stays up


GLib.timeout_add(float(os.environ.get('AUDIT_DELAY', '4')) * 1000,
                 lambda: (dump(), GLib.timeout_add(1000, dump), False)[2] if os.environ.get('AUDIT_KEEP') else dump())
runpy.run_path(sys.argv[0], run_name='__main__')
