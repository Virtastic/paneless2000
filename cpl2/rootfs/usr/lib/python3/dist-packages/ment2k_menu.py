"""Menus that open at a control. GTK 3.24's popup_at_widget() adds the control's place in its window even when the control has a window of its own
(DrawingArea, EventBox, lists, text): the menu then opened far away (Views in Explorer, found 2026-12-25). Use this instead."""
from gi.repository import Gdk


def popup_at(menu, widget, widget_anchor, menu_anchor, event=None):
    if not widget.get_has_window():
        return menu.popup_at_widget(widget, widget_anchor, menu_anchor, event)
    r = Gdk.Rectangle()
    r.x = r.y = 0
    r.width, r.height = widget.get_allocated_width(), widget.get_allocated_height()
    menu.popup_at_rect(widget.get_window(), r, widget_anchor, menu_anchor, event)
