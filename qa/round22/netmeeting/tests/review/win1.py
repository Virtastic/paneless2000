#!/usr/bin/python3
"""win1.py: the windows. Findings 1 (control of a removed one), 2 (control nobody asked for), 5 (Open), 6 (automatically accepted calls), 12 (picture bombs), 13 (offered files), and what
an own look at the Whiteboard and the camera window has found. Needs a display"""
import gui
from base import *
import base, types, io, cairo, base64
from w2k.nm import main, media, share, files, wbdoc, board, ui
from w2k.nm.sharer import Sharer
from gi.repository import Gtk, GLib, Gdk
def spin(t=.2):
    e = time.time() + t
    while time.time() < e: Gtk.main_iteration_do(False) or time.sleep(.005)
# ---- 6
LOG = []
class Cam:
    def __init__(s, dev, *a): LOG.append("on")
    def stop(s): LOG.append("off")
media.Camera = Cam; media.cameras = lambda: [("/dev/none", "cam")]; media.Media._echo_on = lambda *a: None; media.Media._video_up = lambda s: LOG.append("video sent")
v = Pc("127.0.0.2", auto=False, send_video=True, recv_video=False, ready=True)
a = main.App.__new__(main.App); a.set = v.set; a.phone = v.ph; a.media_mod = media; a.media = v.ph.media = media.Media(v.set, a); a.rings, a.tools, a.hosts, a.log_ = {}, {}, {}, store.Log()
a.icon = a.preview = None; a.mine = a.theirs = None; a.note = ""; a.leaving = False; a.loud = 0; a.watch = types.SimpleNamespace(away=False)
a.win = types.SimpleNamespace(mutes=lambda: None, refresh=lambda: None); a.on_picture = a.on_level = a.on_camera = lambda *x: None; v.ph.ui = a
av = "v=0\r\nc=IN IP4 127.0.0.66\r\nm=audio 40000 RTP/AVP 0\r\nm=video 40002 RTP/AVP 98\r\na=rtpmap:98 VP8/90000\r\nm=application 9 TCP/NETMEETING *\r\n"
v.ph.auto = True; r = Raw("127.0.0.66", v.ip); r.invite(av); v.pump(.3); r.final(); r.ack(); v.pump(.3)
ok("6 accepted automatically: the camera does not even blink, the microphone is off", len(v.ph.parties) == 1 and not LOG and a.media.mute_mic, LOG); v.ph.hangup(); v.pump(.5); LOG.clear()
r1, r2 = Raw("127.0.0.66", v.ip), Raw("127.0.0.66", v.ip); r1.invite(); v.pump(.2); r2.invite(av); v.pump(.3); r1.final(); r2.final(); r1.ack(); v.pump(.3); r2.ack(); v.pump(.3)
ok("6 the same with two calls at once", len(v.ph.parties) == 2 and not LOG and not a.media.sending and a.media.mute_mic, LOG); v.ph.hangup(); v.pump(.5); LOG.clear()
v.ph.auto = False; r = Raw("127.0.0.66", v.ip); a.ring = lambda c, j: a.answer(c, True); r.invite(av); v.pump(.3); r.final(); r.ack(); v.pump(.3)
ok("6 a call that somebody accepts has microphone and picture as set", LOG[:1] == ["on"] and "video sent" in LOG and not a.media.mute_mic, LOG); v.ph.hangup(); v.pump(.5)
# ---- 2
sent = []; app = types.SimpleNamespace(phone=v.ph, set=v.set, name_of=lambda i: "M", win=None); real = v.ph.say; v.ph.say = lambda h, b=b"", to=None: sent.append((h, to))
sh = share.Share(app); me = v.ph.conf.id; M = "a" * 12; P0 = []
wins = {"t": "share", "k": "wins", "w": 300, "h": 200, "desktop": True, "wins": [[0, 0, 300, 200, "", 0]]}; state = {"t": "share", "k": "state", "desktop": True, "allow": True, "who": me, "scale": 1}
def look(who=M): sh.on_message(who, "M", wins, b""); w = sh.views[who]; op = w.win.present; w.win.present = lambda: (P0.append(1), op()); return w
def key(w, c): w.key(None, types.SimpleNamespace(type=Gdk.EventType.KEY_PRESS, keyval=ord(c), hardware_keycode=ord(c), state=Gdk.ModifierType(0)))
keys = lambda: "".join(chr(h["s"]) for h, _t in sent if h["k"] == "key" and h["d"]); w = look(); sh.on_message(M, "M", state, b""); [key(w, c) for c in "pw"]
ok("2 control nobody asked for: refused, no window comes up, no key goes out", not w.mine() and not P0 and not keys() and ("rel", M) in [(h["k"], t) for h, t in sent], (w.mine(), len(P0), keys()))
w.request(); sh.on_message(M, "M", state, b""); key(w, "x"); ok("2 asked for: control, but the keyboard is not taken from another window", w.mine() and keys() == "x" and not P0, (keys(), P0))
w.request(); mine = w.mine(); key(w, "y"); ok("2 given back: at once, and the held key is let go", not mine and keys() == "x" and [h for h, _t in sent if h["k"] == "key" and not h["d"]] != [])
sh.on_message(M, "M", state, b""); ok("2 and it does not come back by itself", not w.mine())
sh.on_message(M, "M", {"t": "share", "k": "grant"}, b""); q = [*sh.questions.values()][0]; sh.on_message(M, "M", state, b""); ok("2 an offer that nobody has accepted gives nothing", not w.mine())
q.end(True); sh.on_message(M, "M", state, b""); ok("2 Accept to an offer: control, and the window comes to the front", w.mine() and bool(P0)); sh.on_message(M, "M", dict(state, who=None), b""); ok("2 the other side can end it", not w.mine())
D_ = "d" * 12; P0.clear(); w = look(D_); v.ph.parties["x"] = types.SimpleNamespace(id=D_, asked="rds", begun=False, call=types.SimpleNamespace(secure=True)); sh.on_message(D_, "M", state, b""); one = w.mine() and bool(P0) if hasattr(phone.Phone, "desk") else False
w.request() if w.mine() else 0; sh.on_message(D_, "M", state, b""); ok("2 Remote Desktop Sharing that we logged on to: control at once, but it does not come back after we gave it up", one and not w.mine()); v.ph.parties.clear()
# ---- 12 shared views
for i in range(6): sh.on_message("%012x" % i, "M", dict(wins, w=6000, h=5000), b"")
n = sum(x.w * x.h for x in sh.views.values()); ok("12 shared views: the memory of all together is limited", n <= 64 << 20, "%d million points" % (n >> 20)); [sh.views.pop(k).end() for k in list(sh.views)]
s = cairo.ImageSurface(cairo.FORMAT_RGB24, 4096, 4096); b = io.BytesIO(); s.write_to_png(b); z = b.getvalue(); n = 20
doc = {"whiteboard": 1, "pages": [{"objects": [{"id": "o%d" % i, "k": "pic", "v": [1, "a"], "x": 0, "y": 0, "w": 10, "h": 10, "pic": "p%d" % i} for i in range(n)]}], "pictures": {"p%d" % i: base64.b64encode(z).decode() for i in range(n)}}
def refuses(x):
    try: wbdoc.Doc(M).load(json.dumps(x).encode()); return False
    except ValueError: return True
ok("12 a file with %d KB and 1280 MB of pictures is refused" % (len(json.dumps(doc)) >> 10), refuses(doc))
o1 = doc["pages"][0]["objects"][0]; many = dict(doc, pages=[{"objects": [o1] * 3000}], pictures={"p0": doc["pictures"]["p0"]}); ok("12 one picture shown 3000 times, too", refuses(many))
small = dict(doc, pages=[{"objects": doc["pages"][0]["objects"][:3]}], pictures={k: doc["pictures"][k] for k in ("p0", "p1", "p2")}); ok("12 three such pictures are fine", not refuses(small))
bapp = types.SimpleNamespace(phone=v.ph, set=v.set, name_of=lambda i: "M", win=None, own_ip=lambda: []); B = board.Board(bapp); C = v.ph.conf; v.ph.in_call = lambda: True; bapp.phone.people = {}
rec = lambda op, blob=b"", who=M, **k: B.on_message(who, "M", dict(k, t="wb", op=op), blob); p0 = B.page
for i in range(20): rec("part", z, id="q%d" % i, n=0, of=1); rec("o", page=p0, o=dict(o1, id="b%d" % i, pic="q%d" % i, v=[i + 1, M]))
pts = sum(wbdoc.png_size(x)[0] * wbdoc.png_size(x)[1] for x in B.doc.pics.values()); ok("12 pictures from a peer: limited, too", pts <= 64 << 20, "%d million points" % (pts >> 20))
rec("x", ids=["b%d" % i for i in range(20)]); B.make(); [rec("x", ids=[]) for _ in "a"]; B.surfs["q0"] = 1; B.redraw(); ok("12 a deleted picture is not kept unpacked", "q0" not in B.surfs)
try: r = wbdoc.png_size(z[:20]); short = False
except ValueError: short = True
except Exception as e: short = False
ok("12 a PNG that is cut off is only refused", short)
# ---- 13
app.phone.conf.people = {x * 12: {"name": "M"} for x in "bcdef"}; ft = files.Files(app); up = lambda: [x.who[0] for x in ft.incoming.values() if x.win]
for who in "bcdef":
    for i in range(60):
        for h in ({"k": "offer", "name": "x.txt", "size": 1}, {"k": "stop"}): ft.on_message(who * 12, "M", dict(h, t="file", id="i%d" % i, to=me), b"")
ok("13 60 offers of each of 5 people, all taken back: at most 6 windows each, 12 in all", len(up()) <= 12 and max(map(up().count, "bcdef")) <= 6, len(up())); [x.gone() for x in list(ft.incoming.values())]
# ---- 5
D = W + "/in"; os.makedirs(D); opened = []; files.subprocess = types.SimpleNamespace(Popen=lambda c, **k: opened.append(c), run=lambda *a, **k: None, DEVNULL=None)
from gi.repository import Gio
class App:                                                              # a harmless program for everything: what matters is whether it would be started
    def launch(s, f, c): opened.append(["xdg-open", f[0].get_path()]); return True
    def get_commandline(s): return "viewer"
realapp = Gio.AppInfo.get_default_for_type; Gio.AppInfo.get_default_for_type = staticmethod(lambda t, u: App())
ft.folder = lambda p: opened.append(["folder", p]); png = io.BytesIO(); cairo.ImageSurface(cairo.FORMAT_RGB24, 9, 9).write_to_png(png)
def opens(name, data):
    p = D + "/" + name; open(p, "wb").write(data); opened.clear(); x = types.SimpleNamespace(state="done", path=p, folder=D, tool=ft); files.Incoming.open(x); return opened and opened[0][0] == "xdg-open"
MZ = b"MZ\x90\0\3\0\0\0\4\0\0\0\xff\xff" + b"\0" * 200 + b"PE\0\0" + b"\0" * 300; OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 600
hostile = [("a.cpl", MZ), ("a.msp", OLE), ("a.msi", OLE), ("a.dll", MZ), ("a.txt", MZ), ("a.png", MZ), ("noending", MZ), ("a.pdf", MZ), ("a.scr", MZ), ("a.jpg", b"#!/bin/sh\nid\n"), ("a.txt.exe", MZ), ("b.txt", b"[Desktop Entry]\nExec=id\n"),
           ("c.txt", b"\n #!/bin/sh\n"), ("a.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>"), ("a.html", b"<html><script>1</script>"), ("a.png2", png.getvalue()), ("a.reg", b"REGEDIT4\n"), ("a.docm", b"PK\3\4" + b"\0" * 50), ("a.doc", OLE), ("a.zip", b"PK\3\4" + b"\0" * 50), ("a.hta", b"<html>"), ("a.wsf", b"<job>")]
r = [n for n, d in hostile if opens(n, d)]; ok("5 programs and unknown kinds are only shown in their folder", not r, r)
good = [("t.txt", b"Hello,\nthis is only a text.\n"), ("U.TXT", "Gr\u00fc\u00dfe\n".encode()), ("p.png", png.getvalue()), ("d.pdf", b"%PDF-1.4\n%\xe2\xe3\n1 0 obj\n"), ("s.wav", b"RIFF\x24\0\0\0WAVEfmt \x10\0\0\0\1\0\1\0" + b"\0" * 40), ("j.jpg", b"\xff\xd8\xff\xe0\0\x10JFIF\0" + b"\0" * 40), ("g.gif", b"GIF89a" + b"\0" * 40)]
r = [n for n, d in good if not opens(n, d)]; ok("5 texts, pictures, sound and PDF open", not r, r)
os.symlink(D + "/t.txt", D + "/link.txt"); opened.clear(); files.Incoming.open(types.SimpleNamespace(state="done", path=D + "/link.txt", folder=D, tool=ft)); ok("5 not through a link", not opened or opened[0][0] == "folder"); Gio.AppInfo.get_default_for_type = realapp
# ---- 1, the helper's orders
v.ph.say = real; del v.ph.in_call; v.ph.ui = v; x, y = Raw("127.0.0.66", v.ip), Raw("127.0.0.67", v.ip); v.auto = True; v.ph.conf.people.clear(); call(v, y); call(v, x)
s = Sharer(v.ph, lambda: None); told = []; s.begin = lambda: None; s.tell = told.append; s.share([1], False, True); s.set_allow(True); s.control(x.id); sh.sharer = s; v.left = lambda i, info: sh.gone(i); v.ph.remove(x.id); who = s.who; told.clear(); v.ev.clear()
try: x.fr({"t": "share", "k": "key", "s": 0x61, "d": True})
except OSError: pass
v.pump(.4); [s.act(e[1], e[2]) for e in v.ev if e[0] == "msg"]; ok("1 the one who was removed controls nothing any more, from that moment", who is None and not told, (who, told))
# ---- own look at the Whiteboard
v.ph.in_call = lambda: True; B = board.Board(bapp); B.make(); B.win.show(); boxes = []; board.message = lambda *a, **k: boxes.append(a[2]); p0 = B.page; T = lambda i, n, t="x": {"id": i, "k": "text", "v": [n, M], "x": 1, "y": 1, "c": 0, "t": t}; texts = lambda: sorted(o["t"] for _p, o in B.doc.objs.values())
rec("o", page=p0, o=T("far", (1 << 48) - 1)); mine = lambda t: B.put({"id": wbdoc.new_id(), "k": "text", "x": 1, "y": 1, "c": 0, "t": t, "z": 1})
try: done_ = mine("ours")
except ValueError: done_ = None
ok("+ Whiteboard: a huge version number from a peer does not stop our own changes", bool(done_))
B = board.Board(bapp); B.make(); p0 = B.page; rec = lambda op, blob=b"", who=M, **k: B.on_message(who, "M", dict(k, t="wb", op=op), blob)
def typing(t, o=None): B.start_edit(5, 5, o); B.edit[0].get_buffer().set_text(t)
rec("o", page=p0, o=T("one", 1, "theirs")); typing("changed here", B.doc.objs["one"][1]); rec("x", ids=["one"]); B.stop_edit(); ok("+ a text that is deleted while somebody types in it here is not lost", texts() == ["changed here"], texts())
typing("half a sentence"); rec("lock", on=True); t1 = texts(); rec("lock", on=False); ok("+ nor when somebody locks the contents meanwhile", "half a sentence" in texts() and "half a sentence" not in t1, texts())
rec("page", id="second", z=5.0, v=[9, M]); B.goto("second"); typing("on page two"); rec("px", id="second"); ok("+ nor when its page is deleted", "on page two" in texts(), texts())
kept = []; B.keep_old = lambda raw: kept.append(raw); rec("new", page="fresh"); spin(.2); ok("+ a peer's New asks about what was drawn here", len(kept) == 1 and b"half a sentence" in kept[0], len(kept))
B2 = board.Board(bapp); B = B2; B.make(); q = []; B.ask_keep = lambda raw: q.append(raw)
rec("o", page=B.page, o=T("only", 1)); rec("new", page="fresh"); spin(.2); ok("+ but not about what only the others have drawn", not q)
# ---- the camera's window: a clip that cannot begin leaves nothing behind
from w2k import camera
camera.folder = lambda k: W + "/clips"; fds = len(os.listdir("/proc/self/fd")); C_ = camera.Clip; pl = camera.Gst.parse_launch
class G_:
    @staticmethod
    def parse_launch(t): raise GLib.Error("no element")
    def __getattr__(s, n): return getattr(Gst_, n)
Gst_ = camera.Gst; camera.Gst = G_(); e_ = None
try: C_((320, 240), False, lambda: None)
except GLib.Error: pass
ok("+ camera: a clip that cannot begin leaves no empty file and no open one", not os.listdir(W + "/clips") and len(os.listdir("/proc/self/fd")) <= fds, os.listdir(W + "/clips")); camera.Gst = Gst_
v.ph.stop(); done()
