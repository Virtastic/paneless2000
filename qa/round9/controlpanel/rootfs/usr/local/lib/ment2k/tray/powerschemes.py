"""MENT2K: the power schemes of Power Options, also offered by a click on the taskbar's battery icon.
The settings themselves are the power manager's (xfconf); the schemes are kept in ~/.config/ment2k/power-schemes.json."""
import json
import os
import subprocess

CH, P = "xfce4-power-manager", "/xfce4-power-manager/"
CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "ment2k", "power-schemes.json")
# Win2K stock schemes (HIVEDEF.INF, PowerCfg\PowerPolicies): (monitor, disks, standby, hibernate) on AC, then on batteries; minutes, 0 = Never
STOCK = [
    ("Home/Office Desk", (20, 0, 0, 0), (5, 10, 5, 0)),
    ("Portable/Laptop", (15, 30, 20, 0), (5, 5, 5, 0)),
    ("Presentation", (0, 0, 0, 0), (0, 5, 15, 0)),
    ("Always On", (20, 0, 0, 0), (15, 30, 0, 0)),
    ("Minimal Power Management", (15, 0, 0, 0), (5, 15, 5, 0)),
    ("Max Battery", (15, 0, 20, 0), (1, 3, 2, 0)),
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
            schemes[n] = v
        order = [n for n in order if n not in data.get("deleted", [])]
        current = data.get("current", current)
    except (OSError, ValueError, AttributeError):
        pass
    return order, schemes, current if current in order else order[0]


def store(order, schemes, current):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    tmp = CONF + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"current": current, "schemes": {n: schemes[n] for n in order},
                   "deleted": [n for n, _a, _d in STOCK if n not in order]}, f, indent=1)
    os.replace(tmp, CONF)


def settings(scheme):
    """[(property, type, value)] of the power manager for {ac, dc}"""
    out = [("dpms-enabled", "bool", True)]
    for side, name in (("ac", "ac"), ("dc", "battery")):
        mon, standby = scheme[side][0], scheme[side][2]
        out += [("dpms-on-%s-off" % name, "uint", mon), ("dpms-on-%s-sleep" % name, "uint", max(0, mon - 1) if mon else 0),
                ("inactivity-on-" + name, "uint", standby), ("inactivity-sleep-mode-on-" + name, "uint", 1)]
    return out


def activate(name, laptop=True):
    """The choice in the taskbar menu. A disk timer is left as it is (it needs the password; Power Options sets it)."""
    order, schemes, _cur = load(laptop)
    if name not in schemes:
        return
    for prop, typ, v in settings(schemes[name]):
        subprocess.run(["xfconf-query", "-c", CH, "-p", P + prop, "--create", "-t", typ, "-s",
                        str(v).lower() if typ == "bool" else str(v)], timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    store(order, schemes, name)
