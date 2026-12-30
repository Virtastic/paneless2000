#!/usr/bin/python3
"""shortcut.py (session of the user, test machine): the shortcuts that the first start makes carry the mark of shortcuts.trust(), so Explorer starts them without a question"""
import hashlib, os, subprocess, sys
sys.path.insert(0, "/usr/lib/paneless-accessories")
from w2k.nm import wizard
bad = 0
for p in (os.path.expanduser("~/Desktop/NetMeeting.desktop"), os.path.expanduser("~/.config/paneless-ql-test.desktop")):
    if os.path.exists(p): os.unlink(p)
    wizard.shortcut("desktop") if "Desktop" in p else wizard.copy_link(p)
    m = subprocess.run(["gio", "info", "-a", "metadata::xfce-exe-checksum", p], capture_output=True, text=True).stdout; ok = hashlib.sha256(open(p, "rb").read()).hexdigest() in m and os.access(p, os.X_OK)
    bad += not ok; print("PASS" if ok else "FAIL", "marked", os.path.basename(p))
os.unlink(p); print("failed:", bad)
