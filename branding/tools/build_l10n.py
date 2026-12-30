#!/usr/bin/env python3
"""Build en_US "translations" that rename Xfce/Ubuntu UI strings to Windows 2000 names.

Usage: build_l10n.py <extracted image root> <branding dir>
For every domain below, the msgids are taken from the image's own en_GB catalog (the
most complete English msgid list shipped; decompiled with msgunfmt, so msgids match
the installed program versions exactly), the rules are applied to each msgid, and ONLY
entries that changed are written, so every other string falls through to the program's
built-in English (or to language-pack-en). Output:
  branding/l10n/<domain>.po                       (reviewable source)
  rootfs/usr/share/locale/en_US/LC_MESSAGES/<domain>.mo
en_US (not en) is used so a future language-pack-en "en" catalog can't shadow these;
gettext still falls back to "en" for msgids not listed here.
"""
import os, re, subprocess, sys

COMMON = [(r"\bXubuntu\b", "Windows"), (r"\bUbuntu\b", "Windows"), (r"\bXfce\b", "Windows"),
          (r"\bXFCE\b", "Windows"), (r"\bxfce4-panel\b", "the taskbar")]
TRASH = [(r"\bto trash\b", "to the Recycle Bin"), (r"\bthe [Tt]rash can\b", "the Recycle Bin"), (r"\b[Tt]rash can\b", "Recycle Bin"),
         (r"\bthe [Tt]rash\b", "the Recycle Bin"), (r"\bTrash\b", "Recycle Bin"),
         (r"(?<![:/])\btrash\b(?!:)", "Recycle Bin")]
LOGOFF = [(r"\bLog _Out\b", "Log _Off"), (r"\bLog Out\b", "Log Off"), (r"\bLog out\b", "Log off"),
          (r"\blog out\b", "log off"), (r"\bLogging out\b", "Logging off")]

DOMAINS = {
    "thunar": dict(
        exact={"File System": "Local Disk (C:)", "Computer": "My Computer", "Browse Network": "My Network Places",
               "Browse _Network": "My _Network Places", "Network": "My Network Places", "Mo_ve to Trash": "_Delete",
               "Move to Trash": "Delete", "Thunar": "Windows Explorer", "File Manager": "Windows Explorer",
               "Thunar File Manager": "Windows Explorer", "Thunar Preferences": "Folder Options",
               "Edit Thunar's Preferences": "Change folder options", "Desktop": "Desktop",
               "Restore (opposite of trash)": "Restore"},
        rules=[(r"\b[Tt]hunar [Ff]ile [Mm]anager\b", "Windows Explorer"), (r"\bThunar Bulk Rename\b", "Rename"), (r"\bThunar File Manager\b", "Windows Explorer"),
               (r"\b[Tt]hunar\b", "Windows Explorer"), (r"\bfile manager\b", "Windows Explorer"),
               (r"\bFile Manager\b", "Windows Explorer")] + TRASH + COMMON),
    "gvfs": dict(
        exact={"File System": "Local Disk (C:)", "Trash": "Recycle Bin", "Network": "My Network Places",
               "Windows Network": "Microsoft Windows Network", "Local Network": "Entire Network",
               "Computer": "My Computer"},
        rules=COMMON),
    "xfdesktop": dict(
        exact={"File System": "My Computer", "Desktop _Settings...": "P_roperties", "Desktop Settings": "Display Properties",
               "Mo_ve to Trash": "_Delete", "Create _Launcher...": "New _Shortcut...",
               "Create _URL Link...": "New Internet _Shortcut...", "Create _Folder...": "New _Folder",
               "Create _Folder": "New _Folder", "Create _Document": "_New", "Removable Devices": "Removable Disks",
               },
        rules=TRASH + COMMON),
    "xfce4-panel": dict(
        exact={"Panel": "Taskbar", "Panel Pr_eferences...": "P_roperties", "Panel Preferences": "Taskbar Properties",
               "Panel %d": "Taskbar %d", "The panel of the Xfce Desktop Environment": "The Windows taskbar",
               "Show Desktop": "Show Desktop", "Window Buttons": "Taskbar buttons",
               "Notification Area": "Notification Area", "Applications Menu": "Start", "Applications": "Programs",
               "Directory Menu": "Folder Menu", "Action Buttons": "Log Off / Shut Down"},
        rules=[(r"\bXfce Panel\b", "Taskbar"), (r"\bPanel\b", "Taskbar"), (r"\bpanel\b", "taskbar"),
               (r"\bpanels\b", "taskbars")] + LOGOFF + COMMON),
    "xfce4-session": dict(exact={}, rules=LOGOFF + COMMON),
    "xfce4-settings": dict(
        exact={"Settings Manager": "Control Panel", "Settings": "Control Panel", "Mouse and Touchpad": "Mouse",
               "Accessibility": "Accessibility Options", "Default Applications": "Programs"},
        rules=[(r"\bSettings Manager\b", "Control Panel")] + COMMON),
    "libxfce4ui": dict(exact={"About the Xfce Desktop Environment": "About Windows"}, rules=LOGOFF + COMMON),
    "exo": dict(exact={}, rules=COMMON),
    "garcon": dict(exact={"Settings": "Control Panel"}, rules=COMMON),
    "xfce4-notifyd": dict(exact={}, rules=COMMON),
    "xfce4-power-manager": dict(exact={"Power Manager": "Power Options"},
                                rules=[(r"\bXfce Power Manager\b", "Power Options"), (r"\bPower Manager\b", "Power Options")] + COMMON),
    "xfce4-screensaver": dict(exact={}, rules=[(r"\bXfce Screensaver\b", "Screen Saver")] + COMMON),
    "xfce4-whiskermenu-plugin": dict(exact={}, rules=COMMON),
    "update-notifier": dict(exact={"Software Updater": "Windows Update", "Software Updates": "Windows Update"},
                            rules=[(r"\bSoftware Updater\b", "Windows Update"), (r"\bUbuntu Pro\b", "Windows Update"), (r"\bUbuntu Advantage\b", "Windows Update"), (r"\bLivepatch updates\b", "critical updates"),
                                   (r"\bLivepatch\b", "Critical Update")] + COMMON),
    "update-manager": dict(exact={"Software Updater": "Windows Update"},
                           rules=[(r"\bSoftware Updater\b", "Windows Update"), (r"\bUbuntu Pro\b", "Windows Update"), (r"\bUbuntu Advantage\b", "Windows Update"), (r"\bLivepatch updates\b", "critical updates"),
                                  (r"\bLivepatch\b", "Critical Update")] + COMMON),
    "gtk30": dict(exact={"Other Locations": "My Computer", "Trash": "Recycle Bin", "Recent": "History",
                         "Computer": "My Computer", "Browse Network": "My Network Places",
                         "Networks": "My Network Places"}, rules=[]),
    "catfish": dict(exact={"Catfish": "Search", "Catfish File Search": "Search for Files or Folders"},
                    rules=[(r"\bCatfish\b", "Search")] + COMMON),
    "mousepad": dict(exact={"Mousepad": "Notepad"}, rules=[(r"\bMousepad\b", "Notepad")] + COMMON),
}
# en_GB catalog isn't shipped (or is sparse) for some domains: only the exact map is used
STRINGS_ONLY = {"gvfs"}


def run(*cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw).stdout


def parse_po(text):
    """Minimal parser for msgcat --no-wrap output: -> list of dict(ctx,id,plural)."""
    out, cur, key = [], {}, None

    def unq(s):
        return bytes(s[1:-1], "utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8")

    for line in text.splitlines() + [""]:
        if not line.strip():
            if "id" in cur and cur["id"]:
                out.append(cur)
            cur, key = {}, None
            continue
        if line.startswith("#"):
            continue
        m = re.match(r'^(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?) (".*")$', line)
        if m:
            key = {"msgctxt": "ctx", "msgid": "id", "msgid_plural": "plural"}.get(m.group(1))
            if key:
                cur[key] = unq(m.group(2))
        elif line.startswith('"') and key:
            cur[key] += unq(line)
    return out


def q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def transform(s, spec):
    if s in spec["exact"]:
        return spec["exact"][s]
    for pat, rep in spec["rules"]:
        s = re.sub(pat, rep, s)
    return re.sub(r"\bWindows Windows\b", "Windows", s)


def main():
    img, bdir = sys.argv[1], sys.argv[2]
    podir = os.path.join(bdir, "l10n")
    modir = os.path.join(bdir, "rootfs/usr/share/locale/en_US/LC_MESSAGES")
    os.makedirs(podir, exist_ok=True)
    os.makedirs(modir, exist_ok=True)
    for dom, spec in DOMAINS.items():
        entries = []
        if dom not in STRINGS_ONLY:
            src = None
            for d in ("usr/share/locale/en_GB/LC_MESSAGES", "usr/share/locale-langpack/en_GB/LC_MESSAGES"):
                p = os.path.join(img, d, dom + ".mo")
                if os.path.exists(p):
                    src = p
                    break
            if src is None:
                print("!! no en_GB catalog for", dom)
            else:
                entries = parse_po(run("msgcat", "--no-wrap", "-", input=run("msgunfmt", src)))
        seen = {(e.get("ctx"), e["id"]) for e in entries}
        for k in spec["exact"]:
            if (None, k) not in seen:
                entries.append({"id": k})
        body = ['msgid ""', 'msgstr ""', '"Project-Id-Version: PANELESS %s\\n"' % dom, '"Language: en_US\\n"', '"PO-Revision-Date: 2026-12-22 00:00+0000\\n"', '"Last-Translator: PANELESS\\n"', '"Language-Team: PANELESS\\n"', '"MIME-Version: 1.0\\n"', '"Content-Transfer-Encoding: 8bit\\n"', '"Content-Type: text/plain; charset=UTF-8\\n"',
                '"Plural-Forms: nplurals=2; plural=(n != 1);\\n"',
                '"X-Generator: PANELESS branding/tools/build_l10n.py\\n"', ""]
        n = 0
        for e in entries:
            new = transform(e["id"], spec)
            newp = transform(e["plural"], spec) if "plural" in e else None
            if new == e["id"] and (newp is None or newp == e["plural"]):
                continue
            n += 1
            if "ctx" in e:
                body.append("msgctxt " + q(e["ctx"]))
            body.append("msgid " + q(e["id"]))
            if newp is not None:
                body += ["msgid_plural " + q(e["plural"]), "msgstr[0] " + q(new), "msgstr[1] " + q(newp)]
            else:
                body.append("msgstr " + q(new))
            body.append("")
        po = os.path.join(podir, dom + ".po")
        open(po, "w", encoding="utf-8").write("\n".join(body))
        subprocess.run(["msgfmt", "-c", "-o", os.path.join(modir, dom + ".mo"), po], check=True)
        print(f"{dom}: {n} strings")


if __name__ == "__main__":
    main()
