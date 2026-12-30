"""The sharing side: the helper that takes the pictures (xcap.py), who may control, and what goes to the others. Without windows: NetMeeting and Remote
Desktop Sharing both use it."""
import asyncio
import json
import os
import struct
import subprocess

HELPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xcap.py")


class Sharer:
    def __init__(self, phone, changed, listed=None, local=None, pointer=None):
        """changed(): what is shared or who controls is different now; listed(rows): programs; local(): the person here has taken control back"""
        self.phone, self.changed, self.listed, self.local, self.at = phone, changed, listed, local, pointer
        self.proc, self.clients, self.desktop, self.true = None, [], False, False
        self.withdraw = lambda: None                                    # called when control that was offered must not be taken any more
        self.allow, self.who = False, None                              # may others ask for control; who has it
        self.waiting, self.event, self.n = set(), None, 0
        self.f = 1                                                      # how many points of this screen make one of Windows 2000's

    # -- the helper
    def begin(self):
        if self.proc and self.proc.poll() is None:
            return
        env = dict(os.environ)
        env["GDK_BACKEND"] = "x11"
        self.proc = subprocess.Popen(["/usr/bin/python3", "-I", HELPER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env, close_fds=True)
        os.set_blocking(self.proc.stdin.fileno(), False)
        self.phone.net.go(self.pump(self.proc))

    def tell(self, h):
        if not self.proc or self.proc.poll() is not None:
            return
        j = json.dumps(h).encode()
        try:
            os.write(self.proc.stdin.fileno(), struct.pack(">IH", 2 + len(j), len(j)) + j)
        except BlockingIOError:                                         # it does not follow: better no sharing than one with half an order
            self.stop()
        except OSError:
            pass

    async def pump(self, proc):
        """runs in the network thread: pictures go straight on to the others"""
        loop, conf, post = asyncio.get_running_loop(), self.phone.conf, self.phone.post
        r = asyncio.StreamReader(limit=1 << 20)
        t, _ = await loop.connect_read_pipe(lambda: asyncio.StreamReaderProtocol(r), proc.stdout)
        self.event = asyncio.Event()
        try:
            while True:
                n, j = struct.unpack(">IH", await r.readexactly(6))
                raw = await r.readexactly(n - 2)
                h, blob = json.loads(raw[:j]), raw[j:]
                k = h["k"]
                if k == "list":
                    post(self.listed or (lambda _r: None), h["rows"])
                elif k == "local":
                    post(self.taken_back)
                elif k in ("wins", "tile", "shape", "ptr"):
                    if k == "ptr" and self.at:
                        post(self.at, h["x"], h["y"])
                    await conf.say_wait(dict(h, t="share"), blob)
                elif k == "end":
                    self.n += 1
                    self.waiting = set(conf.people)
                    self.event.clear()
                    await conf.say_wait({"t": "share", "k": "end", "n": self.n})
                    if self.waiting:
                        for _ in range(16):                             # the next picture when the others have this one
                            try:
                                await asyncio.wait_for(self.event.wait(), .25)
                                break
                            except asyncio.TimeoutError:
                                if proc.poll() is not None:             # nobody waits for a dead helper
                                    break
                    post(self.next, proc)
        except (asyncio.IncompleteReadError, OSError, ValueError, KeyError):
            pass
        finally:
            t.close()
            post(self.ended, proc)

    def next(self, proc):
        if proc is self.proc:
            self.tell({"c": "ack"})

    def ended(self, proc):
        if proc is self.proc:
            self.quit()
            if self.clients or self.desktop:
                self.stop()

    def acked(self, who):
        def run():
            self.waiting.discard(who)
            if not self.waiting and self.event:
                self.event.set()
        self.phone.net.do(run)

    def quit(self):
        p, self.proc = self.proc, None
        if p:
            try:
                p.stdin.close()
            except OSError:
                pass
            try:
                p.wait(1)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            if p.returncode:                                            # killed, or broken off: what it held down would stay down
                try:
                    subprocess.run(["/usr/bin/python3", "-I", HELPER, "--release"], timeout=5, env=dict(os.environ, GDK_BACKEND="x11"))
                except (OSError, subprocess.TimeoutExpired):
                    pass

    # -- what is shared
    def sharing(self):
        return self.desktop or bool(self.clients)

    def share(self, clients, desktop, true):
        self.withdraw()
        self.clients, self.desktop, self.true = list(clients), desktop, true
        if not self.sharing():
            return self.stop()
        if self.who:
            self.control(None)
        self.begin()
        self.tell({"c": "share", "clients": self.clients, "desktop": desktop, "true": true})
        self.state()

    def stop(self):
        was, self.clients, self.desktop = self.sharing(), [], False
        self.allow, self.who = False, None
        self.withdraw()
        self.quit()
        if was:
            self.phone.say({"t": "share", "k": "close"})
        self.changed()

    def full(self):
        """somebody new wants to see everything"""
        if self.sharing():
            self.tell({"c": "full"})
            self.state()

    def state(self):
        if self.sharing():
            self.phone.say({"t": "share", "k": "state", "desktop": self.desktop, "allow": self.allow, "who": self.who, "scale": self.f})
        self.changed()

    # -- control
    def control(self, who):
        """who: a person's number, or None"""
        if who and (not self.sharing() or who not in self.phone.conf.people):
            return
        self.who = who
        self.tell({"c": "control", "on": bool(who)})
        self.state()

    def set_allow(self, on):
        self.allow = on
        if not on:
            self.withdraw()
        if not on and self.who:
            return self.control(None)
        self.state()

    def taken_back(self):
        if self.who:
            self.who = None
            self.state()
            if self.local:
                self.local()

    def act(self, who, h):
        """a mouse or keyboard message; only of the one who has control"""
        if not who or who != self.who:
            return
        k = h["k"]
        if k == "mouse" and h.get("e") in ("move", "down", "up") and type(h.get("x")) is int and type(h.get("y")) is int and type(h.get("b", 0)) is int and 0 <= h.get("b", 0) <= 7:
            self.tell({"c": "mouse", "e": h["e"], "x": max(-1, min(99999, h["x"])), "y": max(-1, min(99999, h["y"])), "b": h.get("b", 0)})
        elif k == "key" and type(h.get("s")) is int and 0 < h["s"] < 1 << 29:
            self.tell({"c": "key", "s": h["s"], "d": bool(h.get("d"))})
        elif k == "raise" and type(h.get("w")) is int and 0 < h["w"] < 1 << 32:
            self.tell({"c": "raise", "w": h["w"]})
