"""One QEMU/KVM machine that boots the ISO read-only, driven over QMP. Everything private is in one folder."""
import json, os, select, shutil, signal, socket, subprocess, time
from PIL import Image
import guest

OVMF = [("/usr/share/edk2/x64/OVMF_CODE.4m.fd", "/usr/share/edk2/x64/OVMF_VARS.4m.fd"),
        ("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_VARS_4M.fd"),
        ("/usr/share/edk2/ovmf/OVMF_CODE.fd", "/usr/share/edk2/ovmf/OVMF_VARS.fd")]

_PLAIN = {" ": "spc", "-": "minus", ".": "dot", "/": "slash", "\n": "ret", "=": "equal", "'": "apostrophe", ",": "comma",
          ";": "semicolon", "[": "bracket_left", "]": "bracket_right", "\\": "backslash", "`": "grave_accent"}
_SHIFT = {"_": "minus", ":": "semicolon", "|": "backslash", ">": "dot", "<": "comma", "~": "grave_accent",
          '"': "apostrophe", "+": "equal", "?": "slash", "{": "bracket_left", "}": "bracket_right", "!": "1", "@": "2",
          "#": "3", "$": "4", "%": "5", "^": "6", "&": "7", "*": "8", "(": "9", ")": "0"}


def keys_for(ch):
    if ch in _PLAIN:
        return [_PLAIN[ch]]
    if ch in _SHIFT:
        return ["shift", _SHIFT[ch]]
    if ch.isascii() and ch.isalnum():
        return ["shift", ch.lower()] if ch.isupper() else [ch]
    raise ValueError("no key for %r" % ch)


class QmpError(Exception):
    pass


class Qmp:
    def __init__(self, path):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(path)
        self.buf, self.events, self.gone = b"", [], False
        self._msg(10)                                  # greeting
        self.cmd("qmp_capabilities")

    def _msg(self, timeout):
        end = time.monotonic() + timeout
        while b"\n" not in self.buf:
            left = end - time.monotonic()
            if left <= 0 or not select.select([self.s], [], [], left)[0]:
                return None
            try:
                d = self.s.recv(65536)
            except ConnectionError:
                d = b""
            if not d:
                self.gone = True
                return None
            self.buf += d
        line, self.buf = self.buf.split(b"\n", 1)
        return json.loads(line)

    def cmd(self, name, timeout=60, **args):
        if self.gone:
            raise QmpError("the machine is gone")
        try:
            self.s.sendall(json.dumps({"execute": name, **({"arguments": args} if args else {})}).encode() + b"\n")
        except OSError as e:
            self.gone = True
            raise QmpError(str(e))
        end = time.monotonic() + timeout
        while True:
            m = self._msg(max(0, end - time.monotonic()))
            if m is None:
                raise QmpError("no answer to " + name)
            if "event" in m:
                self.events.append(m)
            elif "error" in m:
                raise QmpError("%s: %s" % (name, m["error"].get("desc")))
            else:
                return m.get("return")

    def pump(self, timeout):
        m = self._msg(timeout) if not self.gone else None
        if m and "event" in m:
            self.events.append(m)
        return m

    def event(self, name):
        return next((e for e in self.events if e["event"] == name), None)


class Machine:
    def __init__(self, iso, folder, vnc, memory, size, cpus=4, scale=None):
        self.dir, self.size, self.proc, self.qmp, self.guest = folder, size, None, None, None
        code, vars_ = next(((c, v) for c, v in OVMF if os.path.exists(c) and os.path.exists(v)), (None, None))
        if not code:
            raise RuntimeError("OVMF firmware not found")
        self.vars = vars_
        d = folder
        esc = lambda p: p.replace(",", ",,")
        self.argv = [
            "qemu-system-x86_64", "-name", "paneless-smoke", "-machine", "q35,accel=kvm", "-cpu", "host", "-smp", str(cpus),
            "-m", str(memory), "-drive", "if=pflash,format=raw,readonly=on,file=" + code,
            "-drive", "if=pflash,format=raw,file=" + esc(d + "/OVMF_VARS.fd"),
            "-drive", "file=%s,media=cdrom,readonly=on,format=raw" % esc(iso),
            "-vga", "none", "-device", "VGA,xres=%d,yres=%d,vgamem_mb=64,edid=on" % size,
            "-device", "qemu-xhci", "-device", "usb-tablet", "-device", "usb-kbd",
            "-netdev", "user,id=n0", "-device", "virtio-net-pci,netdev=n0",
            "-audiodev", "none,id=a0", "-device", "ich9-intel-hda", "-device", "hda-output,audiodev=a0",
            "-device", "virtio-serial-pci", "-chardev", "socket,id=smoke,path=%s,server=on,wait=off" % esc(d + "/guest.sock"),
            "-device", "virtserialport,chardev=smoke,name=paneless.smoke",
            "-vnc", "127.0.0.1:%d" % vnc, "-qmp", "unix:%s,server=on,wait=off" % esc(d + "/qmp.sock"),
            "-display", "none", "-no-reboot"]
        self.creds = guest.credentials(scale)
        for i in range(len(self.creds)):
            self.argv += ["-smbios", "type=11,path=" + esc("%s/cred%d" % (d, i))]

    def start(self, slow=1.0):
        shutil.copyfile(self.vars, self.dir + "/OVMF_VARS.fd")
        for i, c in enumerate(self.creds):
            with open("%s/cred%d" % (self.dir, i), "w") as f:
                f.write(c)
        with open(self.dir + "/qemu.log", "w") as log:
            self.proc = subprocess.Popen(self.argv, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        end = time.monotonic() + 30
        while not (os.path.exists(self.dir + "/qmp.sock") and os.path.exists(self.dir + "/guest.sock")):
            if self.proc.poll() is not None or time.monotonic() > end:
                raise RuntimeError("QEMU did not start: " + open(self.dir + "/qemu.log").read()[-1500:])
            time.sleep(0.1)
        time.sleep(0.3)
        self.qmp = Qmp(self.dir + "/qmp.sock")
        self.guest = guest.Guest(self.dir + "/guest.sock", slow)

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        """Ends only the QEMU process started here."""
        if not self.running():
            return
        try:
            self.qmp.cmd("quit", timeout=5)
        except Exception:
            pass
        for sig in (None, signal.SIGTERM, signal.SIGKILL):
            if sig:
                self.proc.send_signal(sig)
            try:
                self.proc.wait(8)
                return
            except subprocess.TimeoutExpired:
                pass

    # ---- screen, keyboard, mouse --------------------------------------------------------------------------
    def screen(self, path=None):
        p = path or self.dir + "/screen.png"
        self.qmp.cmd("screendump", filename=p, format="png")
        with Image.open(p) as im:
            im = im.convert("RGB")
        self.size = im.size
        return im

    def key(self, *keys):
        self.qmp.cmd("send-key", keys=[{"type": "qcode", "data": k} for k in keys], **{"hold-time": 40})
        time.sleep(0.09)

    def type(self, text):
        for ch in text:
            self.key(*keys_for(ch))

    def move(self, x, y):
        w, h = self.size
        self.qmp.cmd("input-send-event", events=[
            {"type": "abs", "data": {"axis": "x", "value": min(32767, int((x + 0.5) * 32768 / w))}},
            {"type": "abs", "data": {"axis": "y", "value": min(32767, int((y + 0.5) * 32768 / h))}}])

    def _button(self, name, down):
        self.qmp.cmd("input-send-event", events=[{"type": "btn", "data": {"down": down, "button": name}}])

    def click(self, x, y, button="left", times=1):
        self.move(x, y)
        time.sleep(0.25)
        for _ in range(times):
            self._button(button, True)
            time.sleep(0.05)
            self._button(button, False)
            time.sleep(0.08)
