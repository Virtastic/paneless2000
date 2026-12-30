"""PANELESS: batmeter.dll, the battery meter inside "Power Meter" (taskbar icon) and Power Options.

Positions are the original dialog templates 100 and 126, pictures its bitmap strips 300/301, and the rules those of its code:
  picture: on mains the plug, with the blue bolt over it while charging; on batteries full above 66 %, half above 33 %, nearly
           empty above 9 %, below that (or when critical) the crossed-out one
  the time is shown only while it is known; "#1".. exist only for batteries that are there
"""
import os

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

SHARE = os.environ.get("PANELESS_TRAY_SHARE", "/usr/share/paneless/tray")
FULL, HALF, LOW, CRITICAL, PLUG = "bat-high", "bat-charging-red", "bat-low", "bat-none", "plug"   # strip 0-3 and 6; the file names are older


FLAT = Gtk.CssProvider()                             # the battery itself is the button
FLAT.load_from_data(b"button { min-width: 0; min-height: 0; padding: 0; margin: 0; border: none; background: none; box-shadow: none; }")


def mx(v):
    return (v * 6 + 2) // 4


def my(v):
    return (v * 13 + 4) // 8


def picture(percent, on_ac=False, charging=False, critical=False):
    """(bitmap, bolt over it?)  batmeter.dll 76741ab6 and 7674199b"""
    if on_ac:
        name = PLUG
    elif critical or percent <= 9:
        name = CRITICAL
    else:
        name = FULL if percent > 66 else HALF if percent > 33 else LOW
    return name, charging


def pixbuf(name, bolt=False, small=False):
    suffix = "-16.png" if small else ".png"
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file(os.path.join(SHARE, name + suffix))
        if bolt:
            over = GdkPixbuf.Pixbuf.new_from_file(os.path.join(SHARE, "bolt" + suffix))
            pb = pb.copy()
            over.composite(pb, 0, 0, min(pb.get_width(), over.get_width()), min(pb.get_height(), over.get_height()),
                           0, 0, 1, 1, GdkPixbuf.InterpType.NEAREST, 255)
        return pb
    except GLib.Error:
        return None


def image(name, bolt=False):
    pb = pixbuf(name, bolt)
    if not pb:
        return Gtk.Image()
    try:                                             # pixel-doubled at 2x, not bilinear
        import paneless_crisp
        return paneless_crisp.image(pb)
    except ImportError:
        return Gtk.Image.new_from_pixbuf(pb)


def duration(sec):
    h, m = divmod(int(sec) // 60, 60)
    return "%d:%02d hours" % (h, m) if h else "%d min" % m


class BatMeter(Gtk.Fixed):
    """The 226x174 page. Follows power by itself; detailed = "Show details for each battery"."""

    def __init__(self, power, detailed=False):
        super().__init__()
        self.power, self.detailed = power, detailed
        self.set_size_request(mx(226), my(174))
        self.connect("destroy", lambda _w, stop=power.watch(self.refresh): stop())
        self.refresh()

    def set_detailed(self, on):
        self.detailed = on
        self.refresh()

    def _put(self, w, x, y, cx=None, cy=None, center=False):
        if cx:
            w.set_size_request(mx(x + cx) - mx(x), my(y + cy) - my(y))
        if isinstance(w, Gtk.Label):
            w.set_xalign(0.5 if center else 0)
            w.set_yalign(0)
        self.put(w, mx(x), my(y))
        return w

    def refresh(self):
        for c in self.get_children():
            c.destroy()
        s, put = self.power.state(), self._put
        pct = s.percent
        put(image(*picture(pct or 0, s.on_ac, s.charging)), 18, 8)
        put(Gtk.Label(label="Current power source:"), 48, 8)
        put(Gtk.Label(label="AC power" if s.on_ac else "Batteries"), 152, 8)
        put(Gtk.Label(label="Total battery power remaining:"), 48, 18)
        put(Gtk.Label(label="Unknown" if pct is None else "%d%%" % pct), 151, 18)
        if s.charging:
            put(Gtk.Label(label="(charging)"), 185, 18)
        if s.left >= 60:
            put(Gtk.Label(label="Total time remaining:"), 48, 28)
            put(Gtk.Label(label=duration(s.left)), 151, 28)
        if not self.detailed or not s.batteries:
            bar = Gtk.ProgressBar(fraction=(pct or 0) / 100)
            put(bar, 3, 51, 218, 14)
            put(Gtk.Label(label="Unknown" if pct is None else "%d%%" % pct), 105, 73)
        else:
            for i, b in enumerate(s.batteries[:8]):
                x, y = 14 + 56 * (i % 4), 53 + 56 * (i // 4)
                put(Gtk.Label(label="#%d" % (i + 1)), x + 5, y - 11)
                btn = Gtk.Button(relief=Gtk.ReliefStyle.NONE)
                btn.get_style_context().add_provider(FLAT, Gtk.STYLE_PROVIDER_PRIORITY_USER)
                charging = b["state"] == "charging"
                btn.add(image(*picture(b["percent"], False, charging)))
                btn.connect("clicked", lambda *_, bb=b, n=i + 1: self.details(bb, n))
                put(btn, x, y)
                put(Gtk.Label(label="%d%%" % b["percent"]), x + 20, y + 9)
                put(Gtk.Label(label="Charging" if charging else ""), x - 10, y + 22, 50, 8, True)
            put(Gtk.Label(label="Click an individual battery icon for more information"), 29, 160)
        self.show_all()
        return False

    def details(self, b, n):
        """dialog 126; Refresh reads the battery again"""
        top = self.get_toplevel()
        d = Gtk.Dialog(title="Detailed Information for Battery #%d" % n, transient_for=top if isinstance(top, Gtk.Window) else None, modal=True)
        d.set_resizable(False)
        d.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        fx = Gtk.Fixed()
        fx.set_size_request(mx(263), my(156))
        area = d.get_content_area()
        area.set_border_width(0)
        area.pack_start(fx, False, False, 0)
        d.connect("show", lambda w: w.get_action_area().hide())

        def at(w, x, y, cx=0, cy=0):
            if cx:
                w.set_size_request(mx(x + cx) - mx(x), my(y + cy) - my(y))
            fx.put(w, mx(x), my(y))
            return w
        at(Gtk.Frame(label="Battery status"), 7, 7, 249, 120)
        fields = []
        for cap, y, vx in (("Battery name:", 22, 66), ("Unique ID:", 35, 54), ("Chemistry:", 48, 56), ("Power state:", 61, 59),
                           ("Manufacturer:", 74, 66), ("Date manufactured:", 87, 85)):
            at(Gtk.Label(label=cap), 16, y)
            fields.append(at(Gtk.Label(), vx, y))

        def fill():
            now = next((x for x in self.power.batteries() if x["native"] == b["native"]), b)
            state = {"charging": "Charging", "discharging": "Discharging"}.get(now["state"], "On Line")
            for w, v in zip(fields, (now["model"], now["serial"], (now["technology"] or "").replace("-", " ").capitalize(), state,
                                     now["vendor"], "")):
                w.set_text((v or "").strip() or "Unknown")
        fill()
        ref = at(Gtk.Button.new_with_mnemonic("_Refresh"), 16, 104, 50, 14)
        ref.connect("clicked", lambda *_: fill())
        ok = at(Gtk.Button.new_with_mnemonic("_OK"), 206, 134, 50, 14)
        ok.connect("clicked", lambda *_: d.destroy())
        ok.set_can_default(True)
        ok.grab_default()
        ok.grab_focus()
        d.connect("response", lambda *_: d.destroy())
        d.show_all()
