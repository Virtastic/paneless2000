"""hammer.py OUTDIR [--reset] [--delay S] [--secs N] [--key esc] [--every 0.1] [--shot-every 1.0]
Reset the grubinst VM (optional), wait DELAY, then press KEY every EVERY seconds for SECS,
taking a screendump every SHOT_EVERY seconds into OUTDIR/tNN.png (and a final one)."""
import argparse, json, os, shutil, socket, time

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--reset", action="store_true")
ap.add_argument("--delay", type=float, default=0); ap.add_argument("--secs", type=float, default=20)
ap.add_argument("--key", default="esc"); ap.add_argument("--every", type=float, default=0.1)
ap.add_argument("--shot-every", type=float, default=1.0)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
s = socket.socket(socket.AF_UNIX); s.connect("/var/tmp/paneless-grubinst/qmp.sock"); f = s.makefile("rw")
def rd():
    while True:
        m = json.loads(f.readline())
        if "event" not in m: return m
def send(ex, args=None):
    f.write(json.dumps({"execute": ex, **({"arguments": args} if args else {})}) + "\n"); f.flush(); return rd()
rd(); send("qmp_capabilities")
def shot(name):
    p = "/var/tmp/paneless-grubinst/h-%s.png" % name
    send("screendump", {"filename": p, "format": "png"})
    shutil.move(p, os.path.join(a.out, name + ".png"))
if a.reset: send("system_reset")
t0 = time.time(); time.sleep(a.delay)
nshot = 0; last = 0
keys = a.key.split("+")
while time.time() - t0 < a.delay + a.secs:
    send("send-key", {"keys": [{"type": "qcode", "data": k} for k in keys]})
    if time.time() - last >= a.shot_every:
        shot("t%03d" % nshot); nshot += 1; last = time.time()
    time.sleep(a.every)
time.sleep(1.5); shot("final")
print("pressed %s for %.0fs, %d shots" % (a.key, a.secs, nshot))
