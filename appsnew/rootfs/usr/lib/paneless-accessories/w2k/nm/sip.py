"""Calls: the part of SIP (RFC 3261) and SDP that a telephone at the end of a line needs, over UDP, TCP and TLS.

It runs in the network thread (net.py). Whatever arrives here comes from strangers: messages have a size, senders a rate, and nothing is answered with
sound, picture or data before the called person has accepted and the caller has shown (ACK) that it really is at the address it gave."""
import asyncio
import hashlib
import re
import secrets
import socket
import ssl
import time

from .store import clean

PORT, TLS_PORT = 5060, 5061
MAX = 65000
AGENT = "NetMeeting/3.01"
METHODS = "INVITE, ACK, CANCEL, BYE, OPTIONS, MESSAGE, INFO"
SHORT = {"v": "via", "f": "from", "t": "to", "i": "call-id", "m": "contact", "l": "content-length", "c": "content-type", "k": "supported", "s": "subject"}
REASON = {100: "Trying", 180: "Ringing", 200: "OK", 202: "Accepted", 400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 405: "Method Not Allowed",
          415: "Unsupported Media Type", 420: "Bad Extension", 480: "Temporarily Unavailable", 481: "Call/Transaction Does Not Exist", 486: "Busy Here",
          487: "Request Terminated", 488: "Not Acceptable Here", 491: "Request Pending", 500: "Server Internal Error", 501: "Not Implemented",
          503: "Service Unavailable", 603: "Decline"}


class Bad(ValueError):
    pass


class Changed(Exception):
    """a known computer, but not its certificate. Nothing was sent to it"""


class Msg:
    __slots__ = ("method", "uri", "status", "reason", "head", "body")

    def __init__(self, method="", uri="", status=0, reason="", head=None, body=b""):
        self.method, self.uri, self.status, self.reason, self.head, self.body = method, uri, status, reason, head or [], body

    def get(self, name, default=""):
        return next((v for k, v in self.head if k.lower() == name), default)

    def all(self, name):
        return [v for k, v in self.head if k.lower() == name]

    def bytes(self):
        first = "%s %s SIP/2.0" % (self.method, self.uri) if self.method else "SIP/2.0 %d %s" % (self.status, self.reason or REASON.get(self.status, ""))
        h = [first] + ["%s: %s" % kv for kv in self.head] + ["Content-Length: %d" % len(self.body), "", ""]
        return "\r\n".join(h).encode() + self.body


def head_of(raw):
    """(message without body, length of the body)"""
    try:
        t = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Bad("text")
    if "\0" in t:
        raise Bad("nul")
    lines = re.sub(r"\r\n[ \t]+", " ", t).split("\r\n")
    m, head = Msg(), []
    if len(lines) > 120:
        raise Bad("headers")
    a = lines[0].split(" ", 2)
    if len(a) != 3:
        raise Bad("first line")
    if a[0] == "SIP/2.0":
        if not re.fullmatch(r"[1-6]\d\d", a[1]):
            raise Bad("status")
        m.status, m.reason = int(a[1]), clean(a[2])
    elif a[2] == "SIP/2.0" and re.fullmatch(r"[A-Z]{1,20}", a[0]) and len(a[1]) < 512:
        m.method, m.uri = a[0], a[1]
    else:
        raise Bad("first line")
    for x in lines[1:]:
        k, c, v = x.partition(":")
        k = k.strip().lower()
        if not c or not re.fullmatch(r"[a-z0-9.!%*_+`'~-]{1,40}", k) or len(v) > 4096:
            raise Bad("header")
        head.append((SHORT.get(k, k), v.strip()))
    m.head = head
    for need in ("via", "from", "to", "call-id", "cseq"):
        if not m.get(need):
            raise Bad(need)
    if not re.fullmatch(r"\d{1,10} [A-Z]{1,20}", m.get("cseq")) or len(m.get("call-id")) > 256:
        raise Bad("cseq")
    n = m.get("content-length", "0")
    if not n.isdigit() or int(n) > MAX:
        raise Bad("length")
    return m, int(n)


def parse(data):
    """a whole datagram"""
    top, sep, body = data.partition(b"\r\n\r\n")
    if not sep or len(data) > MAX:
        raise Bad("size")
    m, n = head_of(top)
    if m.get("content-length") and n > len(body):
        raise Bad("body")
    m.body = body[:n] if m.get("content-length") else body
    return m


def tag(h):
    m = re.search(r";\s*tag=([^;\s,>]{1,128})", h)
    return m[1] if m else ""


def address(h):
    """("Name", "sip:user@host") of a From, To or Contact"""
    m = re.match(r'\s*(?:"((?:[^"\\]|\\.)*)"|([^<"]*))\s*<([^<>\s]{1,400})>', h)
    if m:
        return clean(re.sub(r"\\(.)", r"\1", m[1] or m[2] or "")), m[3]
    m = re.match(r"\s*([^;\s<>]{1,400})", h)
    return "", m[1] if m else ""


def uri_parts(u):
    """(user, host, port or 0)"""
    m = re.match(r"sips?:(?:([^@;?>\s]*)@)?(\[[0-9a-fA-F:.]+\]|[^:;?>\s]+)(?::(\d{1,5}))?", u, re.I)
    return (clean(re.sub(r"%([0-9a-fA-F]{2})", lambda x: chr(int(x[1], 16)), m[1] or "")), m[2].strip("[]"), int(m[3] or 0)) if m else ("", "", 0)


def quoted(name):
    return '"%s"' % clean(name).replace("\\", "\\\\").replace('"', '\\"')


# ---------------------------------------------------------------- SDP
def read_sdp(body):
    """{'ip', 'media': [{'kind', 'port', 'proto', 'fmt', 'maps', 'attr', 'ip', 'dir'}]}"""
    try:
        t = body.decode("utf-8")
    except UnicodeDecodeError:
        raise Bad("sdp")
    out, cur = {"ip": "", "media": []}, None
    for x in t.replace("\r", "").split("\n")[:400]:
        k, _, v = x.partition("=")
        if k == "c":
            m = re.fullmatch(r"IN IP4 (\d{1,3}(?:\.\d{1,3}){3})", v.strip())
            (cur if cur is not None else out)["ip"] = m[1] if m else ""
        elif k == "m":
            m = re.fullmatch(r"(\w{1,20}) (\d{1,5})(?:/\d+)? (\S{1,40}) (.{1,200})", v.strip())
            if not m or int(m[2]) > 65535 or len(out["media"]) >= 12:
                raise Bad("sdp")
            cur = {"kind": m[1], "port": int(m[2]), "proto": m[3], "fmt": m[4].split(), "maps": {}, "attr": {}, "ip": "", "dir": "sendrecv"}
            out["media"].append(cur)
        elif k == "a" and cur is not None:
            n, _, val = v.partition(":")
            if n in ("sendrecv", "sendonly", "recvonly", "inactive"):
                cur["dir"] = n
            elif n == "rtpmap" and re.match(r"\d{1,3} \S+", val):
                pt, name = val.split(None, 1)
                cur["maps"][pt] = name.strip()[:60]
            elif n == "fmtp":
                pt, _, val = val.partition(" ")
                cur["attr"]["fmtp:" + pt] = val[:200]
            elif len(cur["attr"]) < 40:
                cur["attr"][n[:40]] = val[:200]
    for m in out["media"]:
        m["ip"] = m["ip"] or out["ip"]
    return out


# ---------------------------------------------------------------- one call
class Call:
    """state: calling, ringing, incoming, up, over"""

    def __init__(self, sip, peer, out):
        self.sip, self.peer, self.out, self.state = sip, peer, out, "calling" if out else "incoming"
        self.id = secrets.token_hex(12)
        self.ltag, self.rtag = secrets.token_hex(8), ""
        self.lseq, self.rseq = 1, 0
        self.local = self.remote = self.target = ""                   # From/To without tags, Request-URI
        self.route, self.name, self.address = [], "", ""
        self.invite, self.answer, self.sdp, self.branch = None, None, b"", ""
        self.secure, self.print, self.extra, self.free = peer.secure, peer.print, {}, False
        self.task, self.acked, self.seen, self.data = None, False, False, {}
        self.gone = self.known = False                                  # the window has ended it; the caller has shown a ticket (net.check_password)

    # -- what NetMeeting asks for
    def accept(self, sdp, extra=()):
        if self.state != "incoming":
            return
        self.sdp, self.state = sdp, "up"
        self.answer = self.sip.response(self.invite, 200, self.ltag, [("Contact", self.sip.contact(self.peer)), ("Allow", METHODS), ("Content-Type", "application/sdp")] + list(extra), sdp, self.peer)
        self.peer.send(self.answer)
        self.sip.remember(self.invite, self.peer, self.answer)
        self.task = self.sip.loop.create_task(self._until_ack())

    async def _until_ack(self):
        wait, t = 0.5, 0
        while t < 32:
            await asyncio.sleep(wait)
            if self.acked or self.state != "up":
                return
            t += wait
            wait = min(4, wait * 2)
            if not self.peer.stream:
                self.peer.send(self.answer)
        self.over(408, "")                                             # the caller never showed up at its address

    def reject(self, code=603, extra=()):
        if self.state == "incoming":
            self.sip.reply(self.invite, self.peer, code, self.ltag, extra)
            self.over(code, "", tell=False)

    def hangup(self):
        if self.state == "incoming":
            self.reject()
        elif self.state in ("calling", "ringing"):
            if self.seen:
                m = Msg("CANCEL", self.invite.uri, head=[h for h in self.invite.head if h[0].lower() in ("via", "from", "to", "call-id", "max-forwards", "route")] + [("CSeq", "%d CANCEL" % self.lseq)])
                self.peer.send(m.bytes())
            self.over(487, "", tell=False)
        elif self.state == "up":
            self.request("BYE")
            self.over(200, "", tell=False)

    def request(self, method, body=b"", kind="", extra=()):
        """a request inside the call"""
        self.lseq += 1
        m = Msg(method, self.target, head=[("Via", self.sip.via(self.peer)), ("Max-Forwards", "70"), ("From", "%s;tag=%s" % (self.local, self.ltag)),
                                           ("To", "%s;tag=%s" % (self.remote, self.rtag)), ("Call-ID", self.id), ("CSeq", "%d %s" % (self.lseq, method)),
                                           ("User-Agent", AGENT)] + [("Route", r) for r in self.route] + ([("Content-Type", kind)] if kind else []) + list(extra), body=body)
        raw = m.bytes()
        self.peer.send(raw)
        if not self.peer.stream:
            self.sip.waiting[re.search(r"branch=([^;\s]+)", m.get("via"))[1]] = [raw, self.peer, 0.5, time.monotonic() + 0.5, time.monotonic() + (8 if method == "BYE" else 16)]

    def ack(self, uri, branch=""):
        h = [("Via", self.sip.via(self.peer, branch)), ("Max-Forwards", "70"), ("From", "%s;tag=%s" % (self.local, self.ltag)),
             ("To", "%s;tag=%s" % (self.remote, self.rtag) if self.rtag else self.remote), ("Call-ID", self.id), ("CSeq", "%d ACK" % self.lseq)]
        self.peer.send(Msg("ACK", uri, head=h + [("Route", r) for r in self.route]).bytes())

    line = None                                                         # the connection that was opened for this call alone

    def over(self, code, reason, tell=True, msg=None):
        if self.state == "over":
            return
        was, self.state = self.state, "over"
        if self.task and self.task is not asyncio.current_task():
            self.task.cancel()
        self.sip.loop.call_later(33, self.sip.calls.pop, self.id, None)    # late answers still find it
        if self.line:
            self.sip.loop.call_later(.1 if msg else 2, self.line.close)  # after the last words. Six open ones, and the other computer takes no more
        self.sip.ended(self)
        if tell:
            self.sip.event("over", self, code, reason, was, msg)

    # -- what arrives inside the call
    def got_response(self, m):
        seq, method = m.get("cseq").split(" ")
        if method != "INVITE" or int(seq) != self.inv_seq:
            return
        t = tag(m.get("to"))
        if self.state in ("calling", "ringing"):
            self.seen = True
            if m.status < 200:
                if m.status >= 180 and self.state == "calling":
                    self.state = "ringing"
                    self.sip.event("ringing", self)
                return
            self.rtag = t
            if m.status < 300:
                self.target = address(m.get("contact"))[1] or self.target
                self.route = [r.strip() for v in reversed(m.all("record-route")) for r in reversed(v.split(","))][:8]
                self.lseq = self.inv_seq
                self.ack(self.target)
                try:
                    sdp = read_sdp(m.body)
                except Bad:
                    self.state = "up"
                    self.hangup()
                    self.sip.event("over", self, 488, "", "calling", m)
                    return
                self.state = "up"
                self.task and self.task.cancel()
                self.sip.event("up", self, sdp, m)
                return
            self.ack(self.invite.uri, self.branch)
            self.over(m.status, m.reason, msg=m)
        elif self.state == "up" and 200 <= m.status < 300:
            if t == self.rtag:
                seq, self.lseq = self.lseq, self.inv_seq
                self.ack(self.target)
                self.lseq = seq
        elif self.state == "over" and self.out:
            if 200 <= m.status < 300:                                   # accepted in the moment we gave up
                self.rtag, self.target = t, address(m.get("contact"))[1] or self.target
                self.ack(self.target)
                self.request("BYE")
            elif m.status >= 300:
                self.rtag = t
                self.ack(self.invite.uri, self.branch)

    def got_request(self, m, peer):
        s, n = self.sip, int(m.get("cseq").split(" ")[0])
        if m.method == "ACK":
            if self.state == "up" and not self.out and not self.acked and tag(m.get("to")) == self.ltag:
                self.acked = True
                s.event("acked", self)
            return
        if m.method == "CANCEL":
            if self.state == "incoming" and n == self.rseq:
                s.reply(m, peer, 200, self.ltag)
                s.reply(self.invite, self.peer, 487, self.ltag)
                self.over(487, "")
            else:
                s.reply(m, peer, 481)
            return
        if self.state != "up" or tag(m.get("to")) != self.ltag or tag(m.get("from")) != self.rtag:
            return s.reply(m, peer, 481)
        if n <= self.rseq:
            return s.reply(m, peer, 500)
        self.rseq = n
        if m.method == "BYE":
            s.reply(m, peer, 200)
            self.over(200, "")
        elif m.method == "INVITE":                                      # hold, a new address: we answer with what we have; only its own address counts
            try:
                sdp = read_sdp(m.body) if m.body else None
            except Bad:
                return s.reply(m, peer, 400)
            r = s.response(m, 200, "", [("Contact", s.contact(peer)), ("Allow", METHODS), ("Content-Type", "application/sdp")], self.sdp, peer)
            peer.send(r)
            s.remember(m, peer, r)
            if sdp:
                s.event("changed", self, sdp)
        elif m.method == "MESSAGE":
            if m.get("content-type", "text/plain").split(";")[0].strip().lower() != "text/plain":
                return s.reply(m, peer, 415)
            s.reply(m, peer, 200)
            s.event("text", self, clean(m.body.decode("utf-8", "replace"), 4000, True))
        elif m.method == "INFO":
            s.reply(m, peer, 200)
            if "media_control" in m.get("content-type") and b"picture_fast_update" in m.body:
                s.event("keyframe", self)
        elif m.method == "OPTIONS":
            s.reply(m, peer, 200)
        else:
            s.reply(m, peer, 501)


class Peer:
    """where a message came from and answers go"""

    def __init__(self, ip, port, send, stream=False, secure=False, print_="", local=""):
        self.ip, self.port, self.send, self.stream, self.secure, self.print, self.local = ip, port, send, stream, secure, print_, local
        self.key = (ip, port)                                           # of its connection in Sip.conns


def local_ip(to):
    """our own address on the way to that one"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((to, 9))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


class Bucket:
    """so many at once, so many a second"""

    def __init__(self, burst, rate):
        self.burst, self.rate, self.left, self.t = burst, rate, burst, time.monotonic()

    def take(self, n=1):
        now = time.monotonic()
        self.left, self.t = min(self.burst, self.left + (now - self.t) * self.rate), now
        if self.left < n:
            return False
        self.left -= n
        return True


class Sip:
    def __init__(self, loop, event, pem, port=PORT, tls_port=TLS_PORT, bind="0.0.0.0"):
        self.loop, self.event, self.pem, self.port, self.tls_port, self.bind = loop, event, pem, port, tls_port, bind
        self.calls, self.done, self.waiting, self.rate = {}, {}, {}, {}
        self.total, self.conns, self.user, self.name = {k: Bucket(400, 200) for k in (False, True)}, {}, "user", ""     # datagrams, connections
        self.udp, self.servers, self.ended = None, [], lambda _call: None

    async def start(self):
        """raises OSError when the ports are taken: another telephone program runs"""
        sip = self

        class Udp(asyncio.DatagramProtocol):
            def datagram_received(self, data, addr):
                sip.datagram(data, addr)
        self.udp, _ = await self.loop.create_datagram_endpoint(Udp, local_addr=(self.bind, self.port))
        try:
            self.servers.append(await asyncio.start_server(lambda r, w: self.stream(r, w), self.bind, self.port, limit=MAX))
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            ctx.load_cert_chain(self.pem)
            self.server_ctx = ctx
            self.servers.append(await asyncio.start_server(lambda r, w: self.stream(r, w, True), self.bind, self.tls_port, limit=MAX))
        except OSError:
            self.stop()
            raise
        self.tick = self.loop.create_task(self.repeat())

    def stop(self):
        for s in self.servers:
            s.close()
        for w in list(self.conns.values()):
            w.close()
        if self.udp:
            self.udp.close()
        if getattr(self, "tick", None):
            self.tick.cancel()

    # -- words of our own
    def via(self, peer, branch=""):
        return "SIP/2.0/%s %s:%d;branch=%s;rport" % ("TLS" if peer.secure else "TCP" if peer.stream else "UDP", peer.local, self.tls_port if peer.secure else self.port,
                                                     branch or "z9hG4bK" + secrets.token_hex(10))

    def contact(self, peer):
        return "<%s:%s@%s:%d%s>" % ("sips" if peer.secure else "sip", self.user, peer.local, self.tls_port if peer.secure else self.port, ";transport=tcp" if peer.stream and not peer.secure else "")

    def response(self, m, code, ltag="", extra=(), body=b"", peer=None):
        h = []
        for i, v in enumerate(m.all("via")):
            if i == 0 and peer is not None:
                v = re.sub(r";rport(?=;|$)", ";rport=%d" % peer.port, v) + ";received=%s" % peer.ip
            h.append(("Via", v))
        h += [("Record-Route", v) for v in m.all("record-route")]
        to = m.get("to")
        h += [("From", m.get("from")), ("To", to + (";tag=" + ltag if ltag and not tag(to) else "")), ("Call-ID", m.get("call-id")), ("CSeq", m.get("cseq")), ("User-Agent", AGENT)]
        return Msg(status=code, head=h + list(extra), body=body).bytes()

    def key(self, m, peer):
        b = re.search(r"branch=([^;,\s]{1,200})", m.get("via"))
        return (b[1] if b else m.get("call-id"), m.get("cseq"), peer.ip)

    def remember(self, m, peer, raw):
        while len(self.done) > 400:
            self.done.pop(next(iter(self.done)))
        self.done[self.key(m, peer)] = (raw, time.monotonic() + 33)

    def reply(self, m, peer, code, ltag="", extra=()):
        if m.method == "ACK":
            return
        raw = self.response(m, code, ltag or secrets.token_hex(6), extra, peer=peer)
        if code >= 180:
            self.remember(m, peer, raw)
        peer.send(raw)

    # -- what comes in
    def allowed(self, ip, stream=False):
        """a sender of a datagram can call itself anything, so datagrams never use up what is there for connections"""
        b = self.rate.pop((ip, stream), None) or Bucket(60, 30)
        self.rate[ip, stream] = b                                       # now the newest; the oldest is forgotten first
        while len(self.rate) > 2000:
            self.rate.pop(next(iter(self.rate)))
        return b.take() and self.total[stream].take()

    def room(self, ip):
        """for one more connection. When all are taken, one without a call goes: the oldest of the address that has the most"""
        have = [k[0] for k in self.conns]
        if have.count(ip) >= 6:
            return False
        if len(have) >= 24:
            busy = {c.peer.key for c in self.calls.values() if c.state != "over"}
            idle = [k for k in self.conns if k not in busy]
            if not idle:
                return False
            self.conns.pop(max(idle, key=lambda k: have.count(k[0]))).transport.abort()
        return True

    def datagram(self, data, addr):
        if not self.allowed(addr[0]) or len(data) < 20:
            return
        try:
            m = parse(data)
        except Bad:
            return
        self.message(m, Peer(addr[0], addr[1], lambda raw, a=addr: self.udp.sendto(raw, a), local=local_ip(addr[0])))

    async def stream(self, r, w, secure=False, print_=None):
        ip, port = w.get_extra_info("peername")[:2]
        if not self.room(ip):
            w.close()
            return

        def send(raw):
            if not w.is_closing() and w.transport.get_write_buffer_size() < 1 << 18:
                w.write(raw)
        peer = Peer(ip, port, send, True, secure, print_ or (self.print if secure else ""), w.get_extra_info("sockname")[0])
        self.conns[(ip, port)] = w                                      # counted before its handshake: half-open ones are connections too
        try:
            if secure:
                await w.start_tls(self.server_ctx, ssl_handshake_timeout=8)
            await self.read(r, peer)
        except (OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError, Bad, ssl.SSLError):
            pass
        finally:
            self.conns.pop((ip, port), None)
            w.close()
            for c in list(self.calls.values()):
                if c.peer is peer and c.state != "over" and (c.state != "up" or c.secure):
                    c.over(503, "")

    async def read(self, r, peer):
        while True:
            busy = any(c.peer is peer and c.state != "over" for c in self.calls.values())
            try:
                top = await asyncio.wait_for(r.readuntil(b"\r\n\r\n"), None if busy else 20)
            except asyncio.TimeoutError:
                if any(c.peer is peer and c.state != "over" for c in self.calls.values()):
                    continue
                raise
            top = top.lstrip(b"\r\n")
            if len(top) < 5:
                continue
            m, n = head_of(top[:-4])
            m.body = await asyncio.wait_for(r.readexactly(n), 10) if n else b""
            if not self.allowed(peer.ip, True):
                raise Bad("rate")
            self.message(m, peer)

    def message(self, m, peer):
        cid = m.get("call-id")
        call = self.calls.get(cid)
        if call and call.peer.ip != peer.ip and not call.free:
            return
        if m.status:
            b = re.search(r"branch=([^;\s,]+)", m.get("via"))
            if b and m.status >= 200:
                self.waiting.pop(b[1], None)
            if call:
                call.got_response(m)
            return
        old = self.done.get(self.key(m, peer))
        if old and m.method != "ACK":
            return peer.send(old[0])
        if call:
            if m.method == "INVITE" and call.state == "incoming" and not tag(m.get("to")):
                return peer.send(self.response(m, 180, call.ltag, peer=peer))
            call.peer = peer if peer.stream or not call.peer.stream else call.peer
            return call.got_request(m, peer)
        if m.method == "ACK":
            return
        if m.method == "OPTIONS":
            return self.reply(m, peer, 200, extra=[("Allow", METHODS), ("Accept", "application/sdp")])
        if m.method != "INVITE":
            return self.reply(m, peer, 481 if m.method in ("BYE", "CANCEL", "INFO") else 403 if m.method == "MESSAGE" else 405, extra=[("Allow", METHODS)])
        if tag(m.get("to")):
            return self.reply(m, peer, 481)
        if m.get("require"):
            return self.reply(m, peer, 420, extra=[("Unsupported", clean(m.get("require"), 100))])
        ringing = [c for c in self.calls.values() if c.state == "incoming"]
        if len(ringing) >= 3 or any(c.peer.ip == peer.ip for c in ringing):
            return self.reply(m, peer, 486)
        try:
            sdp = read_sdp(m.body) if m.body else {"ip": "", "media": []}
        except Bad:
            return self.reply(m, peer, 400)
        c = Call(self, peer, False)
        c.id, c.invite, c.rseq, c.rtag = cid, m, int(m.get("cseq").split(" ")[0]), tag(m.get("from"))
        c.local, c.remote = re.sub(r";\s*tag=[^;]*", "", m.get("to")), re.sub(r";\s*tag=[^;]*", "", m.get("from"))
        name, u = address(m.get("from"))
        user, host, _p = uri_parts(u)
        c.name, c.address = name or user or peer.ip, peer.ip
        c.target = address(m.get("contact"))[1] or u
        c.route = [r.strip() for v in m.all("record-route") for r in v.split(",")][:8]
        self.calls[cid] = c
        peer.send(self.response(m, 100, peer=peer))
        self.event("incoming", c, sdp, m)

    def ringing(self, c):
        if c.state == "incoming":
            raw = self.response(c.invite, 180, c.ltag, [("Contact", self.contact(c.peer))], peer=c.peer)
            c.peer.send(raw)

    async def repeat(self):
        while True:
            await asyncio.sleep(0.25)
            now = time.monotonic()
            for b, w in list(self.waiting.items()):
                if now > w[4]:
                    del self.waiting[b]
                elif now > w[3]:
                    w[2] = min(4, w[2] * 2)
                    w[3] = now + w[2]
                    w[1].send(w[0])
            for k, (_raw, t) in list(self.done.items()):
                if now > t:
                    del self.done[k]
            for c in list(self.calls.values()):
                if c.state == "incoming":
                    c.data["age"] = c.data.get("age", 0) + 0.25
                    if c.data["age"] > 90:                              # nobody answers
                        c.reject(480)
                        self.event("missed", c)

    # -- calls we make
    async def dial(self, ip, port, user, secure, make_sdp, extra=(), free=False):
        """a Call whose events come later; OSError when nobody listens there. make_sdp(our address) -> bytes. extra: more headers, or a function that
        gets the certificate's number before the first word is sent, and may raise Changed"""
        if secure:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE       # privacy only: the window says so, and shows the number to compare
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            r, w = await asyncio.wait_for(asyncio.open_connection(ip, port or self.tls_port, ssl=ctx, limit=MAX, ssl_handshake_timeout=8), 10)
            print_ = hashlib.sha256(w.get_extra_info("ssl_object").getpeercert(True)).hexdigest()
            try:
                extra = extra(print_) if callable(extra) else extra
            except Changed:
                w.close()
                raise

            def send(raw):
                if not w.is_closing():
                    w.write(raw)
            peer = Peer(ip, port or self.tls_port, send, True, True, print_, w.get_extra_info("sockname")[0])
            peer.key = (ip, w.get_extra_info("sockname")[1])
        else:
            extra = extra("") if callable(extra) else extra
            peer = Peer(ip, port or self.port, lambda raw, a=(ip, port or self.port): self.udp.sendto(raw, a), local=local_ip(ip))
        c = Call(self, peer, True)
        c.free = free                                                   # through a gateway: it answers for others, from other addresses
        c.inv_seq = 1
        s = "sips" if secure else "sip"
        c.target = "%s:%s%s%s" % (s, (re.sub(r"[^\w.+*#-]", lambda x: "".join("%%%02X" % b for b in x[0].encode()), user) + "@") if user else "", ip, ":%d" % port if port else "")
        c.local, c.remote = "%s <%s:%s@%s>" % (quoted(self.name), s, self.user, peer.local), "<%s>" % c.target
        c.address, c.name, c.branch = ip, user or ip, "z9hG4bK" + secrets.token_hex(10)
        c.sdp = make_sdp(peer.local)
        c.invite = Msg("INVITE", c.target, head=[("Via", self.via(peer, c.branch)), ("Max-Forwards", "70"), ("From", "%s;tag=%s" % (c.local, c.ltag)), ("To", c.remote), ("Call-ID", c.id),
                                                 ("CSeq", "1 INVITE"), ("Contact", self.contact(peer)), ("Allow", METHODS), ("User-Agent", AGENT), ("Content-Type", "application/sdp")] + list(extra), body=c.sdp)
        self.calls[c.id] = c
        if secure:
            self.conns[peer.key] = c.line = w
            self.loop.create_task(self._reader(r, w, peer))
        c.task = self.loop.create_task(self._ask(c))
        return c

    async def _reader(self, r, w, peer):
        try:
            await self.read(r, peer)
        except (OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError, Bad, ssl.SSLError):
            pass
        self.conns.pop(peer.key, None)
        w.close()
        for c in list(self.calls.values()):
            if c.peer is peer:
                c.over(503, "")

    async def _ask(self, c):
        raw, wait, t = c.invite.bytes(), 0.5, 0
        c.peer.send(raw)
        while t < 12 and not c.seen:
            await asyncio.sleep(wait)
            t += wait
            wait = min(3, wait * 2)
            if not c.seen and not c.peer.stream:
                c.peer.send(raw)
        if not c.seen:
            return c.over(408, "")
        await asyncio.sleep(100)
        if c.state in ("calling", "ringing"):
            c.hangup()
            self.event("over", c, 480, "", "ringing", None)
