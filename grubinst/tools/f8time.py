"""f8time.py OUT.png [--reset] [--item N] : (reset,) Esc to reveal the menu, F8, Down*N, Enter; time until the
red-footer OS list is drawn again (screen back to a normal mode and stable). Saves the final screen to OUT.png."""
import json, socket, sys, time, shutil, io
from PIL import Image
out = sys.argv[1]; reset = "--reset" in sys.argv; noesc = "--noesc" in sys.argv
item = int(sys.argv[sys.argv.index("--item") + 1]) if "--item" in sys.argv else 1
s = socket.socket(socket.AF_UNIX); s.connect("/var/tmp/paneless-grubinst/qmp.sock"); f = s.makefile("rw")
def rd():
    while True:
        m = json.loads(f.readline())
        if "event" not in m: return m
def send(ex, args=None):
    f.write(json.dumps({"execute": ex, **({"arguments": args} if args else {})}) + "\n"); f.flush(); return rd()
def key(*k): send("send-key", {"keys": [{"type": "qcode", "data": x} for x in k]})
def shot():
    p = "/var/tmp/paneless-grubinst/f8.png"; send("screendump", {"filename": p, "format": "png"}); return Image.open(p).convert("RGB")
rd(); send("qmp_capabilities")
if reset:
    send("system_reset"); t = time.time()
    # press Esc only until the OS list is drawn (stock config: a 2nd Esc would leave it)
    while time.time() - t < 30:
        if not noesc: key("esc")
        time.sleep(0.3); im = shot()
        if im.size == (640, 480) and im.getpixel((300, 67))[0] > 120: break
    time.sleep(1.0)
key("f8"); time.sleep(1.0)
for _ in range(item): key("down"); time.sleep(0.3)
key("ret"); t0 = time.time(); prev = None; log = []
while time.time() - t0 < 120:
    im = shot(); sz = im.size
    red = sum(1 for x in range(0, sz[0], 4) for y in range(sz[1] - 30, sz[1], 2) if im.getpixel((x, y))[0] > 150 and im.getpixel((x, y))[1] < 60) if sz[0] >= 320 else 0
    log.append("%.1fs %dx%d red=%d" % (time.time() - t0, sz[0], sz[1], red))
    if red > 5: break
    time.sleep(0.5)
im.save(out); print("\n".join(log[:3] + ["..."] + log[-3:]) if len(log) > 6 else "\n".join(log))
