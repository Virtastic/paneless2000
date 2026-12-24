#!/usr/bin/env python3
"""en_US catalogs that only hold the strings that change (same idea as branding/tools/build_l10n.py). Needs msgfmt."""
import os, subprocess, tempfile
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../rootfs/usr/share/locale/en_US/LC_MESSAGES")
EXIT = {"_Quit": "E_xit", "Quit": "Exit"}
D = {
 "atril": {"Atril Document Viewer": "Document Viewer", "MATE Document Viewer": "Document Viewer", "About Atril Document Viewer": "About Document Viewer",
           "A Document Viewer for the MATE desktop environment": "Atril, a viewer for PDF, PostScript and other documents",
           "Atril is a simple multi-page document viewer.": "Atril is a simple multi-page document viewer."},
 "engrampa": {**EXIT, "Engrampa": "Archive Manager", "Engrampa Archive Manager": "Archive Manager", "Dis_play the Engrampa Manual": "Display the manual",
              "Engrampa is an archive manager for the MATE Desktop Environment.": "Engrampa is an archive manager.",
              "_Archive": "_File", "Stat_usbar": "Status _Bar", "Contents": "Help Topics", "_About": "_About Archive Manager", "_Last Output": "_Last Results",
              "%d %B %Y, %H:%M": "%-m/%-d/%Y %-I:%M %p", "Archive": "File",
              "Show the _Files and Quit": "Show the _Files and Exit",
              "Command _Line Output": "_Details"},
 "hexchat": {**EXIT, "Quit HexChat?": "Exit HexChat?"},
 "gimp30": {**EXIT, "Quit GIMP": "Exit GIMP", "Quit the GNU Image Manipulation Program": "Exit the GNU Image Manipulation Program"},
 "rhythmbox": EXIT, "transmission-gtk": {**EXIT, "_Quit Now": "E_xit Now", "Mo_ve torrent file to the trash": "Mo_ve torrent file to the Recycle Bin"}, "simple-scan": EXIT,
 "parole": {**EXIT, "Parole Media Player": "Windows Media Player", "Parole Media Player cannot start.": "Windows Media Player cannot start.",
            "Parole Preferences": "Options", "Parole Plugins": "Plug-ins", "Parole needs <b>%s</b> to play this file.": "Windows Media Player needs <b>%s</b> to play this file.",
            "Please restart Parole for this change to take effect.": "Please restart Windows Media Player for this change to take effect.",
            "Parole can be minimized to the system tray instead.": "Windows Media Player can be minimized to the notification area instead.",
            "A modern simple media player for the Xfce Desktop Environment.": "Parole, a simple media player."},
 "ristretto": {**EXIT, "Image Viewer": "Imaging", "Ristretto Image Viewer": "Imaging", "Image Viewer Preferences": "Options", "Quit Ristretto": "Exits Imaging",
               "Display information about ristretto": "Displays information about Imaging", "Display ristretto user manual": "Displays the manual",
               "Ristretto is an image viewer for the Xfce desktop environment.": "Ristretto is a fast and lightweight image viewer.",
               "_Go": "_Page", "Press open to select an image": "For Help, press F1", "Zoom _Fit": "_Best Fit",
               "An error occurred when sending image '%s' to trash": "Cannot delete %s.",
               "Are you sure you want to send image '%s' to trash?": "Are you sure you want to send '%s' to the Recycle Bin?"},
}
q = lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
os.makedirs(OUT, exist_ok=True)
for dom, m in D.items():
    with tempfile.NamedTemporaryFile("w", suffix=".po") as f:
        f.write('msgid ""\nmsgstr "Language: en_US\\nContent-Type: text/plain; charset=UTF-8\\n"\n\n')
        for k, v in m.items():
            if k != v: f.write(f"msgid {q(k)}\nmsgstr {q(v)}\n\n")
        f.flush(); subprocess.run(["msgfmt", "-o", f"{OUT}/{dom}.mo", f.name], check=True)
