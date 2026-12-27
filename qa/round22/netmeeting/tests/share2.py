#!/usr/bin/env python3
"""share2.py (session of the user, after share1.sh): nothing of other windows gets out, control only as agreed. A shares, B looks."""
import ast, os, subprocess, sys, time
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
bad = 0
def on(x, code):
    r = subprocess.run(["python3", "/opt/nmt/drive.py", x, "-c", code], capture_output=True, text=True).stdout.strip()
    try: return ast.literal_eval(r)
    except (ValueError, SyntaxError): return r
def ok(what, v):
    global bad
    print("PASS" if v else "FAIL", what, flush=True); bad += not v
def text(): return subprocess.run("xdotool search --name Notepad 2>/dev/null | head -1", shell=True, capture_output=True, text=True).stdout
# a pink window that is not shared lies over Notepad, moves about and changes size, and Notepad does, too
pink = subprocess.Popen(["python3", "-c", """
import gi, itertools
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GLib
w = Gtk.Window(title='Pink'); w.override_background_color(0, Gdk.RGBA(1,0,1,1)); w.set_default_size(300,200); w.show_all(); w.set_keep_above(True)
n = itertools.count()
def go():
    i = next(n); w.move(300 + 37*i % 500, 150 + 53*i % 300); w.resize(200 + 31*i % 300, 120 + 17*i % 200); return True
GLib.timeout_add(120, go); Gtk.main()"""])
on("B", """
from w2k.nm import share, wbdoc
import io, cairo
M.pinks = 0; M.tiles = 0
old = share.View.message
def message(self, h, blob):
    if h['k'] == 'tile':
        s = cairo.ImageSurface.create_from_png(io.BytesIO(blob)); d = bytes(s.get_data()); M.tiles += 1
        M.pinks += sum(d[i] > 240 and d[i+1] < 12 and d[i+2] > 240 for i in range(0, len(d), 4))
    return old(self, h, blob)
share.View.message = message""")
for i in range(10):
    on("A", "a.tools['share'].sharer.share(a.tools['share'].sharer.clients, False, %s)" % bool(i % 2)); time.sleep(.6)
wid = on("B", "[v.wins[0][5] for v in a.tools['share'].views.values()][0]")
on("A", """
import gi
gi.require_version('Wnck','3.0')
from gi.repository import Wnck
s = Wnck.Screen.get_default(); s.force_update()
M.note = [w for w in s.get_windows() if 'Notepad' in w.get_name()][0]""")
for i in range(14):
    on("A", "M.note.set_geometry(0, 15, %d, %d, %d, %d)" % (100 + 40 * i % 300, 100 + 30 * i % 200, 400 + 67 * i % 400, 300 + 43 * i % 300)); time.sleep(.35)
r = on("B", "(M.tiles, M.pinks)"); print("  ", r); ok("nothing of another window in %d pictures" % r[0], r[0] > 50 and r[1] == 0)
pink.kill(); time.sleep(.5)
on("A", "M.note.set_geometry(0, 15, 330, 180, 600, 400)"); time.sleep(1)
# control
v = "[*a.tools['share'].views.values()][0]"
note = "__import__('subprocess').run(['xprop','-id',str(M.note.get_xid()),'WM_NAME'],capture_output=True,text=True).stdout"
def send(k, **m): on("B", "%s.say(%r, **%r)" % (v, k, m))
def typed(s):
    for c in s:
        send("key", s=ord(c), d=True); send("key", s=ord(c), d=False)
def body():
    "what is in Notepad: select all, copy, read the clipboard"
    for d, k in ((1, "ctrl+a"), (1, "ctrl+c")): subprocess.run(["python3", "/opt/nmt/keys.py", k])
    time.sleep(.4); return subprocess.run(["python3", "/opt/nmt/keys.py", "clip"], capture_output=True, text=True).stdout.strip()
x, y = 330 + 200, 180 + 200
send("mouse", e="down", x=x, y=y, b=1); send("mouse", e="up", x=x, y=y, b=1); typed("no"); time.sleep(.3)
on("A", "M.note.activate(0)"); time.sleep(.4); ok("nobody can type before control was given", "no" not in body())
on("A", "a.tools['share'].toggle_control()"); time.sleep(.3); on("B", v + ".request()"); time.sleep(.5)
ok("asking while control is not allowed gets no question", on("A", "len(a.tools['share'].questions)") == 0)
time.sleep(.5); subprocess.run(["python3", "/opt/nmt/keys.py", "Escape"]); time.sleep(.3)
on("A", "a.tools['share'].toggle_control()"); time.sleep(.3); on("B", v + ".request()"); time.sleep(.6)
ok("a request is a question at the one who shares", on("A", "[*a.tools['share'].questions]") == ["req"] and on("A", "a.tools['share'].sharer.who") is None)
on("A", "a.tools['share'].questions['req'].end(False)"); time.sleep(.6); ok("Reject: no control", on("A", "a.tools['share'].sharer.who") is None and not on("B", v + ".asking"))
on("B", "[w.response(-5) for w in G.Window.list_toplevels() if isinstance(w, G.Dialog) and w.get_visible()]"); time.sleep(.3)
on("B", v + ".request()"); time.sleep(.5); on("A", "a.tools['share'].questions['req'].end(True)"); time.sleep(.6)
ok("Accept: control, and both say so", on("B", v + ".mine()") is True and "controlled by Person B" in on("A", "a.tools['share'].sign.label.get_text()"))
send("mouse", e="down", x=x, y=y, b=1); send("mouse", e="up", x=x, y=y, b=1); time.sleep(.5); typed("Typed by B: Zq!? \u20ac\u00fc"); time.sleep(.8)
on("A", "M.sh = a.tools['share'].sharer.who"); ok("still in control after typing", on("A", "M.sh is not None") is True)
b = body(); print("  ", repr(b)); ok("it arrives, with signs that are on no key here", b.startswith("Typed by B: Zq!?") and "\u20ac\u00fc" in b)
# outside of the shared window: nothing may happen. A second Notepad-like target that is not shared
log = "/tmp/target.log"; open(log, "w").close()
t = subprocess.Popen(["python3", "-c", """
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk
w = Gtk.Window(title='Target'); w.set_default_size(200,300); w.move(20,420); f = open('/tmp/target.log','a')
e = Gtk.Entry(); w.add(e); w.set_events(0xffffff)
for s in ('button-press-event','key-press-event'):
    e.connect(s, lambda w, ev, s=s: f.write(s + '\\n') or f.flush() and False)
w.show_all(); w.present(); Gtk.main()"""]); time.sleep(1.5)
send("mouse", e="down", x=100, y=500, b=1); send("mouse", e="up", x=100, y=500, b=1); time.sleep(.3); typed("secret"); time.sleep(.6)
ok("clicks and keys reach no window that is not shared", open(log).read() == "")
for m in ((0xffeb,), (0xffe3, 0xffe9, ord("t"))):
    for s in m: send("key", s=s, d=True)
    for s in reversed(m): send("key", s=s, d=False)
time.sleep(1); ok("no key of the system (Windows key, Ctrl+Alt+T)", on("A", "[w.get_name() for w in (M.note.get_screen().force_update(), M.note.get_screen())[1].get_windows() if 'erminal' in w.get_name() or 'Command' in w.get_name()]") == [])
t.kill()
# somebody else speaks, nonsense
who = on("A", "a.tools['share'].sharer.who")
on("B", v + ".say('mouse', e='down', x='1', y=None, b=99)"); on("B", v + ".say('key', s=-5, d=1)"); on("B", v + ".say('raise', w=1)"); on("A", "a.tools['share'].on_message('ffffffffffff','x',{'t':'share','k':'key','s':65,'d':True},b'')")
time.sleep(.5); ok("nonsense does nothing", on("A", "a.tools['share'].sharer.who") == who and on("A", "a.tools['share'].sharer.proc.poll()") is None)
on("A", "a.tools['share'].toggle_control()"); time.sleep(.5); ok("Prevent Control ends it", on("B", v + ".mine()") is False and on("A", "a.tools['share'].sharer.who") is None)
on("A", "a.tools['share'].toggle_control()"); on("A", "a.tools['share'].grant(a.tools['share'].app.phone.parties[[*a.phone.parties][0]].id)"); time.sleep(.5)
ok("Grant asks the other one", on("B", "len(a.tools['share'].questions)") == 1); on("B", "[*a.tools['share'].questions.values()][0].end(True)"); time.sleep(.5); ok("and gives control", on("B", v + ".mine()") is True)
print("NOW A LOCAL KEY", flush=True)
for _ in range(40):
    time.sleep(.25)
    if on("A", "a.tools['share'].sharer.who") is None: break
ok("a key of the person who sits here takes control back", on("A", "a.tools['share'].sharer.who") is None and on("B", v + ".mine()") is False)
on("A", "a.tools['share'].sharer.stop()"); time.sleep(.5); ok("Unshare All: window and sign are gone, the helper too", on("B", "len(a.tools['share'].views)") == 0 and on("A", "a.tools['share'].sign") is None and not subprocess.run(["pgrep", "-f", "nm/xcap.p[y]"], capture_output=True).stdout)
print("failed:", bad)
