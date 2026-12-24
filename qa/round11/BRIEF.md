# Round 11: the differences that are left

The owner's goal: indistinguishable from Windows 2000, 1:1 wherever possible, real Xubuntu behind it. Round 10 compared 82 windows with real pictures (`qa/round10/look/TABLE.tsv`): 31 still differ in drawing. It counted
39 functions as missing. This round closes every one of them that has a cause we can change, and says for each other one, with proof, why not.

`qa/round9/BRIEF.md` and `qa/round10/BRIEF.md` apply in full (no fakes, security rules, no sudo, no downloads of programs, no agents of your own, edit only your own folder, real pictures as yardstick), with these changes:
- Your folder: `qa/round11/<area>/` with `patches/`, `rootfs/`, `REPORT.md` (80 lines at most), `INTEGRATION.md`, `TABLE.tsv` (format of round 10's look, only your rows, measured before and after) and/or `MAP.tsv`, `compare/`, `screenshots/`.
- The project tree is the truth and equals release 6 = `/var/tmp/ment2k-build/vm/final18.iso` (read only). Patches against it, one topic each, `patch -p1 --dry-run` clean in sequence.
- Installed machine: `<scratch>/vmslot.sh bash qa/round11/installed.sh <area> <VNC> [2x]`; live machine as in round 9's brief with final18.iso. VNC installed/live: dialogs 61/71, frames 62/72, tools 63/73.
- `qa/round10/look/tools`, `refs`, `pairs*.tsv` hold the way of measuring: use it, don't invent another. Put ours in the state of the reference (same size, tab, options, list position) before measuring.
- A difference counts as closed when the pixels are equal, or when what is left is only content (names, dates, numbers, devices of the machine).
- Files changed in the texts of messages: every message function passes its text through `ment2k_words.plain()`; a new one must too.
- Pictures that our build redraws: read the rule about `recolor-assets.py` in CLAUDE.md.
- Microsoft's art may come from the CD files in `<scratch>` (extracted pictures, icons, strings only). The CD files themselves never go into the project.
- Everything at 1x AND 2x (the Pixelbook runs 2x).
- The owner decides, so do not build: Fax, Phone Dialer, NetMeeting, Hibernate, Offline Files, Ctrl+Alt+Del before logon, EFS, quota, VPN server or L2TP, camera program, input methods.
- Delete your own `disk.raw` at the end by its literal path; if refused, leave it and say so.

## Areas
- **dialogs** (cpl2, shellfolders, network, everyday, filedlg, accessories2): LAN Properties (height, rows of 17 px, bar, Sharing page only if real), TCP/IP Properties (never measured), Regional Options General (list of languages) and Date,
  Power UPS (picture button), Date/Time (PM, arrow, hands), Display Appearance (1 px) and Effects, Font, Color (steps of the field: read the arithmetic out of comdlg32), Open (Views icon), Add Printer Wizard (the CD's own picture:
  which bitmap does printui.dll use?), Getting Started (heading), Mouse Pointers. Functions: Display > Settings > Advanced pages Troubleshooting and Color Management (colord), the same picture on a second monitor, sound over HDMI
  and headset profiles (Sounds and Multimedia > Hardware > Properties or a fitting place), DNS suffix, plus the untested rows of round 9's controlpanel map that a test machine can prove.
- **frames** (fidelity4, hidpi2/marco, explorer, xfdesktop, logon-browser, iefonts, accessories, cmd): greyed Maximize in Calculator, Sound Recorder and Volume Control, and Edit/Defaults/Properties in the Command Prompt's system menu by
  Alt+Space: both need marco. You may build patched marco and xfdesktop packages in your scratch folder (`hidpi2/marco/build-marco.sh`, `animations/tools/broot`, `<scratch>/xfd/go.sh`, CLAUDE.md "marco"), always with ALL
  existing patches and the next +ment2k number. "Places" 1 px, Command Prompt's close button edge, WordPad's hatch, My Computer's heading, Control Panel's second line, Search (as a bar of Explorer now), Recycle Bin, Help start page
  (texts, underlines, the three photographs from the CD's help file), Internet Explorer (never measured: window, toolbar, address bar, status bar).
- **tools** (admintools, toolsreal, systools, security, cmd, shellnet): Services (sort arrow, columns without a scroll bar, underlines), service Properties (3 px, Start parameters), System Information (rows, columns, toolbar), Device Manager,
  Registry Editor (columns), Network and Dial-up Connections, Folder Options View, Disk Management, Event Viewer, Performance, Backup Wizard page "Items to Back Up", Paint against the CD's resources where no English picture exists.
  Functions: msinfo32 Find and Print, Device Manager Print, dxdiag's tests, certmgr personal certificates (import and export of the user's own only, never trusted roots), Computer Management's Logical Drives properties, Set Program
  Access and Defaults (SP4 has it: Add/Remove Programs), `recover`, account lockout, SMART state, sftp/ftp/NFS places against a server on a second own test machine or in the same one, and every other `untested` row a machine can prove.
