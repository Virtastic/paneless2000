import json, socket, sys, time
s = socket.socket(socket.AF_UNIX); s.connect("/var/tmp/paneless-office-ppt/qmp.sock")
f = s.makefile("rw")
def rd():
    while True:
        m = json.loads(f.readline())
        if "event" not in m: return m
def send(ex, args=None):
    f.write(json.dumps({"execute": ex, **({"arguments": args} if args else {})}) + "\n"); f.flush(); return rd()
rd(); send("qmp_capabilities")
import os; SW, SH = map(int, os.environ.get("RES","1024x768").split("x"))
def move(x, y):
    return send("input-send-event", {"events": [
        {"type": "abs", "data": {"axis": "x", "value": int(x * 32767 / SW)}},
        {"type": "abs", "data": {"axis": "y", "value": int(y * 32767 / SH)}}]})
def btn(b, down):
    return send("input-send-event", {"events": [{"type": "btn", "data": {"down": down, "button": b}}]})
cmd, a = sys.argv[1], sys.argv[2:]
if cmd == "shot": print(send("screendump", {"filename": a[0], "format": "png"}))
elif cmd == "key": print(send("send-key", {"keys": [{"type": "qcode", "data": k} for k in a]}))
elif cmd == "type":   # type text (lowercase, digits, space, few symbols)
    m = {" ": "spc", "-": "minus", ".": "dot", "/": "slash", "\n": "ret", "_": ("shift", "minus"), ":": ("shift", "semicolon"), "=": "equal", "'": "apostrophe", "|": ("shift", "backslash"), ">": ("shift", "dot"), "~": ("shift", "grave_accent"), "&": ("shift", "7"), '"': ("shift", "apostrophe"), "*": ("shift", "8"), "$": ("shift", "4"), ",": "comma", ";": "semicolon", "(": ("shift", "9"), ")": ("shift", "0"), "<": ("shift", "comma"), "{": ("shift", "bracket_left"), "}": ("shift", "bracket_right"), "[": "bracket_left", "]": "bracket_right", "!": ("shift", "1"), "#": ("shift", "3"), "%": ("shift", "5"), "^": ("shift", "6"), "+": ("shift", "equal"), "?": ("shift", "slash"), "@": ("shift", "2"), "\\": "backslash"}
    for ch in " ".join(a).replace("\\n", "\n"):
        k = m.get(ch)
        if k is None: k = ("shift", ch.lower()) if ch.isupper() else ch
        keys = k if isinstance(k, tuple) else (k,)
        send("send-key", {"keys": [{"type": "qcode", "data": x} for x in keys]}); time.sleep(0.02)
    print("typed")
elif cmd in ("click", "rclick", "dclick", "move"):
    x, y = float(a[0]), float(a[1]); move(x, y); time.sleep(0.1)
    b = "right" if cmd == "rclick" else "left"
    for _ in range({"click": 1, "rclick": 1, "dclick": 2, "move": 0}[cmd]):
        btn(b, True); time.sleep(0.05); btn(b, False); time.sleep(0.08)
    print("ok")
elif cmd == "quit": print(send("quit"))
elif cmd == "hmp": print(send("human-monitor-command", {"command-line": " ".join(a)}))
elif cmd == "drag":   # drag x1 y1 x2 y2
    x1,y1,x2,y2 = map(float, a[:4]); move(x1,y1); time.sleep(0.1); btn("left", True); time.sleep(0.2)
    for k in range(1,11): move(x1+(x2-x1)*k/10, y1+(y2-y1)*k/10); time.sleep(0.05)
    time.sleep(0.2); btn("left", False); print("ok")
