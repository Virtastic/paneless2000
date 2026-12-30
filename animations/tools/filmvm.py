# exec'd in the VM session (vm -f): film(name, ms, x,y,w,h, action) -> times of changed frames, frames in /tmp/f/NAME in the guest
def film(name, ms, x, y, w, h, action, lead=0.15):
    sh("rm -rf /tmp/f/%s; mkdir -p /tmp/f/%s; (/tmp/film /tmp/f/%s %d %d %d %d %d > /tmp/f/%s.times 2>/tmp/f/%s.err &) ; for i in $(seq 100); do grep -q go /tmp/f/%s.err && break; sleep 0.01; done" % (name, name, name, ms, x, y, w, h, name, name, name))
    time.sleep(lead); t0 = time.monotonic(); action()
    time.sleep(max(0, ms / 1000 - (time.monotonic() - t0)) + .3)
    for i in range(60):
        o = sh("cat /tmp/f/%s.times" % name)
        if o.strip(): break
        time.sleep(.2)
    return o.strip()
def fetch(name):
    return sh("cd /tmp/f/%s && tar cz *.ppm | curl -s -T - http://10.0.2.2:8391/%s.tgz" % (name, name), True, 60)
def hfilm(name, ms, at, button="left", keys=None, hold=0.03, out="/var/tmp/paneless-anim/films", mid=None):
    """Film from outside the machine (QMP screendump, works while the X server is grabbed): the pointer goes to AT first,
    then press + release (or keys), then pictures as fast as they come; only changed ones are kept."""
    import shutil, hashlib
    d = "%s/%s" % (out, name); shutil.rmtree(d, 1); os.makedirs(d)
    if at: t.m.move(*at); time.sleep(.45)
    q = t.m.qmp; last = None; n = 0; times = []
    t0 = time.monotonic()
    if keys: q.cmd("send-key", keys=[{"type": "qcode", "data": k} for k in keys], **{"hold-time": 30})
    elif button: t.m._button(button, True); time.sleep(hold); t.m._button(button, False)
    while (time.monotonic() - t0) * 1000 < ms:
        if mid and (time.monotonic() - t0) * 1000 > mid[0]: mid[1](); mid = None
        ts = int((time.monotonic() - t0) * 1000); p = "%s/%05d.ppm" % (d, ts)
        q.cmd("screendump", filename=p); n += 1
        h = hashlib.md5(open(p, "rb").read()).digest()
        if h == last: os.unlink(p)
        else: last = h; times.append(ts)
    return "%d pictures in %d ms, %d different: %s" % (n, ms, len(times), " ".join(map(str, times)))
