#!/usr/bin/env python3
"""Generate Microsoft Word/Excel/PowerPoint launchers, NoDisplay overrides for LibreOffice's own
launchers, and the MIME defaults list. Usage: make-desktop.py <dir with libreoffice-*.desktop> <rootfs>"""
import os, re, sys
SRC, R = sys.argv[1:3]

def mimes(f):
    for line in open(os.path.join(SRC, f)):
        if line.startswith("MimeType="):
            return [m for m in line.strip().split("=", 1)[1].split(";") if m]
    return []

APPS = [
    ("msoffice-winword", "Microsoft Word", "word", "libreoffice-writer.desktop", "microsoft office-writer",
     "Create and edit professional-looking documents such as letters, papers, reports, and booklets by using Microsoft Word.",
     {"text/plain"}),
    ("msoffice-excel", "Microsoft Excel", "excel", "libreoffice-calc.desktop", "microsoft office-calc",
     "Perform calculations, analyze information, and manage lists in spreadsheets or Web pages by using Microsoft Excel.",
     set()),
    ("msoffice-powerpnt", "Microsoft PowerPoint", "powerpoint", "libreoffice-impress.desktop", "microsoft office-impress",
     "Create and edit presentations for slide shows, meetings, and Web pages by using Microsoft PowerPoint.",
     set()),
]
os.makedirs(f"{R}/usr/share/applications", exist_ok=True)
os.makedirs(f"{R}/usr/local/share/applications", exist_ok=True)
os.makedirs(f"{R}/usr/share/paneless/office", exist_ok=True)
defaults = []
for did, name, arg, lo, wmclass, comment, skip in APPS:
    ms = [m for m in mimes(lo) if m not in skip]
    open(f"{R}/usr/share/applications/{did}.desktop", "w").write(f"""[Desktop Entry]
Version=1.0
Type=Application
Name={name}
GenericName={name}
Comment={comment}
Icon={did}
Exec=/usr/local/bin/paneless-office {arg} %U
TryExec=/usr/bin/soffice
Terminal=false
StartupNotify=false
StartupWMClass={wmclass}
Categories=Office;
MimeType={';'.join(ms)};
X-PANELESS-Owner=office
""")
    defaults += [f"{m}={did}.desktop" for m in ms]
# LibreOffice's own launchers: hidden (Start menu, Open With); Writer/Calc/Impress lose their
# MIME types so Explorer's Open With lists only the Microsoft names
for f in sorted(os.listdir(SRC)):
    if not (f.startswith("libreoffice-") and f.endswith(".desktop")):
        continue
    s = open(os.path.join(SRC, f)).read()
    s = re.sub(r"(?m)^NoDisplay=.*\n", "", s)
    s = s.replace("[Desktop Entry]\n", "[Desktop Entry]\nNoDisplay=true\n", 1)
    if f in ("libreoffice-writer.desktop", "libreoffice-calc.desktop", "libreoffice-impress.desktop",
             "libreoffice-startcenter.desktop"):
        s = re.sub(r"(?m)^MimeType=.*\n", "", s)
    open(f"{R}/usr/local/share/applications/{f}", "w").write("# PANELESS office/: hidden, see msoffice-*.desktop\n" + s)
open(f"{R}/usr/share/paneless/office/mimeapps-office.list", "w").write(
    "# PANELESS office/: appended to /etc/xdg/mimeapps.list (see office/INTEGRATION.md)\n[Default Applications]\n"
    + "\n".join(defaults) + "\n")
print(len(defaults), "mime defaults")
