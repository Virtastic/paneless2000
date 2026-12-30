#!/usr/bin/env python3
"""dlgkind.py PROJECT CDDIR... : every dialog template of the project whose style has both 0x40 and 0x08: is the original a DIALOGEX or an old DIALOG?"""
import glob, os, re, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../round10/look/tools"))
import dlgs
files = {}
for d in sys.argv[2:]:
    for f in glob.glob(d + "/*"):
        if os.path.isfile(f): files.setdefault(os.path.basename(f).lower().rsplit(".", 1)[0], []).append(f)
for t in sorted(glob.glob(sys.argv[1] + "/*/rootfs/usr/share/paneless/cpl2/dlg/*/DIALOG_*.txt")):
    m = re.search(r"style=([0-9a-f]+)", open(t, encoding="utf-8", errors="replace").readline())
    if not m or int(m[1], 16) & 0x48 != 0x48: continue
    mod, i = t.split("/")[-2], int(re.search(r"_(\d+)\.txt", t)[1]); kind = "CD file not at hand"
    for f in files.get(mod, []):
        try: r = dict(dlgs.res(open(f, "rb").read(), 5))
        except Exception as e: kind = "unreadable"; continue
        if i in r: kind = "DIALOGEX" if r[i][:4] == b"\x01\x00\xff\xff" else "DIALOG"; break
    print("%-10s %-6d %s" % (mod, i, kind))
