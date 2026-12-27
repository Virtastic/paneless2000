"""The network thread: calls (sip.py) and data connections (link.py) in one asyncio loop, and the bridge to the window thread.

post(function, ...) runs something in the window thread; Net.do(function, ...) runs something here."""
import asyncio
import hashlib
import hmac
import re
import secrets
import socket
import ssl
import threading
import time
import traceback

from . import store
from .link import DATA_PORT, Conf
from .sip import Bad, Bucket, Call, Changed, Sip, clean, local_ip, uri_parts  # noqa: F401  (Bad, Changed, uri_parts: for the callers)

AUDIO = {"opus": ("96", "opus/48000/2"), "g722": ("9", "G722/8000"), "pcmu": ("0", "PCMU/8000"), "pcma": ("8", "PCMA/8000")}
VIDEO = {"h264": ("97", "H264/90000", "profile-level-id=42e01f;packetization-mode=1"), "vp8": ("98", "VP8/90000", "")}


def make_sdp(ip, audio=None, video=None, codecs=("opus", "g722", "pcmu", "pcma"), data=None, key="", videos=("h264", "vp8"), refused=()):
    """audio, video: our port or None (left out); data: (port, 'active' or 'passive'). refused: kinds the answer turns down (port 0)."""
    o = ["v=0", "o=- %d 1 IN IP4 %s" % (secrets.randbits(31), ip), "s=NetMeeting", "c=IN IP4 " + ip, "t=0 0"]

    def media(kind):
        if kind == "audio" and audio:
            o.append("m=audio %d RTP/AVP %s" % (audio, " ".join(AUDIO[c][0] for c in codecs)))
            o.extend("a=rtpmap:%s %s" % AUDIO[c] for c in codecs)
            o.extend(["a=ptime:20", "a=sendrecv"])
        elif kind == "video" and video:
            o.append("m=video %d RTP/AVP %s" % (video, " ".join(VIDEO[c][0] for c in videos)))
            for c in videos:
                o.append("a=rtpmap:%s %s" % VIDEO[c][:2])
                if VIDEO[c][2]:
                    o.append("a=fmtp:%s %s" % (VIDEO[c][0], VIDEO[c][2]))
            o.append("a=sendrecv")
        elif kind == "data" and data:
            o.extend(["m=application %d TCP/NETMEETING *" % data[0], "a=setup:" + data[1], "a=nm-key:" + key])
    for k in refused or ("audio", "video", "data"):
        if isinstance(k, str):
            media(k)
        else:
            o.append("m=%s 0 %s %s" % k)
    return ("\r\n".join(o) + "\r\n").encode()


def choose(sdp, kind, codecs):
    """(their address, port, codec, payload number) of the first codec both know, or None"""
    for m in sdp["media"]:
        if m["kind"] == kind and m["port"] and m["proto"] in ("RTP/AVP", "RTP/AVPF") and m["ip"]:
            for pt in m["fmt"]:
                name = m["maps"].get(pt, {"0": "PCMU/8000", "8": "PCMA/8000", "9": "G722/8000"}.get(pt, "")).lower().split("/")
                c = {"opus": "opus", "g722": "g722", "pcmu": "pcmu", "pcma": "pcma", "h264": "h264", "vp8": "vp8"}.get(name[0])
                if c in codecs and pt.isdigit() and int(pt) < 128 and not (c == "h264" and "packetization-mode=2" in m["attr"].get("fmtp:" + pt, "")):
                    return m["ip"], m["port"], c, int(pt)
    return None


def data_line(sdp):
    return next((m for m in sdp["media"] if m["kind"] == "application" and m["proto"] == "TCP/NETMEETING"), None)


def sockets():
    """a UDP socket on an even port, as RTP wants it"""
    for _ in range(40):
        p = 49152 + 2 * secrets.randbelow(8000)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.bind(("0.0.0.0", p))
            s.setblocking(False)
            return s, p
        except OSError:
            s.close()
    raise OSError("no port")


def resolve(name):
    """an address of this name: DNS and what the network's computers call themselves (.local)"""
    tries = [name] + ([name + ".local"] if "." not in name else [])
    for n in tries:
        try:
            return socket.getaddrinfo(n, None, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
        except (OSError, UnicodeError):
            pass
    return ""


def own_addresses():
    """every IPv4 address of this computer (About box, "You have called your own computer")"""
    import json
    import subprocess
    try:
        rows = json.loads(subprocess.run(["ip", "-j", "-4", "addr"], capture_output=True, timeout=5).stdout)
        return [a["local"] for r in rows for a in r.get("addr_info", ()) if a.get("family") == "inet" and not a["local"].startswith("127.")]
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return []


class Net(threading.Thread):
    def __init__(self, post, ui, me, name="", bind="0.0.0.0", ports=(5060, 5061, DATA_PORT)):
        """ui: object with on_<event> methods, called in the window thread"""
        super().__init__(daemon=True, name="netmeeting")
        self.post, self.ui, self.bind, self.ports = post, ui, bind, ports
        self.pem, self.print = store.certificate()
        self.loop = asyncio.new_event_loop()
        self.conf = Conf(me, self.event, self._message)
        self.sip = Sip(self.loop, self.event, self.pem, ports[0], ports[1], bind)
        self.sip.print, self.sip.name, self.sip.ended = self.print, name, self._call_over
        self.listener, self.expected, self.failed = None, {}, ""
        self.secret, self.used, self.guess = secrets.token_bytes(32), {}, {}
        self.first, self.again = Bucket(10, 1 / 30), Bucket(10, 1 / 60)   # wrong passwords from all strangers together
        self.ready = threading.Event()

    def run(self):
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self.sip.start())
        except OSError as e:
            self.failed = str(e)
            self.ready.set()
            return
        self.ready.set()
        try:
            self.loop.run_forever()
        finally:
            self.sip.stop()
            self.conf.reset()
            for t in asyncio.all_tasks(self.loop):
                t.cancel()
            self.loop.run_until_complete(asyncio.sleep(0.05))
            self.loop.close()

    def finish(self):
        """hang up everywhere and close every port"""
        def end():
            for c in list(self.sip.calls.values()):
                c.hangup()
            self.loop.call_later(0.2, self.loop.stop)
        if self.is_alive():
            self.do(end)
            self.join(3)

    def do(self, fn, *a, **k):
        def run():
            try:
                fn(*a, **k)
            except Exception:
                traceback.print_exc()
                for c in (getattr(fn, "__self__", None),) + a[:1]:
                    if isinstance(c, Call) and c.state == "incoming":   # a caller whom nobody can answer does not wait here
                        self.drop(c)
        if self.is_alive():
            self.loop.call_soon_threadsafe(run)

    def drop(self, call):
        """(network thread) an answer went wrong: this call ends, whatever state it is in"""
        try:
            call.reject(500) if call.state == "incoming" else call.hangup()
        except Exception:
            traceback.print_exc()
        call.over(500, "")

    def go(self, coro):
        if not self.is_alive() or self.loop.is_closed():
            return coro.close()
        return asyncio.run_coroutine_threadsafe(coro, self.loop)

    def event(self, name, *a):
        self.post(getattr(self.ui, "on_" + name, lambda *_: None), *a)

    def _message(self, link, sender, head, blob):
        def run():
            try:
                if not link.call.gone:                                  # the window has ended this call: what still waits here is not heard
                    self.ui.on_message(sender, head, blob)
            finally:
                self.do(link.done)
        self.post(run)

    def _call_over(self, call):
        """every call ends here, whoever ended it: nobody is expected for it any more, and its data line goes with it"""
        for k in [k for k, e in self.expected.items() if e[0] is call]:
            self._forget(k)
        self.conf.cut(call)

    def say(self, h, blob=b"", to=None):
        self.do(self.conf.say, h, blob, to)

    # -- the data connection of an accepted call: the called side listens for it, for this one call and for a few seconds
    async def listen(self, call, key, peer_ip):
        """port the caller may now connect to"""
        if self.listener is None:
            ctx = self.sip.server_ctx
            port = self.ports[2]
            for p in (port, 0):
                try:
                    a = await asyncio.start_server(self._plain, self.bind, p)
                    break
                except OSError:
                    if p == 0:
                        raise
            self.listener, self.data_port, self.data_ctx = a, a.sockets[0].getsockname()[1], ctx
        self.expected[key] = (call, peer_ip)
        self.loop.call_later(25, self._forget, key)
        return self.data_port

    def _forget(self, key):
        self.expected.pop(key, None)
        if not self.expected and self.listener:
            self.listener.close()                                       # nobody is expected: the port is closed again
            self.listener = None

    async def _plain(self, r, w):
        """the first line names the call this connection belongs to"""
        ip = w.get_extra_info("peername")[0]
        if not any(e[1] == ip for e in self.expected.values()):
            return w.close()
        secure = any(e[1] == ip and e[0].secure for e in self.expected.values())
        try:
            if secure:
                await w.start_tls(self.data_ctx, ssl_handshake_timeout=8)
            line = (await asyncio.wait_for(r.readuntil(b"\n"), 8)).decode("ascii", "replace").strip()
        except (OSError, ssl.SSLError, asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            return w.close()
        key = next((k for k, e in self.expected.items() if e[1] == ip and e[0].secure == secure and hmac.compare_digest("NM1 " + k, line)), None)
        if not key:
            return w.close()
        call = self.expected[key][0]
        self._forget(key)
        if call.state != "up":
            return w.close()
        await self.conf.run(call, r, w, True)

    async def connect(self, call, ip, port, key):
        """the calling side"""
        try:
            ctx = None
            if call.secure:
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
                ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            r, w = await asyncio.wait_for(asyncio.open_connection(ip, port), 10)
            if ctx:
                await w.start_tls(ctx, server_hostname="", ssl_handshake_timeout=8)
                got = hashlib.sha256(w.get_extra_info("ssl_object").getpeercert(True)).hexdigest()
                if got != call.print:                                   # another computer than the one that took the call
                    w.close()
                    return self.event("linkfailed", call)
            w.write(("NM1 %s\n" % key).encode())
        except (OSError, ssl.SSLError, asyncio.TimeoutError, ValueError):
            return self.event("linkfailed", call)
        await self.conf.run(call, r, w, False)

    # -- passwords of meetings and Remote Desktop Sharing: question and answer
    def question(self, ip, head=None):
        """A number that is good for one answer from this address within two minutes: time, chance, and our seal. Nothing is kept for it, so nobody can
        ask others' questions away"""
        head = head or "%08x%s" % (int(time.monotonic()), secrets.token_hex(4))
        return head + hmac.new(self.secret, ("%s|%s" % (head, ip)).encode(), "sha256").hexdigest()[:16]

    def ask_password(self, call, verifier, kind, name=""):
        """refuses the call and says how to answer"""
        call.reject(403, [("X-NetMeeting-Ask", "%s %s %s" % (kind, verifier["salt"], self.question(call.address))), ("X-NetMeeting-Name", clean(name))])

    def check_password(self, call, verifier, tickets=()):
        """True, False, None when the caller has not answered (or an old question), "wait" when there were too many wrong ones: then this one is not even
        looked at.

        Each address has five wrong ones, then one a minute. All strangers together have ten and then one in 30 seconds for addresses that were not wrong
        within the last hour, and ten and one a minute for the others: so a single computer that floods does not keep others out. Who has been let in once
        has a ticket: it opens nothing, but its owner has five tries of his own, whatever the strangers do."""
        a = call.invite.get("x-netmeeting-answer").split(" ")
        if len(a) != 2 or not re.fullmatch(r"[0-9a-f]{32}", a[0]):
            return None
        now = time.monotonic()
        self.used = {n: t for n, t in self.used.items() if now - t < 130}
        if a[0] in self.used or not 0 <= int(now) - int(a[0][:8], 16) <= 120 or not hmac.compare_digest(a[0], self.question(call.address, a[0][:16])):
            return None
        t = call.invite.get("x-netmeeting-ticket")
        whole = bool(re.fullmatch(r"[0-9a-f]{64}", a[1]) and re.fullmatch(r"([0-9a-f]{32})?", t))      # anything else is a wrong password
        call.known = whole and bool(t) and call.secure and any(hmac.compare_digest(hashlib.sha256(t.encode()).hexdigest(), str(k)) for k in tickets)
        who = "ticket " + t if call.known else call.address
        b = self.guess.pop(who, None) or Bucket(5, 1 / 60)
        self.guess[who] = b
        while len(self.guess) > 1000:
            self.guess.pop(next(iter(self.guess)))
        pools = [] if call.known else [self.again] if now - getattr(b, "wrong", -1e9) < 3600 else [self.first, self.again]
        for p in [b] + pools:
            p.take(0)
        pool = next((p for p in pools if p.left >= 1), None)
        if b.left < 1 or pools and not pool:
            return "wait"
        self.used[a[0]] = now
        if whole and store.proven(verifier, a[0], self.print if call.secure else "", a[1]):
            return True
        b.wrong = now
        b.take()
        if pool:
            pool.take()
        return False
