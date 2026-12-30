#!/usr/bin/env python3
"""clean-paths.py PROJECT CLONE: in the clone's scripts, notes and patches, replace folders of the owner's machine by neutral ones.
Files below a rootfs folder ship in the image and are never touched (check.py stops if one of them has such a path)."""
import os, re, sys

project, clone = (os.path.realpath(p) for p in sys.argv[1:3])
home = os.path.expanduser("~")
RULES = [
    (re.compile(re.escape(os.path.dirname(project).encode()) + rb"/[a-z0-9]+-pixelbook"), b"/path/to/paneless2000"),      # the folder, or the link beside it with today's name
    (re.compile(re.escape(project.encode())), b"/path/to/paneless2000"),
    (re.compile(rb"/tmp/claude-\d+/[^\s\"'`]*?/scratchpad"), b"/tmp/paneless-scratch"),
    (re.compile(re.escape(home.encode()) + rb"(?![A-Za-z0-9_-])"), b"/home/user"),
]
changed = []
for root, dirs, files in os.walk(clone):
    dirs[:] = [d for d in dirs if d != ".git" and not d.startswith("rootfs")]
    for n in files:
        p = os.path.join(root, n)
        if os.path.islink(p) or n.endswith(".msi"):
            continue
        with open(p, "rb") as f:
            old = f.read()
        if b"\0" in old:
            continue
        new = old
        for rx, to in RULES:
            new = rx.sub(to, new)
        if new != old:
            with open(p, "wb") as f:      # same file, so its mode stays
                f.write(new)
            changed.append(os.path.relpath(p, clone))
print(f"paths of this machine replaced in {len(changed)} files")
if os.environ.get("VERBOSE"):
    print("\n".join(sorted(changed)))
