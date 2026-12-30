# programs: how to merge

No new Ubuntu packages, nothing in sudoers or polkit, no compiled parts. Everything runs as the user.

## 1. Patches (from the project root, in this order: `patch -p1 < qa/round9/programs/patches/NAME`)

| Patch | Layer changed | What |
| --- | --- | --- |
| 01-filetypes | linuxapps, accessories | default programs: pictures → Imaging, .chm .hlp .reg .clp, XML → Internet Explorer |
| 02-start-menu | startmenu | Imaging, Internet Connection Wizard, "Freecell", the CD's own info tips |
| 02b-run-names | shell3 | Run: clipbrd kodakimg kodakprv wangimg icwconn1 inetwiz wscript cscript mshta hh winhlp32 fontview mobsync wab |
| 03-games | accessories | Minesweeper xyzzy, FreeCell Ctrl+Shift+F10 |
| 04-message-letters | accessories | Y, N, R, A, I answer the accessories' message boxes (needs keys/, as now) |
| 05-shown-paths | appsreal | accessories show `C:\Documents and Settings\...` as Explorer does |
| 06-wine-path | wine | `paneless-wine path FILE [NAME]`, with the "Please wait" and the error box |
| 07-connection-wizard | network | paneless-connect-wizard opens the new wizard; `--network` = as before |
| 08-help | everyday | two new topics, proxy section |

Dry run in sequence against the tree of 2026-12-24: clean. Also tried on top of the round 9 copies of **cmdline** (startmenu, programs.txt,
paneless-wine), **consoles** (programs.txt) and **controlpanel** (common.py): clean with offsets. Merge by patch, never by copying the
whole file, or one area undoes the other. After `accessories/` `common.py` is patched, controlpanel's copy needs patch 04 too.

## 2. New files (copy from `qa/round9/programs/rootfs`)

| Files | Suggested layer |
| --- | --- |
| `usr/lib/paneless-accessories/w2k/{imaging,imgdoc,imgscan,clipbrd}.py`, `usr/share/paneless-accessories/{imaging,clipbrd}/`, `usr/local/bin/paneless-{imaging,clipbrd}`, `usr/share/applications/paneless-clipbrd.desktop` | accessories |
| `usr/share/paneless/cpl2/dlg/{kodakimg,imgcmn,imgthumb,imgscan,imgadmin,oiui400,clipbrd}/` | accessories (read by both; from the CD's resources) |
| `usr/lib/paneless/cpl2/icw.py`, `usr/local/bin/paneless-icw`, `usr/share/applications/paneless-icw.desktop` | network |
| `usr/local/lib/paneless/winprogs`, `usr/share/applications/paneless-{wscript,mshta,hh,winhlp32,regfile}.desktop`, `usr/share/mime/packages/paneless-programs.xml` | wine |
| `usr/share/icons/Win2K/*/apps/paneless-{icw,clipbrd}.png` | icons |
| `usr/share/paneless/help/topics/{imgtasks,clipbrd}.htm` | everyday |

Executable: the four in `usr/local/bin` and `winprogs`. The files that must be the same twice (`oexpress/`, `oedialogs/`, `oesweep/`
and `rootfs/`) are not touched.

## 3. Afterwards

- Build: `update-mime-database /usr/share/mime`, `update-desktop-database`, `gtk-update-icon-cache` after the files are in.
- Installed machines: the Start menu runs all the time; until the next logon it opens the old Imaging. Restart `paneless-startmenu`
  in the update step, or say that a logon is needed.
- Ristretto stays installed (the image's other parts name it) but opens nothing by default any more.
- People who chose a program for pictures themselves keep it (`~/.config/mimeapps.list` wins).

## 4. How it was tested

`tools/map.py` writes MAP.tsv from `tools/map-rows.py`. `tools/build_imaging.py` and `tools/build_icons.py` made the pictures and templates from the
CD's files. Tested with real keys and clicks in a 1x session, and in a machine started from trial15 at 2x with these files put in: Start menu,
Run, double clicks, printing to a PostScript listener.
