#!/usr/bin/python3
"""Runs in the harness: Notepad .LOG, Calculator paste/copy, Character Map copy, and what stays on the Clipboard after closing."""
import importlib.machinery, importlib.util, os, subprocess, sys, time, unicodedata
sys.path.insert(0, "/usr/lib/paneless-accessories")
from w2k import calc, charmap
from w2k.common import Gtk, Gdk
ok = bad = 0
def t(name, got, want=True):
    global ok, bad
    g = got == want; ok += g; bad += not g; print("PASS" if g else "FAIL", name, "" if g else "got %r want %r" % (got, want))
def spin(s=.1):
    e = time.time() + s
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.005)
l = importlib.machinery.SourceFileLoader("np", "/usr/local/bin/paneless-notepad"); sp = importlib.util.spec_from_loader("np", l); np = importlib.util.module_from_spec(sp); l.exec_module(np)
p = "/tmp/t/log.txt"; open(p, "w", newline="").write(".LOG\r\nfirst"); w = np.Notepad(p); spin(); x = w.text(); t("notepad: .LOG adds time and date", x.startswith(".LOG\nfirst\n") and x.endswith("%s\n" % time.strftime("%Y")) and w.buf.get_modified()); w.on_save(); t("notepad: .LOG saved with CRLF", open(p, "rb").read().count(b"\r\n"), 3); w.destroy()
cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); c = calc.Calculator(); c.set_view(False)
for s, want in (("1,234.50", "1234.50"), ("12+3*2=", "30"), ("2,5", "2.5"), ("1,234,567", "1234567"), ("4@", "2")):
    c.press("Clear"); cb.set_text(s, -1); spin(); c.paste(); t("calc: paste " + s, c.eng.display().strip().rstrip("."), want)
c.press("Clear"); [c.press(k) for k in "12345"]; c.press("/"); c.press("7"); c.press("="); c.copy(); spin(); t("calc: copy", cb.wait_for_text(), "1763.5714285714285714285714285714")
m = charmap.CharMap() if hasattr(charmap, "CharMap") else charmap.CharacterMap(); spin(.5)
m.select(m.view.index("é")); m.add_char("é"); m.add_char("€"); m.copy(); spin(); t("charmap: copy", cb.wait_for_text(), "é€"); t("charmap: Alt code", (m.keystroke("é"), m.keystroke("€")), ("Keystroke: Alt+0233", "Keystroke: Alt+0128"))
m.adv.set_active(True); m.search.set_text("omega"); m.do_search(); t("charmap: search by name", bool(m.view) and all("OMEGA" in unicodedata.name(q) for q in m.view)); m.do_search(); t("charmap: Reset", len(m.view) == len(m.chars)); m.goto.set_text("20AC"); t("charmap: go to Unicode 20AC", m.view[m.sel], "€")
m.page.w[130].set_active([n for n, _ in charmap.CHARSETS].index(next(n for n, k in charmap.CHARSETS if k == "cp1252"))); spin(); t("charmap: Windows Western set has cp1252 only", all(len(q.encode("cp1252", "replace")) == 1 and (q == "?" or q.encode("cp1252", "replace") != b"?") for q in m.view) and len(m.view) > 200)
print("    fonts", len(m.fonts), "characters in", m.font, len(m.chars)); print(ok, "passed", bad, "failed")
