#!/usr/bin/env python3
"""Generate Win2K-named .desktop overrides into rootfs/usr/local/share/applications.

Usage: gen_desktop_overrides.py <extracted image root> <branding/rootfs>
Each override is the image's original file with every localized Name/GenericName/
Comment/Keywords/X-GNOME-FullName dropped (so no locale brings "Xfce"/"Thunar" back),
then the keys below set. Exec, MimeType, Categories etc. are kept, so apps stay
runnable and keep their file associations. Desktop file ID stays the same, so the copy
in /usr/local/share/applications shadows the packaged one (XDG_DATA_DIRS order is
fixed by /etc/X11/Xsession.d/62paneless-branding so this also beats /usr/share/xubuntu).

owner = workstream that owns the real Win2K replacement; those files are installed
with `cp -n` (no-clobber) AFTER the other workstreams, so theirs always win.
"""
import os, re, sys

H = {"NoDisplay": "true"}  # hide from menus, still runnable
# id: (owner, {key: value})
MAP = {
    # ---- shell / Explorer ----
    "thunar.desktop": ("branding", {"Name": "Windows Explorer", "GenericName": None,
                       "Comment": "Displays the files and folders on your computer", "Icon": "system-file-manager"}),
    "xfce4-file-manager.desktop": ("branding", H),
    "thunar-bulk-rename.desktop": ("branding", {"Name": "Rename", "GenericName": None, "Comment": "Renames multiple files", "NoDisplay": "true"}),
    "Thunar-bulk-rename.desktop": ("branding", {"Name": "Rename", "NoDisplay": "true"}),
    "thunar-settings.desktop": ("apps", {"Name": "Folder Options",
                                "Comment": "Customizes the display of files and folders, changes file associations, and makes network files available offline"}),
    "thunar-volman-settings.desktop": ("branding", H),
    "xfce4-about.desktop": ("branding", {"Name": "About Windows", "Comment": "Displays the Windows version and licence information",
                            "Exec": "winver", "Icon": "start-here", "NoDisplay": "true"}),
    "xfce4-appfinder.desktop": ("startmenu", H),
    "xfce4-run.desktop": ("startmenu", {"Name": "Run...", "Comment": "Opens a program, folder, document, or Web site", "NoDisplay": "true"}),
    "xfce4-session-logout.desktop": ("startmenu", {"Name": "Shut Down...", "Comment": "Shuts down or restarts the computer", "NoDisplay": "true"}),
    "org.xfce.Catfish.desktop": ("startmenu", {"Name": "Search for Files or Folders", "GenericName": None,
                                 "Comment": "Searches for files or folders on your computer"}),
    "xfhelp4.desktop": ("everyday", {"Name": "Help", "Comment": "Opens Windows Help", "NoDisplay": "true"}),
    "feh.desktop": ("branding", H),
    "ubuntu-desktop-bootstrap_ubuntu-desktop-bootstrap.desktop": ("branding", {"Name": "Windows 2000 Setup",
                     "Comment": "Installs Windows 2000 Professional on this computer"}),
    # ---- apps with Win2K equivalents (owned elsewhere: fallback names only) ----
    "org.xfce.mousepad.desktop": ("apps", {"Name": "Notepad", "GenericName": None,
                                  "Comment": "Creates and edits text files using basic text formatting", "Icon": "accessories-text-editor"}),
    "xfce4-terminal.desktop": ("cmd", {"Name": "Command Prompt", "GenericName": None,
                               "Comment": "Performs text-based (command-line) functions", "Icon": "utilities-terminal"}),
    "xfce4-terminal-emulator.desktop": ("cmd", H),
    "xfce4-terminal-settings.desktop": ("cmd", {"Name": "Command Prompt Properties", "Comment": "Changes Command Prompt options", "NoDisplay": "true"}),
    "debian-xterm.desktop": ("cmd", H),
    "debian-uxterm.desktop": ("cmd", H),
    "xfce4-taskmanager.desktop": ("security", {"Name": "Task Manager", "GenericName": None,
                                  "Comment": "Provides information about programs and processes running on your computer"}),
    "mate-calc.desktop": ("accessories", {"Name": "Calculator", "GenericName": None,
                          "Comment": "Performs basic arithmetic tasks with an on-screen calculator"}),
    "gucharmap.desktop": ("accessories", {"Name": "Character Map",
                          "Comment": "Selects special characters and copies them to your document"}),
    "org.gnome.Mines.desktop": ("accessories", {"Name": "Minesweeper", "Comment": "Uncover all the squares that do not contain mines"}),
    "org.xfce.ristretto.desktop": ("accessories", {"Name": "Imaging", "GenericName": None,
                                   "Comment": "Views, annotates and manages images"}),
    "org.xfce.Parole.desktop": ("accessories", {"Name": "Windows Media Player", "GenericName": None,
                                "Comment": "Plays digital media including audio, video and animation files", "Icon": "multimedia-video-player"}),
    "onboard.desktop": ("accessories", {"Name": "On-Screen Keyboard", "GenericName": None,
                        "Comment": "Displays a keyboard that is controlled by a mouse or switch input device",
                        "Exec": "osk", "Icon": "paneless-osk", "StartupWMClass": "paneless-osk"}),
    "onboard-settings.desktop": ("accessories", H),
    "xfce4-screenshooter.desktop": ("branding", H),
    "xfce4-dict.desktop": ("branding", H),
    "xfburn.desktop": ("branding", {"Name": "CD Writing", "GenericName": None, "Comment": "Writes files, music and disc images to CDs", "NoDisplay": "true"}),
    "engrampa.desktop": ("branding", {"Name": "Archive Manager", "GenericName": None, "Comment": "Opens, creates and extracts compressed files", "NoDisplay": "true"}),
    "gdebi.desktop": ("pkginstall", {"NoDisplay": "true", "MimeType": None}),  # .deb = paneless-pkgsetup
    "info.desktop": ("branding", H),
    "vim.desktop": ("branding", H),
    "org.bluesabre.Mugshot.desktop": ("branding", H),
    "org.bluesabre.SgtLauncher.desktop": ("accessories", H),
    "org.gnome.baobab.desktop": ("branding", H),
    "gparted.desktop": ("admintools", H),
    "org.gnome.DiskUtility.desktop": ("admintools", {"Name": "Disk Management", "Comment": "Manages disks and volumes"}),
    "atril.desktop": ("branding", {"Name": "Document Viewer", "GenericName": None, "Comment": "Views and prints documents"}),
    "xfce4-mail-reader.desktop": ("logon-browser", {"Name": "Outlook Express", "Comment": "Reads and sends e-mail and news", "Icon": "internet-mail"}),
    "xfce4-web-browser.desktop": ("logon-browser", H),
    "update-manager.desktop": ("everyday", {"Name": "Windows Update", "GenericName": None,
                               "Comment": "Keeps your computer up to date with the latest updates", "Icon": "system-software-update",
                               "Exec": "paneless-windowsupdate", "NoDisplay": "true"}),  # pkginstall: never Software Updater
    "software-properties-gtk.desktop": ("everyday", H),
    "software-properties-drivers.desktop": ("admintools", H),
    "snap-store_snap-store.desktop": ("pkginstall", {"Name": "Add/Remove Programs", "Comment": "Installs and removes programs and Windows components",
                                      "NoDisplay": "true", "MimeType": None}),  # Add/Remove = paneless-cpl2 appwiz
    "synaptic.desktop": ("apps", H),
    "firmware-updater_firmware-updater.desktop": ("branding", H),
    "simple-scan.desktop": ("apps", {"Name": "Scanners and Cameras", "Comment": "Adds, removes, and configures scanners and cameras"}),
    "nm-connection-editor.desktop": ("network", {"Name": "Network and Dial-up Connections",
                                     "Comment": "Connects to other computers, networks, and the Internet"}),
    # ---- Control Panel applets (apps owns the Control Panel folder) ----
    "xfce-settings-manager.desktop": ("apps", {"Name": "Control Panel", "Comment": "Provides options for you to customize your computer",
                                      "Icon": "preferences-system"}),
    "xfce-display-settings.desktop": ("apps", {"Name": "Display", "Comment": "Changes the appearance of your desktop, such as the background, screen saver, colors, font sizes, and screen resolution"}),
    "xfce-backdrop-settings.desktop": ("apps", {"Name": "Wallpaper", "Comment": "Changes the desktop background"}),
    "xfce-ui-settings.desktop": ("apps", {"Name": "Appearance", "Comment": "Changes window colors and fonts"}),
    "xfce-keyboard-settings.desktop": ("apps", {"Name": "Keyboard", "Comment": "Customizes your keyboard settings, such as the cursor blink rate and the character repeat rate"}),
    "xfce-mouse-settings.desktop": ("apps", {"Name": "Mouse", "Comment": "Customizes your mouse settings, such as the button configuration, double-click speed, mouse pointers, and motion speed"}),
    "xfce4-accessibility-settings.desktop": ("apps", {"Name": "Accessibility Options", "Comment": "Adjusts your computer settings for vision, hearing, and mobility"}),
    "xfce4-power-manager-settings.desktop": ("apps", {"Name": "Power Options", "GenericName": None, "Comment": "Configures energy-saving settings for your computer"}),
    "xfce4-screensaver-preferences.desktop": ("apps", {"Name": "Screen Saver", "GenericName": None, "Comment": "Changes the screen saver"}),
    "time.desktop": ("apps", {"Name": "Date/Time", "Comment": "Sets the date, time, and time zone for your computer"}),
    "users.desktop": ("apps", {"Name": "Users and Passwords", "Comment": "Manages users and passwords for this computer"}),
    "gnome-language-selector.desktop": ("apps", {"Name": "Regional Options", "Comment": "Customizes settings for the display of languages, numbers, times, and dates"}),
    "panel-preferences.desktop": ("startmenu", {"Name": "Taskbar & Start Menu", "Comment": "Customizes the Start menu and the taskbar"}),
    "system-config-printer.desktop": ("apps", {"Name": "Printers", "GenericName": None, "Comment": "Adds, removes, and changes settings for printers"}),
    "org.gnome.font-viewer.desktop": ("apps", {"Name": "Fonts", "Comment": "Displays and manages fonts on your computer"}),
    "org.pulseaudio.pavucontrol.desktop": ("apps", {"Name": "Volume Control", "GenericName": None, "Comment": "Adjusts the volume"}),
    "xfce4-mime-settings.desktop": ("apps", H),
    "xfce4-settings-editor.desktop": ("admintools", H),
    "xfce-wm-settings.desktop": ("apps", H),
    "xfce-wmtweaks-settings.desktop": ("apps", H),
    "xfce-workspaces-settings.desktop": ("apps", H),
    "xfce-session-settings.desktop": ("apps", H),
    "xfce4-color-settings.desktop": ("apps", H),
    "xfce4-notifyd-config.desktop": ("apps", H),
    "xfce4-clipman.desktop": ("branding", H),
    "xfce4-clipman-settings.desktop": ("branding", H),
    "org.xfce.PanelProfiles.desktop": ("branding", H),
    "menulibre.desktop": ("startmenu", H),
    "lightdm-gtk-greeter-settings.desktop": ("logon-browser", H),
}

LOCALIZED = re.compile(r"^((Name|GenericName|Comment|X-GNOME-FullName)\[[^]]+\]|Keywords(\[[^]]+\])?)=")
DIRS = ["usr/share/xubuntu/applications", "usr/share/applications", "var/lib/snapd/desktop/applications"]


def rewrite(text, keys):
    out, section, done = [], None, set()
    lines = text.splitlines()
    for line in lines:
        if line.startswith("["):
            if section == "[Desktop Entry]":
                out.extend(_missing(keys, done))
            section = line.strip()
            out.append(line)
            continue
        if LOCALIZED.match(line):
            continue
        k = line.split("=", 1)[0] if "=" in line and not line.startswith("#") else None
        if section == "[Desktop Entry]" and k in keys:
            if k not in done and keys[k] is not None:
                out.append(f"{k}={keys[k]}")
            done.add(k)
            continue
        if section == "[Desktop Entry]" and k == "Hidden":
            continue
        out.append(line)
    if section == "[Desktop Entry]":
        out.extend(_missing(keys, done))
    return "\n".join(out).rstrip("\n") + "\n"


def _missing(keys, done):
    return [f"{k}={v}" for k, v in keys.items() if k not in done and v is not None]


def main():
    img, rootfs = sys.argv[1], sys.argv[2]
    dst = os.path.join(rootfs, "usr/local/share/applications")
    os.makedirs(dst, exist_ok=True)
    owners = {}
    for fid, (owner, keys) in sorted(MAP.items()):
        cands = [os.path.join(img, d, fid) for d in DIRS if os.path.exists(os.path.join(img, d, fid))]
        if not cands:
            print("!! not in image:", fid)
            continue
        # Xubuntu hides some apps with Name-less stub files; prefer a complete original
        src = next((c for c in cands if re.search(r"^Name=", open(c, encoding="utf-8").read(), re.M)), cands[0])
        text = open(src, encoding="utf-8").read()
        if not re.search(r"^Name=", text, re.M):
            text = text.replace("[Desktop Entry]\n", "[Desktop Entry]\nName=%s\n" % fid[:-8], 1)
        if "Install RELEASE" in text or fid.startswith("ubuntu-desktop-bootstrap"):
            text = text.replace("Install RELEASE", "Windows 2000 Setup")
        if fid == "thunar.desktop":
            text = (text.replace("Name=Computer", "Name=My Computer").replace("Name=Trash", "Name=Recycle Bin")
                    .replace("Name=Home", "Name=My Documents")
                    .replace("Exec=thunar %U\n\n[Desktop Action open-computer]",
                             "Exec=paneless-explore mydocs\n\n[Desktop Action open-computer]"))
        body = ("# PANELESS branding override of %s (owner: %s). Presentation only.\n" % (src[len(img):], owner)
                + rewrite(text, keys))
        open(os.path.join(dst, fid), "w", encoding="utf-8").write(body)
        owners.setdefault(owner, []).append(fid)
    with open(os.path.join(rootfs, "..", "desktop-owners.txt"), "w") as f:
        for o, ids in sorted(owners.items()):
            f.write(f"{o}: {' '.join(ids)}\n")
    print("wrote", sum(len(v) for v in owners.values()), "overrides")


if __name__ == "__main__":
    main()
