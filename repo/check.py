#!/usr/bin/env python3
"""check.py CLONE: look at everything git would commit. Stops (exit 1) at raw Microsoft or disk files, files over 50 MB,
paths of the owner's machine and things that look like secrets. Prints file and line, never the secret itself."""
import os, re, subprocess, sys

clone = sys.argv[1]
names = subprocess.run(["git", "-C", clone, "ls-files", "-z"], check=True, capture_output=True).stdout.decode().split("\0")[:-1]
user = os.path.basename(os.path.expanduser("~")).encode()

# built by us from winelook/src and winelook/tools, not Microsoft's
OURS = {"winelook/rootfs/usr/lib/paneless/wine/drwtsn32.exe", "winelook/rootfs/usr/lib/paneless/wine/w2kicons.dll", "winelook/tools/ctltest.exe",
        "wine/rootfs/usr/lib/paneless/wine/shellmenu32.exe", "wine/rootfs/usr/lib/paneless/wine/shellmenu64.exe",
        "winelook/rootfs/usr/lib/paneless/wine/w2kapp32.exe", "winelook/rootfs/usr/lib/paneless/wine/w2kapp64.exe",
        "cpl2/rootfs/usr/lib/paneless/iexpress/stub.exe"}   # source: wine/src, winelook/src, cpl2/src/iexpress
BADEXT = re.compile(r"\.(exe|dll|cpl|ocx|cab|msc|sys|drv|scr|msi|chm|iso|img|raw|qcow2|vmdk|vdi|squashfs|fd|pyc|[a-z]{2}_)$", re.I)
SECRET = [(n, re.compile(rx)) for n, rx in (
    ("GitHub token", rb"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"),
    ("API key", rb"sk-(ant|proj)-[A-Za-z0-9_-]{20,}|\bsk-[A-Za-z0-9]{32,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|xox[abprs]-[A-Za-z0-9-]{20,}|GOCSPX-[A-Za-z0-9_-]{20,}|glpat-[A-Za-z0-9_-]{20,}|npm_[A-Za-z0-9]{36}"),
    ("AWS secret key", rb"(?i)aws_secret_access_key\s*[=:]\s*[\"']?[A-Za-z0-9/+]{40}"),
    ("signed token", rb"eyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\."),
    ("private key", rb"-----BEGIN [A-Z ]*PRIVATE KEY"),
    ("Wi-Fi password", rb"(?i)^\s*(wpa-)?psk\s*=\s*\S{8,}"),
    ("password in an address", rb"[a-z]+://[^/\s:@\"'{}$%<>]+:[^/\s:@\"'{}$%<>]{4,}@[a-z0-9]"),
    ("path or name of this machine", rb"(?i)/home/" + re.escape(user) + rb"\b|\b" + re.escape(user) + rb"\b|scratch-work" rb"spaces/|/tmp/claude-\d+/"),
)]
PRIVATE = re.compile(r"(^|/)(CLAUDE(\.local)?\.md|AGENTS\.md|GEMINI\.md|\.claude|\.cursor|\.mcp\.json|\.env(\..*)?|testpw|id_(rsa|ed25519).*|\.netrc|\.git-credentials)(/|$)"
                     r"|\.(pem|key|p12|pfx|jks|kdbx|pw)$", re.I)
faults, size = [], 0
for n in names:
    if PRIVATE.search(n):
        faults.append(f"{n}: belongs on the owner's computer only")
    p = os.path.join(clone, n)
    if os.path.islink(p):
        if re.search(SECRET[-1][1], os.readlink(p).encode()):
            faults.append(f"{n}: link into this machine")
        continue
    with open(p, "rb") as f:
        data = f.read()
    size += len(data)
    if len(data) > 50_000_000:
        faults.append(f"{n}: over 50 MB")
    if n not in OURS and (BADEXT.search(n) or data[:2] == b"MZ" and b"PE\0\0" in data[:1024] or data[:4] in (b"MSCF", b"SZDD")):
        faults.append(f"{n}: raw Windows, disk or cache file")
    for what, rx in SECRET:
        for m in list(rx.finditer(data))[:3]:
            faults.append(f"{n}:{data.count(10, 0, m.start()) + 1}: {what}")
print(f"check: {len(names)} files, {size / 1e6:.1f} MB, {len(faults)} faults")
print("\n".join("  " + f for f in faults))
sys.exit(bool(faults))
