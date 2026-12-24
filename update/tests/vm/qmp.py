#!/usr/bin/env python3
"""qmp.py SOCKET CMD ARGS: drive one test VM (shot, key, type, click, dclick, rclick, move, quit, hmp, wh W H).
Screen size for the mouse comes from the last screenshot of this VM (SOCKET.size), 1280x800 at first."""
import json, os, socket, sys, time
sock, cmd, a = sys.argv[1], sys.argv[2], sys.argv[3:]
s = socket.socket(socket.AF_UNIX); s.connect(sock); f = s.makefile("rw")
def rd():
    while True:
        m = json.loads(f.readline())
        if "event" not in m: return m
def send(ex, args=None):
    f.write(json.dumps({"execute": ex, **({"arguments": args} if args else {})}) + "\n"); f.flush(); return rd()
rd(); send("qmp_capabilities")
try: SW, SH = map(int, open(sock + ".size").read().split())
except OSError: SW, SH = 1280, 800
def move(x, y):
    send("input-send-event", {"events": [{"type": "abs", "data": {"axis": k, "value": int(v * 32767 / m)}} for k, v, m in (("x", x, SW), ("y", y, SH))]})
def btn(b, down): send("input-send-event", {"events": [{"type": "btn", "data": {"down": down, "button": b}}]})
SYM = {" ": "spc", "-": "minus", ".": "dot", "/": "slash", "\n": "ret", "\t": "tab", "=": "equal", "'": "apostrophe", ",": "comma", ";": "semicolon",
       "[": "bracket_left", "]": "bracket_right", "\\": "backslash", "`": "grave_accent"}
SH_ = dict(zip('_:|>~&"*$()<{}!#%^+?@', ["minus", "semicolon", "backslash", "dot", "grave_accent", "7", "apostrophe", "8", "4", "9", "0", "comma",
      "bracket_left", "bracket_right", "1", "3", "5", "6", "equal", "slash", "2"]))
if cmd == "shot":
    r = send("screendump", {"filename": a[0], "format": "png"})
    time.sleep(.2); d = open(a[0], "rb").read(24); w, h = int.from_bytes(d[16:20], "big"), int.from_bytes(d[20:24], "big")
    open(sock + ".size", "w").write("%d %d" % (w, h)); print(w, h)
elif cmd == "key": send("send-key", {"keys": [{"type": "qcode", "data": k} for k in a]})
elif cmd == "type":
    for ch in " ".join(a).replace("\\n", "\n"):
        k = [SYM[ch]] if ch in SYM else ["shift", SH_[ch]] if ch in SH_ else ["shift", ch.lower()] if ch.isupper() else [ch]
        send("send-key", {"keys": [{"type": "qcode", "data": x} for x in k]}); time.sleep(.03)
elif cmd in ("click", "rclick", "dclick", "move", "press", "release"):
    x, y = float(a[0]), float(a[1]); move(x, y); time.sleep(.12); b = "right" if cmd == "rclick" else "left"
    if cmd == "press": btn(b, True)
    if cmd == "release": btn(b, False)
    for _ in range({"click": 1, "rclick": 1, "dclick": 2}.get(cmd, 0)):
        btn(b, True); time.sleep(.05); btn(b, False); time.sleep(.08)
elif cmd == "quit": send("quit")
elif cmd == "hmp": print(send("human-monitor-command", {"command-line": " ".join(a)})["return"])
