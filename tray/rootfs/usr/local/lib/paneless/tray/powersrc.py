"""PANELESS: what the batteries and the power supply are doing. Used by the taskbar icon, the Power Meter and the alarms.

Two sources, so that the battery icon does not depend on one service:
  * UPower (percentages, times, warning level), whenever it runs and knows the battery
  * the kernel, /sys/class/power_supply, for every battery UPower does not (yet) report: UPower late, stopped or restarting,
    a battery driver that comes up late. The kernel tells us about changes over a netlink socket that any user may listen to;
    only while a battery is known from here alone, it is also read every 30 s (not every driver reports each percent).
Nothing here waits for UPower: the taskbar must not hang in the logon because a battery controller is slow.

Plug or battery: like Windows, the mains adapter decides (type "Mains", ACPI). USB-C chargers count only when there is no such
device, and only while no battery is discharging: a USB port can report "online" with nothing charging. A computer with neither
is on batteries when one is discharging.
"""
import glob
import os
import socket

import gi
from gi.repository import Gio, GLib
try:
    gi.require_version("UPowerGlib", "1.0")
    from gi.repository import UPowerGlib
except (ImportError, ValueError):
    UPowerGlib = None

SYS = os.environ.get("PANELESS_POWER_SYS", "/sys/class/power_supply")
STATES = {"charging": "charging", "discharging": "discharging", "full": "fully-charged", "not charging": "pending-charge"}


def _read(d, name):
    try:
        with open(os.path.join(d, name), encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:                                  # an ACPI battery answers ENODEV while its controller is busy
        return ""


def _num(d, name):
    try:
        return int(_read(d, name))
    except ValueError:
        return None


def kernel_batteries():
    """Batteries of the computer itself; those of a mouse or a headset have scope "Device"."""
    out = []
    for d in sorted(glob.glob(SYS + "/*")):
        if _read(d, "type") != "Battery" or _read(d, "scope") == "Device" or _read(d, "present") == "0":
            continue
        now, full, rate = _num(d, "energy_now"), _num(d, "energy_full"), _num(d, "power_now")
        if now is None or not full:
            now, full, rate = _num(d, "charge_now"), _num(d, "charge_full"), _num(d, "current_now")
        pct = _num(d, "capacity")
        if pct is None:
            pct = now * 100 / full if now is not None and full else None
        if pct is None:
            continue
        state = STATES.get(_read(d, "status").lower(), "unknown")
        left = 0
        if state == "discharging":
            left = _num(d, "time_to_empty_now") or (now * 3600 // abs(rate) if now and rate else 0)
        out.append({"native": os.path.basename(d), "model": _read(d, "model_name"), "vendor": _read(d, "manufacturer"),
                    "serial": _read(d, "serial_number"), "technology": {"Li-ion": "lithium-ion", "Li-poly": "lithium-polymer"}.get(
                        _read(d, "technology"), _read(d, "technology").lower()),
                    "percent": max(0, min(100, round(pct))), "state": state, "present": True, "left": left,
                    "now": now or 0, "full": full or 0, "source": "kernel"})
    return out


def kernel_ac(discharging=False):
    """True on mains, False on batteries, None: the kernel does not say."""
    mains, usb = [], []
    for d in glob.glob(SYS + "/*"):
        t, on = _read(d, "type"), _num(d, "online")
        if on is not None and _read(d, "scope") != "Device":
            if t == "Mains":
                mains.append(on)
            elif t.startswith("USB"):
                usb.append(on)
    if mains:
        return any(mains)
    return any(usb) and not discharging if usb else None


class State:
    """on_ac, percent (None = no battery), left (seconds or 0), charging, warning (UPower's 0..5), batteries"""

    def __init__(self, on_ac, bats, warning=0):
        self.on_ac, self.batteries, self.warning = on_ac, bats, warning
        self.charging = on_ac and any(b["state"] == "charging" for b in bats)
        self.percent, self.left = None, 0
        if bats:
            full = sum(b["full"] for b in bats)
            if len(bats) > 1 and full and all(b["full"] for b in bats):
                self.percent = round(sum(b["now"] for b in bats) * 100 / full)
            else:
                self.percent = round(sum(b["percent"] for b in bats) / len(bats))
            if not on_ac:
                self.left = sum(b["left"] for b in bats)


DEMO = {"native": "BAT0", "model": "Pixelbook battery", "vendor": "Google", "percent": 87, "state": "charging", "present": True,
        "technology": "lithium-ion", "serial": "00001", "left": 0, "now": 0, "full": 0, "source": "demo"}


class Power:
    def __init__(self, demo=False):
        self.demo, self.client, self.display = demo, None, None
        self.listeners, self.pending, self.owner, self.started, self.timer = [], 0, None, False, 0
        self.asking = False

    # ---- what is known now ------------------------------------------------------------------
    def state(self):
        if self.demo:
            return State(True, [dict(DEMO)])
        bats, warning = [], 0
        if self.client:
            for d in self.client.get_devices() or []:
                p = d.props
                if p.kind != UPowerGlib.DeviceKind.BATTERY or not p.power_supply or not p.is_present:
                    continue
                bats.append({"native": os.path.basename(p.native_path or ""), "model": p.model, "vendor": p.vendor, "serial": p.serial,
                             "technology": UPowerGlib.Device.technology_to_string(p.technology), "percent": round(p.percentage),
                             "state": UPowerGlib.Device.state_to_string(p.state), "present": True, "left": int(p.time_to_empty),
                             "now": p.energy, "full": p.energy_full, "source": "upower"})
            if self.display:
                warning = int(self.display.props.warning_level)
        known = {b["native"] for b in bats}
        extra = [b for b in kernel_batteries() if b["native"] not in known]
        if bats and extra:                           # two units (Wh and uAh) do not add up: percentages only
            for b in bats + extra:
                b["full"] = 0
        bats += extra
        self._poll(bool(extra))
        draining = any(b["state"] == "discharging" for b in bats)
        ac = kernel_ac(draining)
        if ac is None:
            ac = not draining
        return State(ac, bats, warning)

    def batteries(self):
        return self.state().batteries

    def summary(self):
        s = self.state()
        return s.on_ac, s.percent, s.left, s.charging

    # ---- changes ----------------------------------------------------------------------------
    def watch(self, cb):
        """cb() on every change of the power supply; returns a function that ends it"""
        self.listeners.append(cb)
        if not self.started:
            self.started = True
            self.start()
        return lambda: cb in self.listeners and self.listeners.remove(cb)

    def changed(self, *_):                           # one update sets several properties: refresh once
        def fire():
            self.pending = 0
            for cb in list(self.listeners):
                cb()
            return False
        if not self.pending:
            self.pending = GLib.timeout_add(200, fire)

    def _poll(self, on):
        if on and not self.timer and self.started:
            self.timer = GLib.timeout_add_seconds(30, lambda: self.changed() or True)
        elif not on and self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def start(self):
        if self.demo:
            return
        self._kernel_events()
        if UPowerGlib:
            Gio.bus_watch_name(Gio.BusType.SYSTEM, "org.freedesktop.UPower", Gio.BusNameWatcherFlags.AUTO_START,
                               self._appeared, self._vanished)
        Gio.bus_get(Gio.BusType.SYSTEM, None, self._got_bus)

    def _got_bus(self, _src, res):
        try:                                         # after standby the charge and the plug have moved on
            self.bus = Gio.bus_get_finish(res)
            self.bus.signal_subscribe("org.freedesktop.login1", "org.freedesktop.login1.Manager", "PrepareForSleep",
                                      "/org/freedesktop/login1", None, Gio.DBusSignalFlags.NONE,
                                      lambda *a: a[5].unpack()[0] or self.changed())
        except GLib.Error:
            pass

    def _kernel_events(self):
        try:
            s = socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM | socket.SOCK_NONBLOCK | socket.SOCK_CLOEXEC, 15)  # KOBJECT_UEVENT
            s.bind((0, 1))
        except OSError:
            return
        self.sock = s

        def ready(_fd, cond):
            if cond & (GLib.IO_HUP | GLib.IO_NVAL):
                return False
            try:
                while True:
                    if b"SUBSYSTEM=power_supply" in s.recv(16384):
                        self.changed()
            except OSError:                          # nothing left (or we missed some: then look anyway)
                pass
            return True
        GLib.io_add_watch(s.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_NVAL, ready)

    def _appeared(self, _c, _name, owner):
        if owner == self.owner and self.client:
            return
        self.owner = owner
        self._connect()

    def _vanished(self, *_):
        self.owner = self.client = self.display = None
        self.changed()

    def _connect(self):
        owner = self.owner

        def done(_src, res):
            try:
                client = UPowerGlib.Client.new_finish(res)
            except (GLib.Error, TypeError, AttributeError):
                client = None
            if owner != self.owner:                  # restarted meanwhile: the newer call wins
                return
            if not client:
                GLib.timeout_add_seconds(10, lambda: owner == self.owner and self._connect() and False)
                return
            self.client = client
            # one display-device proxy, kept: UPower's getter makes a new one every time, and a proxy nobody holds is freed
            # together with its "notify" handler
            self.display = client.get_display_device()
            self.devices = {}
            client.connect("notify::on-battery", self.changed)
            client.connect("device-added", lambda _c, d: self._hook(d) or self.changed())
            client.connect("device-removed", self.changed)
            for d in client.get_devices() or []:
                self._hook(d)
            if self.display:
                self.display.connect("notify", self.changed)
            self.changed()
        UPowerGlib.Client.new_async(None, done)

    def _hook(self, d):
        self.devices[d.get_object_path()] = d
        if d.props.kind == UPowerGlib.DeviceKind.BATTERY:
            d.connect("notify", self.changed)


def report():
    """Plain text for paneless-tray --power-report: what each source says (support, first start on new hardware)."""
    lines = ["kernel:"]
    for d in sorted(glob.glob(SYS + "/*")):
        lines.append("  %-24s %s" % (os.path.basename(d), "  ".join("%s=%s" % (k, v) for k in (
            "type", "scope", "present", "online", "status", "capacity", "energy_now", "charge_now") if (v := _read(d, k)))))
    p, loop = Power(), GLib.MainLoop()
    p.watch(lambda: None)
    GLib.timeout_add(2500, loop.quit)
    loop.run()
    s = p.state()
    lines += ["  adapter: %s" % {True: "plugged in", False: "on batteries", None: "not said"}[kernel_ac()],
              "UPower: %s" % ("running" if p.client else "not reachable")]
    if p.client:
        for d in p.client.get_devices() or []:
            lines.append("  %-24s kind=%s supply=%s present=%s state=%s %d%%" % (
                d.props.native_path, UPowerGlib.Device.kind_to_string(d.props.kind), d.props.power_supply, d.props.is_present,
                UPowerGlib.Device.state_to_string(d.props.state), d.props.percentage))
    lines.append("result: %s, %s%s, %d s left; batteries from %s" % (
        "AC power" if s.on_ac else "batteries", "no battery" if s.percent is None else "%d%%" % s.percent,
        " (charging)" if s.charging else "", s.left, ", ".join(sorted({b["source"] for b in s.batteries})) or "nowhere"))
    return "\n".join(lines)
