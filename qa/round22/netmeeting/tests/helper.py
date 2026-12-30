#!/usr/bin/env python3
"""helper.py: the sharing helper alone (test machine, session of the user)"""
import json, struct, subprocess, sys, time
p = subprocess.Popen(["/usr/bin/python3", "-I", "/usr/lib/paneless-accessories/w2k/nm/xcap.py"], stdin=-1, stdout=-1)
def tell(h): j = json.dumps(h).encode(); p.stdin.write(struct.pack(">IH", 2 + len(j), len(j)) + j); p.stdin.flush()
def get():
    n, j = struct.unpack(">IH", p.stdout.read(6)); b = p.stdout.read(n - 2); return json.loads(b[:j]), b[j:]
tell({"c": "list"}); rows = get()[0]["rows"]; print(rows)
def frames(n):
    for _ in range(n):
        t = time.monotonic(); c = k = 0
        while True:
            h, b = get()
            if h["k"] == "end": break
            c += 1; k += len(b)
            if h["k"] in ("wins", "ptr"): print("  ", str(h)[:300])
        print("frame: %d messages, %d KB, %.0f ms" % (c, k // 1024, 1000 * (time.monotonic() - t))); tell({"c": "ack"})
tell({"c": "share", "clients": [], "desktop": True, "true": False}); frames(4)
c = [r[0] for r in rows if "Notepad" in r[1]]
tell({"c": "share", "clients": c, "desktop": False, "true": True}); frames(3)
p.stdin.close(); print("end", p.wait(5))
