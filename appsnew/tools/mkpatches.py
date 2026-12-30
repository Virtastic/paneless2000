#!/usr/bin/env python3
"""mkpatches.py WORKDIR: make appsnew/patches/ from the current tree (edits are listed here, so stale patches are re-made by running
it again; an edit whose anchor is gone stops the script). WORKDIR gets the edited copies, for the harness."""
import difflib, os, sys
P = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(P, "appsnew", "patches")
WORK = sys.argv[1]
TRAY = "everyday/rootfs/usr/local/bin/paneless-tray"
UTIL = "keys/rootfs/usr/local/bin/paneless-utilman"
MENU = "startmenu/rootfs/usr/local/bin/paneless-startmenu"
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "edits.py")).read())

done, state = {}, []
for name, files in EDITS:
    text, merged = "", []
    for path, edits in files:
        a = b = open(os.path.join(P, path), encoding="utf-8").read()
        for find, repl in edits:
            if b.count(repl) == 1:                            # already merged: the patch is written as it was applied, for the record
                a = a.replace(repl, find)
                merged.append(True)
                continue
            assert b.count(find) == 1, (name, path, find[:60], b.count(find))
            b = b.replace(find, repl)
            merged.append(False)
        text += "".join(difflib.unified_diff(a.splitlines(True), b.splitlines(True), "a/" + path, "b/" + path, n=2))
        w = os.path.join(WORK, path)
        os.makedirs(os.path.dirname(w), exist_ok=True)
        open(w, "w", encoding="utf-8").write(b)
        os.chmod(w, os.stat(os.path.join(P, path)).st_mode)
    done[name] = text
    state.append((name, text.count("\n@@"), "hunks,", "ALREADY MERGED" if all(merged) else "partly merged" if any(merged) else "to merge"))
for old in os.listdir(OUT):                                   # nothing is touched unless every edit found its place
    if old.endswith(".patch"):
        os.remove(os.path.join(OUT, old))
for name, text in done.items():
    open(os.path.join(OUT, name + ".patch"), "w", encoding="utf-8").write(text)
for s in state:
    print(*s)
