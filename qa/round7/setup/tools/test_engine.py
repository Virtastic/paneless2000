#!/usr/bin/env python3
"""Host tests of setup_engine.py against fake_engine.py. Needs no root and touches no disk. usage: test_engine.py WORKDIR"""
import os, subprocess, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.abspath(sys.argv[1]); os.makedirs(W, exist_ok=True)
SOCK, FAULTS = W + "/s", W + "/faults"
snap = W + "/snap"
if not os.path.islink(snap): os.symlink("589", snap)
os.environ.update(PANELESS_SETUP_SOCKET=SOCK, PANELESS_SETUP_SNAP=snap, XDG_RUNTIME_DIR=W)
sys.path.insert(0, HERE + "/../rootfs/usr/local/lib/paneless/installer")
import setup_engine as e
G = 1024 ** 3; extra = {}
def blk():
    d = {"/dev/vda": {"path": "/dev/vda", "size": (4 if "small" in open(FAULTS).read() else 40) * G, "model": None, "serial": None, "fstype": None, "mountpoints": [None], "ro": False, "type": "disk"},
         "/dev/vdb": {"path": "/dev/vdb", "size": 20 * G, "model": "ACME_DISK", "serial": "1", "fstype": None, "mountpoints": [None], "ro": False, "type": "disk"}}
    for k, v in extra.items(): d[k].update(v)
    return d
e.lsblk = blk
def setf(*w): open(FAULTS, "w").write(" ".join(w))
bad = 0
def case(name, want, fn, *faults, before=None):
    """want: 'ok' or a piece of the EngineError's text"""
    global bad
    setf(*faults); extra.clear(); open(FAULTS + ".calls", "w").close()
    p = subprocess.Popen([sys.executable, HERE + "/fake_engine.py", SOCK, FAULTS])
    try:
        for _ in range(100):
            if os.path.exists(SOCK): break
            time.sleep(0.05)
        time.sleep(0.1); en = e.Engine(); got = "ok"
        try: fn(en)
        except e.EngineError as x: got = str(x)
        sent = "/meta/confirm" in open(FAULTS + ".calls").read()
        good = (got == "ok") == (want == "ok") and (want == "ok" or want in got) and (want == "ok" or not sent) and "Secret-1" not in open(W + "/paneless-setup-wizard.log").read() + open(FAULTS + ".calls").read()
        bad += not good; print("PASS" if good else "FAIL", name, "->", got[:110], "" if want == "ok" else "(confirm sent: %s)" % sent)
    finally: p.terminate(); p.wait(); os.path.exists(SOCK) and os.unlink(SOCK)
def upto(en, n=0):
    en.prepare(); en.keyboards(); en.set_region("de_DE.UTF-8", "de", "", "nobody"); assert en.check_username("bob") == "OK"
    en.set_identity("Bob", "bob", "Secret-1", "bob-pc"); en.set_timezone("Europe/Berlin")
    ds = en.disks(); en.make_plan(ds[n]); return ds
def full(en, n=0):
    upto(en, n); en.confirm(); done = []; pr = e.Progress(en, lambda: done.append(pr.phase)); pr.start(); pr.join(40); assert pr.phase == "done", (pr.phase, pr.error)
subprocess.run  # setxkbmap is not wanted on the tester's own screen
e.subprocess = type("S", (), dict(run=staticmethod(lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "")), Popen=subprocess.Popen, PIPE=subprocess.PIPE, DEVNULL=subprocess.DEVNULL, SubprocessError=subprocess.SubprocessError))
def failing(en):
    upto(en); en.confirm(); pr = e.Progress(en, lambda: None); pr.start(); pr.join(40); assert pr.phase == "error" and "finish installing" in pr.error, (pr.phase, pr.error)
def changed(en):
    upto(en); extra["/dev/vda"] = {"serial": "OTHER"}; en.confirm()
def later(word):
    def f(en): upto(en, 0); setf("two", word); en.post("/storage/v2/guided", body=dict(e.call("GET", "/storage/v2/guided")["configured"]), has_body=True); en.confirm()
    return f
def medium(en):
    extra["/dev/vdb"] = {"children": [{"path": "/dev/vdb1", "type": "part", "fstype": "iso9660", "mountpoints": ["/cdrom"]}]}
    en.prepare(); d = en.disks(); assert d[1].start_medium and not d[1].usable and d[0].usable; en.make_plan(d[1])
def inuse(en):
    extra["/dev/vdb"] = {"children": [{"path": "/dev/vdb1", "type": "part", "fstype": "ext4", "mountpoints": ["/media/x"]}]}
    en.prepare(); d = en.disks(); assert d[1].why == "inuse"; en.make_plan(d[1])
def small(en): en.prepare(); d = en.disks(); assert d[0].why == "small", d[0].why; en.make_plan(d[0])
def contents(en): en.prepare(); d = en.disks(); assert d[1].contents() == [("Partition 1  NTFS  -  Windows XP Professional", 20478)], d[1].contents()
def again(en): upto(en, 0); ds = en.disks(); assert not en.plan; en.make_plan(ds[1]); assert en.disk.id == "disk-vdb"; en.confirm()
def restart(en): upto(en); en.restart_server(); assert en.status()["state"] == "WAITING" and e.call("GET", "/identity")["username"] == "" and not en.touched
case("one disk, whole installation", "ok", full)
case("two disks, first", "ok", lambda en: full(en, 0), "two")
case("two disks, second", "ok", lambda en: full(en, 1), "two")
case("change of mind: other disk", "ok", again, "two")
case("contents of a disk", "ok", contents, "two")
case("fresh engine for the stock pages", "ok", restart)
case("engine fails while installing", "ok", failing, "fail")
case("start medium", "cannot be used", medium, "two")
case("mounted disk", "cannot be used", inuse, "two")
case("disk too small", "cannot be used", small, "small")
case("plan for another disk", "storage plan", full, "two", "wrongdisk")
case("plan changes another disk too", "another disk", full, "two", "otherdisk")
case("plan with encryption", "storage plan", full, "encrypted")
case("plan with one more partition", "storage plan", full, "extra")
case("plan changes after it was shown", "storage plan", later("wrongdisk"), "two")
case("another disk touched after it was shown", "another disk", later("otherdisk"), "two")
case("other hardware under the same name", "has changed", changed)
for p in ("/meta/status", "/meta/client_variant", "/source", "/keyboard", "/identity", "/timezone", "/storage/v2", "/storage/v2/guided", "/storage/v2/reset", "/meta/mark_configured"):
    if p != "/meta/status": case("error 500 at " + p, "500", full, "500=" + p)
case("connection lost at /storage/v2/guided", "/storage/v2/guided", full, "drop=/storage/v2/guided")
os.unlink(snap); os.symlink("590", snap); case("another snap revision", "revision 590", full); os.unlink(snap); case("no snap", "installer", full); os.symlink("589", snap)
def nosock(en): e.SOCKET = "/nonexistent"; en.wait_ready = lambda *a, **k: e.Engine.wait_ready(en, 2); full(en)
case("no socket", "did not start", nosock)
print("%d failed" % bad); sys.exit(bool(bad))
