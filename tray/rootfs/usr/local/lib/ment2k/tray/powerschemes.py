"""MENT2K: the power schemes of Power Options, also offered by a click on the taskbar's battery icon.
The settings themselves are the power manager's (xfconf); the schemes are kept in ~/.config/ment2k/power-schemes.json."""
import json
import os
import subprocess
import sys

try:
    import ment2k_hiber as hiber
except ImportError:
    hiber = None
CH, P = "xfce4-power-manager", "/xfce4-power-manager/"
CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "ment2k", "power-schemes.json")
# How long the computer stays in standby before it hibernates, "plugged in, on batteries" in minutes: ment2k-hibernate reads it
AFTER = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/run/user/%d" % os.getuid(), "ment2k-hibernate-after")
# Win2K stock schemes (HIVEDEF.INF, PowerCfg\PowerPolicies): (monitor, disks, standby, hibernate) on AC, then on batteries; minutes, 0 = Never.
# The last one counts from the last key press, too, and means something only while "Enable hibernate support" is on.
STOCK = [
    ("Home/Office Desk", (20, 0, 0, 0), (5, 10, 5, 20)),
    ("Portable/Laptop", (15, 30, 20, 60), (5, 5, 5, 10)),
    ("Presentation", (0, 0, 0, 0), (0, 5, 15, 30)),
    ("Always On", (20, 0, 0, 0), (15, 30, 0, 0)),
    ("Minimal Power Management", (15, 0, 0, 0), (5, 15, 5, 15)),
    ("Max Battery", (15, 0, 20, 45), (1, 3, 2, 5)),
]


def load(laptop):
    """(names in order, {name: {ac, dc}}, current name)"""
    schemes = {n: {"ac": list(a), "dc": list(d)} for n, a, d in STOCK}
    order = [n for n, _a, _d in STOCK]
    current = "Portable/Laptop" if laptop else "Home/Office Desk"
    try:
        with open(CONF, encoding="utf-8") as f:
            data = json.load(f)
        for n, v in data.get("schemes", {}).items():
            if n not in schemes:
                order.append(n)
            elif not data.get("hibernate"):            # saved when there was no hibernation: every scheme had 0 there
                v["ac"][3], v["dc"][3] = schemes[n]["ac"][3], schemes[n]["dc"][3]
            schemes[n] = v
        order = [n for n in order if n not in data.get("deleted", [])]
        current = data.get("current", current)
    except (OSError, ValueError, AttributeError, LookupError, TypeError):
        pass
    return order, schemes, current if current in order else order[0]


def store(order, schemes, current):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    tmp = CONF + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"current": current, "hibernate": True, "schemes": {n: schemes[n] for n in order},
                   "deleted": [n for n, _a, _d in STOCK if n not in order]}, f, indent=1)
    os.replace(tmp, CONF)


def settings(scheme):
    """[(property, type, value)] of the power manager for {ac, dc}"""
    out, on = [("dpms-enabled", "bool", True)], hiber is not None and hiber.enabled()
    hib = on and can_hibernate()
    for side, name in (("ac", "ac"), ("dc", "battery")):
        mon, standby, mode = scheme[side][0], scheme[side][2], 1
        if hib and scheme[side][3] and (not standby or scheme[side][3] <= standby):      # no standby before it
            standby, mode = scheme[side][3], 2
        elif on and scheme[side][3] and not standby:                                    # standby first, see deposit()
            standby = scheme[side][3]
        out += [("dpms-on-%s-off" % name, "uint", mon), ("dpms-on-%s-sleep" % name, "uint", max(0, mon - 1) if mon else 0),
                ("inactivity-on-" + name, "uint", standby), ("inactivity-sleep-mode-on-" + name, "uint", mode)]
    return out


def can_hibernate():
    """With nobody there: the lid, an empty battery, no key pressed"""
    return hiber is not None and hiber.alone()


def deposit(scheme):
    """Tell ment2k-hibernate how long to wait in standby. The user's own folder; it takes two numbers and nothing else from there."""
    t = [max(1, scheme[s][3] - (scheme[s][2] or scheme[s][3])) if scheme[s][3] else 0 for s in ("ac", "dc")]
    try:
        if hiber is not None and hiber.enabled():
            with open(AFTER + ".tmp", "w") as f:
                f.write("%d %d\n" % tuple(min(9999, int(v)) for v in t))
            os.replace(AFTER + ".tmp", AFTER)
        elif os.path.exists(AFTER):
            os.unlink(AFTER)
    except OSError as e:
        print("ment2k-tray: power schemes:", e, file=sys.stderr)


BUTTONS = ("lid-action-on-battery", "lid-action-on-ac", "sleep-button-action")       # the power button has somebody who can type a password


def logged_on(laptop):
    """At every log on, and after the check box "Enable hibernate support" was changed (perhaps by another user): with hibernation
    turned off, whatever was set to hibernate goes to standby instead. It must not do nothing: the lid, an empty battery."""
    order, schemes, cur = load(laptop)
    deposit(schemes[cur])
    if can_hibernate():
        return
    for prop in BUTTONS + (() if hiber is not None and hiber.enabled() else ("power-button-action",)) + ("inactivity-sleep-mode-on-ac", "inactivity-sleep-mode-on-battery"):
        if _query(prop) == "2":
            _put(prop, "uint", 1)
    import alarms
    a = alarms.load()
    if any(v["action"] == "hibernate" for v in a.values()):
        for v in a.values():
            v["action"] = "suspend" if v["action"] == "hibernate" else v["action"]
        alarms.store(a)


def _query(prop):
    try:
        return subprocess.run(["xfconf-query", "-c", CH, "-p", P + prop], timeout=5, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _put(prop, typ, v):
    subprocess.run(["xfconf-query", "-c", CH, "-p", P + prop, "--create", "-t", typ, "-s", str(v).lower() if typ == "bool" else str(v)],
                   timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def activate(name, laptop=True):
    """The choice in the taskbar menu. A disk timer is left as it is (it needs the password; Power Options sets it)."""
    order, schemes, _cur = load(laptop)
    if name not in schemes:
        return
    for prop, typ, v in settings(schemes[name]):
        _put(prop, typ, v)
    deposit(schemes[name])
    store(order, schemes, name)
