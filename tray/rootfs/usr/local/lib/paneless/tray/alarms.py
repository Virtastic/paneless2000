"""PANELESS: the low and critical battery alarms of Power Options > Alarms. Settings: ~/.config/paneless/power-alarms.json.
paneless-tray checks them at every change of the charge (Alarms below); Power Options reads and writes them."""
import json
import os
import shlex
import subprocess
import sys

CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "paneless", "power-alarms.json")
RUN = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "paneless-battery-alarms")
# Windows 2000's own: Control Panel\PowerCfg\GlobalPowerPolicy in HIVEDEF.INF (10 % and 3 %, a message, standby at the critical one)
DEFAULT = {"low": {"on": True, "level": 10, "sound": False, "text": True, "act": False, "action": "suspend", "run": False, "program": ""},
           "critical": {"on": True, "level": 3, "sound": False, "text": True, "act": True, "action": "suspend", "run": False, "program": ""}}
SOUND = {"low": "battery-low", "critical": "battery-caution"}


def load():
    out = {k: dict(v) for k, v in DEFAULT.items()}
    try:
        with open(CONF, encoding="utf-8") as f:
            data = json.load(f)
        for k in out:
            out[k].update({n: v for n, v in data.get(k, {}).items() if type(v) is type(out[k].get(n))})
    except (OSError, ValueError, AttributeError):
        pass
    return out


def store(conf):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF + ".tmp", "w", encoding="utf-8") as f:
        json.dump(conf, f, indent=1)
    os.replace(CONF + ".tmp", CONF)


def running():
    """Does a taskbar program watch the battery? Then the power manager's own message is one too many."""
    try:
        with open(RUN) as f:
            pid = int(f.read())
        with open("/proc/%d/cmdline" % pid, "rb") as f:
            return b"paneless-tray" in f.read()
    except (OSError, ValueError):
        return False


def _spawn(argv):
    try:
        subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as e:
        print("paneless-tray: alarm:", argv[0], e, file=sys.stderr)


class Alarms:
    """show(kind) opens the message box, hide(kind) closes it."""

    def __init__(self, show, hide):
        self.show, self.hide, self.gone_off = show, hide, set()
        try:
            with open(RUN, "w") as f:
                f.write(str(os.getpid()))
        except OSError:
            pass

    def check(self, s):
        """s: powersrc.State. Each alarm goes off once, and again only after the charge was above its level or on mains."""
        conf = load()
        due = [] if s.on_ac or s.percent is None else [k for k in ("low", "critical") if conf[k]["on"] and s.percent <= conf[k]["level"]]
        for k in list(self.gone_off):
            if k not in due:
                self.gone_off.discard(k)
                self.hide(k)
        fresh = [k for k in due if k not in self.gone_off]
        self.gone_off.update(fresh)
        if not fresh:
            return
        k, c = fresh[-1], conf[fresh[-1]]            # both at once: only the critical one
        if k == "critical":
            self.hide("low")
        if c["sound"]:
            _spawn(["canberra-gtk-play", "-i", SOUND[k]])
        if c["text"]:
            self.show(k)
        if c["run"] and c["program"]:
            try:
                _spawn(shlex.split(c["program"]))
            except ValueError:
                pass
        if c["act"]:                                 # the wrapper asks the programs to save first when it shuts down
            import powerschemes
            act = "suspend" if c["action"] == "hibernate" and not powerschemes.can_hibernate() else c["action"]
            _spawn(["paneless-shutdown", "--" + act])
