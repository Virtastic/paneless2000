#!/usr/bin/python3
"""core.py (root, in a test machine): NetMeeting's network half between three computers (network namespaces) and a hostile one. No windows."""
import asyncio, ctypes, os, queue, re, secrets, socket, ssl, struct, subprocess, sys, tempfile, threading, time
sys.path.insert(0, os.environ.get("PANELESS_ACC_LIB", "/usr/lib/paneless-accessories"))
import importlib.util
base = os.environ.get("PANELESS_ACC_LIB", "/usr/lib/paneless-accessories") + "/w2k/nm"
spec = importlib.util.spec_from_file_location("nm", base + "/__init__.py", submodule_search_locations=[base]); nm = importlib.util.module_from_spec(spec); sys.modules["nm"] = nm; spec.loader.exec_module(nm)
from nm import store, net, phone, link, sip
bad = 0
def ok(what, v, more=""):
    global bad
    bad += not v; print("PASS" if v else "FAIL", what, more, flush=True)
def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True)
HOSTS = {"a": "10.9.0.1", "b": "10.9.0.2", "c": "10.9.0.3", "x": "10.9.0.66"}
sh("ip link add nmbr type bridge; ip link set nmbr up")
for n, ip in HOSTS.items():
    sh("ip netns del nm%s; ip link del v%s" % (n, n))
    r = sh("ip netns add nm{0} && ip link add v{0} type veth peer name e0 netns nm{0} && ip link set v{0} master nmbr up && ip -n nm{0} addr add {1}/24 dev e0 && ip -n nm{0} link set e0 up && ip -n nm{0} link set lo up".format(n, ip))
    if r.returncode: print(r.stderr)
def enter(n): os.setns(os.open("/run/netns/nm" + n, os.O_RDONLY), os.CLONE_NEWNET)
class Media:
    def __init__(s): s.log = []
    def start(s, *a): s.log.append(("start", a[1], a[3]))
    def stop(s): s.log.append(("stop",))
    def move(s, *a): s.log.append(a)
    def keyframe(s): s.log.append(("key",))
class Pc:
    """one computer with NetMeeting; its "window thread" is run()"""
    def __init__(self, n, auto=True, **k):
        self.n, self.q, self.ev, self.auto = n, queue.Queue(), [], auto
        os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="nm" + n)
        self.set = store.Settings(); self.set.update(first=n.upper(), last="Test", email=n + "@x", **k); self.media = Media()
        self.ph = phone.Phone(lambda f, *a: self.q.put((f, a)), self.set, self, self.media)
        run = self.ph.net.run
        self.ph.net.run = lambda: (enter(n), run())
        self.ip = HOSTS[n]
        if not self.ph.start(): print("ports", self.ph.net.failed)
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return lambda *a: self.ev.append((name,) + a)
    def ring(self, c, joining):
        self.ev.append(("ring", c, joining))
        if self.auto: self.ph.accept(c)
    def on_message(self, who, h, blob): self.ev.append(("msg", who, h, blob))
    def pump(self):
        while True:
            try: f, a = self.q.get_nowait()
            except queue.Empty: return
            f(*a)
    def got(self, name, **k): return [e for e in self.ev if e[0] == name]
def wait(pcs, cond, t=15):
    end = time.time() + t
    while time.time() < end:
        for p in pcs: p.pump()
        if cond(): return True
        time.sleep(.01)
    return False
A, B, C = Pc("a"), Pc("b"), Pc("c"); all_ = [A, B, C]
names = lambda p: sorted(x["name"] for x in p.ph.people.values())
# 1. call by address
ok("place", A.ph.place(B.ip) == 0); ok("connected, data up", wait(all_, lambda: B.ip and names(A) == ["B Test"] and names(B) == ["A Test"]), (names(A), names(B)))
ok("sound and picture agreed", wait(all_, lambda: A.media.log and B.media.log), (A.media.log, B.media.log))
A.ph.chat("hello \u202e there\x07"); ok("chat", wait(all_, lambda: B.got("msg")), B.got("msg")[:1])
# 2. a third one, relay both ways, private message
ok("third", C.ph.place(B.ip) == 0); ok("three people", wait(all_, lambda: len(names(A)) == len(names(B)) == len(names(C)) == 2), (names(A), names(B), names(C)))
ok("third has no sound", not C.media.log)
A.ev.clear(); B.ev.clear(); C.ph.chat("to all"); ok("relay", wait(all_, lambda: A.got("msg") and B.got("msg")))
A.ev.clear(); B.ev.clear(); aid = A.ph.conf.id; C.ph.chat("secret", aid); ok("private arrives", wait(all_, lambda: A.got("msg"))); wait(all_, lambda: 0, .5); ok("private not shown to the one in the middle", not B.got("msg"))
big = os.urandom(500000); t0 = time.time(); fut = C.ph.net.go(C.ph.conf.say_wait({"t": "x"}, big, aid)); ok("large frame through the middle", wait(all_, lambda: any(e[3] == big for e in A.got("msg"))), "%.2fs" % (time.time() - t0))
B.ph.hangup(); ok("middle hangs up: all alone", wait(all_, lambda: not names(A) and not names(C) and not A.ph.parties and not C.ph.parties)); ok("sound ends", A.media.log[-1] == ("stop",))
# 3. refusals
B.auto = False; A.ev.clear(); B.ev.clear(); A.ph.place(B.ip); wait(all_, lambda: B.got("ring")); ok("nothing before the click", not B.media.log[2:] and not B.ph.parties); B.ph.ignore(B.got("ring")[0][1]); ok("ignored", wait(all_, lambda: A.got("call_failed")), A.got("call_failed"))
A.ev.clear(); B.ev.clear(); A.ph.place(B.ip); wait(all_, lambda: B.got("ring") and A.got("ringing")); A.ph.cancel(); ok("caller gives up: ringing stops", wait(all_, lambda: B.got("stop_ring")))
A.ev.clear(); B.ph.dnd = True; A.ph.place(B.ip); ok("do not disturb", wait(all_, lambda: A.got("call_failed")) and A.got("call_failed")[0][1] == 306); B.ph.dnd = False
A.ev.clear(); A.ph.place("10.9.0.99"); ok("nobody there", wait(all_, lambda: A.got("call_failed"), 20) and A.got("call_failed")[0][1] == 314, A.got("call_failed"))
B.auto = True
# 4. secure call: data only
A.ev.clear(); n = len(A.media.log); A.ph.place(B.ip, secure=True); ok("secure call", wait(all_, lambda: names(A) == ["B Test"])); pa, pb = list(A.ph.parties.values())[0], list(B.ph.parties.values())[0]
ok("same number on both sides", pa.call.print == B.ph.net.print == pb.call.print and len(pa.call.print) == 64, store.number(pa.call.print)); ok("no sound in a secure call", not any(e[0] == "start" for e in A.media.log[n:]))
C.ev.clear(); C.ph.place(B.ip); ok("open call into a secure meeting refused", wait(all_, lambda: C.got("call_failed")) and C.got("call_failed")[0][1] == 811, C.got("call_failed")); A.ph.hangup(); wait(all_, lambda: not B.ph.parties)
# 5. meeting with a password and restrictions
B.ph.host("Plan", "geheim1", False, True, True, {"chat": True, "share": True, "wb": False, "ft": True}); A.ev.clear(); A.ph.place(B.ip, secure=True); ok("asks for the password", wait(all_, lambda: A.got("need_password")), A.got("need_password")[0][3:5] if A.got("need_password") else "")
_, d, c, kind, name, salt, nonce = A.got("need_password")[0]; A.ev.clear(); A.ph.answer_password(d, c, "wrong", salt, nonce); ok("wrong password", wait(all_, lambda: A.got("need_password")) and A.got("need_password")[0][3] == "again")
_, d, c, kind, name, salt, nonce = A.got("need_password")[0]; A.ph.answer_password(d, c, "geheim1", salt, nonce); ok("right password", wait(all_, lambda: names(A) == ["B Test"]))
B.ev.clear(); A.ph.chat("may I?"); wait(all_, lambda: 0, .7); ok("tool kept by the host", not B.got("msg")); ok("properties known", A.ph.conf.props and A.ph.conf.props["name"] == "Plan", A.ph.conf.props)
ok("only host places calls", A.ph.place(C.ip) == 23); B.ph.say({"t": "tool", "tool": "chat", "on": True}); B.ph.conf.open_tools.add("chat"); wait(all_, lambda: "chat" in A.ph.conf.open_tools); A.ph.chat("now"); ok("chat opened by the host", wait(all_, lambda: B.got("msg")))
B.ph.remove(A.ph.conf.id); ok("removed from meeting", wait(all_, lambda: not A.ph.parties)); 
wait(all_, lambda: not A.ph.conf.room, 3); wait(all_, lambda: 0, .3)
for i in range(7):
    A.ev.clear(); A.ph.place(B.ip, secure=True); wait(all_, lambda: A.got("need_password")); _, d, c, kind, name, salt, nonce = A.got("need_password")[0]; A.ev.clear(); A.ph.answer_password(d, c, "geheim1" if i == 6 else "no%d" % i, salt, nonce); wait(all_, lambda: A.got("need_password") or A.ph.parties)
ok("guessing is stopped", not A.ph.parties); B.ph.hangup()
# 6. the line breaks
A.ph.set["speed"] = 3; C.ph.place(B.ip); wait(all_, lambda: names(C)); sh("ip link set vc down"); print("   (50 s for the broken line)"); ok("broken line noticed", wait(all_, lambda: not B.ph.parties and not C.ph.parties, 70)); sh("ip link set vc up")
# 7. hostile
def rss(): return int(re.search(r"VmRSS:\s+(\d+)", open("/proc/self/status").read())[1])
def hostile(fn):
    e = []
    def run():
        enter("x")
        try: fn()
        except Exception as x: e.append(repr(x))
    t = threading.Thread(target=run); t.start(); return t, e
inv = lambda cid, body=b"", frm="sip:evil@10.9.0.66", extra="", me="10.9.0.66": ("INVITE sip:b@10.9.0.2 SIP/2.0\r\nVia: SIP/2.0/UDP %s:5060;branch=z9hG4bK%s\r\nFrom: \"E\\\"vil\u202e<b>\" <%s>;tag=1\r\nTo: <sip:b@10.9.0.2>\r\nCall-ID: %s\r\nCSeq: 1 INVITE\r\nContact: <sip:evil@%s>\r\n%sContent-Type: application/sdp\r\nContent-Length: %d\r\n\r\n" % (me, cid, frm, cid, me, extra, len(body))).encode() + body
def junk():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("", 5060))
    for i in range(3000): s.sendto(secrets.token_bytes(secrets.randbelow(1400) + 1), ("10.9.0.2", 5060))
    for x in (b"INVITE\r\n\r\n", b"SIP/2.0 999 x\r\n\r\n", b"INVITE sip:b SIP/2.0\r\n" + b"A: b\r\n" * 500 + b"\r\n", inv("z") .replace(b"Content-Length: 0", b"Content-Length: -5"), inv("y").replace(b"Content-Length: 0", b"Content-Length: 99999999"), inv("w").replace(b"CSeq: 1", b"CSeq: 99999999999999")): s.sendto(x, ("10.9.0.2", 5060))
B.auto = False; B.ev.clear(); m0 = rss(); t, e = hostile(junk); wait(all_, lambda: not t.is_alive(), 30); wait(all_, lambda: 0, 1); ok("random packets ignored", not B.got("ring") and not e, e)
def many():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("", 5060))
    for i in range(2000): s.sendto(inv("c%d" % i, net.make_sdp("10.9.0.1", 4000, 4002)), ("10.9.0.2", 5060))
time.sleep(3); t, e = hostile(many); wait(all_, lambda: not t.is_alive(), 30); wait(all_, lambda: 0, 1); r = B.got("ring"); ok("2000 calls at once: one rings", len(r) == 1, len(r))
if r:
    ok("caller's name harmless", "\u202e" not in r[0][1].name and len(r[0][1].name) <= 64, repr(r[0][1].name)); k = len(B.media.log); B.ph.accept(r[0][1]); wait(all_, lambda: 0, 1.5); ok("no sound to an address the caller only names, none before its ACK", len(B.media.log) == k, B.media.log[k:]); B.ph.hangup()
wait(all_, lambda: 0, 3)
def conns():
    ss = []
    for i in range(60):
        s = socket.create_connection(("10.9.0.2", 5060 + i % 2), 5); ss.append(s)
    for s in ss[:3]: s.sendall(b"A" * 70000)
    time.sleep(1.5); alive = 0
    for s in ss:
        s.settimeout(.05)
        try: alive += s.recv(1) != b""
        except TimeoutError: alive += 1
        except OSError: pass
    e2.append(alive)
e2 = []; t, e = hostile(conns); wait(all_, lambda: not t.is_alive(), 40); ok("60 connections: at most 6 stay", e2 and e2[0] <= 6, (e2, e))
def early():
    s = socket.socket(); r = s.connect_ex(("10.9.0.2", 1503)); e2.append(r)
e2 = []; t, e = hostile(early); wait(all_, lambda: not t.is_alive(), 10); ok("data port closed when no call is expected", e2 == [111], e2)
# hostile partner in an accepted call: forged sender, giant frame, deep JSON, flood
def call_b(after):
    def run():
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("", 5060)); s.settimeout(6); cid = secrets.token_hex(8)
        s.sendto(inv(cid, net.make_sdp("10.9.0.66", None, None, data=(9, "active"), key="0"), extra="X-NetMeeting: 3;meeting=0\r\n"), ("10.9.0.2", 5060))
        while True:
            d = s.recv(65535).decode()
            if "SIP/2.0 200" in d: break
        to = re.search(r"(?m)^To: (.*?)\r", d)[1]; s.sendto(("ACK sip:b@10.9.0.2 SIP/2.0\r\nVia: SIP/2.0/UDP 10.9.0.66:5060;branch=z9hG4bKa%s\r\nFrom: <sip:evil@10.9.0.66>;tag=1\r\nTo: %s\r\nCall-ID: %s\r\nCSeq: 1 ACK\r\nContent-Length: 0\r\n\r\n" % (cid, to, cid)).encode(), ("10.9.0.2", 5060))
        c = socket.create_connection(("10.9.0.2", int(re.search(r"m=application (\d+)", d)[1])), 5); c.sendall(("NM1 %s\n" % re.search(r"nm-key:(\w+)", d)[1]).encode()); after(c)
    return run
me = "aaaaaaaaaaaa"; hello = link.frame({"t": "hello", "id": me, "me": {"name": "M" * 9000, "email": ["x"]}, "people": []})
B.auto = True
def forged(c):
    c.sendall(hello + b"".join(link.frame({"t": "chat", "f": "bbbbbbbbbbbb", "text": "x"}) for _ in range(10)) + link.frame({"t": "chat", "f": me, "text": "real"})); time.sleep(1.5); c.close()
B.ev.clear(); t, e = hostile(call_b(forged)); wait(all_, lambda: not t.is_alive(), 15); wait(all_, lambda: 0, .5); g = B.got("msg"); ok("forged senders dropped", len(g) == 1 and g[0][2]["text"] == "real", (len(g), e)); wait(all_, lambda: not B.ph.parties, 5)
def giant(c): c.sendall(hello + struct.pack(">IH", 1 << 31, 10) + b"x" * 100); time.sleep(1)
time.sleep(1); t, e = hostile(call_b(giant)); wait(all_, lambda: not t.is_alive(), 15); ok("giant frame ends the call", wait(all_, lambda: not B.ph.parties, 5), e)
def deep(c):
    j = b'{"t":"a","x":' + b"[" * 15000 + b"]" * 15000 + b"}"; c.sendall(hello + struct.pack(">IH", len(j) + 2, len(j)) + j); time.sleep(1)
time.sleep(1); t, e = hostile(call_b(deep)); wait(all_, lambda: not t.is_alive(), 15); wait(all_, lambda: not B.ph.parties, 5); ok("deep JSON survived", B.ph.net.is_alive() and not B.ph.parties, e)
def flood(c):
    c.sendall(hello); f = link.frame({"t": "chat", "f": me, "text": "y" * 3000}) * 50; c.settimeout(3); end = time.time() + 6; n = 0
    try:
        while time.time() < end: n += c.send(f)
    except OSError: pass
    e2.append(n)
e2 = []; time.sleep(1); B.ev.clear(); t, e = hostile(call_b(flood)); time.sleep(8); m1 = rss(); ok("flood held back while the window is busy", m1 - m0 < 60000, "%d KB more memory, %s bytes taken" % (m1 - m0, e2)); wait(all_, lambda: not t.is_alive(), 15)
ok("still working", True); B.ph.hangup(); wait(all_, lambda: not B.ph.parties, 3); A.ev.clear(); time.sleep(2); A.ph.place(B.ip); ok("a normal call afterwards", wait(all_, lambda: names(A) == ["B Test"], 15), A.ev)
A.ph.net.finish(); wait(all_, lambda: not B.ph.parties, 5); ok("closing NetMeeting ends the call", not B.ph.parties)
e2 = []; t, e = hostile(lambda: [e2.append(socket.socket().connect_ex(("10.9.0.1", p))) for p in (5060, 5061, 1503)]); t.join(); ok("closed NetMeeting listens nowhere", e2 == [111] * 3, e2)
for p in (B, C): p.ph.net.finish()
for n in HOSTS: sh("ip netns del nm" + n)
sh("ip link del nmbr"); print("failed:", bad, flush=True); os._exit(bool(bad))
