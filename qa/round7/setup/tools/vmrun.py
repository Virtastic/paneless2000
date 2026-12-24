#!/usr/bin/env python3
"""A test machine with extra disks, to talk to like qa/smoke/interactive.py (NAME.cmd -> NAME.out in DBG, `touch DBG/quit`).
    vmrun.py DBG [--iso ISO [--usb]] [--disk FILE[,MODEL]]... [--vars FILE] [--vnc 56] [--mem 3072] [--slow 1.5] [--hidpi] [--nonet]
--usb: the ISO is a USB stick instead of a CD. Without --iso it starts from the disk (UEFI variables of --vars are kept).
In scope: sh(command, user=True, seconds=60), m (key, type, click, screen), time."""
import argparse, contextlib, io, os, sys, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + "/../../../smoke"); sys.dont_write_bytecode = True
import guest, vm
a = argparse.ArgumentParser(); a.add_argument("dbg"); a.add_argument("--iso"); a.add_argument("--usb", action="store_true"); a.add_argument("--disk", action="append", default=[])
a.add_argument("--vars"); a.add_argument("--vnc", type=int, default=56); a.add_argument("--mem", type=int, default=3072); a.add_argument("--slow", type=float, default=1.5); a.add_argument("--hidpi", action="store_true"); a.add_argument("--nonet", action="store_true")
o = a.parse_args(); os.makedirs(o.dbg, exist_ok=True)
for f in ("quit", "ready", "qmp.sock", "guest.sock"):
    if os.path.lexists(o.dbg + "/" + f): os.unlink(o.dbg + "/" + f)
m = vm.Machine(o.iso or "/none", o.dbg, o.vnc, o.mem, (2400, 1600) if o.hidpi else (1280, 800), scale=2 if o.hidpi else None)
i = next(k for k, x in enumerate(m.argv) if "media=cdrom" in x)
m.argv[i - 1:i + 1] = [] if not o.iso else ["-drive", "id=stick,if=none,file=%s,readonly=on,format=raw" % o.iso, "-device", "usb-storage,drive=stick,removable=on,bootindex=0"] if o.usb else m.argv[i - 1:i + 1]
if o.usb:       # the USB controller has to come first
    k = m.argv.index("qemu-xhci"); x = m.argv[k - 1:k + 1]; del m.argv[k - 1:k + 1]; m.argv[1:1] = x
for n, d in enumerate(o.disk):
    f, _, model = d.partition(",")
    m.argv += ["-drive", "id=d%d,if=none,file=%s,format=raw" % (n, f)]
    m.argv += ["-device", "ide-hd,drive=d%d,bus=ide.%d,model=%s,serial=SN%d" % (n, n + 1, model, n)] if model else ["-device", "virtio-blk-pci,drive=d%d" % n]
if o.nonet:
    k = m.argv.index("virtio-net-pci,netdev=n0"); del m.argv[k - 3:k + 1]; m.argv += ["-nic", "none"]
if o.vars: m.vars = o.vars
m.start(o.slow)
g = m.guest; print("started", m.proc.pid, flush=True)
def sh(c, u=True, s=60): return g.run(c, user=u, timeout=s)[1]
env = {"m": m, "g": g, "sh": sh, "time": time, "o": o}
for _ in range(60):
    try:
        if g.ready or g.hello(10): break
    except Exception as e: print(repr(e), flush=True)
    if not m.running(): sys.exit("the machine stopped")
print("agent", g.ready, flush=True); open(o.dbg + "/ready", "w").close()
while not os.path.exists(o.dbg + "/quit") and m.running():
    for f in sorted(x for x in os.listdir(o.dbg) if x.endswith(".cmd")):
        s, b = io.StringIO(), o.dbg + "/" + f[:-4]
        with contextlib.redirect_stdout(s):
            try: exec(open(b + ".cmd").read(), env)
            except BaseException: traceback.print_exc(file=s)
        os.rename(b + ".cmd", b + ".done"); open(b + ".tmp", "w").write(s.getvalue()); os.rename(b + ".tmp", b + ".out")
    m.qmp.pump(0) if hasattr(m.qmp, "pump") else None
    time.sleep(0.2)
m.stop(); print("stopped", flush=True)
