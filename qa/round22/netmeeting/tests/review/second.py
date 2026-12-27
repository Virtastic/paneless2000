#!/usr/bin/python3
"""second.py: what the second review of NetMeeting has found (2026-12-27). S1 the logon box, S2 answers that are no answers, A/A2 control, B play lists, C passwords in the open, D a dead helper. Needs a display"""
import gui
from base import *
import types, ssl, traceback, signal
from w2k.nm import dialogs, share, files, main, rds, media
from w2k.nm.sharer import Sharer
from gi.repository import Gtk, GLib, Gdk
def spin(t=.2, until=None):
    e = time.time() + t
    while time.time() < e and not (until and until()): Gtk.main_iteration_do(False) or time.sleep(.005)
boxes = lambda: [w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Dialog) and w.get_visible()]
# ---- S1, C: the real boxes, filled in by the main loop as by a user
def with_box(fn, act):
    st = {}
    def go():
        d = next((w for w in boxes() if hasattr(w, "page")), None)
        if not d: return True
        act(d, st); return False
    GLib.timeout_add(50, go)
    try: st["out"] = fn()
    except Exception as e: st["out"] = repr(e)
    [w.destroy() for w in boxes()]; return st
app = types.SimpleNamespace(win=None); c = types.SimpleNamespace(address="10.0.0.1", out=True, print="ab" * 32)
def fill(d, st): st["grey"] = not d.page.w[1].get_sensitive(); d.page.w[1000].set_text("goose-42-test"); st["cert"] = store.number(c.print) in d.page.w[1015].get_buffer().get_property("text"); d.page.w[1].clicked()
st = with_box(lambda: dialogs.rds_logon(app, c, False), fill); ok("S1 the real logon box takes the password and shows the certificate's number", st["out"] == "goose-42-test" and st.get("grey") and st.get("cert"), st)
st = with_box(lambda: dialogs.rds_logon(app, c, False), lambda d, s: d.response(-6)); ok("S1 Cancel gives none", st["out"] is None, st)
got = []; set_ = store.Settings(); happ = types.SimpleNamespace(win=None, set=set_, phone=types.SimpleNamespace(host=lambda *a: got.append(a)), refresh=lambda: None)
def fill(d, st):
    p = d.page; p.check(1202, False); p.w[1061].set_text("x"); st["with"] = (p.check(1202), p.w[1202].get_sensitive()); p.w[1061].set_text(""); st["without"] = (p.check(1202), p.w[1202].get_sensitive()); p.w[1061].set_text("pw"); d.response(-5)
host = next(f for n, f in vars(dialogs).items() if callable(f) and "app.phone.host(" in (__import__("inspect").getsource(f) if getattr(f, "__module__", "") == dialogs.__name__ else ""))
st = with_box(lambda: host(happ), fill); ok("C Host a Meeting: a password turns security on, without one it is the user's choice again", st.get("with") == (True, False) and st.get("without") == (False, True) and got and got[0][2], (st, got))
# ---- S2, over TLS
class Tls:
    def __init__(s, ip, vip):
        x = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); x.check_hostname, x.verify_mode = False, ssl.CERT_NONE; s.s = x.wrap_socket(socket.create_connection((vip, P[1]), 3, (ip, 0))); s.b = b""
    def sendto(s, d, _a): s.s.sendall(d.replace(b"SIP/2.0/UDP", b"SIP/2.0/TLS"))
    def recv(s, _n):
        s.s.settimeout(3)
        while b"\r\n\r\n" not in s.b: s.b += s.s.recv(65000)
        h, _, r = s.b.partition(b"\r\n\r\n"); m = re.search(rb"(?i)content-length: *(\d+)", h); n = int(m[1]) if m else 0
        while len(r) < n: r += s.s.recv(65000)
        s.b = r[n:]; return h + b"\r\n\r\n" + r[:n]
def raw(ip): r = Raw(ip, v.ip); r.u.close(); r.u = Tls(ip, v.ip); return r
class V(Pc):
    raised = 0
    def pump(self, t=.4, until=None):
        e = time.time() + t
        while time.time() < e:
            try: super().pump(max(.01, e - time.time()), until); return
            except Exception: V.raised += 1
v = V("127.0.0.2"); v.ph.host("Plan", "secret77", True, True, True, {"share": True}); v.pump(.3); waiting = lambda: sum(c.state == "incoming" for c in v.ph.net.sip.calls.values())
def ask(ip, extra=""):
    r = raw(ip); r.invite(extra=extra); v.pump(.3)
    try: return r.final(), r
    except OSError: return 0, r
def left(ip): b = v.ph.net.guess.get(ip); return b.left if b else 5
code, r = ask("127.0.0.66"); q = re.search(r"X-NetMeeting-Ask: \S+ (\S+) (\S+)", r.resp); ok("S2 asked over an encrypted line", code == 403 and bool(q), code)
res = []
for i, a in enumerate(("\u00e9" * 5, "\u00e9" * 64, "A" * 64, "0" * 63)):
    ip = "127.0.1.%d" % (i + 1); _c, r = ask(ip); n = re.search(r"X-NetMeeting-Ask: \S+ (\S+) (\S+)", r.resp); n = n[2] if n else "0" * 32; b = left(ip); code, _r = ask(ip, "X-NetMeeting-Answer: %s %s\r\n" % (n, a)); res.append((code, round(b - left(ip), 1)))
ok("S2 a proof with odd signs: answered at once, and counted as wrong", all(x == (403, 1.0) for x in res), res)
_c, r = ask("127.0.1.9"); n = re.search(r"X-NetMeeting-Ask: \S+ (\S+) (\S+)", r.resp); n = n[2] if n else "0" * 32
good = store.proof("secret77", v.ph.meeting["lock"]["salt"], n, v.ph.net.print); code, _r = ask("127.0.1.9", "X-NetMeeting-Answer: %s %s\r\nX-NetMeeting-Ticket: \u00e9\u00e9\r\n" % (n, good)); ok("S2 an odd ticket: the same", code == 403 and left("127.0.1.9") < 4.2, (code, left("127.0.1.9")))
ok("S2 no call waits and nothing was raised", waiting() == 0 and V.raised == 0, (waiting(), V.raised))
_c, r = ask("127.0.1.20"); n = re.search(r"X-NetMeeting-Ask: \S+ (\S+) (\S+)", r.resp); n = n[2] if n else "0" * 32
code, r = ask("127.0.1.20", "X-NetMeeting-Answer: %s %s\r\n" % (n, store.proof("secret77", v.ph.meeting["lock"]["salt"], n, v.ph.net.print))); ok("S2 the right password from somebody else gets in", code == 200, code); v.ph.hangup(); v.pump(.4)
print("   (three errors on purpose follow)", flush=True); old = v.ph.why_not; hush = traceback.print_exc; traceback.print_exc = lambda *a: None
def boom(*a, **k): raise RuntimeError("on purpose")
v.ph.why_not = boom; codes = [ask("127.0.2.%d" % i)[0] for i in range(1, 5)]; v.ph.why_not = old; ok("S2 an error while a call is looked at: the call ends, the next one is heard", waiting() == 0 and 0 not in codes, (codes, waiting()))
olda = v.ph._theirs; v.ph.audio_ok, okk = boom, v.ph.audio_ok; code, _r = ask("127.0.2.9"); v.ph.audio_ok = okk; ok("S2 an error in Accept: the same", waiting() == 0 and code >= 400 and not v.ph.parties, (code, waiting()))
rj = v.ph.net.ask_password; v.ph.host("Plan", "secret77", True, True, True, {}); v.pump(.2); v.ph.net.ask_password = boom; code, _r = ask("127.0.2.10"); v.ph.net.ask_password = rj; ok("S2 an error in the network's half: the same", waiting() == 0 and code >= 400, (code, waiting())); v.ph.hangup(); v.pump(.3); traceback.print_exc = hush
# ---- C, the caller
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("127.0.0.66", P[0])); s.settimeout(3); out = {}
for kind in ("meeting", "again"):
    v.ev.clear(); d = {"text": "x", "raw": "x", "secure": False, "host": "x", "gateway": False, "call": None, "stop": False, "answer": None}; v.ph.dialing = d; v.ph._dial(d, "", "127.0.0.66", 0); v.pump(.3); m, a = next(x for x in iter(lambda: s.recvfrom(65000), None) if x[0].startswith(b"INVITE")); m = m.decode(); g = lambda n: re.search(r"(?mi)^%s: (.*?)\r" % n, m)[1]
    s.sendto(("SIP/2.0 403 Forbidden\r\nVia: %s\r\nFrom: %s\r\nTo: %s;tag=9\r\nCall-ID: %s\r\nCSeq: 1 INVITE\r\nX-NetMeeting-Ask: %s %s %s\r\nContent-Length: 0\r\n\r\n" % (g("Via"), g("From"), g("To"), g("Call-ID"), kind, "ab" * 16, "cd" * 16)).encode(), a); v.pump(.4); out[kind] = [e[0] for e in v.ev]; v.ph.cancel(); v.pump(.2)
s.close(); ok("C no meeting password over a line that is not encrypted, but a reason", all("need_password" not in e and "call_failed" in e for e in out.values()), out)
v.ph.host("Plan", "pw", False, True, True, {}); ok("C a hosted meeting with a password is a secure one", v.ph.secure_now() is True); v.ph.hangup(); v.pump(.3)
# ---- S3: found with the real box (a refused secure call left its connection open: after six quick tries "nobody is there")
w2 = Pc("127.0.0.3"); v.ph.host("Plan", "secret77", True, True, True, {}); v.pump(.3); n = []
for i in range(8):
    w2.ev.clear(); d = {"text": "x", "raw": "x", "secure": True, "host": "x", "gateway": False, "call": None, "stop": False, "answer": None}; w2.ph.dialing = d; w2.ph._dial(d, "", v.ip, 0); e = time.time() + 3
    while time.time() < e and not any(x[0] in ("need_password", "call_failed") for x in w2.ev): v.pump(.05); w2.pump(.05)
    n.append(w2.ev[-1][0]); v.pump(.2)
ok("S3 eight quick secure calls that are refused: every one is answered, no connection stays open", n == ["need_password"] * 8 and not [k for k in v.ph.net.sip.conns if k[0] == w2.ip], n); w2.ph.stop(); v.ph.hangup(); v.pump(.3)
# ---- A
sent = []; real = v.ph.say; v.ph.say = lambda h, b=b"", to=None: sent.append((h, to)); app = types.SimpleNamespace(phone=v.ph, set=v.set, name_of=lambda i: "M", win=None, say=lambda *a: None); A_, B_ = "a" * 12, "b" * 12; v.ph.conf.people = {A_: {"name": "M"}, B_: {"name": "N"}}; me = v.ph.conf.id
sh = share.Share(app); on = lambda sender, **h: sh.on_message(sender, "M", dict(h, t="share"), b""); wins = lambda: on(A_, k="wins", w=300, h=200, desktop=True, wins=[[0, 0, 300, 200, "", 0]]); state = lambda: on(A_, k="state", desktop=True, allow=True, who=me, scale=1)
def desk_call():
    p = phone.Party(types.SimpleNamespace(id="x", secure=True)); p.id, p.asked = A_, "rds"; v.ph.parties["x"] = p
desk_call(); wins(); state(); first = sh.views[A_].mine(); sh.views[A_].release(); state(); second = sh.views[A_].mine(); on(A_, k="close"); wins(); state(); ok("A Remote Desktop Sharing: control with the logon, once; not back after it was given up, also not with a new window", first and not second and not sh.views[A_].mine(), (first, second, sh.views[A_].mine()))
on(A_, k="close"); desk_call(); wins(); state(); ok("A a new logon has it again", sh.views[A_].mine()); v.ph.parties.clear(); on(A_, k="close")
# ---- A2
x = sh.sharer; x.begin = lambda: None; x.tell = lambda h: None; x.quit = lambda: None; r = []
x.share([1], False, True); x.set_allow(True); sh.grant(B_); x.set_allow(False); x.set_allow(True); on(B_, k="take"); r.append(x.who); sh.grant(B_); x.share([1, 2], False, True); on(B_, k="take"); r.append(x.who); sh.forward = B_; x.set_allow(False); x.set_allow(True); on(B_, k="take"); r.append(x.who); ok("A2 an old offer is not good any more after Prevent Control or when something else is shared", r == [None] * 3, r)
sh.grant(B_); on(B_, k="take"); ok("A2 one that is still open is", x.who == B_); x.stop(); sent.clear(); x.set_allow(True); ok("A2 nothing shared: nobody is told anything", not [h for h, _t in sent if h.get("k") == "state"], sent)
# ---- B
from gi.repository import Gio
rg = Gio.AppInfo.get_default_for_type; Gio.AppInfo.get_default_for_type = staticmethod(lambda *a: types.SimpleNamespace(get_commandline=lambda: "viewer")); os.makedirs(W + "/f"); r = {}
for n, d in (("a.wmv", b"[Reference]\r\nRef1=http://10.0.0.1/x\r\n"), ("a.wma", b"[Reference]\r\nRef1=http://10.0.0.1/x\r\n"), ("b.wmv", bytes.fromhex("3026b2758e66cf11a6d900aa0062ce6c") + b"\0" * 200), ("a.asf", b"[Reference]\r\n")): open(W + "/f/" + n, "wb").write(d); r[n] = bool(files.viewer(W + "/f/" + n))
Gio.AppInfo.get_default_for_type = rg; ok("B a list of addresses is not opened as a film, a film is", r == {"a.wmv": False, "a.wma": False, "b.wmv": True, "a.asf": False}, r)
# ---- D
def helper():
    h = Sharer(v.ph, lambda: None); h.share([], True, True); h.set_allow(True); h.control(B_); v.pump(.8); return h
h = helper(); p = h.proc; p.kill(); v.pump(1, lambda: not h.sharing()); ok("D the helper is killed: nothing is shared any more, the others are told", not h.sharing() and h.who is None and any(x.get("k") == "close" for x, _t in sent), h.sharing())
h = helper(); p = h.proc; sent.clear(); os.kill(p.pid, signal.SIGSTOP); n = 0
while h.proc is p and n < 300000: h.act(B_, {"k": "mouse", "e": "move", "x": 5, "y": 5, "b": 0}); n += 1
ok("D the helper hangs: the same, at once", not h.sharing() and h.who is None and [x.get("k") for x, _t in sent][-1:] == ["close"], (h.sharing(), [x.get("k") for x, _t in sent][-3:], n)); h.quit()
v.ph.say = real; v.ph.stop(); done()
