"""Speech for Narrator: speech-dispatcher's own text protocol (SSIP) over its socket, so nothing but the speech service is needed.
The service is started if it is not running and uses the sound server like any other program; its volume only goes down from 100 %."""
import os
import socket
import subprocess
import time


class NoSpeech(Exception):
    pass


class Speech:
    def __init__(self):
        self.s = None
        self.log = os.environ.get("PANELESS_NARRATOR_LOG")       # tests only: what was said
        self.path = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid()), "speech-dispatcher", "speechd.sock")
        self.want = {}
        self.connect()

    def connect(self):
        for i in range(30):
            s = socket.socket(socket.AF_UNIX)
            s.settimeout(3)
            try:
                s.connect(self.path)
                break
            except OSError:
                s.close()
                if i == 0:
                    try:
                        subprocess.run(["speech-dispatcher", "--spawn"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8)
                    except (OSError, subprocess.TimeoutExpired):
                        raise NoSpeech
                time.sleep(.1)
        else:
            raise NoSpeech
        self.s, self.buf = s, b""
        s.settimeout(20)                # systemd holds the socket: the first answer waits until the service has read the disk
        self.cmd("SET self CLIENT_NAME %s:narrator:main" % (os.environ.get("USER") or "user"))
        s.settimeout(3)
        for k, v in self.want.items():
            self.cmd("SET self %s %s" % (k, v))

    def answer(self):
        out = []
        while True:
            while b"\r\n" not in self.buf:
                d = self.s.recv(65536)
                if not d:
                    raise OSError("closed")
                self.buf += d
            l, self.buf = self.buf.split(b"\r\n", 1)
            l = l.decode("utf-8", "replace")
            out.append(l[4:])
            if l[3:4] != "-":
                return l[:1] == "2", out[:-1]

    def cmd(self, c):
        self.s.sendall(c.encode("utf-8") + b"\r\n")
        return self.answer()

    def ask(self, c):
        """One command; a service that was restarted is found again."""
        for again in (True, False):
            try:
                return self.cmd(c)
            except OSError:
                if not again:
                    return False, []
                try:
                    self.connect()
                except (NoSpeech, OSError):
                    return False, []

    def set(self, k, v):
        self.want[k] = v
        return self.ask("SET self %s %s" % (k, v))[0]

    def say(self, text, stop=True):
        text = " ".join(text.split())
        if not text:
            return
        if self.log:
            with open(self.log, "a") as f:
                f.write(text + "\n")
        if stop:
            self.ask("CANCEL self")
        if self.ask("SPEAK")[0]:
            self.ask(("." if text.startswith(".") else "") + text[:2000] + "\r\n.")

    def quiet(self):
        self.ask("CANCEL self")

    def voices(self):
        """[(module, voice, language)] of every speech engine that is installed."""
        ok, mods = self.ask("LIST OUTPUT_MODULES")
        out = []
        for m in mods if ok else ():
            if m in ("dummy", "generic") or m.endswith("-generic") or not self.ask("SET self OUTPUT_MODULE " + m)[0]:
                continue
            ok, v = self.ask("LIST SYNTHESIS_VOICES")
            v = [(l.split("\t") + ["", "", ""])[:3] for l in v] if ok else []
            out += [(m, n, l) for n, l, variant in v if variant in ("", "none")]     # eSpeak lists each voice again with a hundred variants
        if "OUTPUT_MODULE" in self.want:
            self.set("OUTPUT_MODULE", self.want["OUTPUT_MODULE"])
        return out
