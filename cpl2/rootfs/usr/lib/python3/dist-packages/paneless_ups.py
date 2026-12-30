"""The UPS service as every part sees it: the makers and models of powercfg.cpl, the settings (HKLM\\...\\Services\\UPS), what the service
found out. Used by Power Options, the Administrative Tools' helper, the service (libexec/paneless-ups) and the taskbar program."""
import json
import os

CONF = "/etc/paneless/ups.json"
RUN = "/run/paneless-ups"
STATE = RUN + "/state.json"
DRIVERS = "/usr/libexec/nut"              # package nut-server
UNIT = "paneless-ups.service"
APC, GENERIC, CUSTOM = "American Power Conversion", "Generic", "Custom"
# (model, how it is connected to a serial port): "simple" = three signal lines, "smart" = APC's own language
MODELS = [("Back-UPS", "simple"), ("Back-UPS Pro", "smart"), ("Smart-UPS", "smart"), ("Matrix-UPS", "smart"), ("PowerStack", "smart"),
          ("Symmetra Power Array", "smart"), ("Basic signaling to any APC UPS", "simple"), ("Smart signaling to any APC UPS", "smart"),
          ("Basic Port on Communications Accessory", "simple")]
VENDORS = {GENERIC: [CUSTOM], APC: [m for m, _k in MODELS]}
# Defaults of ups.exe. low/fail/off: the voltage of a signal line when it means something, True = positive
DEFAULT = {"vendor": "", "model": "", "port": "", "fail": None, "low": None, "off": None, "notify": True, "first": 5, "interval": 120,
           "timed": False, "minutes": 2, "run": False, "program": "", "action": "shutdown", "turnoff": False}
RANGES = {"first": (0, 120), "interval": (5, 300), "minutes": (2, 720)}


def installed():
    return os.access(DRIVERS + "/usbhid-ups", os.X_OK) and os.access(DRIVERS + "/genericups", os.X_OK)


def ports():
    """[(name, device)]: the serial ports of this computer, adapters after them, and USB"""
    out = []
    try:
        names = sorted(os.listdir("/sys/class/tty"), key=lambda n: (n.rstrip("0123456789"), len(n), n))
    except OSError:
        names = []
    for n in names:
        if n.startswith("ttyS") and n[4:].isdigit():
            try:
                with open("/sys/class/tty/%s/type" % n) as f:
                    if f.read().strip() not in ("", "0"):
                        out.append(("COM%d" % (int(n[4:]) + 1), "/dev/" + n))
            except OSError:
                pass
    free = max([int(p[3:]) for p, _d in out] + [2]) + 1                 # as Windows numbers the ports that come later
    for n in names:
        if n.startswith("ttyUSB") and n[6:].isdigit():
            out.append(("COM%d" % (free + int(n[6:])), "/dev/" + n))
    return out + [("USB", "auto")]


def check(d):
    """The settings if every one of them is allowed, else ValueError. Whatever comes from outside goes through here."""
    c = dict(DEFAULT)
    if set(d) - set(c):
        raise ValueError("unknown setting")
    c.update(d)
    if not c["vendor"]:
        return dict(DEFAULT)
    if c["model"] not in VENDORS.get(c["vendor"], ()):
        raise ValueError("model")
    if not (c["port"] == "USB" or (c["port"][:3] == "COM" and c["port"][3:].isdigit() and 1 <= int(c["port"][3:]) <= 256)):
        raise ValueError("port")
    for k in ("fail", "low", "off"):
        if c[k] not in (None, True, False):
            raise ValueError(k)
    for k in ("notify", "timed", "run", "turnoff"):
        if type(c[k]) is not bool:
            raise ValueError(k)
    for k, (lo, hi) in RANGES.items():
        if type(c[k]) is not int or not lo <= c[k] <= hi:
            raise ValueError(k)
    if c["action"] not in ("shutdown", "hibernate"):
        raise ValueError("action")
    p = c["program"]
    if type(p) is not str or len(p) > 255 or any(ord(x) < 32 for x in p) or (p and not p.startswith("/")) or (c["run"] and not p):
        raise ValueError("program")
    return c


def load(path=CONF):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return check({k: v for k, v in d.items() if k in DEFAULT})
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return dict(DEFAULT)


def state():
    """What the service last wrote, {} if it does not run"""
    try:
        with open(STATE, encoding="utf-8") as f:
            d = json.load(f)
        os.kill(int(d["pid"]), 0)
        return d
    except PermissionError:                      # it runs, as somebody else
        return d
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def signalling(c):
    if c["port"] == "USB":
        return "usb"
    return "simple" if c["vendor"] == GENERIC else dict(MODELS).get(c["model"], "simple")


def can_turn_off(c):
    """A UPS on three lines only if its shutdown line is known"""
    return bool(c["vendor"]) and (c["vendor"] != GENERIC or c["port"] == "USB" or c["off"] is not None)


def drivers(c):
    """[[program, options], ...]: the package's drivers for these settings, to be tried one after the other; [] if the port is not there"""
    if signalling(c) == "usb":                              # the USB class for UPSs first, then makers with a language of their own
        return [[d, "-x", "port=auto"] for d in ("usbhid-ups", "nutdrv_qx", "tripplite_usb", "bcmxcp_usb", "riello_usb")]
    one = serial_driver(c)
    return [one] if one else []


def serial_driver(c):
    dev = dict(ports()).get(c["port"])
    if dev is None:
        return None
    if signalling(c) == "smart":
        return ["apcsmart", "-x", "port=" + dev]
    if c["vendor"] == APC:
        return ["genericups", "-x", "port=" + dev, "-x", "upstype=2"]
    if c["fail"] is None:                                   # no line for a power failure: there is nothing to listen to
        return None
    # Windows 2000: CTS = power failure, DCD = low battery, DTR = turn the UPS off
    out = ["genericups", "-x", "port=" + dev, "-x", "upstype=2", "-x", "mfr=" + GENERIC, "-x", "model=" + CUSTOM]
    off = c["off"] is True
    out += ["-x", "CP=RTS" if off or c["off"] is None else "CP=DTR+RTS", "-x", "OL=" + ("-CTS" if c["fail"] else "CTS"),
            "-x", "LB=" + ("NULL" if c["low"] is None else "DCD" if c["low"] else "-DCD"), "-x", "SD=" + ("DTR" if off else "RTS")]
    return out
