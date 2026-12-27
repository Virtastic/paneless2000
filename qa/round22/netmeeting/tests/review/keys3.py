#!/usr/bin/python3
"""keys3.py: findings 3 (keys of the desktop with ONE shared program) and 15 (keys stay pressed when the helper is killed), with the real helper on a real X server.
A program that grabs keys as xfsettingsd and marco do must get none of them; the shared window gets what it needs. Without a window manager (Xvfb) or beside one"""
from base import *
import ctypes as C, signal
if len(sys.argv) > 1:
    X = C.CDLL("libX11.so.6"); P_, L, I = C.c_void_p, C.c_ulong, C.c_int; X.XOpenDisplay.restype = P_; X.XDefaultRootWindow.restype = L; X.XDefaultRootWindow.argtypes = [P_]; X.XCreateSimpleWindow.restype = L
    X.XCreateSimpleWindow.argtypes = [P_, L, I, I] + [C.c_uint] * 3 + [L] * 2; X.XSelectInput.argtypes = [P_, L, C.c_long]; X.XMapWindow.argtypes = [P_, L]; X.XKeysymToKeycode.argtypes = [P_, L]; X.XKeysymToKeycode.restype = C.c_ubyte
    X.XGrabKey.argtypes = [P_, I, C.c_uint, L, I, I, I]; X.XNextEvent.argtypes = [P_, P_]; X.XSetInputFocus.argtypes = [P_, L, I, L]; X.XSync.argtypes = [P_, I]; X.XLookupKeysym.argtypes = [P_, I]; X.XLookupKeysym.restype = L; H = C.CFUNCTYPE(I, P_, P_)(lambda *_: 0); X.XSetErrorHandler(H)
    d = X.XOpenDisplay(None); r = X.XDefaultRootWindow(d); ev = (C.c_long * 24)()
    if sys.argv[1] == "grab":
        for sym, mod in ((0xFF61, 0), (0xFF61, 8), (0xFF1B, 4), (0xFF1B, 5), (0xFF1B, 8), (0xFF09, 8), (0xFFEB, 0), (0x20, 8), (0xFFC1, 8), (0xFFFF, 12), (0x74, 12), (0x31, 9), (0x31, 5), (0x20, 4)): X.XGrabKey(d, X.XKeysymToKeycode(d, sym), mod, r, 1, 1, 1)
        X.XSync(d, 0); print("ready", flush=True)
    else:
        w = X.XCreateSimpleWindow(d, r, 50, 50, 200, 150, 0, 0, 0xffffff); X.XSelectInput(d, w, 3); X.XMapWindow(d, w); X.XSync(d, 0); time.sleep(.5); X.XSetInputFocus(d, w, 1, 0); X.XSync(d, 0); print(w, flush=True)
    while 1:
        X.XNextEvent(d, ev); t = C.cast(ev, C.POINTER(I))[0]
        if t in (2, 3): print("+-"[t - 2] + "%X" % X.XLookupKeysym(ev, 0), flush=True)
import importlib.util
sp = importlib.util.spec_from_file_location("xcap", S + "/xcap.py"); xc = importlib.util.module_from_spec(sp); sp.loader.exec_module(xc)
def prog(k): return subprocess.Popen([sys.executable, "-B", __file__, k], stdout=subprocess.PIPE, text=True)
g = prog("grab"); g.stdout.readline(); p = prog("win"); w = int(p.stdout.readline()); s = xc.Share(); s.say = lambda h, b=b"": None
s.order({"c": "share", "clients": [w & ~s.s.mask], "desktop": False, "true": True}); s.order({"c": "control", "on": True}); assert s.focus_ok()
def k(*syms): [s.order({"c": "key", "s": x, "d": True}) for x in syms]; [s.order({"c": "key", "s": x, "d": False}) for x in syms[::-1]]; time.sleep(.02)
CT, SH, AL, WI = 0xFFE3, 0xFFE1, 0xFFE9, 0xFFEB
for c in ((0xFF61,), (AL, 0xFF61), (CT, 0xFF1B), (CT, SH, 0xFF1B), (AL, 0xFF1B), (AL, 0xFF09), (WI,), (WI, 0x72), (AL, 0x20), (AL, 0xFFC1), (CT, AL, 0xFFFF), (CT, AL, 0x74), (AL, SH, 0x31), (CT, SH, 0x31), (CT, 0x20)): k(*c)
s.order({"c": "key", "s": 0xFF1B, "d": True}); s.order({"c": "key", "s": CT, "d": True}); s.order({"c": "key", "s": 0xFF1B, "d": True}); s.order({"c": "key", "s": 0xFF1B, "d": False}); s.order({"c": "key", "s": CT, "d": False})      # Esc held, then Ctrl
for _ in range(6): k(SH)
k(0x61); k(SH, 0x42); k(CT, 0x63); k(CT, SH, 0xFF53); k(AL, 0x66); k(AL); k(0x20AC); time.sleep(.5); g.terminate(); p.terminate(); got, win = g.stdout.read().split(), p.stdout.read().split()
ok("3 what the desktop has grabbed gets nothing", not got, got); ok("3 letters, Shift, Ctrl+C, Ctrl+Shift+Right, Alt+F, Alt alone and signs without a key arrive", all(x in win for x in ("+61", "+62", "+63", "+FF53", "+66")) and win.count("+FFE9") == 2, win)
ok("3 Win+R leaves no R in the program", "+72" not in win); ok("3 modifiers alone (five times Shift: StickyKeys) do not arrive", win.count("+FFE1") <= 2 and all(win.count("+" + m) == win.count("-" + m) for m in ("FFE1", "FFE3", "FFE9")), win.count("+FFE1")); s.let_go()
# ---- 15: the real helper, killed with a key and a button down
X = C.CDLL("libX11.so.6"); X.XOpenDisplay.restype = C.c_void_p; X.XQueryKeymap.argtypes = [C.c_void_p, C.c_char_p]; X.XQueryPointer.argtypes = [C.c_void_p, C.c_ulong] + [C.c_void_p] * 7; X.XDefaultRootWindow.argtypes = [C.c_void_p]; X.XDefaultRootWindow.restype = C.c_ulong; d = X.XOpenDisplay(None)
def down():
    b = C.create_string_buffer(32); X.XQueryKeymap(d, b); x = [(C.c_ulong * 1)() for _ in range(7)]; X.XQueryPointer(d, X.XDefaultRootWindow(d), *x); return sum(bin(c).count("1") for c in b.raw) + bin(x[6][0] & 0x1F00).count("1")
from nm.sharer import Sharer
import types
for how in ("kill", "end", "hang"):
    ph = types.SimpleNamespace(net=types.SimpleNamespace(go=lambda c: c.close(), do=lambda *a: None), conf=types.SimpleNamespace(people={"a": 1}), say=lambda *a, **k: None, post=lambda *a: None)
    h = Sharer(ph, lambda: None); before = down(); h.share([], True, True); h.control("a"); time.sleep(1.5)
    for c in ({"k": "key", "s": 0xFFE1, "d": True}, {"k": "key", "s": 0x61, "d": True}, {"k": "mouse", "e": "down", "x": 5, "y": 5, "b": 1}): h.act("a", c)
    time.sleep(.8); held = down()
    if how == "kill": h.proc.kill(); h.proc.wait()
    if how == "hang": os.kill(h.proc.pid, signal.SIGSTOP)
    h.quit(); time.sleep(.3); after = down(); ok("15 %s: held %d, and nothing stays down" % (how, held - before), held > before and after == before, after - before)
    if after: subprocess.run([sys.executable, S + "/xcap.py", "--release"], timeout=3) if "--release" in open(S + "/xcap.py").read() else subprocess.run(["true"])
done()
