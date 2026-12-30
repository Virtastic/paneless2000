"""Names, roles, states and values for controls that a program draws itself (what Windows 2000 calls Active Accessibility).

    import paneless_a11y as a11y                                   after Gtk
    a11y.control(widget, "push button", "Play", press=fn)        the whole widget is one control
    a11y.items(widget, fn, press=None)                           fn() gives a list of item(...) for what is painted on it; press(key)
    a11y.live(widget, fn)                                        the same as control(), but fn() -> (role, name, states[, description]) tells it anew
                                                                 after every drawing
    a11y.label(widget, text or widget)                           the text beside a field, list or slider is its name, as in Windows
    a11y.changed(widget)                                         only for a change that draws nothing: a drawing is noticed by the module
    a11y.say(widget, "text")                                     a result that is no control

Roles are ATK's names; states are letters, see keys/ paneless-a11y-module.c (f focusable F focus c checkable C checked P pressed s selectable S selected
e expandable E open d greyed p pressable r read only). Without the module every call does nothing."""
import ctypes

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Atk", "1.0")
from gi.repository import Atk, GLib, GObject, Gtk  # noqa: E402

try:
    _lib = ctypes.CDLL("/usr/local/lib/paneless/a11y/libpaneless-a11y.so")
    _p, _s = ctypes.c_void_p, ctypes.c_char_p
    _lib.paneless_a11y_init.argtypes = []
    _lib.paneless_a11y_self.argtypes = [_p, _s, _s, _s, _s]
    _lib.paneless_a11y_items.argtypes = [_p, _s]
    _lib.paneless_a11y_say.argtypes = [_p, _s]
    _lib.paneless_a11y_asked.argtypes = [_p]
    _lib.paneless_a11y_init()                                      # a program started without our modules (as root, for example)
    if not GObject.signal_lookup("paneless-a11y-ask", Gtk.Widget):
        _lib = None
except (OSError, AttributeError):
    _lib = None


def _b(t):
    return None if t is None else str(t).replace("\t", " ").replace("\n", " ").replace("\r", "").replace("\0", "").encode("utf-8", "replace")


def item(key, role, name, x, y, w, h, states="", value=None, low=0, high=0, description=""):
    v = ("", "", "") if value is None else (repr(float(value)), repr(float(low)), repr(float(high)))
    f = (key, role, int(x), int(y), int(w), int(h), states) + v + (name, description or "")
    return "\t".join(_b(x).decode() for x in f)


def control(widget, role=None, name=None, states=None, description=None, press=None):
    """What the whole widget is. Call it again when something changes; None leaves a part as it is."""
    if _lib is None:
        return
    _lib.paneless_a11y_self(hash(widget), _b(role), _b(states), _b(name), _b(description))
    if press is not None and not getattr(widget, "_a11y_press", None):
        widget._a11y_press = widget.connect("paneless-a11y-press", lambda _w, key: press() if not key else None)


def _fill(widget):
    fn = getattr(widget, "_a11y_items", None)
    if fn is not None:
        _lib.paneless_a11y_items(hash(widget), "\n".join(i for i in fn() if i).encode("utf-8", "replace"))


def live(widget, fn, press=None):
    if _lib is None:
        return

    ready = []

    def tell(w):
        try:
            r = fn()
        except (AttributeError, KeyError):              # the program is not that far yet: the next question gets it
            if ready:
                raise
            return
        if r:
            ready[:] = [True]
            control(w, *r[:4])
    widget.connect("paneless-a11y-ask", tell)
    tell(widget)                                        # what it is from the first moment on: a reader keeps the first answer
    if press is not None and not getattr(widget, "_a11y_press", None):
        widget._a11y_press = widget.connect("paneless-a11y-press", lambda _w, key: press() if not key else None)


def label(widget, by):
    """`by` = the text (a Gtk.Label keeps its changes), or a string"""
    a = widget.get_accessible()
    if a is None or not by:
        return
    if isinstance(by, Gtk.Widget):
        a.add_relationship(Atk.RelationType.LABELLED_BY, by.get_accessible())
        by = by.get_text() if isinstance(by, Gtk.Label) else ""
    if by and not a.get_name():
        a.set_name(" ".join(str(by).replace("_", "").split()))


def text(widget, fn, role="status bar"):
    """Painted text: fn() gives it"""
    control(widget, role)                               # at once, also when the text cannot be told yet
    live(widget, lambda: (role, fn() or "", ""))


def decor(widget):
    """A line or a frame: nothing to read"""
    control(widget, "separator")


def slider(widget, name, get, states="f"):
    """A trackbar that is painted: get() -> (value, lowest, highest)"""
    def fn():
        v, low, high = get()
        s = states + ("F" if widget.has_focus() else "") + ("" if widget.is_sensitive() else "d")
        n = name() if callable(name) else name
        return [item("v", "slider", n or accessible_name(widget), 0, 0, widget.get_allocated_width(), widget.get_allocated_height(), s, v, low, high)]
    items(widget, fn, None, "panel")
    for sig in ("focus-in-event", "focus-out-event"):
        widget.connect(sig, lambda *_: changed(widget) and False)


def accessible_name(widget):
    a = widget.get_accessible()
    return (a.get_name() or "") if a is not None else ""


def accessible_label(widget):
    """The text of the label in front of the widget"""
    a = widget.get_accessible()
    for r in ([a.ref_relation_set().get_relation(i) for i in range(a.ref_relation_set().get_n_relations())] if a is not None else ()):
        if r.get_relation_type() == Atk.RelationType.LABELLED_BY:
            return ", ".join(t.get_name() or "" for t in r.get_target()).rstrip(":")
    return ""


def items(widget, fn, press=None, role=None, name=None):
    if _lib is None:
        return
    if role or name:
        control(widget, role, name)
    new = not hasattr(widget, "_a11y_items")
    widget._a11y_items = fn
    if new:
        widget.connect("paneless-a11y-ask", _fill)
        widget.connect("destroy", lambda w: setattr(w, "_a11y_items", None))
        if press is not None:
            widget.connect("paneless-a11y-press", lambda _w, key: press(key) if key else None)
        changed(widget)                                 # asked before the list was there


def asked(widget):
    return _lib is not None and bool(_lib.paneless_a11y_asked(hash(widget)))


def changed(widget):
    if not asked(widget) or getattr(widget, "_a11y_due", False):
        return
    widget._a11y_due = True

    def now():
        widget._a11y_due = False
        _fill(widget)
        return False
    GLib.idle_add(now)


def say(widget, text):
    if _lib is not None and text:
        _lib.paneless_a11y_say(hash(widget), _b(text))


def name(widget, text, description=None):
    """A name for an ordinary GTK control that has no text (a picture button, a list, a field without a label)."""
    a = widget.get_accessible()
    if a is not None:
        if text and a.get_name() != text:
            a.set_name(text)
        if description and a.get_description() != description:
            a.set_description(description)
