#!/usr/bin/env python3
"""Runs setup-wizard.py against qa/round7/setup/tools/fake_engine.py and does what it is told over a socket (say.py): no disk anywhere near it.
usage (inside the test root): harness.py WIZARD.py WORKDIR"""
import contextlib, importlib.util, io, os, socket, subprocess, sys, threading, traceback
sys.dont_write_bytecode = True
wizard, work = sys.argv[1:3]
G = 1024 ** 3
sock, faults, snap = work + "/s", work + "/faults", work + "/snap"
if not os.path.islink(snap):
    os.symlink("589", snap)
open(faults, "a").close()
os.environ.update(PANELESS_SETUP_SOCKET=sock, PANELESS_SETUP_SNAP=snap, XDG_RUNTIME_DIR=work)
fake = subprocess.Popen([sys.executable, "/p/qa/round7/setup/tools/fake_engine.py", sock, faults])
s = importlib.util.spec_from_file_location("wizard", wizard)
w = importlib.util.module_from_spec(s)
s.loader.exec_module(w)


def blk():
    f = open(faults).read().split()
    d = {"/dev/vda": {"path": "/dev/vda", "size": (4 if "small" in f else 40) * G, "model": None, "serial": None, "fstype": None, "mountpoints": [None], "ro": False, "type": "disk"}}
    if "two" in f:
        d["/dev/vdb"] = {"path": "/dev/vdb", "size": 20 * G, "model": "ACME_DISK", "serial": "1", "fstype": None, "mountpoints": [None], "ro": False, "type": "disk"}
    return d


w.eng.lsblk = blk
real, started = subprocess.Popen, []


class NoStart:                          # nothing is ever started or restarted from here
    PIPE, DEVNULL, SubprocessError, CompletedProcess = subprocess.PIPE, subprocess.DEVNULL, subprocess.SubprocessError, subprocess.CompletedProcess

    @staticmethod
    def run(a, **_k):
        started.append(a)
        return subprocess.CompletedProcess(a, 1, "", "")

    @staticmethod
    def Popen(a, **_k):
        started.append(a)
        raise OSError("test")


w.subprocess = w.eng.subprocess = NoStart
made = []
init = w.Wizard.__init__


def keep(self):
    made.append(self)
    init(self)


w.Wizard.__init__ = keep
env = {"w": w, "started": started, "Gtk": w.Gtk, "GLib": w.GLib}


def serve():
    ls = socket.socket(socket.AF_UNIX)
    if os.path.exists(work + "/say"):
        os.unlink(work + "/say")
    ls.bind(work + "/say")
    ls.listen(1)
    while True:
        c, _ = ls.accept()
        code = c.makefile().read()
        done = threading.Event()
        out = io.StringIO()

        def do():
            env["z"] = made[-1] if made else None
            with contextlib.redirect_stdout(out):
                try:
                    exec(code, env)
                except Exception:
                    traceback.print_exc(file=out)
            done.set()
            return False
        w.GLib.idle_add(do)
        done.wait(20)
        c.sendall(out.getvalue().encode())
        c.close()


threading.Thread(target=serve, daemon=True).start()
rc = 99
try:
    rc = w.main()
finally:
    print("exit code", rc, flush=True)
    fake.terminate()
os._exit(rc)
