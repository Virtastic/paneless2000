#!/usr/bin/env python3
"""A stand-in for the installation engine, for tests on the host: same addresses and answer shapes as revision 589
(recorded in qa/install3/logs), no disk anywhere near it. usage: fake_engine.py SOCKET FAULTFILE
FAULTFILE holds words, read at every request: 500=/path  drop=/path  otherdisk  encrypted  wrongdisk  extra  small  two  fail
slow=N (seconds per phase)"""
import copy, json, os, socketserver, sys, threading, time, http.server, urllib.parse
SOCK, FAULTS = sys.argv[1:3]
G = 1024 ** 3
LOCK = threading.RLock(); COND = threading.Condition(LOCK)
def faults():
    try: return open(FAULTS).read().split()
    except OSError: return []
def disk(i, size, model, parts=None):
    return {"id": "disk-" + i, "label": "/dev/" + i, "type": "local disk", "size": size, "usage_labels": [],
            "partitions": parts or [{"offset": 1048576, "size": size - 2097152, "usable": "YES", "$type": "Gap"}],
            "ok_for_guided": size > 9718202368, "ptable": "gpt" if parts else None, "preserve": True, "path": "/dev/" + i,
            "boot_device": False, "can_be_boot_device": True, "model": model, "vendor": None,
            "has_in_use_partition": False, "requires_reformat": False}
def part(d, n, off, size, fmt, mount, boot, preserve=False):
    return {"size": size, "number": n, "preserve": preserve, "wipe": None if preserve else "superblock", "annotations": [], "mount": mount,
            "format": fmt, "grub_device": True if boot else None, "boot": boot, "os": None, "offset": off, "estimated_min_size": -1,
            "resize": None, "path": "/dev/%s%d" % (d, n), "name": None, "is_in_use": False, "effective_mount": mount,
            "effective_format": fmt, "effectively_encrypted": False, "$type": "Partition"}
class S: pass
def fresh():
    f = faults(); s = S(); S.n = getattr(S, "n", 100) + 1
    s.pid, s.state, s.net, s.conf, s.ident, s.tz, s.loc, s.kb = S.n, "WAITING", False, None, {}, "America/New_York", "en_US.UTF-8", {"layout": "us", "variant": "", "toggle": None}
    s.disks = [disk("vda", (4 if "small" in f else 40) * G, None)]
    if "two" in f:
        w = part("vdb", 1, 1048576, 20 * G - 2097152, "ntfs", None, False, True); w["os"] = {"long": "Windows XP Professional", "label": "WinXP", "type": "chain"}
        s.disks.append(disk("vdb", 20 * G, "ACME DISK", [w]))
    s.orig = copy.deepcopy(s.disks); return s
st = fresh(); CALLS = []
def setstate(v):
    with COND: st.state = v; COND.notify_all()
def install():
    f = faults(); t = float(next((x[5:] for x in f if x.startswith("slow=")), 2))
    for v in ("RUNNING", "UU_RUNNING", "LATE_COMMANDS", "DONE"):
        if "fail" in f and v == "UU_RUNNING": v = "ERROR"
        setstate(v); time.sleep(t)
        if v == "ERROR": return
def targets():
    return [{"disk_id": d["id"], "ptable": None, "allowed": ["DIRECT", "LVM"] if d["size"] > 9718202368 else [], "disallowed": [] if d["size"] > 9718202368 else
             [{"capability": "DIRECT", "reason": "TOO_SMALL", "message": None, "errors": None}], "$type": "GuidedStorageTargetReformat"} for d in st.orig] + [{"allowed": ["MANUAL"], "disallowed": [], "$type": "GuidedStorageTargetManual"}]
def storage(): return {"status": "DONE", "error_report": None, "disks": st.disks, "need_root": not st.conf, "need_boot": not st.conf, "install_minimum_size": 9718202368}
def guided(b):
    f = faults(); st.conf = b; i = b["target"]["disk_id"]
    if "wrongdisk" in f: i = next(d["id"] for d in st.disks if d["id"] != i)
    d = next(d for d in st.disks if d["id"] == i); n = i[5:]
    d.update(preserve=False, ptable="gpt", boot_device=True)
    d["partitions"] = [part(n, 1, 1048576, 1127219200, "fat32", "/boot/efi", True), part(n, 2, 1128267776, d["size"] - 1129316352, "ext4", "/", False)]
    if "encrypted" in f: d["partitions"][1]["effectively_encrypted"] = True
    if "extra" in f: d["partitions"].append(part(n, 3, 5, 5 * G, "ext4", "/x", False))
    if "otherdisk" in f: next(x for x in st.disks if x["id"] != i)["partitions"][0]["wipe"] = "superblock"
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    def log_message(self, *a): pass
    def address_string(self): return "x"
    def do_GET(self): self.go("GET")
    def do_POST(self): self.go("POST")
    def go(self, m):
        global st
        u = urllib.parse.urlparse(self.path); q = {k: json.loads(v[0]) for k, v in urllib.parse.parse_qs(u.query).items()}
        n = int(self.headers.get("Content-Length") or 0); b = json.loads(self.rfile.read(n)) if n else None
        p = u.path; f = faults(); CALLS.append(m + " " + p); open(FAULTS + ".calls", "a").write(m + " " + self.path + "\n")
        if "drop=" + p in f: return self.connection.close()
        if "500=" + p in f:
            self.send_response(500); self.send_header("x-status", "error"); self.send_header("x-error-msg", json.dumps("made up")); self.end_headers(); return
        if (m, p) == ("GET", "/meta/status"):
            with COND:
                if "cur" in q: COND.wait_for(lambda: st.state != q["cur"], 30)
            r = {"state": st.state, "confirming_tty": "", "error": {"state": "DONE", "base": "x", "kind": "INSTALL_FAIL", "seen": False, "oops_id": None} if st.state == "ERROR" else None,
                 "nonreportable_error": None, "cloud_init_ok": True, "interactive": True, "echo_syslog_id": "subiquity_echo.%d" % st.pid, "log_syslog_id": "subiquity_log.%d" % st.pid, "event_syslog_id": "subiquity_event.%d" % st.pid}
        elif p == "/meta/restart": st = fresh(); r = None
        elif p == "/meta/interactive_sections": r = None
        elif p == "/storage/has_rst": r = False
        elif p == "/storage/has_bitlocker": r = []
        elif p == "/source": r = {"sources": [{"name": "x", "description": "x", "id": "xubuntu-desktop", "size": 4849973390, "variant": "desktop", "default": True}], "current_id": "xubuntu-desktop", "search_drivers": False} if m == "GET" else None
        elif p == "/locale": r = st.loc if m == "GET" else setattr(st, "loc", b)
        elif p == "/keyboard/needs_toggle": r = q["layout_code"] in ("ru", "gr")
        elif p == "/keyboard" and m == "GET": r = {"setting": st.kb, "layouts": [{"code": "us", "name": "English (US)", "variants": [{"code": "", "name": "English (US)"}, {"code": "dvorak", "name": "English (Dvorak)"}]}, {"code": "de", "name": "German", "variants": [{"code": "", "name": "German"}]}, {"code": "ru", "name": "Russian", "variants": [{"code": "", "name": "Russian"}]}]}
        elif p == "/keyboard": st.kb = b; r = None
        elif p == "/identity/validate_username": r = "SYSTEM_RESERVED" if q["username"] == "admin" else "OK"
        elif p == "/identity": r = {"realname": "", "username": st.ident.get("username", ""), "crypted_password": "", "hostname": st.ident.get("hostname", "")} if m == "GET" else setattr(st, "ident", b)
        elif p == "/timezone": r = {"timezone": st.tz, "from_geoip": False} if m == "GET" else setattr(st, "tz", q["tz"])
        elif p == "/storage/v2/reset": st.disks = copy.deepcopy(st.orig); st.conf = None; r = storage()
        elif p == "/storage/v2": r = storage()
        elif p == "/storage/v2/guided":
            if m == "POST": guided(b)
            r = {"status": "DONE", "error_report": None, "configured": st.conf, "targets": targets()}
        elif p == "/meta/confirm": threading.Thread(target=install, daemon=True).start(); r = None
        elif p == "/meta/mark_configured":
            r = None
            if "network" in q["endpoint_names"]: setstate("NEEDS_CONFIRMATION")
        elif m == "POST" and p in ("/meta/client_variant", "/drivers", "/codecs", "/keyboard/input_source", "/shutdown"): r = None
        else: self.send_response(404); self.end_headers(); return
        d = json.dumps(r).encode(); self.send_response(200); self.send_header("x-status", "ok"); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)
class U(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    def get_request(self): r, _ = super().get_request(); return r, ("x", 0)
if os.path.exists(SOCK): os.unlink(SOCK)
U(SOCK, H).serve_forever()
