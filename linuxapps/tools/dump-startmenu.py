#!/usr/bin/python3
"""Print what Start > Programs really lists (runs the Start menu's own build_programs())."""
import importlib.machinery, importlib.util, sys
import gi
gi.require_version("Gtk", "3.0")
l = importlib.machinery.SourceFileLoader("sm", "/usr/local/bin/paneless-startmenu")
s = importlib.util.spec_from_loader("sm", l); m = importlib.util.module_from_spec(s); sys.modules["sm"] = m; l.exec_module(m)
def show(n, d=0):
    kids = getattr(n, "children", None)
    lab = getattr(n, "label", None) or getattr(n, "name", None) or "?"
    t = getattr(n, "target", None); a = getattr(t, "app", None) if t else None
    print("  " * d + str(lab) + (" [folder]" if kids is not None else "") + (("  <" + a.get_id() + ">") if a is not None and a.get_id() else ""))
    for k in kids or []: show(k, d + 1)
r = m.build_programs(); show(r[0] if isinstance(r, tuple) else r)
