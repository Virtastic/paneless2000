#!/usr/bin/python3
"""fits.py [folder of nm]: which keys may go to ONE shared program: everything that the desktop of this system listens to (its shortcuts file, marco, the language
switch, the input methods) must be refused, what a program needs must pass. Needs an X library, no display."""
import importlib.util, os, re, sys, xml.etree.ElementTree as E
base = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("NM", "/usr/lib/paneless-accessories/w2k/nm")
xmls = [p for p in ("/etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml", os.environ.get("KEYSXML", "")) if os.path.isfile(p)]
sp = importlib.util.spec_from_file_location("xcap", base + "/xcap.py"); x = importlib.util.module_from_spec(sp); sp.loader.exec_module(x)
import gi; gi.require_version("Gdk", "3.0"); from gi.repository import Gdk
bad = 0
def ok(w, v, more=""):
    global bad; bad += not v; print("PASS" if v else "FAIL", w, more)
M = {"Shift": 1, "Primary": 4, "Control": 4, "Ctrl": 4, "Alt": 8, "Mod1": 8, "Super": None, "AltGr": 128}
def fits(accel):
    mods, key = re.findall(r"<(\w+)>", accel), re.sub(r"<\w+>", "", accel)
    m = [M[k] for k in mods]
    if None in m: m = [64]
    k = Gdk.keyval_from_name(key); assert k not in (0, 0xFFFFFF), key
    return x.Share.fits(k, sum(set(m)))
if not hasattr(x.Share, "fits"): print("FAIL no allow rule in this version"); sys.exit(1)
system = [p.get("name") for f in xmls for p in E.parse(f).getroot().iterfind("property[@name='commands']/property[@name='default']/property")]
marco = ["<Alt>Escape", "<Shift><Alt>Escape", "<Alt>F6", "<Shift><Alt>F6", "<Alt>Tab", "<Shift><Alt>ISO_Left_Tab", "<Shift><Alt>Tab", "<Alt>space", "<Control><Alt>Tab", "<Alt>Print", "<Alt>F1", "<Alt>F2"] + ["<Alt>F%d" % i for i in range(3, 13)] + [
    "<Control><Alt>" + k for k in ("Left", "Right", "Up", "Down", "t", "l", "Delete", "BackSpace", "Escape", "F1", "F7", "space")] + ["<Shift><Control><Alt>" + k for k in ("Left", "r")]
lang = ["<%s><Shift>%s" % (m, k) for m in ("Alt", "Control") for k in list("0123456789") + ["grave", "asciitilde"]] + ["<Control>space", "<Control>period", "<Control><Shift>space", "<Alt><Shift>a"]
other = ["Super_L", "Super_R", "Hyper_L", "Meta_L", "Print", "<Shift>Print", "Sys_Req", "Pause", "Scroll_Lock", "Num_Lock", "Caps_Lock", "Multi_key", "ISO_Next_Group", "XF86PowerOff", "XF86AudioMute", "XF86MonBrightnessUp",
         "<Shift>Escape", "<Control>Escape", "<Control><Shift>Escape", "Zenkaku_Hankaku", "Hangul"]
ok("shortcuts file read", len(system) > 25, len(system))
for name, a in (("shortcuts file", system), ("marco", marco), ("language", lang), ("others", other)): ok("refused: " + name, not [k for k in a if fits(k)], [k for k in a if fits(k)] or len(a))
need = list("azAZ09") + ["space", "exclam", "EuroSign", "Cyrillic_ya", "Greek_alpha", "udiaeresis", "dead_acute", "Return", "Tab", "<Shift>ISO_Left_Tab", "BackSpace", "Delete", "Insert", "<Shift>Insert", "<Shift>Delete", "Escape", "Menu", "<Shift>F10",
    "F1", "F5", "F12", "<Control>F4", "<Control>c", "<Control>v", "<Control><Shift>z", "<Control>Home", "<Control><Shift>End", "<Shift>Left", "<Control>Tab", "<Control><Shift>ISO_Left_Tab", "<Alt>f", "<Alt>Down", "KP_5", "KP_Enter",
    "<Control>KP_Add", "<AltGr>at", "<AltGr>EuroSign", "<Control>equal"]
ok("allowed: what a program needs", not [k for k in need if not fits(k)], [k for k in need if not fits(k)] or len(need))
allm = [m for m in range(16)] + [64, 65, 68, 72, 192, 128, 132, 140]
n = {m: sum(x.Share.fits(k, m) for k in list(range(0x20, 0x10000)) + list(range(0x1008FF00, 0x10090000))) for m in allm}
ok("nothing at all with Ctrl+Alt, Alt+Shift", not any(n[m] for m in allm if m & 64 or not m & 128 and m & 12 == 12 or not m & 128 and (m & 9 == 9 or m & 2)), n)
ok("no key with a picture on it", not any(x.Share.fits(k, m) for k in range(0x10000000, 0x10100000, 1) for m in (0, 4)))
print("failed:", bad); sys.exit(bool(bad))
