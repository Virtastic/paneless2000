#!/usr/bin/env python3
"""A test machine you can talk to: boots an ISO like boot.py does, then waits for commands.

    DBG=EMPTY_FOLDER PYTHON interactive.py ISO [--hidpi] [--vnc N]      (run in the background; PYTHON needs PIL)
    DBG/ready appears when the desktop is there. Write python to DBG/NAME.tmp and rename it to DBG/NAME.cmd; what it
    prints comes back as DBG/NAME.out. `touch DBG/quit` ends the session (then a few more steps and the machine stops).
In scope: sh(command, user=True, seconds=60) runs a shell command in the guest (user=False = root) and returns its text;
t.m.click(x, y, times=2), t.m.key("ctrl", "a"), t.m.type("text"), t.m.screen("file.png"); t.places = desktop icon positions.
The guest reaches a http.server on the host (127.0.0.1:PORT) at http://10.0.2.2:PORT."""
import sys, os, time, io, contextlib, traceback
ROOT = os.path.dirname(os.path.abspath(__file__)); DIR = os.environ["DBG"]
sys.path.insert(0, ROOT); import boot
def dbg(t):
    open(DIR + "/ready", "w").close(); env = {"t": t, "time": time}
    sh = lambda c, u=True, s=60: t.g.run(c, user=u, timeout=s)[1]; env["sh"] = sh
    while not os.path.exists(DIR + "/quit"):
        for f in sorted(x for x in os.listdir(DIR) if x.endswith(".cmd")):
            o = io.StringIO()
            with contextlib.redirect_stdout(o):
                try: exec(open(DIR + "/" + f).read(), env)
                except BaseException: traceback.print_exc(file=o)
            os.rename(DIR + "/" + f, DIR + "/" + f[:-4] + ".done")
            open(DIR + "/" + f[:-4] + ".tmp", "w").write(o.getvalue()); os.rename(DIR + "/" + f[:-4] + ".tmp", DIR + "/" + f[:-4] + ".out")
        time.sleep(0.2)
i = [s[0] for s in boot.STEPS].index("icons") + 1
boot.STEPS.insert(i, ("dbg", "interactive", False, dbg))
sys.argv = ["boot.py", sys.argv[1], "--only", "icons,dbg", "--minutes", "90"] + sys.argv[2:]
sys.exit(boot.main())
