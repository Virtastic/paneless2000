"""PANELESS: the input methods (IMEs). Fcitx 5 does the work out of sight: this starts it with only the engines the list of input locales needs,
is its panel (the kimpanel D-Bus interface) and draws what Windows 2000's IMEs showed. langicon.py loads this only while there is an IME in
the list and says which input locale is in use; a user without one never starts any of it."""
import os
import re
import signal
import subprocess
import sys
import time

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk

import imewin
import inputs
import trayconf

HOME = os.path.join(GLib.get_user_config_dir(), "paneless", "ime")       # its settings; an own Fcitx of the owner's keeps ~/.config/fcitx5
ADDONS = {"mozc": "mozc", "hangul": "hangul", "mspy": "pinyin", "quanpin": "pinyin", "shuangpin": "pinyin", "zhengma": "table",
          "newphonetic": "chewing", "phonetic": "chewing"}               # the others: table
METHOD = {"mozc": "mozc", "hangul": "hangul", "mspy": "pinyin", "quanpin": "pinyin", "shuangpin": "shuangpin", "zhengma": "zhengma",
          "newphonetic": "chewing", "phonetic": "chewing", "newchangjie": "cangjie3", "changjie": "cangjie3", "quick": "quick3", "array": "array30-large"}
LOOK = {"mozc": "jp", "hangul": "ko", "mspy": "py", "newphonetic": "tw", "newchangjie": "tw"}       # the others: wpy
NAMES = {"quanpin": "全拼", "shuangpin": "双拼", "zhengma": "郑码"}
MODES = (("hiragana", "_Hiragana", "Hiragana", "jp-14", "jp-icon8"), ("katakana_full", "Full-width _Katakana", "Full-width Katakana", "jp-15", "jp-icon9"),
         ("alpha_full", "Full-width _Ascii", "Full-width Ascii", "jp-13", "jp-icon7"),
         ("katakana_half", "Half-width Ka_takana", "Half-width Katakana", "jp-17", "jp-icon11"),
         ("alpha_half", "Half-width Asc_ii", "Half-width Ascii", "jp-16", "jp-icon10"), ("direct", "_Direct Input", "Direct Input", "jp-16", "jp-icon5"))

GLOBAL = """[Hotkey]
EnumerateWithTriggerKeys=False
[Hotkey/TriggerKeys]
0=%s
1=Hangul
[Hotkey/AltTriggerKeys]
[Hotkey/EnumerateForwardKeys]
[Hotkey/EnumerateBackwardKeys]
[Hotkey/EnumerateGroupForwardKeys]
[Hotkey/EnumerateGroupBackwardKeys]
[Hotkey/ActivateKeys]
[Hotkey/DeactivateKeys]
[Hotkey/TogglePreedit]
[Behavior]
ActiveByDefault=False
ShareInputState=All
PreeditEnabledByDefault=%s
ShowInputMethodInformation=False
showInputMethodInformationWhenFocusIn=False
CompactInputMethodInformation=False
AllowInputMethodForPassword=False
"""
CONF = {"xcb": "Allow Overriding System XKB Settings=False\n",
        "mozc": "InitialMode=Direct\nVertical=True\nExpandMode=Hotkey\n",
        "pinyin": "ShuangpinProfile=MS\nShowShuangpinMode=False\nPageSize=9\nSpellEnabled=False\nSymbolsEnabled=False\nChaiziEnabled=False\nCloudPinyinEnabled=False\n"
                  "PreeditMode=%s\nPrediction=False\nFirstRun=False\n",
        "chewing": "SelectionKey=1234567890\nPageSize=9\nCandidateLayout=Vertical\nSpaceAsSelection=False\n",
        "hangul": "Keyboard=%s\n",
        "punctuation": "Enabled=True\n[Hotkey]\n0=%s\n", "fullwidth": "[Hotkey]\n0=%s\n", "chttrans": "Engine=OpenCC\n[Hotkey]\n"}
PANEL = """<node><interface name="org.kde.impanel"><signal name="PanelCreated"/><signal name="TriggerProperty"><arg type="s"/></signal>
<signal name="SelectCandidate"><arg type="i"/></signal><signal name="LookupTablePageUp"/><signal name="LookupTablePageDown"/></interface>
<interface name="org.kde.impanel2"><signal name="PanelCreated2"/>
<method name="SetSpotRect"><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="SetRelativeSpotRect"><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="SetLookupTable"><arg type="as" direction="in"/><arg type="as" direction="in"/><arg type="as" direction="in"/><arg type="b" direction="in"/>
<arg type="b" direction="in"/><arg type="i" direction="in"/><arg type="i" direction="in"/></method></interface></node>"""


def fcitx_key(s):
    """ctrl+space -> Control+space"""
    *mods, key = s.split("+")
    return "+".join([{"ctrl": "Control", "alt": "Alt", "shift": "Shift"}[m] for m in mods] + [key]) if mods else ""


def put_file(path, text):
    """Only when it says something else: the disk is left alone otherwise"""
    data = text if isinstance(text, bytes) else text.encode()
    try:
        with open(path, "rb") as f:
            if f.read() == data:
                return
    except OSError:
        pass
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


def mozc_settings():
    """config1.db of the Japanese engine, once: the keys of MS-IME, Alt+` for on and off, and no suggestions while typing (Windows 2000 had none)."""
    path = os.path.join(GLib.get_user_config_dir(), "mozc", "config1.db")
    if os.path.exists(path):
        return
    try:
        with open(os.path.join(inputs.DIR, "jpkeys.tsv"), "rb") as f:
            keys = f.read()
    except OSError:
        return

    def num(n):
        out = b""
        while n > 127:
            out, n = out + bytes([n & 127 | 128]), n >> 7
        return out + bytes([n])

    def field(no, v):
        return num(no << 3) + num(v) if isinstance(v, int) else num(no << 3 | 2) + num(len(v)) + v
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    put_file(path, field(1, field(1, 1)) + field(40, 0) + field(41, 0) + field(42, keys) + field(100, 0) + field(101, 0) + field(102, 0))
    os.chmod(path, 0o600)


class Ime:
    def __init__(self, lang):
        self.lang, self.pid, self.engines, self.entry, self.st, self.props = lang, 0, (), None, {}, {}
        self.deaf, self.spot, self.table, self.pre, self.aux = 0, (0, 0, 0, 0), None, ("", 0), ""
        self.status = self.comp = self.cand = None
        self.run_to, self.group, self.preedit_mode, self.falls = 0, None, None, []
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        for i in Gio.DBusNodeInfo.new_for_xml(PANEL).interfaces:
            self.bus.register_object("/org/kde/impanel", i, self.on_call, None, None)
        self.bus.signal_subscribe(None, "org.kde.kimpanel.inputmethod", None, None, None, Gio.DBusSignalFlags.NONE, self.on_signal)
        Gio.bus_own_name_on_connection(self.bus, "org.kde.impanel", Gio.BusNameOwnerFlags.NONE, lambda *_: self.say_hello(), None)
        Gio.bus_watch_name_on_connection(self.bus, "org.fcitx.Fcitx5", Gio.BusNameWatcherFlags.NONE, self.came, self.went)
        Gdk.Keymap.get_default().connect("state-changed", lambda *_: self.status and self.look() == "jp" and self.status.queue_draw())

    # ---------------------------------------------------------------- the engine process
    def settings(self, engines):
        keys = inputs.load_keys()
        fam = "chs" if any(e in ("mspy", "quanpin", "shuangpin", "zhengma") for e in engines) else "cht"
        self.preedit_mode = "Commit preview" if "mspy" in engines else "Do not show"
        inline = any(LOOK.get(e) for e in engines)             # the older Chinese IMEs show what is typed only in their own box
        put_file(HOME + "/config", GLOBAL % (fcitx_key(keys[fam + ".onoff"]), inline))
        groups = ["[Groups/0]\nName=plain\nDefault Layout=us\nDefaultIM=keyboard-us\n[Groups/0/Items/0]\nName=keyboard-us\nLayout=\n"]
        order = ["0=plain\n"]
        for n, m in enumerate(sorted(set(METHOD[e] for e in engines)), 1):
            groups.append("[Groups/%d]\nName=%s\nDefault Layout=us\nDefaultIM=%s\n" % (n, m, m))
            for i, item in enumerate([m] if m == "mozc" else ["keyboard-us", m]):       # Japanese is switched on and off by its own engine
                groups.append("[Groups/%d/Items/%d]\nName=%s\nLayout=\n" % (n, i, item))
            order.append("%d=%s\n" % (n, m))
        put_file(HOME + "/profile", "".join(groups) + "[GroupOrder]\n" + "".join(order))
        for name, body in CONF.items():
            if "%s" in body:
                body %= {"pinyin": self.preedit_mode, "punctuation": fcitx_key(keys[fam + ".symbol"]), "fullwidth": fcitx_key(keys[fam + ".shape"]),
                         "hangul": self.hangul_keyboard()}[name]
            put_file("%s/conf/%s.conf" % (HOME, name), body)
        if "mozc" in engines:
            mozc_settings()

    # One after the other: a Fcitx that ends writes its own idea of the settings, so the next one's are written only when it has gone.
    # owner: somebody has Fcitx's name on the bus (None: not known yet); up: it is ours, with the engines the list needs
    up, owner, started, asked = False, None, (), 0

    def run(self, engines):
        """The engines the list needs, or none at all"""
        engines = tuple(sorted(set(engines)))
        if engines != self.engines or not self.pid:
            self.engines = engines
            self.turn()

    def turn(self):
        if self.owner is None or self.up and self.started == self.engines:
            return False
        if self.owner:
            self.up = False
            self.hide()
            self.ask("Exit")
            if self.pid and not self.asked:                     # should it not listen
                self.asked = GLib.timeout_add(4000, lambda pid=self.pid: self.pid == pid and os.kill(pid, 9))
        elif not self.pid and self.engines:
            self.start()
        return False

    def came(self, *_):
        self.owner, self.group = True, None
        if self.pid and self.started == self.engines:
            self.up = True
            self.say_hello()
            if self.entry:
                self.use(self.entry, self.st)
        else:
            self.turn()

    def went(self, *_):
        self.owner, self.up, self.props = False, False, {}
        self.hide()
        self.turn()

    def ended(self, pid, _status):
        self.pid, self.up = 0, False
        self.hide()
        if self.asked:
            GLib.source_remove(self.asked)
        elif self.owner is not True:                            # by itself: again, but not for ever
            self.falls = [t for t in self.falls if t > time.monotonic() - 60] + [time.monotonic()]
            if len(self.falls) > 3:
                return
        self.asked = 0
        if "mozc" in self.started and "mozc" not in self.engines:            # its server would stay
            subprocess.Popen(["pkill", "-u", str(os.getuid()), "-x", "mozc_server"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        GLib.timeout_add(100, self.turn)

    def start(self):
        engines = self.started = self.engines
        self.settings(engines)
        on = ["dbus", "dbusfrontend", "xcb", "xim", "kimpanel", "keyboard", "fullwidth"] + sorted({ADDONS.get(e, "table") for e in engines})
        if any(inputs.family(e) in ("chs", "cht") for e in self.lang.entries):
            on += ["punctuation", "chttrans", "pinyinhelper"]
        env = dict(os.environ, FCITX_CONFIG_HOME=HOME)
        for k in ("GTK_IM_MODULE", "QT_IM_MODULE", "XMODIFIERS"):
            env.pop(k, None)
        try:
            self.pid = subprocess.Popen(["fcitx5", "--disable=all", "--enable=" + ",".join(on), "-u", "kimpanel"], env=env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True).pid
        except OSError as e:
            print("paneless-tray: ime:", e, file=sys.stderr)
            return
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, self.pid, self.ended)

    def ask(self, method, args=None, done=None):
        def answer(bus, res):
            try:
                bus.call_finish(res)
            except GLib.Error as e:
                print("paneless-tray: ime: %s: %s" % (method, e.message), file=sys.stderr)
            if done:
                done()
        self.bus.call("org.fcitx.Fcitx5", "/controller", "org.fcitx.Fcitx.Controller1", method, args, None, Gio.DBusCallFlags.NO_AUTO_START, 5000,
                      None, answer)

    def config(self, what, values):
        self.ask("SetConfig", GLib.Variant("(sv)", ("fcitx://config/" + what, GLib.Variant("a{sv}", values))))

    def emit(self, name, args=None):
        iface = "org.kde.impanel2" if name.endswith("2") else "org.kde.impanel"
        self.bus.emit_signal(None, "/org/kde/impanel", iface, name, args)

    def trigger_prop(self, name):
        self.emit("TriggerProperty", GLib.Variant("(s)", ("/Fcitx/" + name,)))

    def say_hello(self):
        self.emit("PanelCreated")
        self.emit("PanelCreated2")

    # ---------------------------------------------------------------- which input locale, and its state in this window
    # st: on = the IME is open; eng = MS-PinYin's own 中/英 button; mode = the Japanese input mode
    def fresh(self, entry):
        """The state a program begins with: Japanese and Korean type Latin letters until they are switched on, Chinese is ready"""
        fam = inputs.family(entry)
        return {"on": fam in ("chs", "cht"), "eng": False, "mode": "direct"}

    def look(self):
        return LOOK.get(inputs.engine(self.entry), "wpy") if self.entry else ""

    def use(self, entry, st):
        """ENTRY is in use now, in the state ST (a dict of the window's own, changed here as the user changes it)"""
        if entry != self.entry:
            self.hide()
            self.status and self.status.destroy()
            self.cand and self.cand.destroy()
            self.comp and self.comp.destroy()
            self.status = self.cand = self.comp = None
        self.entry, self.st = entry, st
        if not self.up:
            return
        eng = inputs.engine(entry)
        method = METHOD.get(eng)
        self.deaf = float("inf")
        if self.group != (method or "plain"):
            self.group = method or "plain"
            self.ask("SwitchInputMethodGroup", GLib.Variant("(s)", (self.group,)))
        if eng in ("mspy", "quanpin", "shuangpin"):
            want = "Commit preview" if eng == "mspy" else "Do not show"
            if want != self.preedit_mode:
                self.preedit_mode = want
                self.config("addon/pinyin", {"PreeditMode": GLib.Variant("s", want)})
        want = method if method and (st["on"] or method == "mozc") else "keyboard-us"

        def done():
            self.deaf = time.monotonic() + .35
            if method == "mozc":
                self.trigger_prop("mozc-mode-" + st["mode"])
        self.ask("SetCurrentIM", GLib.Variant("(s)", (want,)), done)
        self.show_status()

    def toggle(self):
        """Open or close the IME: what its key does"""
        fam = inputs.family(self.entry)
        if fam == "jp":
            self.set_mode("hiragana" if self.st["mode"] == "direct" else "direct")
        else:
            self.st["on"], self.st["eng"] = not self.st["on"], False
            self.use(self.entry, self.st)

    def set_mode(self, mode):
        self.st["mode"] = mode
        self.trigger_prop("mozc-mode-" + mode)
        self.show_status()

    def note_state(self):
        """What the engine says about itself after a key of the user's"""
        im = self.props.get("im")
        if not im or time.monotonic() < self.deaf or not self.entry or not inputs.engine(self.entry):
            return
        fam = inputs.family(self.entry)
        if fam == "jp":
            m = re.match(r"fcitx_mozc_(\w+)", im[1])
            if m and m[1] in [x[0] for x in MODES]:
                self.st["mode"] = m[1]
        elif im[0] != "Not available":
            on = not im[0].startswith("Keyboard")
            if on != self.st["on"]:
                self.st["on"], self.st["eng"] = on, False

    # ---------------------------------------------------------------- what the engine says
    def on_call(self, _c, _s, _p, _i, method, args, inv):
        inv.return_value(None)
        if method in ("SetSpotRect", "SetRelativeSpotRect"):
            x, y, w, h = args.unpack()
            if (x, y, w, h) != (0, 0, 0, 0):
                self.spot = (x, y, w, h)
                self.arrange()
        elif method == "SetLookupTable":
            labels, rows, notes, prev, nxt, cur, _layout = args.unpack()
            if inputs.engine(self.entry) == "mozc" if self.entry else False:
                rows = [re.sub(r" \[.*\]\Z", "", r) for r in rows]          # "[Hiragana]" behind the word: MS-IME had no such notes
            self.table = (rows, cur, prev, nxt)

    def on_signal(self, _c, _s, _p, _i, sig, args):
        a = args.unpack() if args else ()
        if sig in ("RegisterProperties", "UpdateProperty"):
            rows = a[0] if sig == "RegisterProperties" else [a[0]]
            if sig == "RegisterProperties":
                self.props = {}
            for r in rows:
                p = r.split(":")
                if len(p) > 2 and p[0].startswith("/Fcitx/"):
                    self.props[p[0][7:]] = (p[1], p[2])
            self.note_state()
            self.show_status()
        elif sig == "UpdatePreeditText":
            self.pre = (a[0], self.pre[1])
        elif sig == "UpdatePreeditCaret":
            self.pre = (self.pre[0], a[0])
        elif sig == "UpdateAux":
            self.aux = a[0]
        elif sig == "ShowPreedit":
            self.pre = self.pre if a[0] else ("", 0)
            self.later()
        elif sig == "ShowAux":
            self.aux = self.aux if a[0] else ""
        elif sig == "ShowLookupTable":
            if not a[0]:
                self.table = None
                self.run_to = 0
            self.later()
            if self.run_to and self.table:                      # to the first or last page
                more = self.table[2 if self.run_to < 0 else 3]
                self.run_to += -1 if self.run_to < 0 else 1
                if more and abs(self.run_to) < 80:
                    self.page(self.run_to, True)
                else:
                    self.run_to = 0

    _due = 0

    def later(self):
        """Once for the several signals of one key"""
        if not self._due:
            self._due = GLib.idle_add(self.arrange, priority=GLib.PRIORITY_HIGH_IDLE + 10)

    # ---------------------------------------------------------------- the windows
    def arrange(self):
        self._due = 0
        eng = inputs.engine(self.entry) if self.entry else None
        if not eng:
            return False
        s = max(1, Gdk.Screen.get_default().get_monitor_scale_factor(0))
        x, top, h = self.spot[0] // s, self.spot[1] // s, self.spot[3] // s
        y, look, fam = top + h + 1, self.look(), inputs.family(self.entry)
        beside = 0
        if self.pre[0]:
            if self.comp is None:
                self.comp = imewin.Comp(fam, look)
            self.comp.show_at(self.pre[0], self.pre[1], x, y + (6 if look == "wpy" else 0), top - 4)
            beside = self.comp.get_size_request()
        elif self.comp:
            self.comp.hide()
        if self.table and self.table[0]:
            if self.cand is None:
                self.cand = imewin.Cand(fam, look, eng, lambda n: self.emit("SelectCandidate", GLib.Variant("(i)", (n,))), self.page, self.ends, self.close)
            if beside:                                          # beside the older IMEs' composition window, under the others'
                x, y = (x + beside[0] + 2, y + 4) if look == "wpy" else (x, y + beside[1] + 1)
            count = re.match(r"\[?(\d+/\d+)\]?", self.aux)
            self.cand.show_at(*self.table, count[1] if count else "", x, y, top - 2 - (beside[1] + 2 if beside and look != "wpy" else 0))
        elif self.cand:
            self.cand.hide()
        self.mark()
        return False

    _mark = False

    def mark(self):
        """For the keys module of every program: Enter and Esc belong to the IME now"""
        on = bool(self.pre[0] or self.table)
        if on != self._mark:
            self._mark = on
            self.lang.mark(on)

    def page(self, d, more=False):
        if not more:
            self.run_to = 0
        self.emit("LookupTablePageUp" if d < 0 else "LookupTablePageDown")

    def ends(self, d):
        self.run_to = d
        self.page(d, True)

    def close(self):
        self.table = None
        self.cand.hide()

    def hide(self):
        self.table, self.pre, self.aux = None, ("", 0), ""
        for w in (self.cand, self.comp, self.status):
            if w:
                w.hide()
        self.mark()

    def active(self, prop):
        return self.props.get(prop, ("", ""))[1].endswith("-active")

    def flip(self, prop):
        return (lambda _ev: self.trigger_prop(prop)) if prop in self.props else None

    def keyboard(self, _ev=None):
        """The soft keyboard: Windows' On-Screen Keyboard, which types through the IME"""
        try:                                        # open: its own name on the bus says which process to close
            pid = Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
                "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "GetConnectionUnixProcessID",
                GLib.Variant("(s)", ("org.paneless.OnScreenKeyboard",)), None, 0, 2000, None).unpack()[0]
            os.kill(pid, signal.SIGTERM)
        except (GLib.Error, OSError):
            GLib.spawn_async(["osk"], flags=GLib.SpawnFlags.SEARCH_PATH)

    def items(self):
        eng, st = inputs.engine(self.entry), self.st
        look, on = self.look(), self.st["on"]
        shape = "Fullwidth/Halfwidth Toggle"
        if look == "jp":
            mode = next(m for m in MODES if m[0] == st["mode"])
            return [(mode[3], 21, "Input Mode : " + mode[2], self.mode_menu), ("jp-123", 22, "Conversion Mode : General", None),
                    ("jp-121", 22, "IME Pad : Provides powerful methods to find and type a Kanji character", self.pad_menu),
                    ("jp-122", 22, "Register Words/Examples : Adds frequently used words/examples to custom dictionary", None),
                    ("jp-119", 22, "Properties : Customizes Input settings, Toolbar buttons, and key assignments", None),
                    ("jp-120", 22, "Help : Opens the Online Help index and table of contents for Microsoft IME 2000", None), ("caps", 21, None, None)]
        if look == "ko":
            return [("kr-106" if on else "kr-132", 22, "Han/Eng Toggle", lambda _e: self.toggle()),
                    ("kr-133" if self.active("fullwidth") else "kr-108", 22, shape, self.flip("fullwidth")),
                    ("kr-110", 22, "Hanja Conversion", self.flip("hangul"))]
        kbd = lambda pic: (pic, 20, "Soft Keyboard", self.keyboard)
        if look == "py":
            return [("py-776" if on else "py-784", 19, None, lambda _e: self.english()),
                    ("py-792" if self.active("fullwidth") else "py-800", 19, None, self.flip("fullwidth")),
                    ("py-824" if self.active("punctuation") else "py-832", 19, None, self.flip("punctuation")), kbd("py-856"),
                    ("py-896" if self.active("chttrans") else "py-888", 19, None, self.flip("chttrans")), ("py-872", 19, None, None)]
        if look == "tw":
            return [(("cj-776" if eng == "newchangjie" else "tw-776") if on else "tw-784", 19, None, lambda _e: self.english()),
                    ("tw-792" if self.active("fullwidth") else "tw-800", 19, None, self.flip("fullwidth")), kbd("tw-856"), ("tw-872", 19, None, None)]
        if eng in NAMES:
            first = {"quanpin": "winpy", "shuangpin": "winsp", "zhengma": "winzm"}[eng]
            return [(first + "-CHINESE" if on else "wpy-ENGLISH", 20, None, lambda _e: self.english()), ("=" + NAMES[eng], 38, None, None),
                    ("wpy-FULLSHAPE" if self.active("fullwidth") else "wpy-HALFSHAPE", 20, None, self.flip("fullwidth")),
                    ("wpy-SYMBOL" if self.active("punctuation") else "wpy-NOSYMBOL", 20, None, self.flip("punctuation")), kbd("wpy-SOFTKBD")]
        first = {"phonetic": "phon", "changjie": "chajei", "quick": "quick", "array": "winar30"}[eng]
        return [(first + "-256" if on else "ph-273", 24, None, lambda _e: self.english()),
                ("ph-275" if self.active("fullwidth") else "ph-276", 24, None, self.flip("fullwidth")), ("ph-278", 24, None, self.flip("punctuation"))]

    def english(self):
        """The IME's own Chinese / English button: the bar stays"""
        self.st["on"] = not self.st["on"]
        self.st["eng"] = not self.st["on"]
        self.use(self.entry, self.st)

    def show_status(self):
        eng = inputs.engine(self.entry) if self.entry else None
        self.lang.ime_icon()
        fam = inputs.family(self.entry) if eng else ""
        if not eng or not self.pid or not self.lang.has_window() or not trayconf.get("ime.status") or (
                fam in ("chs", "cht") and not self.st["on"] and not self.st["eng"]):
            self.status and self.status.hide()
            return
        if self.status is None:
            self.status = imewin.Status(fam, self.look(), self.keep_place, self.bar_menu)
        self.status.items = self.items()
        w, h = self.status.size()
        g = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        g = g.get_workarea()
        x, y = trayconf.number("ime.x", g.x + g.width - w - 2), trayconf.number("ime.y", g.y + g.height - h - 2)
        if self.status.drag is None:
            self.status.place(x, y, w, h)

    @staticmethod
    def keep_place(x, y):
        trayconf.put("ime.x", max(0, int(x))); trayconf.put("ime.y", max(0, int(y)))

    # ---------------------------------------------------------------- menus
    def pop(self, rows, ev):
        """rows: (label, tick or None, what it does or None for greyed), or None for a line"""
        m = Gtk.Menu()
        for r in rows:
            if r is None:
                m.append(Gtk.SeparatorMenuItem())
                continue
            it = Gtk.MenuItem.new_with_mnemonic(r[0]) if r[1] is None else Gtk.CheckMenuItem.new_with_mnemonic(r[0])
            if r[1]:
                it.set_active(True)
            it.set_sensitive(r[2] is not None)
            if r[2]:
                it.connect("activate", lambda _i, f=r[2]: f())
            m.append(it)
        m.show_all()
        m.connect("selection-done", lambda *_: GLib.idle_add(m.destroy))
        m.popup_at_pointer(ev)

    def mode_menu(self, ev):
        self.pop([(label, name == self.st["mode"], lambda n=name: self.set_mode(n)) for name, label, *_ in MODES] + [None, ("Cancel", None, lambda: None)], ev)

    def pad_menu(self, ev):
        """Hand writing, strokes and radicals need an engine that is not here; the character list and the keyboard are Windows' own programs"""
        self.pop([("Hand _Writing", None, None), ("_Character List", None, lambda: GLib.spawn_async(["paneless-charmap"], flags=GLib.SpawnFlags.SEARCH_PATH)),
                  ("Soft _Keyboard", None, self.keyboard), ("S_trokes", None, None), ("_Radicals", None, None)], ev)

    def bar_menu(self, ev):
        """internat.exe's menu for an IME; Japanese and Korean have their own"""
        fam, st = inputs.family(self.entry), self.st
        locales = lambda: GLib.spawn_async(["paneless-cpl2", "keyboard", "Input Locales"], flags=GLib.SpawnFlags.SEARCH_PATH)
        shown = trayconf.get("ime.status")
        bar = lambda: (trayconf.put("ime.status", not shown), self.show_status())
        if fam == "jp":
            rows = [(label, name == st["mode"], lambda n=name: self.set_mode(n)) for name, label, *_ in MODES]
            rows += [None, ("D_isplay Toolbar", shown, bar), None, ("P_roperties", None, locales)]
        elif fam == "ko":
            kb = self.hangul_keyboard()
            rows = [("Properties (_R)...", None, locales), None]
            rows += [(label, kb == v, lambda v=v: self.hangul_keyboard(v)) for label, v in (
                ("2 Beolsik (_2)", "Dubeolsik"), ("3 Beolsik 390 (_3)", "Sebeolsik 390"), ("3 Beolsik Final (_F)", "Sebeolsik Final"))]
            rows += [None, ("Hangul mode (_H)", st["on"], lambda: st["on"] or self.toggle()), ("English mode (_E)", not st["on"], lambda: st["on"] and self.toggle()),
                     None, ("Show IME _Status", shown, bar)]
        else:
            rows = [("_Close IME" if st["on"] else "_Open  IME", None, self.toggle), ("Open Soft _Keyboard", None, self.keyboard),
                    ("Show IME _Status", shown, bar), None, ("Configure _IME...", None, locales), ("_Help", None, None)]
        self.pop(rows, ev)

    def hangul_keyboard(self, new=None):
        kinds = ("Dubeolsik", "Sebeolsik 390", "Sebeolsik Final")
        if new:
            trayconf.put("ime.hangul", kinds.index(new))
            self.config("addon/hangul", {"Keyboard": GLib.Variant("s", new)})
        return kinds[trayconf.number("ime.hangul", 0) % 3]

    # ---------------------------------------------------------------- the icon beside the language indicator
    def picture(self):
        """(picture, tip) for the notification area, or None"""
        eng = inputs.engine(self.entry) if self.entry else None
        if not eng or not self.pid:
            return None
        fam, on = inputs.family(self.entry), self.st["on"]
        if fam == "jp":
            m = next(m for m in MODES if m[0] == self.st["mode"])
            return m[4], m[2]
        if fam == "ko":
            wide = self.active("fullwidth")
            return ("kr-icon5" if wide else "kr-icon6", "Hangul/English " + ("Fullwidth" if wide else "Halfwidth")) if on else (
                "kr-icon7" if wide else "kr-icon3", "English " + ("Fullwidth" if wide else "Halfwidth") + " mode")
        return ("pen-1" if on else "pen-3"), inputs.layouts()[self.entry[1]][0]
