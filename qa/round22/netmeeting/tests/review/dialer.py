#!/usr/bin/python3
"""dialer.py (test machine, session of the user, NetMeeting not running): Phone Dialer's "Internet Call" with friendly and hostile addresses. The real place() of phonedial.py starts
the real conf; a small program in front of it on the PATH writes down what arrives. Then the same addresses go through NetMeeting's own reading. Second half: a directory server that lies"""
import json, os, socket, subprocess, sys, tempfile, threading, time, types
sys.path[:0] = ["/usr/lib/paneless/cpl2", "/usr/share/paneless/cpl", "/usr/lib/paneless-accessories"]
T = tempfile.mkdtemp(); open(T + "/conf", "w").write('#!/usr/bin/python3\nimport json,os,sys\nopen("%s/log","a").write(json.dumps(sys.argv[1:])+"\\n")\n' % T); os.chmod(T + "/conf", 0o755); os.environ["PATH"] = T + ":" + os.environ["PATH"]
import phonedial as D
from w2k.nm import main, phone, store
bad = 0
def ok(w, v, m=""):
    global bad; bad += not v; print("PASS" if v else "FAIL", w, "" if v else m)
me = types.SimpleNamespace(set=types.SimpleNamespace(called=lambda e: None), states=lambda: None, win=None); D.write_log = lambda *a: None
C = next(c for c in vars(D).values() if isinstance(c, type) and "place" in vars(c) and "modem" in vars(c))
def dial(a):
    n = len(got()); C.place(me, {"type": "internet", "name": "x", "address": a}); e = time.time() + 5
    while len(got()) == n and time.time() < e: time.sleep(.02)
    return got()[n:]
got = lambda: [json.loads(x) for x in open(T + "/log")] if os.path.exists(T + "/log") else []
bad_ = ["--gapplication-service", "-h", "/background", "; touch %s/HACKED" % T, "$(touch %s/HACKED)" % T, "`touch %s/HACKED`" % T, "a\ntouch %s/HACKED" % T, "|xterm", "10.9.0.2 /background", "../../etc/passwd.nmw", "/etc/x.cnf",
        "a@b\r\nVia: evil", "%0d%0aVia:%20evil@h", "%2d%2dhelp", "file:///etc/passwd", "x" * 9000, "\u202eabc", "h;transport=tcp?body=1", "<b>x</b>&amp;"]
opened = []; app = types.SimpleNamespace(open_tool=lambda t: opened.append("tool " + t), tools={}, win=None); main.dialogs.place_a_call = lambda a, t="", *k: opened.append(t); main.tell = lambda *a: opened.append("error")
r = [(a, x) for a in bad_ for x in [dial(a)] if not (len(x) == 1 and len(x[0]) == 1 and x[0][0].startswith("callto:"))]; ok("a hostile address is always one single argument that begins with callto:", not r, r); ok("nothing was carried out", not os.path.exists(T + "/HACKED"))
opened.clear(); [main.start_call(app, x[0], "/") for x in got()]; ok("it only ever fills the box Place A Call: no file, no tool, no control characters", len(opened) == len(bad_) and all(not o.startswith("tool ") and o != "error" and o == store.clean(o, 200) for o in opened), opened)
def lines(a): u, h, p, e = phone.address(a); return not e and any(ord(c) < 33 for c in u + h)
ok("and none gives an address with a line end or blank in it", not any(lines(o) for o in opened), opened)
for a in ("10.9.0.2", "bob@10.9.0.2", "10.9.0.2:5070", "a+b@example.net", "+49 30 1234567"):
    opened.clear(); x = dial(a); main.start_call(app, x[0][0], "/"); ok("friendly: " + a, opened == [a.replace(" ", "")], opened)
opened.clear(); main.start_call(app, "callto:ils.example.net/bob+type=directory", "/"); ok("old Web pages: +type= is left out", opened == ["ils.example.net/bob"], opened)
# ---- a directory server that lies
b = D._ber; s = lambda t: b(4, t.encode())
def entry(**k): return b(0x30, b(2, b"\2"), b(0x64, s("cn=x"), b(0x30, *[b(0x30, s(n), b(0x31, s(v))) for n, v in k.items()])))
raw = b"".join(entry(cn="n%d" % i, givenname="A\nB", surname="\u202eC", rfc822mailbox=a[:3000], sipaddress=["", "-1", "9" * 4000, "33556746", "0x7f"][i % 5]) for i, a in enumerate(bad_)) + b(0x30, b(2, b"\2"), b(0x65, b(10, b"\0")))
def serve(l, data): c = l.accept()[0]; c.recv(9999); c.sendall(data); time.sleep(.5); c.close()
def ask(data): l = socket.create_server(("127.0.0.1", 0)); threading.Thread(target=serve, args=(l, data), daemon=True).start(); return D.ask_server("127.0.0.1:%d" % l.getsockname()[1])
try: people = ask(raw)
except Exception as e: people = []; print("   ", type(e).__name__, str(e)[:90])
os.path.exists(T + "/log") and os.unlink(T + "/log"); [dial(ip or mail) for _w, ip, mail in people if ip or mail]
ok("people of a hostile directory server: listed, and the same holds for a click on them", len(people) == len(bad_) and got() and all(len(x) == 1 and x[0].startswith("callto:") for x in got()), (len(people), len(got())))
print("failed:", bad)
