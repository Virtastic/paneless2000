#!/usr/bin/python3
"""net1.py: findings 1 (the data line ends with the call), 7 (the host stays host), 8 (other certificate, question without encryption), 9 (guessing), 10 (call log)"""
from base import *
import types, hashlib
v = Pc("127.0.0.2"); shared = lambda x: [f for f in x.frames(.4) if f != "EOF" and isinstance(f, tuple) and f[0]["t"] == "share"]
def two(): a, b = Raw("127.0.0.66", v.ip), Raw("127.0.0.67", v.ip); call(v, b); call(v, a); assert len(v.ph.parties) == 2; return a, b
# ---- 1
g = Raw("127.0.0.66", v.ip); call(v, g, hello=False); v.ph.hangup(); v.pump(.5); time.sleep(.5)
try: g.hello()
except OSError: pass
v.pump(.5); n = Raw("127.0.0.67", v.ip); call(v, n); v.ph.say({"t": "share", "k": "tile"}, b"PICTURE"); v.pump(.3)
ok("1 hello after Hang Up is refused", len(v.ph.conf.links) == 1 and not shared(g) and g.id not in v.ph.conf.people, len(v.ph.conf.links)); v.ph.hangup(); v.pump(.5)
a, b = two(); a.bye(); v.pump(.5); v.ph.say({"t": "share", "k": "tile"}, b"SECRET"); v.pump(.3)
ok("1 BYE with the connection kept: nothing arrives any more", len(v.ph.conf.links) == 1 and not shared(a) and shared(b)); v.ph.hangup(); v.pump(.5)
a, b = two(); v.ev.clear(); v.ph.remove(a.id); ok("1 Remove: the window hears at once who has gone", [e[1] for e in v.ev if e[0] == "left"] == [a.id]); v.pump(.5)
ok("1 ... and only once", [e[1] for e in v.ev if e[0] == "left"] == [a.id]); v.ph.say({"t": "share", "k": "tile"}, b"SECRET"); v.pump(.3)
ok("1 Remove from Meeting: nothing arrives any more", len(v.ph.conf.links) == 1 and not shared(a) and shared(b)); v.ev.clear()
try: a.fr({"t": "chat", "text": "still here"})
except OSError: pass
v.pump(.4); ok("1 and nothing of the removed one is heard", not [e for e in v.ev if e[0] == "msg"]); v.ph.hangup(); v.pump(.5)
a, b = two(); a.fr({"t": "chat", "text": "bye all"}); time.sleep(.2); a.bye(); v.pump(.5); ok("1 the last word before a hang-up still arrives", [e[2]["text"] for e in v.ev if e[0] == "msg"] == ["bye all"]); v.ph.hangup(); v.pump(.5)
g = Raw("127.0.0.66", v.ip); g.invite(); v.pump(.3); g.final(); g.ack(); v.pump(.2); v.ph.hangup(); v.pump(.4)
try: g.data(); g.hello(); v.pump(.4); late = [f for f in g.frames(.3) if f != "EOF" and isinstance(f, tuple)]
except OSError: late = []
ok("1 a connection opened after the call gets no word", not late and not v.ph.conf.links, late)
# ---- 7
for what, h in (("people", dict(people=[["0123456789ab", {"name": "x"}]])), ("hosted", dict(hosted=True, people=[]))):
    v.ph.host("Plan", "", False, True, True, {"share": True, "ft": True, "wb": True, "chat": True}); v.pump(.3); a = Raw("127.0.0.66", v.ip); call(v, a, hello=False); a.hello(room="a" * 16, host=a.id, props=None, **h); v.pump(.4)
    ok("7 the host stays host (%s)" % what, v.ph.is_host() and v.ph.conf.props["name"] == "Plan" and v.ph.conf.host == v.ph.conf.id and not v.ph.conf.may("share", a.id), v.ph.conf.props)
    try: a.fr({"t": "kick", "to": v.ph.conf.id})
    except OSError: pass
    v.pump(.4); ok("7 nobody throws the host out", v.ph.in_call()); v.ph.hangup(); v.pump(.5)
# ---- 8
def dial(ip, secure): v.ph.dialing = d = {"text": ip, "raw": ip, "secure": secure, "host": ip, "gateway": False, "call": None, "stop": False, "answer": None}; v.ph._dial(d, "", ip, P[1] if secure else P[0]); return d
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("127.0.0.66", P[0])); s.settimeout(3); v.ev.clear(); dial("127.0.0.66", False); v.pump(.3); m, at = s.recvfrom(65000); m = m.decode()
h = lambda k: re.search(r"(?mi)^%s: (.*?)\r" % k, m)[1]
s.sendto(("SIP/2.0 403 Forbidden\r\nVia: %s\r\nFrom: %s\r\nTo: %s;tag=9\r\nCall-ID: %s\r\nCSeq: 1 INVITE\r\nX-NetMeeting-Ask: rds %s %s\r\nContent-Length: 0\r\n\r\n" % (h("Via"), h("From"), h("To"), h("Call-ID"), "00" * 16, "11" * 16)).encode(), at)
v.pump(.5); e = [x[0] for x in v.ev]; ok("8 no password box over a line that is not encrypted, but a reason", "need_password" not in e and "call_failed" in e, e); s.close(); v.ph.cancel(); v.pump(.3)
mine = v.ph.net.print; open(store.folder() + "/hosts.json", "w").write(json.dumps({"127.0.0.66": mine}))
if hasattr(store, "Hosts"): v.ph.hosts = store.Hosts()
new_cert(); x = Pc("127.0.0.66"); assert x.ph.net.print != mine; seen = []; x.ph.net.sip.event_ = x.ph.net.sip.event; v.ev.clear(); dial("127.0.0.66", True)
for _ in range(8): v.pump(.1); x.pump(.1)
e = [q[0] for q in v.ev]; ok("8 known address, other certificate: asked, and nothing was sent", "other_certificate" in e and not v.ph.parties and not [q for q in x.ev if q[0] == "ring"], e)
q = [q for q in v.ev if q[0] == "other_certificate"]
if q:
    d = q[0][1]; v.ev.clear(); v.ph.dialing = d2 = dict(d, call=None, trust=q[0][3]); v.ph._dial(d2, "", "127.0.0.66", P[1])
    for _ in range(8): v.pump(.1); x.pump(.1)
    ok("8 after Yes it goes on, and only then the new number is kept", len(v.ph.parties) == 1 and v.ph.hosts.number("127.0.0.66") == x.ph.net.print)
v.ph.hangup(); v.pump(.3); x.pump(.3)
# ---- 9
ver, N = store.make_verifier("secret77"), v.ph.net
class C:
    def __init__(s, ip, t="", good=None):
        s.address, s.secure, s.q, s.t, s.known = ip, bool(t), {}, t, False
        N.ask_password(s, ver, "rds"); no = s.ask.split()[2]; pr = store.proof(good, ver["salt"], no, N.print if s.secure else "") if good else "0" * 64
        s.invite = types.SimpleNamespace(get=lambda k: {"x-netmeeting-answer": no + " " + pr, "x-netmeeting-ticket": t}.get(k, ""))
    def reject(s, code, hs): s.ask = hs[0][1]
real, looked = store.proven, [0]
def count(*a): looked[0] += 1; return real(*a)
store.proven = count
for i in range(100, 140):
    for k in range(8): N.check_password(C("127.0.0.%d" % i), ver)
ok("9 wrong passwords from 40 addresses in a second: few are compared", looked[0] <= 25, looked[0])
if hasattr(store, "Hosts"):
    ok("9 a stranger with the right password has to wait now", N.check_password(C("127.0.0.200", good="secret77"), ver) == "wait")
    t = "ab" * 16; ok("9 the owner's computer gets in meanwhile", N.check_password(C("127.0.0.201", t, "secret77"), ver, [hashlib.sha256(t.encode()).hexdigest()]) is True)
    ok("9 ... its ticket alone opens nothing", N.check_password(C("127.0.0.201", t), ver, [hashlib.sha256(t.encode()).hexdigest()]) is False)
    for b_ in (N.first, N.again): b_.t -= 45
    ok("9 45 s later a stranger who knows it gets in", N.check_password(C("127.0.0.202", good="secret77"), ver) is True)
    N.guess.clear(); N.first, N.again = sip.Bucket(10, 1/30), sip.Bucket(10, 1/60)
    for k in range(500): N.check_password(C("127.0.0.99"), ver)
    ok("9 one computer that floods keeps no other out", N.check_password(C("127.0.0.203", good="secret77"), ver) is True)
    c = C("127.0.0.204", good="secret77"); ok("9 an answer is good for one time", N.check_password(c, ver) is True and N.check_password(c, ver) is None)
    c = C("127.0.0.204", good="secret77"); c.address = "127.0.0.205"; ok("9 and for one address", N.check_password(c, ver) is None)
    for i in range(3000): N.guess["x%d" % i] = sip.Bucket(5, 0)
    ok("9 full table: the oldest goes, not everything", N.check_password(C("127.0.0.206"), ver) is False and len(N.guess) == 1000 and "x2999" in N.guess)
else: ok("9 the owner has a way in while others flood", False)
store.proven = real
# ---- 10
W0, writes = store.write, [0]
def w(*a): writes[0] += 1; return W0(*a)
store.write = w; t = []
try: L = store.Log(lambda s, f: t.append(f))
except TypeError: L = store.Log()
for i in range(20): L.add("Friend %d" % i, "10.0.0.%d" % i, 1402)
for i in range(400): L.add("Evil", "10.9.0.%d" % (i % 30), 1403)
[f() for f in t]; r = json.load(open(store.folder() + "/calls.json"))
ok("10 refused calls push our own out of the list", sum(x["what"] == 1402 for x in r) == 20, sum(x["what"] == 1402 for x in r)); ok("10 and hardly write to the disk", writes[0] <= 5, writes[0]); ok("10 the same caller has one line with a number", any(x.get("n", 1) > 1 for x in r))
v.ph.stop(); x.ph.stop(); ok("closed: no port is open", not [p for p in P if not socket.socket().connect_ex(("127.0.0.2", p))]); done()
