#!/usr/bin/env python3
"""gui.py (session of the user, after call.sh): Chat, Whiteboard and File Transfer of the real program, their questions answered by the test. A and B are in a call."""
import ast, os, subprocess, sys, time
bad = 0
def on(x, code):
    r = subprocess.run(["python3", "/opt/nmt/drive.py", x, "-c", code], capture_output=True, text=True).stdout.strip()
    if "Traceback" in r: print("   !!", x, code[:80], r[-400:])
    try: return ast.literal_eval(r)
    except (ValueError, SyntaxError): return r
def ok(what, v, more=""):
    global bad
    bad += not v; print("PASS" if v else "FAIL", what, "" if v else more, flush=True)
def wait(f, t=6):
    e = time.time() + t
    while time.time() < e:
        r = f()
        if r: return r
        time.sleep(.15)
    return f()
hook = """
from w2k.nm import chat, files, board, dialogs
M.new_id = board.new_id; M.asked = []; M.answers = []; M.paths = []
def message(win, title, text, *a, **k):
    M.asked.append((title, text)); return M.answers.pop(0) if M.answers else (a[1][-1] if len(a) > 1 else None)
def choose(win, title, **k):
    M.asked.append((title, k.get('name', ''))); return M.paths.pop(0) if M.paths else None
for m in (chat, files, board): m.message = message; m.choose = choose
"""
subprocess.run(["rm", "-rf", "/tmp/gui"]); os.makedirs("/tmp/gui", exist_ok=True)
for x in "AB": on(x, hook)
# ------------------------------------------------------------ Chat
for x in "AB": on(x, "a.open_tool('chat')")
on("A", "(a.tools['chat'].text.get_buffer().set_text('Hello <b>&amp; you</b>\\nsecond line'), a.tools['chat'].send())")
t = "a.tools['chat'].buf.get_text(a.tools['chat'].buf.get_start_iter(), a.tools['chat'].buf.get_end_iter(), False)"
ok("chat arrives as plain text", wait(lambda: "Hello <b>&amp; you</b>" in on("B", t)), on("B", t))
on("A", "(a.tools['chat'].to.set_active(1), a.tools['chat'].text.get_buffer().set_text('for you only'), a.tools['chat'].send())")
ok("private message marked", wait(lambda: "for you only" in on("B", t)) and "private" in on("B", t).lower(), on("B", t)); print("  ", repr(on("A", t)))
on("A", "a.phone.say({'t': 'chat', 'text': 'x' * 30000 + '\\u202e\\x07'})"); time.sleep(1)
ok("30000 letters are cut", len(on("B", t)) < 5000)
on("B", "M.paths[:] = ['/tmp/gui/log']; a.tools['chat'].save()"); s = open("/tmp/gui/log.htm").read(); ok("saved as a page, escaped", "&lt;b&gt;&amp;amp; you" in s and "<b>&amp; you" not in s, s[:400])
on("B", "M.paths[:] = ['/tmp/gui/log.txt']; a.tools['chat'].save(True)"); ok("saved as text", "for you only" in open("/tmp/gui/log.txt").read())
on("B", "M.asked[:] = []; M.answers[:] = ['Cancel']; a.phone.say({'t': 'chat', 'text': 'x'}); a.tools['chat'].dirty = True; M.r = a.tools['chat'].close_window()")
ok("closing asks, Cancel keeps", on("B", "(M.r, len(M.asked), a.tools['chat'].shown())") == (False, 1, True), on("B", "(M.r, M.asked)"))
on("B", "M.answers[:] = ['_No']; a.tools['chat'].close_window()"); ok("No closes and clears", on("B", "(a.tools['chat'].shown(), a.tools['chat'].log)") == (False, []))
on("A", "(a.tools['chat'].text.get_buffer().set_text('once more'), a.tools['chat'].send())"); ok("a message opens the window again", wait(lambda: on("B", "a.tools['chat'].shown()")))
on("A", "M.answers[:] = ['_No']; a.tools['chat'].close_window()"); on("B", "M.answers[:] = ['_No']; a.tools['chat'].close_window()")
# ------------------------------------------------------------ Whiteboard
for x in "AB": on(x, "a.open_tool('wb')")
time.sleep(1); b = "a.tools['wb']"
same = lambda: on("A", "sorted((p, sorted(o.items())) for p, o in %s.doc.objs.values()).__repr__()" % b) == on("B", "sorted((p, sorted(o.items())) for p, o in %s.doc.objs.values()).__repr__()" % b)
on("A", "[%s.put({'id': M.new_id(), 'k': k, 'x': 40 + 60 * i, 'y': 40, 'dx': 50, 'dy': 60, 'c': 0xff0000, 'w': 2, 'z': 1.0 + i}) for i, k in enumerate(('rect', 'frect', 'ell', 'line'))]" % b)
n = on("A", "len(%s.doc.objs)" % b); ok("objects on both sides", n and wait(lambda: on("B", "len(%s.doc.objs)" % b) == n) and same(), (n, on("B", "len(%s.doc.objs)" % b)))
on("B", "(%s.select_all(), %s.delete())" % (b, b)); ok("deleted on both", wait(lambda: on("A", "len(%s.doc.objs)" % b) == 0)); on("B", "%s.undelete()" % b); ok("Undelete on both", wait(lambda: on("A", "len(%s.doc.objs)" % b) == n) and same())
on("A", "%s.insert_page()" % b); ok("page 2, synchronized", wait(lambda: on("B", "(%s.doc.order().index(%s.page), len(%s.doc.pages))" % (b, b, b)) == (1, 2)), on("B", "%s.doc.order()" % b))
on("B", "%s.mb.items['Synchronize'].set_active(False)" % b); on("A", "%s.step(-1)" % b); time.sleep(.7); ok("not synchronized: stays", on("B", "%s.doc.order().index(%s.page)" % (b, b)) == 1)
on("B", "%s.mb.items['Synchronize'].set_active(True)" % b); on("A", "%s.step(1)" % b); on("A", "%s.step(-1)" % b); ok("synchronized again", wait(lambda: on("B", "%s.doc.order().index(%s.page)" % (b, b)) == 0))
on("A", "%s.mb.items['Lock Contents'].set_active(True)" % b); ok("locked for the other", wait(lambda: on("B", "(bool(%s.lock), %s.mb.items['New...'].is_sensitive(), %s.mb.items['Lock Contents'].is_sensitive())" % (b, b, b)) == (True, False, False)))
m = on("B", "len(%s.doc.objs)" % b); on("B", "[a.phone.say({'t': 'wb', 'op': 'x', 'ids': [i]}) for i in list(%s.doc.objs)]" % b); time.sleep(.8); ok("lock holds against a peer that ignores it", on("A", "len(%s.doc.objs)" % b) == m, on("A", "len(%s.doc.objs)" % b))
on("A", "%s.mb.items['Lock Contents'].set_active(False)" % b); ok("free again", wait(lambda: on("B", "%s.mb.items['New...'].is_sensitive()" % b)))
on("A", "%s.mb.items['Remote Pointer'].set_active(True)" % b); ok("pointer on the other side", wait(lambda: on("B", "len(%s.pointers)" % b) == 1)); on("A", "%s.mb.items['Remote Pointer'].set_active(False)" % b); ok("pointer gone", wait(lambda: on("B", "len(%s.pointers)" % b) == 0))
on("A", "%s.put_picture(G.IconTheme.get_default().load_icon('paneless-netmeeting', 48, 0))" % b)
ok("picture on both", wait(lambda: on("B", "len(%s.doc.pics)" % b) == 1) and same())
on("A", "M.paths[:] = ['/tmp/gui/plan']; %s.save(True)" % b); ok("saved .nmw", os.path.getsize("/tmp/gui/plan.nmw") > 200); print("  ", os.path.getsize("/tmp/gui/plan.nmw"), on("A", "%s.win.get_title()" % b))
k = on("A", "len(%s.doc.objs)" % b); on("A", "M.asked[:] = []; M.answers[:] = ['_Yes']; %s.reset()" % b); ok("cleared on both", wait(lambda: on("B", "len(%s.doc.objs)" % b) == 0))
on("A", "M.asked[:] = []; M.answers[:] = ['_Yes', '_Yes']; %s.load('/tmp/gui/plan.nmw')" % b); ok("opened on both", wait(lambda: on("B", "len(%s.doc.objs)" % b) == k) and same() and on("B", "len(%s.doc.pages)" % b) == 2, (k, on("B", "len(%s.doc.objs)" % b)))
for name, raw in (("junk.nmw", os.urandom(5000)), ("empty.nmw", b""), ("json.nmw", b"[" * 100000)):
    open("/tmp/gui/" + name, "wb").write(raw); on("A", "M.asked[:] = []; %s.load('/tmp/gui/%s')" % (b, name)); ok("bad file %s refused, page kept" % name, on("A", "(len(M.asked), len(%s.doc.objs))" % b) == (1, k), on("A", "M.asked"))
on("B", "[a.phone.say({'t': 'wb', 'op': o, 'id': 'x' * 9, 'page': 5, 'o': {'id': [], 'k': 'pic', 'x': 1e400, 'z': None}, 'z': 'a', 'v': -1, 'ids': 7, 'x': {}, 'y': [], 'on': 3}) for o in ('put', 'x', 'o', 'page', 'px', 'at', 'ptr', 'lock', 'begin', 'part')]"); time.sleep(.6)
ok("nonsense ignored", on("A", "len(%s.doc.objs)" % b) == k)
for x in "AB": on(x, "(setattr(%s, 'dirty', False), %s.close_window())" % (b, b))
# ------------------------------------------------------------ File Transfer
got = "/home/test/gotB"; subprocess.run(["rm", "-rf", got])
for n_, d in (("one.txt", b"hello\n"), ("big.bin", os.urandom(30 << 20)), ("run.sh", b"#!/bin/sh\ntouch /tmp/gui/STARTED\n"), ("nothing", b"")): open("/tmp/gui/" + n_, "wb").write(d)
os.chmod("/tmp/gui/run.sh", 0o755)
for x in "AB": on(x, "a.open_tool('ft')")
f = "a.tools['ft']"; inc = "[(x.name, x.state, x.path) for x in %s.incoming.values()]" % f
on("A", "(%s.put(['/tmp/gui/one.txt']), %s.send_all())" % (f, f)); ok("file asks first, nothing written", wait(lambda: on("B", inc) == [("one.txt", "ask", None)]) and not os.path.exists(got), on("B", inc))
on("B", "[x.accept() for x in %s.incoming.values()]" % f); ok("accepted", wait(lambda: os.path.exists(got + "/one.txt")) and open(got + "/one.txt").read() == "hello\n"); ok("Status Sent", wait(lambda: on("A", "%s.rows[0].text()" % f)) == "Sent", on("A", "%s.rows[0].text()" % f))
on("B", "[x.close() for x in list(%s.incoming.values())]" % f)
on("A", "(%s.put(['/tmp/gui/one.txt', '/tmp/gui/big.bin', '/tmp/gui/run.sh', '/tmp/gui/nothing']), %s.send_all())" % (f, f))
def take(yes=True):
    wait(lambda: any(r[1] == "ask" for r in on("B", inc)), 8); on("B", "[x.accept() if %s else x.delete() for x in list(%s.incoming.values()) if x.state == 'ask']" % (yes, f))
for i in range(4): take()
ok("four files", wait(lambda: len([p for p in os.listdir(got) if not p.startswith(".")]) == 5, 60), os.listdir(got)); print("  ", sorted(os.listdir(got)))
ok("same content", open(got + "/big.bin", "rb").read() == open("/tmp/gui/big.bin", "rb").read()); ok("not executable, not started", not os.access(got + "/run.sh", os.X_OK) and not os.path.exists("/tmp/gui/STARTED"))
on("B", "[x.close() for x in list(%s.incoming.values())]" % f); before = sorted(os.listdir(got)); on("A", "M.asked[:] = []; %s.put(['/tmp/gui/one.txt']); %s.send_all()" % (f, f)); take(False)
ok("refused: sender told, nothing kept", wait(lambda: on("A", "M.asked")) and sorted(os.listdir(got)) == before, on("A", "M.asked")); print("  ", on("A", "(M.asked, %s.rows[-1].text())" % f))
on("A", "%s.put(['/tmp/gui/big.bin']); %s.send_all()" % (f, f)); wait(lambda: any(r[1] == "ask" for r in on("B", inc)))
on("B", "M.x = [x for x in %s.incoming.values() if x.state == 'ask'][0]; M.x.accept(); M.old = M.x.data; M.x.data = lambda n, bl: (M.old(n, bl), M.x.delete() if n == 20 else None)" % f); time.sleep(3)
ok("stopped in the middle: nothing stays", sorted(os.listdir(got)) == before, os.listdir(got)); print("  ", on("A", "%s.rows[-1].text()" % f))
say = lambda **h: on("A", "a.phone.say(%r, to=a.phone.conf.host if a.phone.conf.host != a.phone.conf.id else list(a.phone.conf.people)[0])" % dict({"t": "file"}, **h))
names = list(enumerate(("../../.bashrc", "/etc/passwd", "..", ".", "", "a\x00b\n\u202egpj.exe", "x" * 5000 + ".txt", "C:\\WINNT\\win.ini", ".profile", 7, "CON", "con\u0301" * 300)))
r = []
for part in (names[:6], names[6:]):                                 # one person has at most 6 windows, so in two halves
    for i, nm in part: say(k="offer", id="h%d" % i, name=nm, size=3)
    time.sleep(1); r += on("B", inc); part[0][0] or on("B", "[x.gone() for x in list(%s.incoming.values())]" % f)
print("  ", [x[0][:40] for x in r]); ok("hostile names: no path, no hidden file", len(r) == 12 and all(x[0] and "/" not in x[0] and "\\" not in x[0] and not x[0].startswith(".") and len(x[0].encode()) <= 255 and "\u202e" not in x[0] for x in r), r)
for i in range(30): say(k="offer", id="f%d" % i, name="f%d" % i, size=1 << 60 if i % 3 == 0 else -1 if i % 3 == 1 else 5)
time.sleep(1); ok("at most 6 questions of one person", len(on("B", inc)) == 6, len(on("B", inc)))
on("B", "[x.accept() for x in %s.incoming.values()]" % f); time.sleep(.5)
for i in range(12): say(k="end", id="h%d" % i, sum="0")
time.sleep(1); ok("wrong length: nothing kept", sorted(os.listdir(got)) == before, os.listdir(got)); on("B", "[x.gone() for x in list(%s.incoming.values())]" % f)
on("B", "a.set['folder'] = '/etc'"); on("A", "%s.put(['/tmp/gui/one.txt']); %s.send_all()" % (f, f)); on("B", "M.asked[:] = []"); take(); time.sleep(.5); q = on("B", "M.asked"); print("  ", q); ok("folder without rights: asked for another", len(q) == 1 and on("B", inc)[0][1] == "ask", q)
on("B", "[x.delete() for x in list(%s.incoming.values())]; a.set['folder'] = '/home/test/gotB'" % f)
# ------------------------------------------------------------ the call ends in the middle of a file
on("A", "%s.put(['/tmp/gui/big.bin']); %s.send_all()" % (f, f)); wait(lambda: any(r[1] == "ask" for r in on("B", inc))); on("B", "M.x = [x for x in %s.incoming.values() if x.state == 'ask'][0]; M.x.accept(); M.old = M.x.data; M.x.data = lambda n, bl: (M.old(n, bl), a.phone.hangup() if n == 20 else None)" % f); time.sleep(3)
ok("call ends: nothing half stays", sorted(os.listdir(got)) == before, os.listdir(got)); ok("both out of the call", wait(lambda: on("A", "len(a.phone.people)") == 0), on("A", "(a.phone.people, a.phone.parties, a.phone.conf.people)")); print("  ", on("A", "%s.rows[-1].text()" % f), on("B", "[x.page.w[313].get_text() for x in %s.incoming.values()]" % f))
print("failed:", bad)
