"""The part of our Windows 2000 Setup wizard that talks to the installation engine.

The engine is the one the stock front end uses: the server inside the ubuntu-desktop-bootstrap snap,
reached over its own local socket. Everything that touches a disk is done there. This module only asks,
checks the answers and says "go". It has no GTK in it, so tests can drive it against a fake server.

Rules:
  - EngineError before confirm() = "use the stock installer instead" (the caller does that);
  - verify_plan() has to accept the server's storage plan twice, the second time right before confirm();
  - nothing personal is written to the log: only method, address without its values, and the result.
"""
import ctypes
import http.client
import json
import os
import re
import secrets
import socket
import struct
import subprocess
import threading
import time
import urllib.parse

SOCKET = os.environ.get("PANELESS_SETUP_SOCKET", "/run/subiquity/socket")
SNAP = os.environ.get("PANELESS_SETUP_SNAP", "/snap/ubuntu-desktop-bootstrap/current")
REVISIONS = ("589",)                    # the snap this was tested with; any other one: stock pages
SOURCE_ID = "xubuntu-desktop"
STARTING = ("STARTING_UP", "CLOUD_INIT_WAIT", "EARLY_COMMANDS")
BUSY = ("RUNNING", "UU_RUNNING", "LATE_COMMANDS")
OVER = ("DONE", "ERROR", "EXITED")
MB = 1024 * 1024


class EngineError(Exception):
    """The engine did not answer the way we know."""


class ApiError(EngineError):
    def __init__(self, status, title, msg, code=None):
        super().__init__("%s %s %s" % (status, title or "", msg or ""))
        self.status, self.title, self.msg, self.code = status, title, msg, code


class _Conn(http.client.HTTPConnection):
    def __init__(self, path, timeout):
        super().__init__("localhost", timeout=timeout)
        self._path = path

    def connect(self):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(self.timeout)
        s.connect(self._path)
        self.sock = s


_loglock = threading.Lock()


def log(text):
    d = os.environ.get("XDG_RUNTIME_DIR")
    if not d:
        return
    try:
        with _loglock:
            fd = os.open(os.path.join(d, "paneless-setup-wizard.log"),
                         os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "a") as f:
                f.write("%s %s\n" % (time.strftime("%H:%M:%S"), text))
    except OSError:
        pass


def call(method, path, query=None, body=None, has_body=False, timeout=60):
    """One request. Values in the address are JSON, as the server wants them."""
    url = path
    if query:
        url += "?" + urllib.parse.urlencode({k: json.dumps(v) for k, v in query.items()})
    data = json.dumps(body).encode() if has_body else None
    c = _Conn(SOCKET, timeout)
    try:
        c.request(method, url, body=data, headers={"Content-Type": "application/json"} if has_body else {})
        r = c.getresponse()
        raw = r.read()
    except (OSError, http.client.HTTPException) as e:
        log("%s %s -> %s" % (method, path, type(e).__name__))
        raise EngineError("%s %s: %s" % (method, path, e)) from e
    finally:
        c.close()
    if path != "/meta/status" or r.status != 200:
        log("%s %s -> %s" % (method, path, r.status))

    def head(n):
        v = r.getheader(n)
        try:
            v = json.loads(v) if v else None
        except ValueError:
            pass
        return v if v is None or isinstance(v, str) else json.dumps(v)
    if r.status != 200:
        raise ApiError(r.status, head("x-error-title") or head("x-error-type"), head("x-error-msg"), head("x-error-code"))
    try:
        return json.loads(raw) if raw else None
    except ValueError as e:
        raise EngineError("%s %s: not JSON" % (method, path)) from e


# ---- password -------------------------------------------------------------------------------------------------
def crypt_sha512(password):
    """$6$ + 16 random characters, 5000 rounds: what the stock front end makes. Never leaves this process."""
    abc = "./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    salt = "$6$" + "".join(secrets.choice(abc) for _ in range(16))
    try:
        lib = ctypes.CDLL("libcrypt.so.1")
        lib.crypt.restype = ctypes.c_char_p
        lib.crypt.argtypes = (ctypes.c_char_p, ctypes.c_char_p)
        h = (lib.crypt(password.encode(), salt.encode()) or b"").decode()
    except (OSError, AttributeError) as e:
        raise EngineError("crypt: %s" % type(e).__name__) from None
    if not re.fullmatch(re.escape(salt) + r"\$[./0-9A-Za-z]{86}", h):
        raise EngineError("crypt: unexpected result")
    return h


# ---- disks ----------------------------------------------------------------------------------------------------
def lsblk():
    """The kernel's own list of disks, to check the engine's against. {path: node}"""
    try:
        out = subprocess.run(["lsblk", "-J", "-b", "-o", "NAME,PATH,SIZE,MODEL,SERIAL,FSTYPE,LABEL,MOUNTPOINTS,RO,RM,TRAN,TYPE"],
                             capture_output=True, text=True, timeout=30, env=dict(os.environ, LC_ALL="C.UTF-8")).stdout
        return {n["path"]: n for n in json.loads(out)["blockdevices"]}
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
        raise EngineError("lsblk: %s" % type(e).__name__) from e


def walk(node):
    yield node
    for c in node.get("children") or []:
        yield from walk(c)


class Disk:
    """One disk as the wizard shows it. `why` is None when Setup may use it, else the reason why not."""

    def __init__(self, number, d, target, node):
        self.number, self.raw, self.node = number, d, node
        self.id, self.path, self.size = d["id"], d["path"], d["size"]
        self.model = (node or {}).get("model") or d.get("model") or ""
        self.model = re.sub(r"[_\s]+", " ", self.model).strip()
        self.serial = (node or {}).get("serial") or ""
        self.start_medium = False
        self.why = self._why(d, target, node)

    def _why(self, d, target, node):
        if node is None or node.get("type") != "disk" or int(node["size"]) != d["size"]:
            return "unknown"
        nodes = list(walk(node))
        if any("/cdrom" in (n.get("mountpoints") or []) or n.get("fstype") == "iso9660" for n in nodes):
            self.start_medium = True
            return "start"
        if node.get("ro") in (True, "1", 1):
            return "readonly"
        if d.get("has_in_use_partition") or any(m for n in nodes for m in (n.get("mountpoints") or [])):
            return "inuse"
        if any(n.get("type") not in ("disk", "part") for n in nodes):
            return "group"
        if target is None or not d.get("ok_for_guided"):
            return "small" if target is None or not target.get("allowed") else "unknown"
        if "DIRECT" not in target["allowed"]:
            reasons = [x.get("reason") for x in target.get("disallowed") or [] if x.get("capability") == "DIRECT"]
            return "small" if reasons == ["TOO_SMALL"] or not target["allowed"] else "unknown"
        return None

    @property
    def usable(self):
        return self.why is None

    @property
    def mb(self):
        return self.size // MB

    def contents(self):
        """[(what, size in MB)] for the list, in disk order."""
        out = []
        kids = {n["path"]: n for n in walk(self.node)} if self.node else {}
        n = 0
        for p in self.raw.get("partitions") or []:
            if p.get("$type") == "Gap":
                if p["size"] >= 8 * MB:
                    out.append(("Unpartitioned space", p["size"] // MB))
                continue
            n += 1
            k = kids.get(p.get("path")) or {}
            fs = {"ntfs": "NTFS", "vfat": "FAT32", "fat32": "FAT32", "fat16": "FAT", "exfat": "exFAT", "BitLocker": "BitLocker",
                  "swap": "page file"}.get(k.get("fstype") or p.get("format") or "", (k.get("fstype") or p.get("format") or "").upper())
            what = "Partition %d" % n
            if fs:
                what += "  " + fs
            if k.get("label"):
                what += "  (%s)" % k["label"]
            o = p.get("os") or {}
            if o:
                name = o.get("long") or o.get("label") or ""
                if not name or re.search(r"linux|ubuntu|gnu", name, re.I):
                    name = "another operating system"
                what += "  -  " + name
            out.append((what, p["size"] // MB))
        if not n and self.node and self.node.get("fstype"):
            out = [("%s  (%s)" % (self.node["fstype"].upper(), self.node.get("label") or "no name"), self.mb)]
        return out

    def same_hardware(self, node):
        return bool(node) and int(node["size"]) == self.size and (node.get("model") or "") == ((self.node or {}).get("model") or "") \
            and (node.get("serial") or "") == ((self.node or {}).get("serial") or "") and node.get("type") == "disk"


def verify_plan(before, after, guided, disk):
    """The server's plan must be: exactly this disk erased, one start partition and one system partition on it,
    every other disk exactly as it was. Returns the planned partitions; raises EngineError otherwise."""
    def need(ok, what):
        if not ok:
            raise EngineError("storage plan: " + what)
    for r, n in ((before, "before"), (after, "after")):
        need(r.get("status") == "DONE" and not r.get("error_report"), n + " not ready")
    need(after.get("need_root") is False and after.get("need_boot") is False, "incomplete")
    conf = guided.get("configured") or {}
    t = conf.get("target") or {}
    need(conf.get("capability") == "DIRECT" and t.get("$type") == "GuidedStorageTargetReformat" and t.get("disk_id") == disk.id,
         "another target is configured")
    need(not conf.get("password") and not conf.get("reset_partition"), "unexpected options")
    old, new = {d["id"]: d for d in before["disks"]}, {d["id"]: d for d in after["disks"]}
    need(len(old) == len(before["disks"]) and len(new) == len(after["disks"]) and set(old) == set(new), "other disks appeared")
    need(disk.id in new, "the disk is gone")
    for i, d in old.items():
        need(d.get("preserve") is True, "something was planned before")
        if i != disk.id:
            need(new[i] == d, "another disk would be changed")
    o, d = old[disk.id], new[disk.id]
    for k in ("path", "size", "model", "vendor", "type", "label"):
        need(o.get(k) == d.get(k) == disk.raw.get(k), "the disk is a different one (%s)" % k)
    need(not d.get("has_in_use_partition"), "the disk is in use")
    need(d.get("preserve") is False and d.get("ptable") == "gpt", "unexpected partition table")
    parts = [p for p in d["partitions"] if p.get("$type") == "Partition"]
    gaps = [p for p in d["partitions"] if p.get("$type") == "Gap"]
    need(len(parts) + len(gaps) == len(d["partitions"]) and len(parts) == 2, "unexpected partitions")
    need(sum(g["size"] for g in gaps) < 16 * MB, "space would be left out")
    for p in parts:
        need(p.get("preserve") is False and p.get("wipe") == "superblock" and not p.get("resize") and not p.get("is_in_use")
             and p.get("effectively_encrypted") is False and p.get("mount") == p.get("effective_mount")
             and p.get("format") == p.get("effective_format"), "unexpected partition")
        need(re.fullmatch(re.escape(disk.path) + r"p?%d" % p["number"], p.get("path") or ""), "unexpected partition name")
    boot, root = sorted(parts, key=lambda p: p["offset"])
    need(boot.get("boot") is True and boot.get("grub_device") is True and boot["mount"] == "/boot/efi" and boot["format"] == "fat32",
         "unexpected start partition")
    need(root["mount"] == "/" and root["format"] == "ext4" and not root.get("boot"), "unexpected system partition")
    need(boot["size"] < 3 * 1024 * MB and boot["size"] + root["size"] > d["size"] - 32 * MB, "unexpected sizes")
    return [boot, root]


# ---- the conversation ----------------------------------------------------------------------------------------
class Engine:
    def __init__(self):
        self.touched = False            # something was sent: a fallback needs a fresh server first
        self.confirmed = False
        self.disk = None
        self.plan = None
        self.before = None
        self.server = None              # its log name carries its process number
        self.min_size = 0

    def post(self, path, query=None, **kw):
        self.touched = True
        return call("POST", path, query, **kw)

    def status(self, cur=None, timeout=60):
        s = call("GET", "/meta/status", {"cur": cur} if cur else None, timeout=timeout)
        if not isinstance(s, dict) or "state" not in s:
            raise EngineError("status: unknown answer")
        return s

    def wait_ready(self, seconds=120, other_than=None):
        """Waits for the server; returns its status once it has finished starting. Early in the try-out session it
        waits for the rest of the system itself (CLOUD_INIT_WAIT): that is no error, so it gets ten minutes."""
        begin, last = time.monotonic(), None
        while time.monotonic() < begin + seconds:
            try:
                s = self.status(timeout=10)
                if s["log_syslog_id"] != other_than:
                    if s["state"] not in STARTING:
                        self.server = s["log_syslog_id"]
                        return s
                    seconds = max(seconds, 600)
            except EngineError as e:
                last = e
            time.sleep(0.5)
        raise EngineError("the engine did not start (%s)" % last)

    def restart_server(self, wait=True):
        """A server without any of our answers: it ends itself and systemd starts a new one."""
        if self.confirmed:
            return
        old = self.server
        try:
            call("POST", "/meta/restart", timeout=10)
        except EngineError:
            pass                        # it goes away in the middle of the answer
        self.touched = False
        self.disk = self.plan = self.before = None
        if wait:
            self.wait_ready(90, other_than=old)

    def check_version(self):
        try:
            rev = os.path.basename(os.readlink(SNAP))
        except OSError as e:
            raise EngineError("installer: %s" % e) from e
        if rev not in REVISIONS:
            raise EngineError("installer revision %s is not known" % rev)
        if not os.path.isdir("/sys/firmware/efi") and not os.environ.get("PANELESS_SETUP_SOCKET"):
            raise EngineError("not started by UEFI firmware")

    def prepare(self):
        """Everything the stock front end does before its first question. Returns "ready" or "running" (an
        installation is already under way: only its progress can be shown)."""
        self.check_version()
        s = self.wait_ready()
        if s["state"] in BUSY:
            self.confirmed = True
            return "running"
        if s["state"] in OVER or s["state"] == "NEEDS_CONFIRMATION":
            self.restart_server()
            s = self.status()
        if s["state"] != "WAITING" or s.get("interactive") is not True:
            raise EngineError("engine state %s" % s["state"])
        # as the stock launcher does: no automatic mounting while Setup looks at the disks
        try:
            subprocess.run(["sudo", "-n", "systemctl", "start", "udisks2-inhibit.service"], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        except (OSError, subprocess.SubprocessError):
            pass
        self.post("/meta/client_variant", {"variant": "desktop"})
        self.post("/meta/mark_configured", {"endpoint_names": ["mirror", "proxy", "ssh", "snaplist", "ubuntu_pro"]})
        if call("GET", "/meta/interactive_sections") is not None:
            raise EngineError("an automatic installation is set up")
        if call("GET", "/storage/has_rst") is not False:
            raise EngineError("RST is on")
        src = call("GET", "/source")
        ids = {x["id"]: x for x in src["sources"]}
        if SOURCE_ID not in ids or ids[SOURCE_ID].get("variant") != "desktop":
            raise EngineError("unknown source")
        self.post("/source", {"source_id": SOURCE_ID, "search_drivers": False})
        self.post("/drivers", body={"install": False}, has_body=True)
        self.post("/codecs", body={"install": False}, has_body=True)
        return "ready"

    # -- regional settings
    def locale(self):
        v = call("GET", "/locale")
        return v if isinstance(v, str) and v else "en_US.UTF-8"

    def keyboards(self):
        k = call("GET", "/keyboard", timeout=60)
        if not k.get("layouts"):
            raise EngineError("no keyboard layouts")
        return k["setting"], k["layouts"]

    def set_region(self, locale, layout, variant, user):
        self.post("/locale", body=locale, has_body=True)
        toggle = None
        if call("GET", "/keyboard/needs_toggle", {"layout_code": layout, "variant_code": variant}):
            toggle = "alt_shift_toggle"     # Left Alt+Shift, as in Windows
        ks = {"layout": layout, "variant": variant, "toggle": toggle}
        try:
            self.post("/keyboard/input_source", {"user": user}, body=ks, has_body=True)
        except ApiError:
            pass                            # only this try-out session's own setting; setxkbmap below does it here
        self.post("/keyboard", body=ks, has_body=True)
        # the password is typed with the chosen keyboard
        cmd = ["setxkbmap", "-option", "", "-layout", ("us," + layout) if toggle else layout,
               "-variant", ("," + variant) if toggle else variant]
        if toggle:
            cmd += ["-option", "grp:" + toggle]
        try:
            subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass

    # -- who and when
    def check_username(self, name):
        return call("GET", "/identity/validate_username", {"username": name})

    def set_identity(self, realname, username, password, hostname):
        crypted = crypt_sha512(password)
        self.post("/meta/mark_configured", {"endpoint_names": ["active_directory"]})
        self.post("/identity", body={"realname": realname, "username": username, "crypted_password": crypted,
                                     "hostname": hostname}, has_body=True)
        got = call("GET", "/identity")
        if got.get("username") != username or got.get("hostname") != hostname:
            raise EngineError("the account was not taken over")

    def timezone(self):
        t = call("GET", "/timezone", timeout=30)
        return t.get("timezone") or ""

    def set_timezone(self, tz):
        self.post("/timezone", {"tz": tz})
        if self.timezone() != tz:
            raise EngineError("the time zone was not taken over")

    # -- disks
    def disks(self):
        """Forgets any plan and lists the disks (the start stick comes with start_medium set)."""
        if self.plan:
            self.post("/storage/v2/reset")
            self.plan = self.disk = None
        if call("GET", "/storage/has_bitlocker") != []:
            raise EngineError("BitLocker")
        b = call("GET", "/storage/v2", {"wait": True}, timeout=180)
        g = call("GET", "/storage/v2/guided", {"wait": True}, timeout=180)
        if b.get("status") != "DONE" or b.get("error_report") or g.get("status") != "DONE" or g.get("error_report") or g.get("configured"):
            raise EngineError("the disks could not be read")
        self.min_size = b.get("install_minimum_size") or 0
        targets = {t["disk_id"]: t for t in g["targets"] if t.get("$type") == "GuidedStorageTargetReformat"}
        blk = lsblk()
        self.before = b
        return [Disk(i, d, targets.get(d["id"]), blk.get(d["path"])) for i, d in enumerate(b["disks"])]

    def make_plan(self, disk):
        """Asks the server for its plan for this disk and checks it. Nothing is written yet."""
        if not disk.usable:
            raise EngineError("this disk cannot be used")
        now = lsblk()
        if not disk.same_hardware(now.get(disk.path)):
            raise EngineError("the disk has changed")
        self.post("/storage/v2/reset")
        before = call("GET", "/storage/v2", {"wait": True}, timeout=180)
        if before != self.before:
            raise EngineError("the disks have changed")
        g = call("GET", "/storage/v2/guided", {"wait": True}, timeout=180)
        t = [t for t in g["targets"] if t.get("$type") == "GuidedStorageTargetReformat" and t["disk_id"] == disk.id]
        if len(t) != 1 or "DIRECT" not in t[0]["allowed"]:
            raise EngineError("this disk is not offered any more")
        self.plan, self.disk = [], disk         # from here on disks() has something to forget
        self.post("/storage/v2/guided", body={
            "target": t[0], "capability": "DIRECT", "password": None, "pin": None, "recovery_key": None,
            "sizing_policy": "ALL", "reset_partition": False, "reset_partition_size": None}, has_body=True)
        self.post("/storage/v2")
        self.plan = self._checked(disk)
        return self.plan

    def _checked(self, disk):
        after = call("GET", "/storage/v2", {"wait": True}, timeout=60)
        guided = call("GET", "/storage/v2/guided", {"wait": True}, timeout=60)
        plan = verify_plan(self.before, after, guided, disk)
        node = lsblk().get(disk.path)
        if not disk.same_hardware(node) or Disk(disk.number, disk.raw, {"allowed": ["DIRECT"]}, node).why:
            raise EngineError("the disk has changed")
        return plan

    def confirm(self):
        """The point of no return. Raises EngineError as long as nothing was written."""
        if not self.plan or self._checked(self.disk) != self.plan:
            raise EngineError("storage plan: not the one that was shown")
        s = self.status()
        if s["log_syslog_id"] != self.server or s["state"] != "WAITING":
            raise EngineError("engine state %s" % s["state"])
        try:
            with open("/tmp/bootstrap-postinst.conf", "x"):      # the stock front end leaves this empty too
                pass
        except OSError:
            pass
        self.post("/meta/mark_configured", {"endpoint_names": ["network"]})
        end = time.monotonic() + 60
        while s["state"] != "NEEDS_CONFIRMATION":
            if s["state"] != "WAITING" or time.monotonic() > end:
                raise EngineError("engine state %s" % s["state"])
            time.sleep(0.2)
            s = self.status()
        if self._checked(self.disk) != self.plan:
            raise EngineError("storage plan: not the one that was shown")
        self.confirmed = True           # from the moment the word is sent, there is no way back to the stock pages
        log("confirmed")
        self.post("/meta/confirm", {"tty": "/dev/tty1"})

    def reboot(self):
        self.post("/shutdown", {"mode": "REBOOT", "immediate": False}, timeout=120)


# ---- progress ------------------------------------------------------------------------------------------------
class Progress(threading.Thread):
    """Follows the installation. phase: 'prepare', 'copy', 'components', 'settings', 'updates', 'cleanup',
    'done' or 'error'. Only the server's own DONE makes 'done'. copied() is measured, not guessed."""

    def __init__(self, engine, changed):
        super().__init__(daemon=True)
        self.e, self.changed = engine, changed
        self.phase, self.text, self.error = "prepare", "", ""
        self.updates = False
        self._files = 0
        self._proc = None

    def files(self):
        """How many files the source holds: the counts in the heads of its layers (squashfs), as named by the disc."""
        n, name = 0, None
        with open("/cdrom/casper/install-sources.yaml") as f:
            name = re.search(r"^  path: ([\w.]+)\.squashfs$", f.read(), re.M).group(1).split(".")
        for i in range(len(name)):
            with open("/cdrom/casper/%s.squashfs" % ".".join(name[:i + 1]), "rb") as f:
                h = f.read(8)
            if h[:4] != b"hsqs":
                raise ValueError("not a squashfs")
            n += struct.unpack("<I", h[4:])[0]
        return n

    def copied(self):
        """0..1: files that are on the new disk / files to copy. None when it cannot be told."""
        try:
            if not self._files:
                self._files = self.files()
            if not os.path.ismount("/target"):
                return None
            v = os.statvfs("/target")
            return max(0.0, min(0.99, (v.f_files - v.f_ffree) / self._files))
        except (OSError, ValueError, AttributeError, ZeroDivisionError):
            return None

    ORDER = ("prepare", "copy", "components", "settings", "updates", "cleanup")

    def go(self, phase):
        if phase in self.ORDER and self.phase in self.ORDER and self.ORDER.index(phase) <= self.ORDER.index(self.phase):
            return
        self.phase = phase
        log("phase " + phase)
        self.changed()

    def events(self, ident):
        """The server's own messages, for the text under the bar and to tell the phases apart."""
        try:
            self._proc = subprocess.Popen(["journalctl", "-f", "-n", "200", "-o", "json", "-t", ident], stdin=subprocess.DEVNULL,
                                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        except OSError:
            return
        for line in self._proc.stdout:
            try:
                m = json.loads(line)
                msg, kind = str(m.get("MESSAGE") or ""), m.get("SUBIQUITY_EVENT_TYPE") or m.get("CURTIN_EVENT_TYPE")
            except ValueError:
                continue
            if kind != "start":
                continue
            if "curtin install extract step" in msg:
                self.go("copy")
            elif "curtin install curthooks step" in msg:
                self.go("components")
            elif "final system configuration" in msg:
                self.go("settings")
            t = describe(msg)
            if t and t != self.text:
                self.text = t
                self.changed()

    def fail(self, text):
        self.error, self.phase = text, "error"
        self.changed()

    def run(self):
        ident, cur, lost, started, t0 = None, None, None, False, time.monotonic()
        while True:
            try:
                s = self.e.status(cur, timeout=600 if cur else 30)
                lost = None
            except ApiError as e:
                return self.fail("The installation engine reported an error: %s" % e)
            except EngineError as e:
                if isinstance(e.__cause__, TimeoutError):
                    continue            # nothing new for ten minutes: ask again
                lost = lost or time.monotonic()
                if time.monotonic() - lost > 60:
                    return self.fail("Setup lost the connection to the installation engine.")
                time.sleep(1)
                continue
            if self.e.server and s["log_syslog_id"] != self.e.server:
                return self.fail("The installation engine stopped and was started again. The installation was not finished.")
            self.e.server = s["log_syslog_id"]
            if ident is None:
                ident = s["event_syslog_id"]
                threading.Thread(target=self.events, args=(ident,), daemon=True).start()
            st = s["state"]
            started = started or st in BUSY + OVER
            if not started:             # the word may not have arrived: do not wait for ever
                if time.monotonic() - t0 > 60:
                    return self.fail("The installation did not start.")
                time.sleep(1)
                continue
            if st == cur:
                time.sleep(1)
            cur = st
            log("state " + st)
            if st == "DONE":
                self.phase = "done"
                self.changed()
                return None
            if s.get("nonreportable_error") or s.get("error") or st in ("ERROR", "EXITED"):
                ne, er = s.get("nonreportable_error") or {}, s.get("error") or {}
                what = ne.get("message") or er.get("kind") and self.kind(er["kind"]) or "The installation engine stopped."
                step = self.text.rstrip(".")
                return self.fail(what + "  (%s%s)" % (er.get("kind") or ne.get("cause") or st, step and ", during: " + step))
            if st == "UU_RUNNING":
                self.updates = True
                self.go("updates")
            elif st == "LATE_COMMANDS":
                self.go("cleanup")

    @staticmethod
    def kind(k):
        return {"INSTALL_FAIL": "Setup could not finish installing the files.", "DISK_PROBE_FAIL": "Setup could not read the disks.",
                "BLOCK_PROBE_FAIL": "Setup could not read the disks.", "UNKNOWN": "An unknown error occurred."
                }.get(k, "The installation engine reported: %s" % k.replace("_", " ").lower())

    def stop(self):
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()


WORDS = [                               # the engine's messages in Setup's words; anything else is not shown
    ("curtin install partitioning step", "Preparing the disk..."),
    ("curtin install extract step", "Copying files..."),
    ("configuring apt", "Preparing the installation..."),
    ("installing missing packages", "Installing startup components..."),
    ("installing kernel", "Installing system components..."),
    ("setting up swap", "Setting up virtual memory..."),
    ("writing etc/fstab", "Saving disk settings..."),
    ("updating packages on target system", "Installing components..."),
    ("final kernel configuration", "Registering system components..."),
    ("configuring target system bootloader", "Setting up startup..."),
    ("installing grub to target devices", "Setting up startup..."),
    ("final system configuration", "Saving settings..."),
    ("calculating extra packages to install", "Installing additional components..."),
    ("restoring apt configuration", "Saving settings..."),
    ("downloading and installing", "Downloading and installing updates..."),
]


def describe(msg):
    return next((t for k, t in WORDS if k in msg), None)


# ---- tables for the pages -----------------------------------------------------------------------------------
def locale_names():
    """{'en_US.UTF-8': 'English (United States)'} from the C library's own list."""
    out = {}
    try:
        with open("/usr/share/i18n/SUPPORTED") as f:
            lines = f.read().splitlines()
    except OSError:
        return {"en_US.UTF-8": "English (United States)"}
    for line in lines:
        p = line.split()
        if len(p) != 2 or p[1] != "UTF-8" or "@" in p[0] or not p[0].endswith(".UTF-8"):
            continue
        lang = terr = ""
        try:
            with open("/usr/share/i18n/locales/" + p[0].split(".")[0], encoding="utf-8", errors="replace") as f:
                for _i, l in zip(range(120), f):
                    m = re.match(r'\s*(language|territory)\s+"([^"]*)"', l)
                    if m:
                        if m.group(1) == "language":
                            lang = m.group(2)
                        else:
                            terr = m.group(2)
        except OSError:
            continue
        if lang:
            lang = re.sub(r"^(American|British|Australian|Canadian) ", "", lang)
            terr = {"USA": "United States", "United States of America": "United States"}.get(terr, terr)
            out[p[0]] = "%s (%s)" % (lang, terr) if terr else lang
    out.setdefault("en_US.UTF-8", "English (United States)")
    return out


def time_zones(path="/usr/share/paneless/cpl2/timezones.tsv"):
    """[(text, zone)] in Windows 2000's order."""
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if not line.startswith("#") and len(p) >= 6 and os.path.exists("/usr/share/zoneinfo/" + p[5]):
                out.append((p[2], p[5]))
    return out
