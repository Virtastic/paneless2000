#!/usr/bin/env python3
"""mk-scan-ui.py: the dialogs of Document Scanner (simple-scan 48.1) as Windows 2000 property sheets, for overlays/simple-scan.
The program looks its controls up by name and type (libadwaita rows, switches, joined buttons). They all stay, in a box that is never shown;
the controls one sees are plain GTK ones tied to them in both directions, so the program's own code reads and stores every setting."""
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../rootfs/usr/share/paneless/linuxapps/overlays/simple-scan/")
def P(n, v, tr=False, **a):
    return f'<property name="{n}"{" translatable=" + chr(34) + "yes" + chr(34) if tr else ""}' + "".join(f' {k.replace("_", "-")}="{x}"' for k, x in a.items()) + (f">{v}</property>" if v is not None else "/>")
def B(n, src, prop, both=True): return P(n, None, bind_source=src, bind_property=prop, bind_flags="sync-create|bidirectional" if both else "sync-create")
def O(cls, *inner, id=None): return f'<object class="{cls}"' + (f' id="{id}"' if id else "") + ">" + "".join(inner) + "</object>"
def C(*w): return "".join(f"<child>{x}</child>" for x in w)
def BOX(*w, v=False, sp=6, extra=""): return O("GtkBox", P("orientation", "vertical" if v else "horizontal"), P("spacing", sp), extra, C(*w))
def STYLE(*c): return "<style>" + "".join(f'<class name="{x}"/>' for x in c) + "</style>"
def LABEL(t, target=None, w=0, extra=""):
    return O("GtkLabel", P("label", t, True), P("use-underline", 1), P("xalign", 0), P("mnemonic-widget", target) if target else "", P("width-request", w) if w else "", extra)
def GROUP(title, *rows):
    return O("GtkFrame", P("label", title, True), STYLE("paneless-group"), P("child", BOX(*rows, v=True, sp=7, extra="".join(P("margin-" + s, m) for s, m in (("start", 9), ("end", 9), ("top", 5), ("bottom", 9))))))
def HIDDEN(*w): return O("GtkBox", P("visible", 0), C(*w))
def BUTTONS(*w): return BOX(*w, extra=P("halign", "end"))
def BUTTON(t, *x, id=None): return O("GtkButton", P("label", t, True), P("use-underline", 1), STYLE("paneless-push"), *x, id=id)
CLOSE = P("action-name", "window.close")
def FILE(name, *body):
    open(OUT + name, "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<!-- made by linuxapps/tools/mk-scan-ui.py -->\n<interface><requires lib="gtk" version="4.0"/><requires lib="libadwaita" version="1.0"/>\n' + "\n".join(body) + "\n</interface>\n")
def T(cls, parent, *inner): return f'<template class="{cls}" parent="{parent}">' + "".join(inner) + "</template>"
def MARGIN(m): return "".join(P("margin-" + s, m) for s in ("start", "end", "top", "bottom"))

# --- Options ---
def ADJ(id, lo, hi, v=None): return O("GtkAdjustment", P("lower", lo), P("upper", hi), P("value", v) if v else "", P("step-increment", 1), P("page-increment", 10), id=id)
# tied together by libpaneless-gtk4app.so when the window opens: a binding made here runs while the program fills its lists, and GTK dies of that
def combo(t, row): return BOX(LABEL(t, "v_" + row, 122), O("GtkDropDown", P("hexpand", 1), P("name", "v_" + row), id="v_" + row))
def radios(t, ids, extra=""):
    first = "v_" + ids[0][0]
    return BOX(LABEL(t, first, 122), *[O("GtkCheckButton", P("label", l, True), P("use-underline", 1), P("group", first) if i else "", B("active", n, "active"), id="v_" + n) for i, (n, l) in enumerate(ids)], sp=8, extra=extra)
def toggles(ids): return [O("GtkToggleButton", P("group", ids[0][0]) if i else "", id=n) for i, (n, l) in enumerate(ids)]
def scale(t, id, adj): return BOX(LABEL(t, id, 122), O("GtkScale", P("hexpand", 1), P("adjustment", adj), P("draw-value", 0), id=id))
def deep(w): return BOX(BOX(BOX(BOX(w))))                    # the program hides the fourth parent of these
def entry(t, id): return BOX(LABEL(t, "v_" + id, 122), O("GtkEntry", P("hexpand", 1), B("text", id, "text"), B("sensitive", "postproc_enable_switch", "active", False), id="v_" + id))
SIDES = [("front_side_button", "F_ront"), ("back_side_button", "Bac_k"), ("both_side_button", "Bot_h")]
DELAY = [("page_delay_%ds_button" % s, str(s)) for s in (0, 3, 6, 10, 15)]
FILE("preferences-dialog.ui", ADJ("brightness_adjustment", -100, 100), ADJ("contrast_adjustment", -100, 100), ADJ("compression_adjustment", 0, 100, 75),
  T("PreferencesDialog", "AdwPreferencesWindow", P("title", "Options", True), P("search-enabled", 0), P("resizable", 0), P("default-width", 380), P("default-height", -1), P("content",
    BOX(
      HIDDEN(*[O("AdwComboRow", P("name", r), id=r) for r in ("paper_size_row", "text_dpi_row", "photo_dpi_row")], *toggles(SIDES), *toggles(DELAY),
             O("GtkSwitch", id="postproc_enable_switch"), deep(O("GtkEntry", id="postproc_script_entry")), deep(O("GtkEntry", id="postproc_args_entry")), deep(O("GtkSwitch", id="postproc_keep_original_switch"))),
      GROUP("Scanning", radios("Sides to scan:", SIDES), combo("_Page size:", "paper_size_row"), radios("Seconds between pages:", DELAY)),
      GROUP("Quality", combo("_Text resolution:", "text_dpi_row"), combo("_Image resolution:", "photo_dpi_row"), scale("_Brightness:", "brightness_scale", "brightness_adjustment"),
            scale("_Contrast:", "contrast_scale", "contrast_adjustment"), scale("C_ompression:", "compression_scale", "compression_adjustment")),
      GROUP("After scanning", O("GtkCheckButton", P("label", "_Run a program on the saved file", True), P("use-underline", 1), B("active", "postproc_enable_switch", "active")),
            entry("Pro_gram:", "postproc_script_entry"), entry("Para_meters:", "postproc_args_entry"),
            O("GtkCheckButton", P("label", "_Keep the original file", True), P("use-underline", 1), B("active", "postproc_keep_original_switch", "active"), B("sensitive", "postproc_enable_switch", "active", False))),
      BUTTONS(BUTTON("Close", CLOSE)), v=True, sp=8, extra=MARGIN(9)))),
  O("GtkSizeGroup", P("mode", "horizontal"), '<widgets><widget name="brightness_scale"/><widget name="contrast_scale"/><widget name="compression_scale"/></widgets>', id="scale_size_group"))

# --- user name and password for a scanner on the network ---
FILE("authorize-dialog.ui", T("AuthorizeDialog", "GtkWindow", P("title", "Enter Network Password", True), P("modal", 1), P("resizable", 0), P("default-widget", "authorize_button"), C(
    BOX(HIDDEN(O("AdwPreferencesGroup", id="preferences_group"), O("AdwEntryRow", id="username_entry"), O("AdwPasswordEntryRow", id="password_entry")),
      O("GtkLabel", B("label", "preferences_group", "title", False), P("xalign", 0), P("wrap", 1), P("max-width-chars", 50)),
      BOX(LABEL("_User name:", "v_user", 80), O("GtkEntry", P("hexpand", 1), P("activates-default", 1), B("text", "username_entry", "text"), id="v_user")),
      BOX(LABEL("_Password:", "v_pass", 80), O("GtkPasswordEntry", P("hexpand", 1), P("activates-default", 1), B("text", "password_entry", "text"), id="v_pass")),
      BUTTONS(BUTTON("OK", '<signal name="clicked" handler="authorize_button_cb" swapped="no"/>', id="authorize_button"), BUTTON("Cancel", '<signal name="clicked" handler="cancel_button_cb" swapped="no"/>')),
      v=True, sp=9, extra=MARGIN(11)))))

# --- a scanner that needs software of its maker ---
def TEXT(id, w=52): return O("GtkLabel", P("xalign", 0), P("wrap", 1), P("max-width-chars", w), P("use-markup", 1), id=id)
FILE("drivers-dialog.ui", T("DriversDialog", "GtkWindow", P("title", "Install Scanner Software", True), P("modal", 1), P("resizable", 0), P("default-width", 380), C(
    BOX(HIDDEN(O("GtkRevealer", id="header_revealer"), O("GtkImage", id="result_icon")),
      O("GtkStack", P("transition-type", "none"), C(
        O("GtkStackPage", P("name", "main"), P("child", BOX(TEXT("main_label"), TEXT("main_sublabel"), O("GtkRevealer", P("transition-type", "none"), P("child", O("GtkProgressBar", id="progress_bar")), id="progress_revealer"), v=True, sp=9))),
        O("GtkStackPage", P("name", "result"), P("child", BOX(TEXT("result_label"), TEXT("result_sublabel"), v=True, sp=9)))), id="stack"),
      BUTTONS(BUTTON("Close", CLOSE)), v=True, sp=12, extra=MARGIN(11)))))

# --- Reorder Pages ---
def item(id, t, a, b): return O("ReorderPagesItem", P("label", t, True), P("before", a), P("after", b), id=id)
FILE("reorder-pages-item.ui", T("ReorderPagesItem", "GtkButton", C(
    BOX(O("GtkImage", P("pixel-size", 64), id="before_image"), O("GtkImage", P("icon-name", "go-next"), P("pixel-size", 16)), O("GtkImage", P("pixel-size", 64), id="after_image"),
        O("GtkLabel", P("xalign", 0), P("hexpand", 1), id="title"), sp=8, extra=P("margin-end", 8)))))
FILE("reorder-pages-dialog.ui", T("ReorderPagesDialog", "GtkWindow", P("title", "Reorder Pages", True), P("modal", 1), P("resizable", 0), C(
    BOX(LABEL("Click the new order of the pages:"),
      item("combine_sides", "Combine front and back sides", "interleave-before", "interleave-after"), item("combine_sides_rev", "Combine sides, back sides in reverse order", "interleave-before", "interleave-reverse-after"),
      item("flip_odd", "Turn odd pages upside down", "flip-before", "flip-odd"), item("flip_even", "Turn even pages upside down", "flip-before", "flip-even"),
      item("reverse", "Reverse the order", "reverse-before", "reverse-after"),
      BUTTONS(BUTTON("Cancel", CLOSE)), v=True, sp=5, extra=MARGIN(11)))))

# --- main window: the page without a document is a plain form, not a picture in the middle ---
f = OUT + "app-window.ui"; s = open(f).read().replace('<object class="GtkStackPage"><property name="name">startup', '<object class="GtkStackPage">\n        <property name="name">startup')
a = s.index('       <object class="GtkStackPage">\n        <property name="name">startup'); b = s.index('       <object class="GtkStackPage">\n        <property name="name">document')
b = s.rindex("      </child>", a, b)
page = O("GtkStackPage", P("name", "startup"), P("child", BOX(
    O("AdwStatusPage", P("visible", 0), id="status_page"),
    O("GtkImage", P("icon-name", "org.gnome.SimpleScan"), P("pixel-size", 32), P("valign", "start")),
    BOX(O("GtkLabel", P("xalign", 0), B("label", "status_page", "title", False)),
        O("GtkLabel", P("visible", 0), P("xalign", 0), P("wrap", 1), P("max-width-chars", 60), P("use-markup", 1), '<signal name="activate-link" handler="status_label_activate_link_cb" swapped="no"/>', id="status_secondary_label"),
        BOX(LABEL("S_canner:", "device_drop_down"), O("GtkDropDown", P("width-request", 220), '<signal name="notify::selected" handler="device_drop_down_changed_cb" swapped="no"/>', id="device_drop_down"),
            BUTTON("_Refresh", P("tooltip-text", "Refresh Device List", True), '<signal name="clicked" handler="redetect_button_clicked_cb" swapped="no"/>', id="refresh_devices"), extra=P("visible", 0)).replace("<object class=\"GtkBox\">", "<object class=\"GtkBox\" id=\"device_buttons_box\">", 1),
        v=True, sp=11), sp=11, extra=MARGIN(11))))
open(f, "w").write(s[:a] + "       " + page + "\n" + s[b:])
